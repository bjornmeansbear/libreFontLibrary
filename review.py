#!/usr/bin/env python3
"""Wjould you use it? Yes, no or maybe to each face from other people's lists (see lists.py).

  python3 review.py          opens http://localhost:8765
  python3 review.py 9000     another port

Answers go to lists/decisions.json. build_manifest.py adds every "yes" to
fonts.toml and takes out every "no" (a "maybe" changes nothing).
A "source" is a place with many faces, not one face; those are collected in
lists/sources.md. verify.py and fetch.py take the rest from there.
Everything is asked about, the faces already in the library included: the
question is whether I'd really use it. Runs only on this machine.
"""
import json, re, sys, tomllib, urllib.parse, webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LISTS = ROOT / "lists"
DECISIONS = LISTS / "decisions.json"
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
FILES = {
    "/": (ROOT / "review/index.html", "text/html; charset=utf-8"),
    "/kit.css": (ROOT / "review/kit.css", "text/css"),
    "/favicon.svg": (ROOT / "review/favicon.svg", "image/svg+xml"),
    "/basteleur.otf": (next((ROOT / "Families/Basteleur").rglob("*Bold*.otf"), None), "font/otf"),
}


def decisions():
    return json.loads(DECISIONS.read_text()) if DECISIONS.exists() else {}


def local_font(name):
    """A file already here, so a face I have can be set from this machine."""
    folder = ROOT / "Families" / re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")
    source = folder / ".source.json"
    files = []
    if source.exists():
        files = [folder / f for f in json.loads(source.read_text())["files"]]
    claims = ROOT / "audit/claims.json"      # the loose 2019 files in Unsorted/
    if not files and claims.exists():
        files = [ROOT / f for f, family in json.loads(claims.read_text()).items() if family == name]
    return min((f for f in files if f.exists()), default=None, key=lambda f: (
        "italic" in f.name.lower() or "oblique" in f.name.lower(),
        not re.search(r"regular|variable|\[wght", f.name, re.I), len(f.name)))


def faces():
    """Every list merged: one entry per face, however many lists carry it."""
    mine = tomllib.loads((ROOT / "fonts.toml").read_text())["family"]
    names = {k: f["name"] for f in mine for k in [*f.get("match", []), norm(f["name"])]}
    repos = {f["upstream"].lower().rstrip("/"): f["name"] for f in mine
             if re.search(r"github\.com|gitlab\.com|fonts\.google\.com/specimen", f["upstream"])}
    # Once said no, a face leaves fonts.toml; remember it by every name it went by.
    said = {k: d for d in decisions().values() for k in [norm(d["name"])]}
    said |= decisions()
    measured = ROOT / "audit/styles.json"
    measured = json.loads(measured.read_text()) if measured.exists() else {}
    out = {}
    library = {"about": {"name": "your library"}, "fonts": [
        {"slug": norm(f["name"]), "name": f["name"], "designer": f.get("foundry", ""), "category": "",
         "page": f["upstream"], "upstream": f["upstream"], "specimen": "",
         "license": "" if f["license"] == "unverified" else f["license"],
         "wordmark": ""} for f in mine]}
    sources = [("library", library)] + [(p.stem, json.loads(p.read_text()))
                                        for p in sorted(LISTS.glob("*.json")) if p != DECISIONS]
    for source, d in sources:
        for f in d["fonts"]:
            listed = norm(f["name"]) or f["slug"]
            have = repos.get(f["upstream"].lower().rstrip("/")) or names.get(listed)
            key = norm(have) if have else listed
            face = out.get(key)
            if not face:
                face = out[key] = {**f, "key": key, "name": have or f["name"], "owned": bool(have),
                                   "lead": f.get("lead", False) and not have, "lists": [], "aka": []}
                if have and local_font(have):
                    face["specimen"] = "/font/" + urllib.parse.quote(key)
            for field in ("specimen", "license", "wordmark", "summary", "designer", "category"):
                face[field] = face.get(field) or f.get(field, "")
            face["styles"] = face.get("styles") or f.get("styles")
            face["aka"].append(listed)
            if not any(l["id"] == source for l in face["lists"]):
                face["lists"].append({"id": source, "name": d["about"]["name"], "page": f["page"]})
    for face in out.values():
        # what was measured from files beats what a list says about them
        face["styles"] = ((face["owned"] and measured.get("family:" + face["key"]))
                          or measured.get(face["upstream"]) or face.get("styles"))
        cuts = (face["styles"] or {}).get("cuts")
        if not face["specimen"] and cuts:      # any file styles.py found will do
            face["specimen"] = min(cuts, key=lambda c: abs(c.get("weight", 400) - 400))["url"]
        face["decided"] = next((said[k]["choice"] for k in [face["key"], *face["aka"]] if k in said), None)
    return list(out.values())


def decide(key, choice, name=""):
    d = decisions()
    if choice is None:
        d.pop(key, None)
    else:
        face = next(f for f in faces() if f["key"] == key)
        d[key] = {"choice": choice, "name": (face["lead"] and name.strip()) or face["name"],
                  "upstream": face["upstream"], "lists": [l["id"] for l in face["lists"] if l["id"] != "library"],
                  "date": date.today().isoformat()}
    tmp = DECISIONS.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    tmp.replace(DECISIONS)
    places = sorted((v for v in d.values() if v["choice"] == "source"), key=lambda v: v["name"].lower())
    link = lambda v: f"- [{v['name'].replace('[', '(').replace(']', ')')}](<{v['upstream']}>)\n"
    (LISTS / "sources.md").write_text(
        "# Places to find more\n\nMarked \"Source\" in review.py, which writes this file.\n\n"
        + "".join(map(link, places)))


class Handler(BaseHTTPRequestHandler):
    def local(self):
        """Only answer pages served from here, not other sites open in the browser."""
        port = self.server.server_port
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (not origin or origin.split("//")[-1] in hosts)

    def reply(self, body, kind="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.local():
            return self.reply(b"", status=403)
        if self.path == "/data":
            return self.reply(json.dumps({"faces": faces(), "decisions": decisions()}).encode())
        path, kind = FILES.get(self.path, (None, None))
        if self.path.startswith("/file/"):   # only font files styles.py listed
            asked = urllib.parse.unquote(self.path[6:])
            allowed = {urllib.parse.unquote(c["url"][6:]) for f in faces() if f["styles"]
                       for c in f["styles"].get("cuts", []) if c["url"].startswith("/file/")}
            path, kind = (ROOT / asked if asked in allowed else None), "font/otf"
        if self.path.startswith("/font/"):
            key = urllib.parse.unquote(self.path[6:])
            face = next((f for f in faces() if f["key"] == key and f["owned"]), None)
            path, kind = face and local_font(face["name"]), "font/otf"
        if path and path.exists():
            return self.reply(path.read_bytes(), kind)
        self.reply(b"", status=404)

    def do_POST(self):
        if (not self.local() or self.path != "/decide"
                or self.headers.get("Content-Type") != "application/json"):
            return self.reply(b"", status=403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if d["choice"] not in ("yes", "no", "maybe", "source", None):
                raise ValueError
            decide(d["key"], d["choice"], str(d.get("name", "")))
        except (ValueError, KeyError, StopIteration):
            return self.reply(b"", status=400)
        self.reply(b"{}")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if not any(p != DECISIONS for p in LISTS.glob("*.json")):
        sys.exit("No lists yet. Run: python3 lists.py")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"http://localhost:{port}  (Ctrl-C to stop)")
    webbrowser.open(f"http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
