#!/usr/bin/env python3
"""Download the fonts I may use but not republish, for this machine only.

  python3 lists.py bbb fontshare   the lists, first
  python3 local.py                 anything not downloaded yet
  ./install.sh                     installs them along with the rest

What goes into Local/<Name>/, which git ignores:

  every face in the Bye Bye Binary typotheque (its whole repository). Most are under
  CUTE (https://genderfluid.space/documents/2024_BBB_CUTE-EN.pdf). CUTE allows
  redistribution as a complete package with credit, so the ones I said yes to are
  promoted into Families/ by `python3 cute.py` (see there). The rest stay here.

  the Fontshare faces I said yes to that aren't OFL. The ITF Free Font License
  lets me use them, not pass them on, so none of this goes in the public repo.

  the ESA le75 typothèque faces I said yes to that carry no license file.

Fonts already in install-list.txt (Families/) are left out of Local/install-list.txt,
so nothing installs twice. `python3 local.py --list` rewrites just that list, without
downloading. Run it on each computer.
"""
import json, re, sys, time, urllib.error, urllib.parse
from pathlib import Path

from fetch import BROWSER, download, open_archive, pick_fonts

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / "Local"


def archive(upstream):
    path = urllib.parse.quote(re.search(r"gitlab\.com/(.+?)/?$", upstream).group(1), safe="")
    url = f"https://gitlab.com/api/v4/projects/{path}/repository/archive.zip"
    for attempt in range(4):
        try:
            return open_archive(download(url, 400))
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            # GitLab says when its hourly allowance comes back; wait for that
            wait = min(int(e.headers.get("Retry-After") or 60) + 15, 3700)
            print(f"  GitLab's limit reached; waiting {wait // 60 + 1} min", flush=True)
            time.sleep(wait)


def fontshare_yes():
    """Fontshare faces said yes to that can't go in the repo."""
    listed, said = ROOT / "lists/fontshare.json", ROOT / "lists/decisions.json"
    if not (listed.exists() and said.exists()):
        return []
    yes = {d["upstream"] for d in json.loads(said.read_text()).values() if d["choice"] == "yes"}
    return [f for f in json.loads(listed.read_text())["fonts"]
            if f["upstream"] in yes and f["license"].startswith("ITF")]


def le75_yes():
    """Faces from the ESA le75 typothèque I said yes to. The school calls them free and
    asks for credit, but most zips carry no license, so they stay on this machine."""
    listed, said = ROOT / "lists/le75.json", ROOT / "lists/decisions.json"
    if not (listed.exists() and said.exists()):
        return []
    yes = {re.sub(r"[^a-z0-9]", "", d["name"].lower()) for d in json.loads(said.read_text()).values()
           if d["choice"] == "yes"}
    return [f for f in json.loads(listed.read_text())["fonts"]
            if re.sub(r"[^a-z0-9]", "", f["name"].lower()) in yes and f["license"].startswith("Free")]


def unpack(folder, names, read):
    top = names[0].split("/")[0] + "/" if len({n.split("/")[0] for n in names}) == 1 else ""
    kept = []
    for n in names:
        rel = Path(n.removeprefix(top))
        if rel.is_absolute() or ".." in rel.parts or "__MACOSX" in rel.parts:
            continue
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_bytes(read(n))
        kept.append(str(rel))
    return kept


def write_install_list(done=None):
    """What install.sh should add from Local/, leaving out names the library already installs."""
    mine = ROOT / "install-list.txt"
    taken = {Path(l).name.lower() for l in mine.read_text().splitlines()
             if l and not l.startswith("#")} if mine.exists() else set()
    install = []
    for source in sorted(LOCAL.glob("*/.source.json")):
        for font in json.loads(source.read_text())["fonts"]:
            if Path(font).name.lower() not in taken:
                taken.add(Path(font).name.lower())
                install.append(f"Local/{source.parent.name}/{font}")
    (LOCAL / "install-list.txt").write_text("".join(p + "\n" for p in install))
    print(f"{done if done is not None else len(list(LOCAL.glob('*/.source.json')))} packages in Local/, "
          f"{len(install)} fonts to install")


def main():
    if "--list" in sys.argv:
        return write_install_list()
    faces = json.loads((ROOT / "lists/bbb.json").read_text())["fonts"]
    done, by_hand, repos = 0, [], set()
    for f in faces + fontshare_yes() + le75_yes():
        share = f["upstream"].startswith("https://www.fontshare.com/")
        zipped = f["upstream"].endswith(".zip")
        if not share and not zipped and "gitlab.com" not in f["upstream"]:
            by_hand.append(f)
            continue
        if f["upstream"] in repos:      # two faces, one repository
            continue
        repos.add(f["upstream"])
        folder = LOCAL / re.sub(r"[^\w.-]+", "-", f["name"]).strip("-.")
        if (folder / ".source.json").exists():
            done += 1
            continue
        time.sleep(3)
        try:
            if zipped:
                names, read = open_archive(download(f["upstream"], 400, BROWSER))
            elif share:
                url = f"https://api.fontshare.com/v2/fonts/download/{f['slug']}"
                names, read = open_archive(download(url, 400))
            else:
                names, read = archive(f["upstream"])
            kept = unpack(folder, names, read)
        except Exception as e:      # one bad repository shouldn't stop the rest
            print(f"  FAIL  {f['name']}: {e}", flush=True)
            continue
        fonts = pick_fonts(kept)
        (folder / ".source.json").write_text(json.dumps(
            {"name": f["name"], "upstream": f["upstream"], "license": f["license"],
             "fonts": fonts}, indent=1, ensure_ascii=False))
        done += 1
        print(f"  ok    {f['name']:<24} {len(fonts):>3} fonts  {f['license']}", flush=True)

    write_install_list(done)
    for f in by_hand:
        print(f"  by hand: {f['name']} ({f['license']}) {f['page']}")


if __name__ == "__main__":
    main()
