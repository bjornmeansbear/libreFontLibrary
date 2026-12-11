#!/usr/bin/env python3
"""Move the Bye Bye Binary faces I said yes to from Local/ into Families/, as packages.

  python3 lists.py bbb && python3 local.py    the whole typotheque lands in Local/
  python3 cute.py --dry-run                   what would move, and what is held back
  python3 cute.py                             write Families/<Name>/, then:
  python3 build_manifest.py                   records them, adds them to install-list.txt

CUTE (https://genderfluid.space/documents/2024_BBB_CUTE-EN.pdf) allows redistribution
if the font travels as a complete package with its conditions text, with credit and a
link to the source, and stays under CUTE. fetch.py can't do that: it only accepts a
license it can read as plain text, and most of these ship the CUTE text as a PDF.

A package here is: the installable fonts, every license / conditions text, and the
README, FONTLOG, COPYRIGHT and TRADEMARKS files, flat in one folder. Not mirrored:
UFO/Glyphs sources, web builds, specimens and images. `.source.json` links to the
upstream repository that has them.

The catalog's license label is not trusted. Each package is read for what it ships:
  CUTE text found          -> CUTE
  OIFL / OFL text found    -> OFL-1.1 (the OIFL is the OFL reworded)
  no license text at all   -> CUTE if the catalog says so; licenses/2024_BBB_CUTE-EN.pdf
                              is added to the package, and `license_added` is recorded
  anything else            -> held, named in the output, for a person to read
"""
import argparse, json, re, shutil, subprocess
from datetime import date
from pathlib import Path

from licenses import classify

ROOT = Path(__file__).resolve().parent
LOCAL, OUT = ROOT / "Local", ROOT / "Families"
CUTE_TEXT = ROOT / "licenses/2024_BBB_CUTE-EN.pdf"
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
SOURCEY = re.compile(r"(^|/)(sources?|ufos?|glyphs?|masters?|webfonts?|web|woff2?|src)(/|$)"
                     r"|\.ufo/|\.glyphspackage/|\.glyphs$|\.sfd$|\.vfb$|\.vfj$", re.I)
LICENSEY = re.compile(r"licen[cs]e|copying|cute|ofl|copyright|trademark|fontlog|readme|infos?\.txt", re.I)
DOC = {".txt", ".md", ".markdown", ".rst", ".rtf", ".pdf", ""}
HOLD = {   # decided by reading them
}


OVERRIDE = {   # settled by reading; (license, {license file in the package: name to write it as}, note)
    "Let-Her-Go": ("OFL-1.1",
                   {"licence.txt": "licence.txt"},
                   "licence.txt is a French rendering, in inclusive spelling, of the OFL 1.1's permission and "
                   "conditions, termination and disclaimer. The OFL's preamble and definitions are left out and "
                   "the file names no copyright holder; the designer is recorded above."),
    "Ductus": ("OFL-1.1",
               {"Ductus/regular/Licence.txt": "Licence-regular.txt",
                "Ductus/monospace/Licence.txt": "Licence-monospace.txt"},
               "Ductus and Ductus Mono each carry the OIFL (OFL 1.1, reworded), (c) 2022 Amélie Dumont. "
               "The repository's top-level LICENSE is an unlabelled Creative Commons text and is kept as shipped."),
}


def text_of(path):
    if path.suffix.lower() == ".pdf":
        try:
            return subprocess.run(["pdftotext", str(path), "-"], capture_output=True,
                                  text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            return "CUTE" if "cute" in path.name.lower() else ""   # no pdftotext: trust the name
    return path.read_text(errors="replace")


def reads_as(text):
    t = " ".join(text.upper().replace("\u2019", "'").split())     # PDFs break phrases across lines
    # CUTE first: its own notes mention the OFL and the OIFL
    if ("TYPOGRAPHIQUES ENGAGE" in t or "ENGAGING TYPOGRAPHIC USE" in t
            or ("CUTE" in t.split()[:5] and "BYE BYE BINARY" in t)):
        return "CUTE"
    if "OIFL" in t or "OPEN FONT LICENCE" in t or "SIL OPEN FONT LICEN" in t:
        return "OFL-1.1"
    return classify(text)


def package(folder):
    """The package's metadata, its documentation files, and what its license texts read as."""
    meta = json.loads((folder / ".source.json").read_text())
    docs, reads = [], []
    for f in sorted(folder.rglob("*")):
        rel = str(f.relative_to(folder))
        if not f.is_file() or SOURCEY.search(rel) or rel.count("/") > 2:
            continue
        if f.suffix.lower() in DOC and LICENSEY.search(f.name) and f.stat().st_size < 8 << 20:
            docs.append(rel)
            if f.suffix.lower() in {".txt", ".md", ".pdf", ""} and re.search(r"licen|cute|ofl|copying", f.name, re.I):
                if (r := reads_as(text_of(f))):
                    reads.append(r)
    kinds = set(reads)
    return meta, docs, kinds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    said = json.loads((ROOT / "lists/decisions.json").read_text())
    yes = {norm(d["name"]) for d in said.values() if d["choice"] == "yes"}
    faces = json.loads((ROOT / "lists/bbb.json").read_text())["fonts"]
    done_repos, moved, held = set(), 0, []
    for f in faces:
        if norm(f["name"]) not in yes or f["license"] != "CUTE":
            continue
        folder = LOCAL / re.sub(r"[^\w.-]+", "-", f["name"]).strip("-.")
        if f["upstream"] in done_repos or not (folder / ".source.json").exists():
            continue                                  # two faces, one repository / not downloaded
        done_repos.add(f["upstream"])
        if folder.name in HOLD:
            held.append((f["name"], HOLD[folder.name]))
            continue
        dest = OUT / re.sub(r"[^A-Za-z0-9._-]+", "-", f["name"]).strip("-")
        if (dest / ".source.json").exists():           # already fetched from its own upstream (Ouvrières)
            print(f"  have  {f['name']:<22} already in Families/")
            continue
        meta, docs, kinds = package(folder)
        added, note, renames = False, "", {}
        if folder.name in OVERRIDE:
            lic, renames, note = OVERRIDE[folder.name]
            docs = docs + [r for r in renames if r not in docs]
        elif kinds == {"CUTE"}:
            lic = "CUTE"
        elif kinds == {"OFL-1.1"}:
            lic = "OFL-1.1"
        elif not kinds:
            lic, added = "CUTE", True             # the catalog's word; the text is added below
        else:
            held.append((f["name"], f"license texts read as {sorted(kinds)}"))
            continue
        fonts = meta["fonts"]
        names = {}
        for rel in fonts + docs:
            names.setdefault(renames.get(rel, Path(rel).name), rel)   # flat; first one wins on a name clash
        license_files = [n for n in names if re.search(r"licen|cute|ofl|copying", n, re.I)]
        if added:
            license_files.append(CUTE_TEXT.name)
        print(f"  {'move' if not args.dry_run else 'would'}  {f['name']:<22} {lic:<8} "
              f"{len(fonts):>2} fonts, {len(names) - len(fonts)} docs{'  +CUTE text added' if added else ''}")
        if args.dry_run:
            moved += 1
            continue
        dest.mkdir(parents=True, exist_ok=True)
        for name, rel in names.items():
            shutil.copyfile(folder / rel, dest / name)
        if added:
            shutil.copyfile(CUTE_TEXT, dest / CUTE_TEXT.name)
        (dest / ".source.json").write_text(json.dumps({
            "name": f["name"], "upstream": f["upstream"], "license": lic, "license_file_reads_as": lic,
            "license_added": added, "designer": f.get("designer", ""), "catalog_page": f.get("page", ""),
            "fetched": date.today().isoformat(),
            "files": [Path(n).name for n in fonts], "license_files": license_files,
            "not_mirrored": "sources, web builds, specimens; the full package is at upstream",
            **({"note": note} if note else {}),
        }, indent=1, ensure_ascii=False))
        moved += 1
    print(f"\n{moved} packages {'would be ' if args.dry_run else ''}written to Families/")
    for name, why in held:
        print(f"  HELD  {name}: {why}")


if __name__ == "__main__":
    main()
