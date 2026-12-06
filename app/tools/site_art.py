#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the front page's pictures (app/site/img), from the firmware's own:

  friends.png   every friend's picture (crew_art.h: CREW_PIX), 48 by 48, side by side in PRESET's order: the page's
                friends, a picture each (site/index.html, filled in by tools/site_page.py)
  modes.png     ALGORITHM's pictures (MODE_PIX), the same way
  s-*.png       moments of the screen, from the host build running site/shots.txt from fresh settings
  card.png      the picture a link to the site shows (1200 by 630): the title in the band's letters, rainbow waves,
                Ducky's screen

Run it after the friends or the screen change, and commit what it makes (it needs Pillow and the host build:
python3 base/tools/build.py app --host).

  python3 app/tools/site_art.py      (from the top)
"""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

APP = Path(__file__).resolve().parents[1]
IMG = APP / "site" / "img"


def arrays(text, name):
    """a C array of arrays of numbers from crew_art.h, as lists"""
    body = re.search(rf"{name}\[\d+\]\[[^\]]+\] = \{{(.*?)\n\}};", text, re.S).group(1)
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    return [[int(v, 0) for v in re.findall(r"0x[0-9A-Fa-f]+|\d+", part)] for part in re.findall(r"\{([^{}]*)\}", body)]


def sprite(pals, pixs):
    im = Image.new("RGBA", (48 * len(pixs), 48), (0, 0, 0, 0))
    for i, (pal, px) in enumerate(zip(pals, pixs)):
        for p in range(48 * 48):
            c = px[p >> 1] >> (0 if p & 1 else 4) & 15
            if c:
                v = pal[c]
                im.putpixel((i * 48 + p % 48, p // 48),
                            ((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31, 255))
    return im


def card():
    import math
    import sys
    sys.path.insert(0, str(APP / "tools"))
    from site_page import RAINBOW, font
    from PIL import ImageDraw
    im = Image.new("RGB", (1200, 630), (28, 18, 48))
    d = ImageDraw.Draw(im)
    cols = ["#ec3440", "#ff8c1e", "#ffd82e", "#ffffff", "#50c85a", "#24c4be", "#3880f4", "#9658e2", "#ff6fb5"]
    for i, c in enumerate(cols):                  # the landscape: waves along the foot
        y0, per, amp = 400 + i * 24, 150 + 37 * (i % 4), 9 + 3 * (i % 3)
        pts = [(x, y0 + amp * math.sin((x + 53 * i) / per * 2 * math.pi)) for x in range(-4, 1206, 4)]
        d.line(pts, fill=c, width=6, joint="curve")
    f, sc = font(), 11                            # the title, a letter a rainbow color on a dark edge
    for row, (word, y) in enumerate((("RAINBOW", 60), ("WAVE", 160))):
        for i, ch in enumerate(word):
            x = 60 + i * 6 * sc
            g = f[ch]
            for layer in (0, 1):
                for gy in range(7):
                    for gx in range(5):
                        if g[gy] >> (4 - gx) & 1:
                            px, py = x + gx * sc, y + gy * sc
                            if layer == 0:
                                d.rectangle((px - sc, py - sc, px + 2 * sc - 1, py + 2 * sc - 1), fill="#2a1638")
                            else:
                                d.rectangle((px, py, px + sc - 1, py + sc - 1), fill=RAINBOW[(row * 7 + i) % len(RAINBOW)])
    for i, ch in enumerate("FOR THE M-VAVE FM-1"):   # what it's for, small and white
        if ch == " ":
            continue
        g = f[ch]
        for layer in (0, 1):
            for gy in range(7):
                for gx in range(5):
                    if g[gy] >> (4 - gx) & 1:
                        px, py = 64 + i * 30 + gx * 5, 278 + gy * 5
                        d.rectangle((px - 3, py - 3, px + 7, py + 7) if layer == 0 else (px, py, px + 4, py + 4),
                                    fill="#2a1638" if layer == 0 else "#ffffff")
    shot = Image.open(IMG / "s-ducky.png").convert("RGB").resize((420, 420), Image.NEAREST)
    d.rounded_rectangle((722, 70, 1142, 490), 28, fill=(74, 53, 112))
    mask = Image.new("L", (420 - 28, 420 - 28), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 391, 391), 18, fill=255)
    im.paste(shot.resize((392, 392), Image.NEAREST), (736, 84), mask)
    im.save(IMG / "card.png", optimize=True)


def main():
    h = (APP / "crew_art.h").read_text()
    sprite(arrays(h, "CREW_PAL"), arrays(h, "CREW_PIX")).save(IMG / "friends.png", optimize=True)
    sprite(arrays(h, "MODE_PAL"), arrays(h, "MODE_PIX")).save(IMG / "modes.png", optimize=True)
    host = APP / "build" / "host" / "wave_host"
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(APP / "site" / "shots.txt", d)
        subprocess.run([str(host), str(Path(d) / "shots.txt"), d], check=True, capture_output=True)
        for p in sorted(Path(d).glob("s-*.png")):
            Image.open(p).convert("RGB").save(IMG / p.name, optimize=True)
            print(p.name)
    card()
    print("friends.png, modes.png, card.png")


if __name__ == "__main__":
    main()
