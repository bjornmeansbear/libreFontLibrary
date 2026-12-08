#!/usr/bin/env python3
"""How much is in each face: weights, italics, variable axes. For review.py.

  python3 styles.py          anything not looked up yet
  python3 styles.py --all    look everything up again

Reads, best first: the files already here, Google's METADATA.pb, the file list
of a GitHub (needs gh) or GitLab repo. Writes audit/styles.json, keyed by
upstream. Standard library only.
"""
import json, re, shutil, struct, subprocess, sys, tomllib, urllib.parse, urllib.request, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "audit/styles.json"
UA = {"User-Agent": "libreFontLibrary-styles"}
FONT = re.compile(r"\.(otf|ttf|woff2?)$", re.I)
IS_VAR = re.compile(r"\[|variable|(^|[-_])vf\b|vf\.\w+$", re.I)
ITALIC = re.compile(r"italic|oblique|[-_](it|ita)\b", re.I)
WEIGHTS = (("hairline", 100), ("thin", 100), ("extralight", 200), ("ultralight", 200),
           ("semibold", 600), ("demibold", 600), ("extrabold", 800), ("ultrabold", 800),
           ("light", 300), ("medium", 500), ("black", 900), ("heavy", 900), ("bold", 700))
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def get(url, limit=8_000_000):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read(limit)


def tables(data):
    """The sfnt tables of an otf, ttf or woff. woff2 needs Brotli, so none."""
    if data[:4] == b"wOFF":
        out = {}
        for i in range(struct.unpack(">H", data[12:14])[0]):
            tag, off, size, full = struct.unpack(">4sIII", data[44 + 20 * i:60 + 20 * i])
            raw = data[off:off + size]
            out[tag] = zlib.decompress(raw) if size < full else raw
        return out
    if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        return {}
    out = {}
    for i in range(struct.unpack(">H", data[4:6])[0]):
        tag, _, off, size = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        out[tag] = data[off:off + size]
    return out


def inside(data):
    """(weight, italic, variable axes) as the font itself says, or None."""
    try:
        t = tables(data)
        if b"OS/2" not in t:
            return None
        weight = struct.unpack(">H", t[b"OS/2"][4:6])[0]
        italic = bool(struct.unpack(">H", t[b"OS/2"][62:64])[0] & 1)
        axes = []
        if f := t.get(b"fvar"):
            start, _, count, size = struct.unpack(">HHHH", f[4:12])
            for i in range(count):
                tag, low, default, high = struct.unpack(">4siii", f[start + i * size:start + i * size + 16])
                axes.append({"tag": tag.decode("latin-1"), "min": round(low / 65536),
                             "max": round(high / 65536), "default": round(default / 65536)})
        return weight, italic, axes
    except (struct.error, zlib.error, IndexError):
        return None


def by_name(path):
    stem = norm(Path(path).stem)
    weight = next((w for word, w in WEIGHTS if word in stem), 400)
    return weight, bool(ITALIC.search(Path(path).stem)), []


def describe(files, read, url):
    """files: font paths. read: path -> bytes, or None. url: path -> what the browser loads."""
    one = {}   # one file per style, whatever formats it ships in
    for p in sorted(files, key=lambda p: (not p.lower().endswith(("ttf", "otf")), p.count("/"), p)):
        one.setdefault(norm(Path(p).stem), p)
    paths = list(one.values())
    var = [p for p in paths if IS_VAR.search(Path(p).name)]
    axes, cuts = {}, []
    for p in var[:4]:
        found = inside(read(p)) if read else None
        listed = re.search(r"\[(.+?)\]", p)
        for a in (found[2] if found else []) or [{"tag": t} for t in (listed.group(1).split(",") if listed else [])]:
            axes.setdefault(a["tag"], a)
        cuts.append({"url": url(p), "italic": bool(ITALIC.search(Path(p).stem)), "label": "Variable"})
    static = [p for p in paths if p not in var]
    seen = {}
    for p in static:
        found = (inside(read(p)) if read and read.cheap else None) or by_name(p)
        seen[p] = (found[0], found[1] or bool(ITALIC.search(Path(p).stem)))
    upright = [p for p in static if not seen[p][1]]
    if not var:
        for p in sorted(upright, key=lambda p: (seen[p][0], p)):
            label = re.split(r"[-_]", Path(p).stem)[-1] if re.search(r"[-_]", Path(p).stem) else "Regular"
            cuts.append({"url": url(p), "weight": seen[p][0], "italic": False, "label": label})
    return {"count": len(upright) or len([p for p in var if not ITALIC.search(p)]) or len(paths),
            "weights": sorted({seen[p][0] for p in upright}),
            "italic": any(seen[p][1] for p in static) or any(ITALIC.search(Path(p).stem) for p in var),
            "variable": bool(var), "axes": list(axes.values()), "cuts": cuts[:24]}


class Reader:
    def __init__(self, fetch, cheap):
        self.fetch, self.cheap = fetch, cheap   # cheap: fine to open every static file

    def __call__(self, path):
        try:
            return self.fetch(path)
        except OSError:
            return b""


def local(name):
    folder = ROOT / "Families" / re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")
    source = folder / ".source.json"
    files = []
    if source.exists():
        files = [str((folder / f).relative_to(ROOT)) for f in json.loads(source.read_text())["files"]]
    claims = ROOT / "audit/claims.json"
    if not files and claims.exists():
        files = [f for f, family in json.loads(claims.read_text()).items() if family == name]
    files = [f for f in files if FONT.search(f) and (ROOT / f).exists()]
    if not files:
        return None
    return describe(files, Reader(lambda p: (ROOT / p).read_bytes(), True),
                    lambda p: "/file/" + urllib.parse.quote(p))


def google(family):
    for kind in ("ofl", "apache", "ufl"):
        base = f"https://raw.githubusercontent.com/google/fonts/main/{kind}/{norm(family)}/"
        try:
            meta = get(base + "METADATA.pb").decode("utf-8", "replace")
        except OSError:
            continue
        fonts = [(re.search(r'style: "(\w+)"', b).group(1) == "italic",
                  int(re.search(r"weight: (\d+)", b).group(1)),
                  re.search(r'filename: "([^"]+)"', b).group(1))
                 for b in re.findall(r"^fonts \{(.*?)^\}", meta, re.M | re.S)]
        axes = [{"tag": t, "min": round(float(a)), "max": round(float(b))} for t, a, b in re.findall(
            r'tag: "(\w+)"\s*min_value: ([\d.-]+)\s*max_value: ([\d.-]+)', meta)]
        url = lambda f: base + urllib.parse.quote(f)
        upright = sorted((w, f) for it, w, f in fonts if not it)
        return {"count": len(upright), "weights": sorted({w for w, _ in upright}),
                "italic": any(it for it, _, _ in fonts), "variable": bool(axes), "axes": axes,
                "cuts": [{"url": url(f), "weight": w, "italic": False,
                          "label": "Variable" if axes else str(w)} for w, f in upright][:24]}
    return None


def repo(upstream):
    gh = re.match(r"https://github\.com/([^/]+/[^/?#]+)/?$", upstream)
    gl = re.match(r"https://gitlab\.com/([^?#]+?)/?$", upstream)
    if gh and shutil.which("gh"):
        r = subprocess.run(["gh", "api", f"repos/{gh.group(1)}/git/trees/HEAD?recursive=1",
                            "--jq", ".tree[].path"], capture_output=True, text=True)
        paths = r.stdout.splitlines() if not r.returncode else []
        base = f"https://raw.githubusercontent.com/{gh.group(1)}/HEAD/"
    elif gl:
        enc, paths = urllib.parse.quote(gl.group(1), safe=""), []
        for page in range(1, 6):
            batch = json.loads(get(f"https://gitlab.com/api/v4/projects/{enc}/repository/tree"
                                   f"?recursive=true&per_page=100&page={page}"))
            paths += [t["path"] for t in batch if t["type"] == "blob"]
            if len(batch) < 100:
                break
        # GitLab's raw pages refuse cross-site font loads; its API allows them
        base = None
    else:
        return None
    files = [p for p in paths if FONT.search(p)
             and not re.search(r"(^|/)(sources?|old|tests?|archive|proofs?|docs?)/", p, re.I)]
    if not files:
        return None
    url = ((lambda p: base + urllib.parse.quote(p)) if gh else
           (lambda p: f"https://gitlab.com/api/v4/projects/{enc}/repository/files/"
                      f"{urllib.parse.quote(p, safe='')}/raw?ref=HEAD"))
    return describe(files, Reader(lambda p: get(url(p)), False), url)


def main():
    everything = "--all" in sys.argv
    out = {} if everything or not OUT.exists() else json.loads(OUT.read_text())
    mine = tomllib.loads((ROOT / "fonts.toml").read_text())["family"]
    for f in mine:                                   # local files: quick, always fresh
        if found := local(f["name"]):
            out["family:" + norm(f["name"])] = found
    upstreams = [f["upstream"] for f in mine if "family:" + norm(f["name"]) not in out]
    for path in (ROOT / "lists").glob("*.json"):
        if path.name != "decisions.json":
            upstreams += [f["upstream"] for f in json.loads(path.read_text())["fonts"]]
    todo = [u for u in dict.fromkeys(upstreams)
            if u and u not in out and re.search(r"github\.com|gitlab\.com|fonts\.google\.com/specimen", u)]
    print(f"{len(todo)} to look up", flush=True)
    for i, u in enumerate(todo, 1):
        g = re.search(r"fonts\.google\.com/specimen/([^/?#]+)", u)
        try:
            out[u] = google(urllib.parse.unquote_plus(g.group(1))) if g else repo(u)
        except (OSError, ValueError) as e:
            print(f"  {u}: {e}")
            continue
        if not i % 20 or i == len(todo):
            print(f"{i}/{len(todo)}", flush=True)
            OUT.write_text(json.dumps(out, indent=1) + "\n")
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"audit/styles.json: {sum(1 for v in out.values() if v)} faces described")


if __name__ == "__main__":
    main()
