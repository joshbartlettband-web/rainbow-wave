#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the site's front page, after fm1-base's tools/make_site.py has made the site.

make_site.py turns site/landing.md into the site's index.html. This moves that page to controls/ (every control,
in words, restyled to match) and puts site/index.html at the front instead, filled in:

  {{VERSION}}   the version
  {{PKG}}       the package's file name (firmware/)
  {{FRIENDS}}   the friends, a picture and a name each, in PRESET's order (dsp/crew_list.h; img/friends.png)
  {{NFRIENDS}}  how many
  {{TITLE}}     RAINBOW WAVE in the band's own letters (kidfont.h), a picture a letter, so each can bob on the wave

and puts the expansion packs (app/packs/*.rwpk and their pictures, tools/make_pack.py) at packs/, with their card
(site/packs.html: Add, Remove, Try, "What's on my FM-1?") in the installer, before "Back to the stock firmware".

  python3 app/tools/site_page.py app/build/site VERSION      (from the top; the Build workflow runs it)
"""
import html
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]

# the controls page: the front page's colors and letters over make_site's own, and a way back
CONTROLS_CSS = """
:root { --paper: #1c1230; --sheet: #2b1d45; --rule: #45335f; --ink: #fff4e0; --muted: #c9b8e6;
  --hot: #ff8c1e; --hot-t: #3d2a52; --cool: #ffd82e; --cool-t: #2b1d45; --hot-ink: #ffb35c; color-scheme: dark; }
body { font: 500 18px/1.6 ui-rounded, "SF Pro Rounded", "Nunito", "Segoe UI", system-ui, sans-serif; padding-top: 0; }
body::before { content: ""; display: block; height: 10px; margin: 0 -16px 28px;
  background: linear-gradient(90deg, #ec3440, #ff8c1e, #ffd82e, #50c85a, #3880f4, #9658e2); }
h1 { font-weight: 900; letter-spacing: 0; }
h2 { border-top: 3px dotted var(--hot); }
img { max-width: 100%; height: auto; image-rendering: pixelated; border-radius: 14px; }
a { color: var(--cool); }
.back { display: inline-block; margin: 0 0 18px; font-weight: 800; text-decoration: none; }
"""


RAINBOW = ["#ec3440", "#ff8c1e", "#ffd82e", "#50c85a", "#3880f4", "#9658e2", "#ff6fb5"]


def font():
    h = (APP / "kidfont.h").read_text()
    chars = re.search(r'#define KF_CHARS "([^"]+)"', h).group(1)
    rows = re.findall(r"\{(0x[0-9A-F]{2}(?:, 0x[0-9A-F]{2}){6})\}", h)
    return {c: [int(v, 16) for v in r.split(", ")] for c, r in zip(chars, rows)}


def pixel_word(word):
    """the word in the band's letters, each in a rainbow color on a dark outline: an inline SVG a letter"""
    f, out, n = font(), ['<span class="w">'], 0
    for ch in word:
        if ch == " ":                    # (a word's letters stay together on a line)
            out.append('</span><span class="sp"></span><span class="w">')
            continue
        g, lit, edge = f[ch], set(), set()
        for y in range(7):
            for x in range(5):
                if g[y] >> (4 - x) & 1:
                    lit.add((x + 1, y + 1))
                    edge.update((x + dx, y + dy) for dx in range(3) for dy in range(3))
        d = lambda cells: "".join(f"M{x} {y}h1v1h-1z" for x, y in sorted(cells))
        out.append(f'<svg class="ch" style="--n:{n}" viewBox="0 0 7 9" aria-hidden="true">'
                   f'<path fill="#2a1638" d="{d(edge)}"/><path fill="{RAINBOW[n % len(RAINBOW)]}" d="{d(lit)}"/></svg>')
        n += 1
    return "".join(out) + "</span>"


def friends():
    rows = re.findall(r'F\("([^"]+)", 0x([0-9A-Fa-f]{6})u', (APP / "dsp" / "crew_list.h").read_text())
    out = []
    for i, (name, rgb) in enumerate(rows):
        out.append(f'      <li style="--i:{i};--c:#{rgb.lower()}"><span class="pic" aria-hidden="true"></span>'
                   f'<span class="nm">{html.escape(name)}</span></li>')
    return "\n".join(out), len(rows)


def packs(site):
    """the packs at packs/ and their card in the installer page"""
    import json
    import shutil
    out = site / "packs"
    out.mkdir(exist_ok=True)
    listed = []
    for conf in sorted((APP / "packs").glob("*.json")):
        key = conf.stem
        c = json.loads(conf.read_text(encoding="utf-8"))
        for ext in (".rwpk", ".png"):
            src = APP / "packs" / (key + ext)
            if not src.exists():
                raise SystemExit(f"site_page.py: no {src} (tools/make_pack.py {key})")
            shutil.copy(src, out / (key + ext))
        listed.append({"id": key, "title": c["title"], "blurb": c["blurb"], "friends": len(c["friends"])})
    card = (APP / "site" / "packs.html").read_text(encoding="utf-8").replace("/*PACKS*/", json.dumps(listed))
    inst = site / "install" / "index.html"
    page = inst.read_text(encoding="utf-8")
    mark = '<h2 data-t="stockh">'
    if page.count(mark) != 1:
        raise SystemExit(f"site_page.py: the installer has no {mark!r} once: where the packs' card goes")
    inst.write_text(page.replace(mark, card + "\n  " + mark), encoding="utf-8")
    return len(listed)


def main(site, version):
    site = Path(site)
    npk = packs(site)
    pkg = next((site / "firmware").glob("wave-*.fwsc")).name
    ctl = (site / "index.html").read_text(encoding="utf-8")
    for d in ("img/", "emu/", "install/", "companion/", "firmware/", "manual/"):
        ctl = ctl.replace(f'src="{d}', f'src="../{d}').replace(f'href="{d}', f'href="../{d}')
    ctl = ctl.replace("</style>", CONTROLS_CSS + "</style>", 1)
    ctl, n = re.subn(r'<a class="home" href="[^"]*">[^<]*</a>', '<a class="back" href="../">&larr; Rainbow Wave</a>', ctl, 1)
    if not n:                            # (make_site's way home, now the front page's)
        ctl = ctl.replace('<main id="content" tabindex="-1">',
                          '<main id="content" tabindex="-1">\n<a class="back" href="../">&larr; Rainbow Wave</a>', 1)
    ctl = ctl.replace("<h1>Rainbow Wave</h1>", "<h1>Every control</h1>", 1)
    ctl = re.sub(r"<title>[^<]*</title>", "<title>Every control · Rainbow Wave</title>", ctl, 1)
    (site / "controls").mkdir(exist_ok=True)
    (site / "controls" / "index.html").write_text(ctl, encoding="utf-8")
    items, n = friends()
    page = (APP / "site" / "index.html").read_text(encoding="utf-8")
    page = page.replace("{{FRIENDS}}", items).replace("{{NFRIENDS}}", str(n))
    page = page.replace("{{TITLE}}", pixel_word("RAINBOW WAVE"))
    page = page.replace("{{VERSION}}", version).replace("{{PKG}}", pkg)
    if "{{" in page:
        raise SystemExit(f"site/index.html: left unfilled: {sorted(set(re.findall(r'{{[A-Z]+}}', page)))}")
    (site / "index.html").write_text(page, encoding="utf-8")
    print(f"{site}: index.html (the front page, {n} friends), controls/index.html, packs/ ({npk} packs, and their card in install/)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
