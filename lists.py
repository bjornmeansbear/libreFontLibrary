#!/usr/bin/env python3
"""Pull other people's lists of free typefaces into lists/<name>.json.

  arena              my own are.na channel, libretype. Also refreshes
                     audit/libretype-channel.json, which build_manifest.py reads.
  uncut              uncut.wtf: its fonts.json, then one page per face for the
                     license, 10 seconds apart as its robots.txt asks. The first
                     run takes about half an hour; later runs only read new faces.
  beautifulwebtype   beautifulwebtype.com, from its MIT-licensed repo.

  womxn              design-research.be/by-womxn, from Loraine Furter's repo
                     (a 2018 copy; the live page sits behind a bot check).

  python3 lists.py                    all of them
  python3 lists.py beautifulwebtype   just one

Then styles.py looks up weights and axes. Nothing here touches fonts.toml. Run review.py to say yes or no to each face.
A license recorded here is the list's claim; verify.py and fetch.py still check
the real one.
"""
import html, json, re, shutil, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "lists"
UA = {"User-Agent": "libreFontLibrary-lists"}
BWT_REPO = "ubuwaits/beautiful-web-type"
BWT_RAW = f"https://raw.githubusercontent.com/{BWT_REPO}/main/"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def repo_url(url):
    """A GitHub or GitLab link cut back to the repo itself; anything else as it was."""
    u = urllib.parse.urlsplit(url.strip())
    parts = [p for p in u.path.split("/") if p]
    if u.netloc.endswith("github.com") and len(parts) >= 2:
        return f"https://github.com/{parts[0]}/{parts[1].removesuffix('.git')}"
    if u.netloc.endswith("gitlab.com") and len(parts) >= 2:
        path = "/".join(parts).split("/-/")[0].split("/tree/")[0]
        return f"https://gitlab.com/{path.removesuffix('.git')}"
    return url.strip()


def font_in_repo(url):
    """One font file in a GitHub repo, so review.py can set sample text in it. Needs gh."""
    m = re.match(r"https://github\.com/([^/]+/[^/]+)$", url)
    if not m or not shutil.which("gh"):
        return ""
    r = subprocess.run(["gh", "api", f"repos/{m.group(1)}/git/trees/HEAD?recursive=1",
                        "--jq", ".tree[].path"], capture_output=True, text=True)
    if r.returncode:
        return ""
    fonts = [p for p in r.stdout.splitlines() if re.search(r"\.(woff2|woff|otf|ttf)$", p, re.I)]
    if not fonts:
        return ""
    def score(p):   # prefer a Regular, upright, shipped web or desktop file
        low = p.lower()
        return (bool(re.search(r"(^|/)(sources?|old|tests?|archive|ufo)/", low)),
                "italic" in low or "oblique" in low,
                not ("regular" in low or "variable" in low or "[wght]" in low),
                not low.endswith("woff2"), len(p))
    return f"https://raw.githubusercontent.com/{m.group(1)}/HEAD/" + urllib.parse.quote(min(fonts, key=score))


def save(name, about, fonts):
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(
        {"about": about, "fonts": fonts}, indent=1, ensure_ascii=False) + "\n")


def previous(name):
    path = OUT / f"{name}.json"
    return {f["slug"]: f for f in json.loads(path.read_text())["fonts"]} if path.exists() else {}


def uncut():
    about = {"name": "UNCUT.wtf", "url": "https://uncut.wtf/"}
    index = json.loads(get("https://uncut.wtf/fonts.json"))
    old, fonts = previous("uncut"), []
    entries = [(cat, f) for cat, c in index["categories"].items() for f in c["fonts"]]
    for i, (cat, f) in enumerate(entries, 1):
        if "styles" in old.get(f["slug"], {}):
            fonts.append(old[f["slug"]])
            continue
        page = f"https://uncut.wtf/{cat}/{f['slug']}/"
        license, styles = "", None
        time.sleep(10)
        try:
            src = get(page)
            info = dict(re.findall(r'font-info__label[^"]*">([^<]+)</span>\s*<span[^>]*>([^<]*)<', src))
            if info.get("Cuts", "").strip().isdigit():
                styles = {"count": int(info["Cuts"]), "variable": info.get("Variable", "").strip() == "Yes"}
            m = re.search(r'font-license__subtitle [^"]*">(.*?)</p>', src, re.S)
            license = html.unescape(m.group(1)).replace("\xa0", " ").strip() if m else ""
        except OSError as e:
            print(f"  {f['name']}: page not read ({e})")
        dl = repo_url(f["dl"].split("?ref=")[0])
        upstream = page if "uncut.wtf/downloads/" in dl else dl
        fonts.append({"slug": f["slug"], "name": f["name"],
                      "designer": ", ".join(a["name"] for a in f["authors"]),
                      "category": cat, "page": page, "upstream": upstream, "license": license,
                      "specimen": old.get(f["slug"], {}).get("specimen") or font_in_repo(upstream),
                      "styles": styles,
                      "wordmark": f"https://uncut.wtf/assets/images/{f['slug']}.svg"})
        print(f"{i}/{len(entries)} {f['name']}: {license or 'no license stated'}", flush=True)
        save("uncut", about, fonts + [old[g["slug"]] for _, g in entries[i:] if g["slug"] in old])
    save("uncut", about, fonts)
    print(f"uncut: {len(fonts)} faces")


def beautifulwebtype():
    about = {"name": "Beautiful Web Type", "url": "https://www.beautifulwebtype.com/"}
    tree = json.loads(get(f"https://api.github.com/repos/{BWT_REPO}/git/trees/main?recursive=1"))
    slugs = [m.group(1) for t in tree["tree"]
             if (m := re.match(r"content/typefaces/([^/]+)/data\.ts$", t["path"]))]
    fonts = []
    for slug in slugs:
        src = get(f"{BWT_RAW}content/typefaces/{slug}/data.ts")
        field = lambda key: (m.group(1) if (m := re.search(rf'^\s*{key}:\s*"((?:[^"\\]|\\.)*)"', src, re.M)) else "")
        designer = re.search(r'creator:\s*\{\s*name:\s*"([^"]+)"', src)
        project, google = repo_url(field("projectUrl")), field("gFontsUrl")
        repo = project.startswith(("https://github.com/", "https://gitlab.com/"))
        file = field("fontFile")
        weights = re.search(r"^\s*weights:\s*weights\(([\d,\s]+)\)", src, re.M)
        weights = [int(w) for w in weights.group(1).split(",") if w.strip()] if weights else []
        count = re.search(r'^\s*styles:\s*(\d+|"Variable")', src, re.M)
        variable = bool(count) and not count.group(1).isdigit()
        styles = {"count": len(weights) or 1, "weights": weights, "variable": variable,
                  "italic": bool(re.search(r"^\s*italic:\s*true", src, re.M))}
        fonts.append({"slug": slug, "name": field("name"),
                      "designer": designer.group(1) if designer else "",
                      "category": field("category").lower(),
                      "page": f"{about['url']}{slug}/",
                      "upstream": project if repo else google or project, "license": "",
                      "specimen": BWT_RAW + "public" + urllib.parse.quote(file) if file else "",
                      "wordmark": "", "summary": field("summary"), "styles": styles})
    save("beautifulwebtype", about, fonts)
    print(f"beautifulwebtype: {len(fonts)} faces")


def arena():
    about = {"name": "libretype on are.na", "url": "https://www.are.na/kristian-bjornard/libretype"}
    blocks, page = [], 1
    while page:
        d = json.loads(get(f"https://api.are.na/v3/channels/libretype/contents?per=100&page={page}"))
        blocks += d["data"]
        page = d["meta"]["next_page"]
    text = lambda v: (v.get("plain") or "") if isinstance(v, dict) else v or ""
    url_of = lambda b: ((b.get("source") or {}).get("url")
                        or (b.get("attachment") or {}).get("url") or "")
    blocks.sort(key=lambda b: b["id"])
    (ROOT / "audit/libretype-channel.json").write_text(json.dumps(
        [{"id": b["id"], "class": b["type"], "title": b.get("title") or "",
          "description": text(b.get("description")), "url": url_of(b)} for b in blocks],
        indent=1, ensure_ascii=False) + "\n")

    old, fonts = previous("arena"), []
    for b in blocks:
        url, slug = url_of(b), str(b["id"])
        if not url or b["type"] == "Channel":
            continue
        upstream = repo_url(url)
        google = re.search(r"fonts\.google\.com/specimen/([^/?#\s]+)", url)
        repo = re.match(r"https://git(?:hub|lab)\.com/.+/([^/]+)$", upstream)
        if google:
            name = urllib.parse.unquote_plus(google.group(1))
        elif repo:
            name = re.sub(r"(?<=[A-Za-z0-9])[-_]?(fonts?|typeface)$", "", repo.group(1), flags=re.I)
            name = re.sub(r"[-_]+", " ", name).strip()
            name = name.title() if name == name.lower() else name
        else:
            name = html.unescape(b.get("title") or "") or urllib.parse.urlsplit(url).netloc
        image = b.get("image") or {}
        fonts.append({"slug": slug, "name": name, "designer": "", "category": "",
                      "page": f"https://www.are.na/block/{slug}", "upstream": upstream, "license": "",
                      "specimen": old[slug]["specimen"] if slug in old else font_in_repo(upstream),
                      "wordmark": (image.get("medium") or {}).get("src") or image.get("src") or "",
                      "summary": text(b.get("description"))[:280],
                      # a page that may hold one face, many, or none
                      "lead": not (google or repo)})
    save("arena", about, fonts)
    print(f"arena: {len(fonts)} links")


def womxn():
    about = {"name": "Libre fonts by womxn", "url": "https://www.design-research.be/by-womxn/"}
    src = get("https://raw.githubusercontent.com/furter/by-womxn/HEAD/index.html")
    src = re.sub(r"<!--.*?-->", "", src, flags=re.S)
    fonts = []
    for slug, body, link in re.findall(
            r'<div class="font ([\w-]+)">\s*<p[^>]*>(.*?)</p>\s*<div class="download">\s*<a href="([^"]*)"',
            src, re.S):
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())
        google = re.search(r"fonts\.google\.com/specimen/([^/?#\s]+)", link)
        name = urllib.parse.unquote_plus(google.group(1)) if google else text.split(" by ")[0].strip()
        upstream = repo_url(link) if link else about["url"]
        fonts.append({"slug": slug, "name": name, "designer": "", "category": "",
                      "page": about["url"], "upstream": upstream, "license": "",
                      "specimen": font_in_repo(upstream), "wordmark": "", "summary": text[:280]})
    save("womxn", about, fonts)
    print(f"womxn: {len(fonts)} faces")


SOURCES = {"womxn": womxn, "arena": arena, "uncut": uncut, "beautifulwebtype": beautifulwebtype}

if __name__ == "__main__":
    for name in sys.argv[1:] or SOURCES:
        SOURCES[name]()
