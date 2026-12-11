# libreFontLibrary

The free/libre/open-source fonts I use on all my machines.

> When people see type that they feel could be improved, if it is in the public domain they are free to do so. With the development of free software font editors, everyone has access to the necessary tools. Now the obstacle is that the knowledge of how to develop and refine type is not freely available.
> — David Crossland

## How it fits together

**[libretype on are.na](https://www.are.na/kristian-bjornard/libretype)** is where finds land first — anything interesting, saved as it turns up.

**`fonts.toml`** is the list. One entry per family: where it comes from, what license it carries, whether it's in this repo yet.

**Font Library** is too big to review whole: `python3 lists.py fontlibrary <page url>` adds one face I like.

**`Families/`** holds the fonts: one folder per family, fetched from its upstream, with its license inside. That's the only folder that gets installed.

**`Unsorted/`** holds files from the 2019 collection that haven't been fetched fresh yet — kept, not installed. `audit/AUDIT.md` has the history of how it got here.

## Wjould you use it?

Going through the library and other people's lists.

```sh
python3 lists.py     # pull the lists: are.na, UNCUT.wtf, Beautiful Web Type, by womxn, Bye Bye Binary, Fontshare, Fontain, Collletttivo, Etcetera, the League
python3 styles.py    # weights, italics, variable axes
python3 review.py    # one face at a time: would I use it?
```

`review.py` opens in the browser and asks about everything, the faces already here included. Answers are saved to `lists/decisions.json` as you go. A maybe changes nothing and can be revisited under "Show". A source is a foundry or catalog rather than one face, and is listed in `lists/sources.md`. A yes goes into `fonts.toml` and a no comes out of it (and out of installs; files in `Families/` stay until deleted by hand, and a machine that already has it keeps it until `./install.sh --remove && ./install.sh`). Then run the four commands under "Adding a font".

The lists belong to the people who made them: [UNCUT.wtf](https://uncut.wtf/), [Beautiful Web Type](https://www.beautifulwebtype.com/) by Chad Mazzola, [Libre fonts by womxn](https://www.design-research.be/by-womxn/) by Loraine Furter, the [Bye Bye Binary typotheque](https://typotheque.genderfluid.space/), [Fontshare](https://www.fontshare.com/) by Indian Type Foundry, [Fontain](https://fontain.org/) by LAFKON, [Raph Levien](https://levien.com/type/myfonts/ofl.html), [v-fonts](https://v-fonts.com/) by Nick Sherman, [Free Faces](https://www.freefaces.gallery/) by Simon Foster, [Use & Modify](https://usemodify.com/) by Raphaël Bastide, the [typothèque of ESA le75](https://typotheque.le75.be/), and picks from [Omnibus-Type](https://www.omnibus-type.com/fonts/), [Fonthausen](https://github.com/Fonthausen) and [Mohamed Gaber](https://github.com/Gue3bara).

## Fonts that stay on this machine

```sh
python3 local.py && ./install.sh
```

Downloads into `Local/`, which git ignores: every face in the Bye Bye Binary typotheque, the Fontshare faces I said yes to that are under the ITF Free Font License, and the ESA le75 faces that ship no license file. The Fontshare and le75 faces are mine to use, not to republish, so they stay here. Run it on each computer.

The Bye Bye Binary faces I said yes to are different. They're mostly under CUTE, which allows republishing (see [Licenses](#licenses)), so `python3 cute.py` moves them into `Families/` as packages, and `build_manifest.py` adds them to the install list. The `Local/` copy of those is left out of the install, so nothing installs twice. `python3 local.py --list` redoes that list without downloading anything.

## Adding a font

Save it to the are.na channel. A link to its GitHub repo or its Google Fonts specimen page is enough. Then:

```sh
python3 lists.py arena      # downloads the channel
python3 build_manifest.py   # reads it into fonts.toml
python3 verify.py           # checks each new family's license upstream
python3 fetch.py            # downloads it, with its license, into Families/
python3 build_manifest.py   # records what was fetched
```

For Google Fonts, `google-fonts.txt` takes the embed link from a "Get font" bag on fonts.google.com.

Or add a `[[family]]` to `fonts.toml` by hand. Foundries whose whole catalog belongs here are listed under `foundries` at the top of that file — Velvetyne, so far.

**A hand-added entry doesn't survive `build_manifest.py`.** The script rebuilds `fonts.toml` from its sources (the are.na channel, the 2018 list, Google's catalog, the files in `Families/`). It keeps the `license` and `updated` values `verify.py` filled in, but overwrites any other hand edit. So a font added by hand also needs:

- **Its licence set by hand when `verify.py` can't check it.** It doesn't check Google Fonts entries, and `fetch.py` holds a family until it has a licence. Read it from the source, e.g. `ofl/<name>/OFL.txt` in [google/fonts](https://github.com/google/fonts).
- **Its files added to `install-list.txt` by hand**, since that list is generated by `build_manifest.py` too. Otherwise `./install.sh` won't install it (`./install.sh --all` would).
- **Saving to the are.na channel as well**, so the next `build_manifest.py` run rebuilds the entry instead of dropping it. The best fix: it puts the font back on the main route above.

EB Garamond (2026-11-24) was the first font added this way.

**Keeping an old copy off the machine.** Some families arrive bundled inside another project (Geneve 1564 carries the old static EB Garamond). Two copies sharing a family name make apps misbehave. List the files to leave out in `install-skip.txt`, with the reason. `build_manifest.py` reads it on every run, so it holds through updates.

## On a new machine

```sh
git clone https://github.com/bjornmeansbear/libreFontLibrary
cd libreFontLibrary && ./install.sh
```

Later, `git pull && ./install.sh`. On macOS it copies into `~/Library/Fonts`; on Linux into `~/.local/share/fonts`. It keeps a list of what it put there, so `./install.sh --remove` takes out exactly that and nothing else.

## Licenses

Every family ships with its license. The OFL allows redistribution "provided that each copy contains the above copyright notice and this license," and a public repo is redistribution.

`verify.py` records what each upstream declares, and reads the license text itself when the host can't tell. `fetch.py` won't write a family without a license file, and for families with only a web page, the license inside the download decides. Anything free to use but not free to redistribute stays out.

### CUTE

Many faces from the [Bye Bye Binary typotheque](https://typotheque.genderfluid.space/) are published under the *Conditions d'utilisations typographiques engageantes* (CUTE), written by the collective ([text](https://genderfluid.space/documents/2024_BBB_CUTE-EN.pdf), [licences page](https://typotheque.genderfluid.space/fr/licences)). CUTE invites you to use, copy, share, redistribute and modify the fonts, commercially too, on these conditions:

- **Credit the designers and link to the original source.**
- **Share complete files.** A font travels as a package, with its license text, docs and FONTLOG. A catalog publishes the whole zip, not one `.otf`.
- **Find your place on the donation scale.** This is a condition, not a request, and it applies to whoever uses the font.
- **Keep CUTE.** A redistributed or modified font stays under CUTE, alone or beside kindred licenses such as CC4r or the Non-Violent Public License.
- **Forks:** rename them by adding to the original name (Adelphe becomes Adelphe-Sylex), and never delete the post-binary characters or the OpenType features that activate them.

CUTE covers the font, not what you set in it: a book typeset in a CUTE font isn't under CUTE.

The donation scale is written for a Belgian-French context, and the collective says to judge your own position. Roughly: nothing required for student, fanzine, protest or other unfunded projects; €10–50 for your own work or research; €50–1,000 when you use the fonts on a client commission, and the client is the one to be asked; €50–150 for a subsidized association; €50–500 for a cultural organization or a small local business; €300–1,000 for a cultural institution; large companies are told to look elsewhere.

CUTE says it inherits free, libre and open-source culture but is deliberately not compatible with any FLOSS license. So a CUTE face is open to use, share and modify, not libre in the OFL sense.

**How they're kept here.** `cute.py` reads what each package actually ships, not the catalog's label. A family goes into `Families/` with its fonts, its CUTE text, and its README, FONTLOG, COPYRIGHT and TRADEMARKS files, flat in one folder, plus a `.source.json` with the designer, the upstream link and the catalog page. Not mirrored: the UFO and Glyphs sources, web builds and specimens. Those stay upstream, linked from `.source.json`. If a package ships no CUTE text (BBB Herthey Futural and BBB ReadMe), the English text is added from `licenses/` and `license_added` is recorded. Families whose files say something else are recorded under that license: Beast is WTFPL, Ouvrières and the two Mirat-Masson/Bidaut OIFL faces (Amiamie, Roberte) are OFL. A package whose license `cute.py` can't settle is held back and named until I've read it; none are held now. Two were settled by reading: Ductus (a Creative Commons file at its root, but its two fonts each carry the OIFL) and Let Her Go (a French rendering of the OFL's conditions, without the preamble and definitions). Both went in as OFL, with notes in their `.source.json`.

## History

- **2018** — [libreFontList](https://github.com/bjornmeansbear/libreFontList), a list of favourites. It came out of [a Twitter thread](https://twitter.com/imagineterrain/status/1017789533390286849) and the Spring 2018 course *Special Topics in Graphic Design: Open Source* at MICA ([gd399-osd](https://github.com/gd399-osd)). Absorbed into `fonts.toml`, where those families are marked `favourite = true`.
- **2019** — the first files, added to this repo by hand.
- **2026** — the manifest, the audit, license checks against every upstream.

## Where to look

- [Libre fonts by womxn](http://design-research.be/by-womxn/)
- [Fontain](https://fontain.org/)
- [Google Fonts](https://fonts.google.com/), and its source at [github.com/googlefonts](https://github.com/googlefonts)
- [Use & Modify](http://usemodify.com/)
- [Typotheque Interstices](http://typotheque.interstices.io/)
- [Velvetyne](https://velvetyne.fr/) — source on [GitLab](https://gitlab.com/velvetyne)
