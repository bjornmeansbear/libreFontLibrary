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

  bbb                the Bye Bye Binary typotheque of post-binary fonts: one
                     page for the list, then one per face for its GitLab repo.

  fontshare          fontshare.com, from its public API. Some faces are OFL; the
                     rest are free to use but not to republish (see local.py).
  fontain            fontain.org: its front page, then one page per face.
  levien             the two I want from Raph Levien's OFL page.
  fontlibrary        fontlibrary.org is too big to take whole, so name the ones
                     I like: python3 lists.py fontlibrary <page url> ...

  collletttivo       collletttivo.it, all OFL, each with its own GitHub repo.

  etcetera           etceteratype.co's published faces, all OFL on Google Fonts.

  league             The League of Moveable Type, from its GitHub repos (needs gh).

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


# are.na titles these by the studio's name, which merged three faces into one card
ONE_FACE = {"https://manufacturaindependente.org/propcourier-sans/": "PropCourier Sans",
            "https://manufacturaindependente.org/le-jerk/": "Le Jerk",
            "https://manufacturaindependente.org/serreria/": "Serrería"}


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
        if one := ONE_FACE.get(url):
            name = one
        elif google:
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
                      "lead": not (one or google or repo)})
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


def bbb():
    about = {"name": "Bye Bye Binary typotheque", "url": "https://typotheque.genderfluid.space/fr"}
    home = get(about["url"])
    old, fonts = previous("bbb"), []
    clean = lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())
    for slug, block in re.findall(r'<a href="/fr/fontes/([^"]+)" class="fonte-home">(.*?)</a>', home, re.S):
        info = block.split("<style")[0]
        paragraphs = re.findall(r"<p>(.*?)</p>", info, re.S)
        if not paragraphs:
            continue
        name, _, designer = clean(paragraphs[0]).partition("\u2014")
        weights = re.search(r'class="weights-desktop">(.*?)</p>', info, re.S)
        weights = re.findall(r'class="fonte-weight">([^<]*)<', weights.group(1)) if weights else []
        page = f"{about['url']}/fontes/{slug}"
        if slug in old:
            upstream = old[slug]["upstream"]
        else:
            time.sleep(2)
            try:
                found = re.search(r'href="(https://git(?:hub|lab)\.com/[^"]+)"', re.sub(
                    r'href="[^"]*(?:Specimen|/-/raw/|/-/archive/)[^"]*"', "", get(page)))
                upstream = repo_url(found.group(1)) if found else page
            except OSError as e:
                print(f"  {name}: page not read ({e})")
                upstream = page
        fonts.append({"slug": slug, "name": name.strip(), "designer": designer.strip(),
                      "category": "", "page": page, "upstream": upstream,
                      "license": clean(paragraphs[-1]), "specimen": "", "wordmark": "",
                      "styles": {"count": len(weights), "variable": False} if weights else None})
    save("bbb", about, fonts)
    print(f"bbb: {len(fonts)} faces")


def fontshare():
    about = {"name": "Fontshare", "url": "https://www.fontshare.com/"}
    fonts = []
    for f in json.loads(get("https://api.fontshare.com/v2/fonts?limit=200"))["fonts"]:
        upright = [s for s in f["styles"] if not s["is_italic"]]
        static = sorted((s for s in upright if not s["is_variable"]), key=lambda s: s["weight"]["weight"])
        variable = [s for s in upright if s["is_variable"]]
        woff = lambda s: "https:" + s["file"] + ".woff2"
        cuts = [{"url": woff(s), "weight": s["weight"]["weight"], "italic": False,
                 "label": "Variable" if s["is_variable"] else s["weight"]["label"]}
                for s in (variable or static)]
        regular = next((s for s in f["styles"] if s["default"]), (static or variable)[0])
        fonts.append({"slug": f["slug"], "name": f["name"],
                      "designer": ", ".join(d["name"].strip() for d in f["designers"]),
                      "category": f["category"].split(",")[0].strip().lower(),
                      "page": f"{about['url']}fonts/{f['slug']}",
                      "upstream": f"{about['url']}fonts/{f['slug']}",
                      "license": "SIL Open Font License 1.1" if f["license_type"] == "sil_ofl"
                                 else "ITF Free Font License (not open source)",
                      "specimen": woff(regular), "wordmark": "",
                      "styles": {"count": len(static) or len(variable),
                                 "weights": sorted({s["weight"]["weight"] for s in static}),
                                 "italic": any(s["is_italic"] for s in f["styles"]),
                                 "variable": bool(variable),
                                 "axes": [{"tag": a["property"], "min": round(a["range_left"]),
                                           "max": round(a["range_right"])} for a in f["axes"]],
                                 "cuts": cuts}})
    save("fontshare", about, fonts)
    print(f"fontshare: {len(fonts)} faces")


def fontain():
    about = {"name": "Fontain", "url": "https://fontain.org/"}
    home = get(about["url"])
    old, fonts = previous("fontain"), []
    entries = re.findall(r'data-typeclass="([^"]*)" href="([\w.-]+)/index\.html"', home)
    for category, slug in entries:
        if slug in old:
            fonts.append(old[slug])
            continue
        page = f"{about['url']}{slug}/"
        time.sleep(1)
        try:
            src = get(page)
            css = get(page + "webfont/webfont.css")
        except OSError as e:
            print(f"  {slug}: page not read ({e})")
            continue
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", src)).split())
        found = re.search(r"<title>(.*?) on fontain</title>", src)
        license = re.search(r"License:\s*(.*?)\s*Author:", text)
        author = re.search(r"Author:\s*(.*?)\s*(?:Fontlog|-->|$)", text)
        faces = css.count("@font-face")
        fonts.append({"slug": slug, "name": html.unescape(found.group(1)) if found else slug,
                      "designer": author.group(1)[:80] if author else "",
                      "category": category.split()[0].lower() if category else "",
                      "page": page, "upstream": page,
                      "license": license.group(1)[:80] if license else "",
                      "specimen": "", "wordmark": "",
                      "styles": {"count": faces, "variable": False} if faces else None})
    save("fontain", about, fonts)
    print(f"fontain: {len(fonts)} faces")


def levien():
    about = {"name": "Raph Levien's OFL fonts", "url": "https://levien.com/type/myfonts/ofl.html"}
    face = lambda slug, name, upstream: {
        "slug": slug, "name": name, "designer": "Raph Levien", "category": "", "page": about["url"],
        "upstream": upstream, "license": "SIL Open Font License", "specimen": "", "wordmark": ""}
    save("levien", about, [
        face("century-catalogue", "Century Catalogue", about["url"]),
        face("inconsolata", "Inconsolata", "https://fonts.google.com/specimen/Inconsolata")])
    print("levien: 2 faces")


def fontlibrary(*pages):
    about = {"name": "Font Library", "url": "https://fontlibrary.org/"}
    fonts = previous("fontlibrary")
    for page in pages:
        slug = [p for p in urllib.parse.urlsplit(page).path.split("/") if p][-1]
        d = json.loads(get(f"{about['url']}api/catalogue/{urllib.parse.quote(slug)}"))
        family, cuts = d["family"], d["fonts"]
        url = f"{about['url']}font/{slug}/"
        fonts[slug] = {"slug": slug, "name": family["family_name"],
                       "designer": cuts[0]["designer"] if cuts else family["contributor_name"],
                       "category": family["category_tag"], "page": url, "upstream": url,
                       "license": family["license"], "specimen": "", "wordmark": "",
                       "summary": family["description"][:280],
                       "styles": {"count": len({c["sub_family"] for c in cuts}) or 1, "variable": False}}
        print(f"fontlibrary: {family['family_name']}, {family['license']}")
    save("fontlibrary", about, list(fonts.values()))


def collletttivo():
    about = {"name": "Collletttivo", "url": "https://www.collletttivo.it/typefaces"}
    src = get(about["url"])
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", "", src, flags=re.S))).split())
    fonts = []
    for slug in dict.fromkeys(re.findall(r'/typefaces/([a-z0-9-]+)"', src)):
        name = slug.replace("-", " ").title()
        entry = re.search(rf"{name} by (.+?) (\d+) Weights?( \+ Var)?", text, re.I)
        fonts.append({"slug": slug, "name": name, "designer": entry.group(1) if entry else "",
                      "category": "", "page": f"{about['url']}/{slug}",
                      "upstream": f"https://github.com/collletttivo/{slug}",
                      "license": "SIL Open Font License 1.1", "specimen": "", "wordmark": "",
                      "styles": {"count": int(entry.group(2)), "variable": bool(entry.group(3))} if entry else None})
    save("collletttivo", about, fonts)
    print(f"collletttivo: {len(fonts)} faces")


def etcetera():
    about = {"name": "Etcetera Type Co", "url": "https://etceteratype.co/"}
    src = get(about["url"])
    fonts = []
    for slug in dict.fromkeys(re.findall(r'href="/pages/([a-z]+)"', src)):
        if slug == "about":
            continue
        name = slug.title()
        fonts.append({"slug": slug, "name": name, "designer": "Tyler Finck", "category": "",
                      "page": f"{about['url']}pages/{slug}",
                      "upstream": f"https://fonts.google.com/specimen/{name}",
                      "license": "SIL Open Font License 1.1", "specimen": "", "wordmark": ""})
    save("etcetera", about, fonts)
    print(f"etcetera: {len(fonts)} faces")


def league():
    about = {"name": "The League of Moveable Type", "url": "https://www.theleagueofmoveabletype.com/"}
    names = ["Blackout", "Chunk", "Fanwood", "Goudy Bookletter 1911", "Junction", "Knewave",
             "League Gothic", "League Mono", "League Script Number One", "League Spartan",
             "Linden Hill", "Orbitron", "Ostrich Sans", "Prociono", "Raleway", "Sniglet",
             "Sorts Mill Goudy"]
    fonts = []
    for name in names:
        slug = name.lower().replace(" ", "-")
        upstream = f"https://github.com/theleagueof/{slug}"
        fonts.append({"slug": slug, "name": name, "designer": "", "category": "", "page": upstream,
                      "upstream": upstream, "license": "SIL Open Font License 1.1",
                      "specimen": font_in_repo(upstream), "wordmark": ""})
    save("league", about, fonts)
    print(f"league: {len(fonts)} faces")


def freefaces():
    """Simon Foster's gallery. "Free" there covers several licenses, not all open."""
    about = {"name": "Free Faces", "url": "https://www.freefaces.gallery/"}
    slugs = {}
    for cat in ("slab", "serif", "sans-serif", "monospace", "display", "cursive"):
        url = about["url"] + cat
        while url:
            time.sleep(3)
            src = get(url)
            for s in re.findall(r'href="/typefaces/([^"]+)"', src):
                slugs.setdefault(s, cat.replace("-serif", ""))
            more = re.search(r'href="(\?\w+_page=\d+)"[^>]*class="[^"]*w-pagination-next', src)
            url = about["url"] + cat + more.group(1) if more else ""
    old, fonts = previous("freefaces"), []
    for slug, cat in slugs.items():
        if slug in old:
            fonts.append(old[slug])
            continue
        page = about["url"] + "typefaces/" + slug
        time.sleep(3)
        src = get(page)
        body = re.sub(r"(?s)<(script|style).*?</\1>", "", src)
        lines = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", body)).split("\n") if l.strip()]
        link = next((u for u, label in re.findall(r'(?s)<a\b[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', src)
                     if "Get this typeface" in label), "")
        after = lambda label: lines[lines.index(label) + 1] if label in lines[:-1] else ""
        upstream = repo_url(html.unescape(link)) if link else page
        fonts.append({"slug": slug, "name": lines[0], "designer": "", "category": cat, "page": page,
                      "upstream": upstream, "license": after("License"), "specimen": font_in_repo(upstream),
                      "wordmark": ""})
    save("freefaces", about, fonts)
    print(f"freefaces: {len(fonts)} faces")


def usemodify():
    """Raphaël Bastide's Use & Modify."""
    about = {"name": "Use & Modify", "url": "https://usemodify.com/"}
    index = get(about["url"])
    old, fonts = previous("usemodify"), []
    entries = dict.fromkeys(re.findall(r"<a href='/fonts/([^'/]+)/'>(.*?)</a>", index))
    for slug, name in entries:
        if slug in old:
            fonts.append(old[slug])
            continue
        page = f"{about['url']}fonts/{slug}/"
        time.sleep(3)
        try:
            src = get(page)
        except OSError as e:
            print(f"  {slug}: {e}")
            continue
        part = lambda cls: (re.search(rf"<ul class='{cls}'>(.*?)</ul>", src, re.S) or [None, ""])[1]
        words = lambda s: ", ".join(html.unescape(w).strip() for w in re.findall(r">([^<>]+)<", s) if w.strip())
        link = re.search(r"href='([^']+)'", part("download_url"))
        upstream = repo_url(html.unescape(link.group(1))) if link else page
        fonts.append({"slug": slug, "name": html.unescape(name), "designer": words(part("authors")),
                      "category": "", "page": page, "upstream": upstream, "license": words(part("license")),
                      "specimen": font_in_repo(upstream), "wordmark": ""})
    save("usemodify", about, fonts)
    print(f"usemodify: {len(fonts)} faces")


SOURCES = {"league": league, "etcetera": etcetera, "collletttivo": collletttivo, "fontshare": fontshare, "fontain": fontain, "levien": levien, "bbb": bbb, "womxn": womxn, "arena": arena, "uncut": uncut, "beautifulwebtype": beautifulwebtype, "freefaces": freefaces, "usemodify": usemodify}

if __name__ == "__main__":
    if sys.argv[1:2] == ["fontlibrary"]:
        fontlibrary(*sys.argv[2:])
    else:
        for name in sys.argv[1:] or SOURCES:
            SOURCES[name]()
