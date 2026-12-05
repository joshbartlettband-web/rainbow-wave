#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the friends in high fantasy, for the turning friend on the screen (a try).

Reads app/crew_art.h (the friends as Rainbow mode draws them) and writes app/fantasy_art.h: each friend recoloured
and given fantasy gear (a knight's helm, a wizard's hat, a phoenix's fire...), on a 56 by 56 canvas so hats and
plumes have room above the head. The friend sits at (4, 8), the same size as before. All the gear is drawn here, in
code: original drawings only.

    python3 app/tools/fantasy_art.py            (from the top; also writes app/build/fantasy_preview.png)
"""
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

APP = Path(__file__).resolve().parents[1]
W, OX, OY = 56, 4, 8
KEY = 0xF81F
INK = (0x31, 0x18, 0x39)                 # the friends' own outline colour


def rgb(c):
    return ((c >> 11 & 31) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31)


def to565(p):
    return (p[0] >> 3) << 11 | (p[1] >> 2) << 5 | p[2] >> 3


def hexc(s):
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


def load_crew():
    src = (APP / "crew_art.h").read_text()
    out = []
    for name, body in re.findall(r"\{ /\* ([^*]+?) \*/(.*?)\}", src, re.S):
        v = [int(t, 16) for t in re.findall(r"0x[0-9A-Fa-f]+", body)]
        out.append((name, v))
    return out


class Friend:
    """the friend on the canvas: px[y][x] an (r, g, b) or None (see-through); src the original 565 colours"""

    def __init__(self, v):
        self.px = [[None] * W for _ in range(W)]
        self.src = [[None] * W for _ in range(W)]
        for i, c in enumerate(v):
            if c != KEY:
                x, y = OX + i % 48, OY + i // 48
                self.px[y][x] = rgb(c)
                self.src[y][x] = c

    def recolor(self, table, rows=None, cols=None):
        """original 565 colour -> new colour, only in friend rows/cols (48 coordinates) when given"""
        for y in range(W):
            for x in range(W):
                c = self.src[y][x]
                if c is None or c not in table:
                    continue
                if rows and not rows[0] <= y - OY <= rows[1]:
                    continue
                if cols and not cols[0] <= x - OX <= cols[1]:
                    continue
                self.px[y][x] = hexc(table[c])

    def top(self, x):
        """the friend's top row at friend column x (48 coordinates), in canvas rows"""
        for y in range(W):
            if self.src[y][OX + x] is not None:
                return y
        return W

    def gear(self, draw_fn):
        """draw gear on its own layer (canvas coordinates), outline it in the friends' ink, lay it on top"""
        g = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(g), g)
        a = g.load()
        lay = [[a[x, y] if a[x, y][3] else None for x in range(W)] for y in range(W)]
        ink = set()
        for y in range(W):
            for x in range(W):
                if lay[y][x] is None:
                    continue
                if lay[y][x][:3] == (1, 1, 1):   # a hole: see-through
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < W and 0 <= yy < W and lay[yy][xx] is None:
                        ink.add((xx, yy))
        for y in range(W):
            for x in range(W):
                if lay[y][x] is not None and lay[y][x][:3] != (1, 1, 1):
                    self.px[y][x] = lay[y][x][:3]
                    self.src[y][x] = -1
        for x, y in ink:
            self.px[y][x] = INK
            self.src[y][x] = -1


def P(x, y):
    """friend (48) coordinates to the canvas"""
    return (OX + x, OY + y)


def poly(d, pts, fill):
    d.polygon([P(x, y) for x, y in pts], fill=hexc(fill))


def ell(d, x0, y0, x1, y1, fill):
    d.ellipse([P(x0, y0), P(x1, y1)], fill=hexc(fill))


def rect(d, x0, y0, x1, y1, fill):
    d.rectangle([P(x0, y0), P(x1, y1)], fill=hexc(fill))


def dot(d, x, y, fill):
    d.point([P(x, y)], fill=hexc(fill))


def clear_below(g, y_friend):
    """rub out the gear layer below a friend row (to cut an ellipse into a dome)"""
    a = g.load()
    for y in range(OY + y_friend + 1, W):
        for x in range(W):
            a[x, y] = (0, 0, 0, 0)


# ---------------------------------------------------------------- the crew ---
SILVER, SILVER_D, GOLD, GOLD_D, RUBY, SAPPHIRE, EMERALD, AMETHYST, TOPAZ = (
    "#D4DCEC", "#8C96B4", "#F2C440", "#B07A1C", "#E0284A", "#2E5EE8", "#1FBF6A", "#8A3AD8", "#FFB020")


def ducky(f):                            # a knight: a steel helm with a red plume
    def g(d, im):
        ell(d, 7, 4, 31, 24, SILVER)
        ell(d, 9, 5, 21, 15, "#F2F6FF")
        clear_below(im, 11)
        rect(d, 7, 10, 31, 11, GOLD)
        for x in (10, 16, 22, 28):
            dot(d, x, 10, GOLD_D)
        poly(d, [(17, 5), (21, 4), (26, -3), (29, -8), (24, -6), (20, -2)], "#E8304A")
        poly(d, [(19, 4), (22, 0), (25, -5), (22, -2)], "#FF7A8A")
    f.recolor({0xED23: "#E8A010"})
    f.gear(g)


def kitty(f):                            # a wizard: a tall starry hat
    def g(d, im):
        poly(d, [(13, 10), (35, 10), (28, -1), (33, -8), (24, -3)], "#2A3AA8")
        poly(d, [(16, 9), (22, 9), (24, -1)], "#3A52D0")
        ell(d, 9, 7, 39, 12, "#20308A")
        rect(d, 14, 6, 34, 7, AMETHYST)
        for x, y in ((19, 3), (27, 1), (24, 6), (30, 4), (21, -1)):
            dot(d, x, y, GOLD)
        dot(d, 33, -8, "#FFF4A0")
    f.gear(g)


def pompom(f):                           # a forest spirit: moss, lichen, a crown of leaves and antlers
    f.recolor({0x2637: "#3FAE6A", 0x3592: "#2A8A50", 0x6F38: "#C8EE6A"})

    def g(d, im):
        for x in range(6, 42):
            t = f.top(x) - OY
            if t < 40:
                dot(d, x, t, "#2E7A32" if x % 3 else "#5ACB4A")
                dot(d, x, t + 1, "#4AB040")
        for x, c in ((10, "#FF8AC0"), (18, "#FFF4A0"), (27, "#FF8AC0"), (36, "#FFF4A0")):
            t = f.top(x) - OY
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                dot(d, x + dx, t + dy, c)
            dot(d, x, t, "#FFD040")
        for x0, s in ((14, -1), (33, 1)):
            t = f.top(x0) - OY
            poly(d, [(x0, t), (x0 + 1, t), (x0 + 1 + s * 2, t - 7), (x0 + s * 2, t - 7)], "#8A5A2E")
            poly(d, [(x0 + s, t - 4), (x0 + s * 5, t - 8), (x0 + s * 5, t - 7), (x0 + s, t - 3)], "#8A5A2E")
    f.gear(g)


def wobble(f):                           # a sorcerer: amethyst, its three bobbles turned to gems, a moon on its brow
    f.recolor({0x92DC: "#7A34D0", 0x69D6: "#48208E", 0xCD3F: "#E2B6FF"})
    f.recolor({0xFEC5: RUBY, 0xEA12: SAPPHIRE, 0x6F38: EMERALD}, rows=(0, 8))

    def g(d, im):
        ell(d, 21, 12, 27, 18, GOLD)
        ell(d, 23, 11, 28, 16, "#010101")   # (a hole: the crescent's inside)
    f.gear(g)


def stretch(f):                          # the jester of the court, out of a treasure chest
    f.recolor({0xE9A8: "#A01E50", 0x92DC: "#5A2A9A"}, rows=(0, 12))
    f.recolor({0xFEC5: GOLD}, rows=(0, 12))
    f.recolor({0x3C1E: "#9A5E2E", 0x1A35: "#5E3618", 0xFEC5: GOLD}, rows=(29, 47))

    def g(d, im):
        rect(d, 5, 35, 42, 35, GOLD)
        rect(d, 5, 43, 42, 43, GOLD)
        rect(d, 21, 37, 26, 41, GOLD)
        dot(d, 23, 39, "#2A1530")
        dot(d, 24, 39, "#2A1530")
    f.gear(g)


def queen(f):                            # the fairy queen: wings of stained glass
    rnd = random.Random(5)
    seeds = [(rnd.randrange(OX, OX + 48), rnd.randrange(OY + 10, OY + 47)) for _ in range(16)]
    pal = ["#E0284A", "#FF8A1E", "#FFD02E", "#1FBF6A", "#2E8AE8", "#8A3AD8", "#FF5AB4", "#20C6BD"]
    wing = {0x967F, 0x3C1E, 0x2637, 0x6F38}
    cell = {}
    for y in range(W):
        for x in range(W):
            if f.src[y][x] in wing:
                cell[(x, y)] = min(range(len(seeds)), key=lambda i: (seeds[i][0] - x) ** 2 + (seeds[i][1] - y) ** 2)
    for (x, y), i in cell.items():
        lead = any(cell.get((x + dx, y + dy), i) != i for dx, dy in ((1, 0), (0, 1)))
        c = hexc(pal[i % len(pal)])
        if f.src[y][x] in (0x967F, 0x6F38):
            c = tuple(min(255, v + 50) for v in c)
        f.px[y][x] = (0x2A, 0x15, 0x30) if lead else c


def peacock(f):                          # a phoenix
    f.recolor({0x3C1E: "#D8283A", 0x1A35: "#8A1028", 0x192B: "#4A0818", 0x2408: "#C8401A", 0x356A: "#F07A20",
               0x15D6: "#FFA020", 0x2637: "#FFC838", 0xFE25: "#FFF6B0"})

    def g(d, im):
        for x in range(0, 48):
            t = f.top(x) - OY
            if t > 30 or 17 <= x <= 30:
                continue
            h = 2 + (x * 7) % 4
            for k in range(h):
                dot(d, x, t - 1 - k, "#FFD040" if k == h - 1 else "#FF6A1A")
    f.gear(g)


def axolotl(f):                          # a baby dragon: horns, purple frills, a belly of gold scales
    f.recolor({0xFC58: "#E8608E", 0xDAF4: "#A83470", 0xEA12: "#8A3AD8", 0xFE5C: "#F2C060"})

    def g(d, im):
        for x0, s in ((16, -1), (31, 1)):
            t = f.top(x0) - OY
            poly(d, [(x0 - 1, t + 1), (x0 + 2, t + 1), (x0 + 1 + s * 2, t - 5), (x0 + s * 3, t - 6)], "#F2E8C8")
        for x in range(14, 36, 3):
            dot(d, x, 30, "#C89030")
    f.gear(g)


def coolducky(f):                        # a ranger: a green cap with a long red feather
    f.recolor({0xE9A8: "#2F7D3B", 0xFC24: "#3B9147", 0xFEC5: "#2F7D3B", 0x3C1E: "#3B9147", 0x92DC: "#1F5A2A"},
              rows=(0, 12))

    def g(d, im):
        poly(d, [(33, 6), (35, 7), (44, -4), (46, -8), (42, -5)], "#E8304A")
        poly(d, [(34, 6), (43, -4), (44, -5)], "#FFF4E0")
        rect(d, 13, 8, 35, 8, GOLD)
    f.recolor({0x464B: "#2EB060", 0x2408: "#1C7040", 0xB748: "#C8F060"})
    f.gear(g)


def unicorn(f):                          # a war unicorn: a shining horn and silver barding
    f.recolor({0xFD83: "#FFE680", 0xFEC5: "#FFF6C0"}, rows=(0, 15), cols=(18, 34))
    f.recolor({0xFFFF: SILVER, 0xCEBD: SILVER_D}, rows=(38, 47))

    def g(d, im):
        rect(d, 4, 37, 34, 37, GOLD)
        for x in (10, 18, 26):
            dot(d, x, 42, RUBY)
    f.gear(g)


def april(f):                            # a valkyrie: a winged silver helm
    def g(d, im):
        ell(d, 13, 6, 35, 24, SILVER)
        ell(d, 15, 7, 24, 15, "#F2F6FF")
        clear_below(im, 13)
        rect(d, 13, 12, 35, 13, GOLD)
        dot(d, 24, 9, RUBY)
        for s, x0 in ((-1, 13), (1, 35)):
            poly(d, [(x0, 10), (x0 + s * 9, -3), (x0 + s * 7, 2), (x0 + s * 10, 3), (x0 + s * 6, 6),
                     (x0 + s * 8, 9), (x0, 12)], "#FFFFFF")
            poly(d, [(x0 + s, 10), (x0 + s * 7, 2), (x0 + s * 5, 7)], "#C8D4F0")
    f.gear(g)


def flytrap(f):                          # a witch's plant in a bubbling cauldron
    f.recolor({0x464B: "#2E9A5A", 0xB748: "#9AE84A", 0xEA12: "#C83AD0", 0x2408: "#1C6A3A"})
    f.recolor({0xD2C3: "#3A3A4C", 0xFC24: "#5E5E74"}, rows=(34, 47))

    def g(d, im):
        for x in (17, 22, 27, 32):
            dot(d, x, 42, "#7CFF6A")
        for x, y in ((14, 32), (31, 31), (36, 33)):
            ell(d, x, y, x + 2, y + 2, "#7CFF6A")
    f.gear(g)


def nightlight(f):                       # a frost spirit: ice spikes, a moonstone heart
    f.recolor({0x6F38: "#B4F4FF"}, rows=(0, 29))
    f.recolor({0x6F38: "#C0DCFF", 0x3592: "#6A86E0"}, rows=(30, 47))
    f.recolor({0xFFFF: "#EEF6FF", 0xCEBD: "#A6BEEA"})


def boombox(f):                          # a treasure chest that sings: wood, gold and gems
    f.recolor({0xEA12: "#9A5A2A", 0xDAF4: "#6A3A1A", 0xFC58: "#C8843A", 0x630F: GOLD})
    f.recolor({0xFEC5: TOPAZ, 0x6F38: EMERALD, 0xFC24: RUBY, 0x967F: SAPPHIRE}, rows=(14, 19))


DRESS = [ducky, kitty, pompom, wobble, stretch, queen, peacock, axolotl, coolducky, unicorn, april, flytrap,
         nightlight, boombox]


def main():
    crew = load_crew()
    if len(crew) != len(DRESS):
        sys.exit(f"crew_art.h has {len(crew)} friends, this has {len(DRESS)}: add the new one here too")
    out = ["/* Made by tools/fantasy_art.py from crew_art.h: do not edit. */", "#pragma once", "#include <stdint.h>",
           f"#define FANTASY_ART_W {W}", f"static const uint16_t FANTASY_ART[{len(crew)}][{W} * {W}] = {{"]
    sheet = Image.new("RGB", (7 * (W * 4 + 8) + 8, 2 * (W * 4 + 8) + 8), (24, 18, 36))
    for k, ((name, v), dress) in enumerate(zip(crew, DRESS)):
        f = Friend(v)
        dress(f)
        vals = []
        im = Image.new("RGB", (W, W), (24, 18, 36))
        for y in range(W):
            for x in range(W):
                p = f.px[y][x]
                c = KEY if p is None else to565(p)
                if c == KEY:
                    c = KEY ^ 0x20 if p is not None else KEY
                vals.append(c)
                if p is not None:
                    im.putpixel((x, y), p)
        out.append(f"    {{ /* {name} */")
        for y in range(W):
            out.append("        " + ",".join(f"0x{c:04X}" for c in vals[y * W:(y + 1) * W]) + ",")
        out.append("    },")
        sheet.paste(im.resize((W * 4, W * 4), Image.NEAREST), (8 + (k % 7) * (W * 4 + 8), 8 + (k // 7) * (W * 4 + 8)))
    out.append("};")
    (APP / "fantasy_art.h").write_text("\n".join(out) + "\n")
    (APP / "build").mkdir(exist_ok=True)
    sheet.save(APP / "build" / "fantasy_preview.png")
    print("wrote app/fantasy_art.h and app/build/fantasy_preview.png")


if __name__ == "__main__":
    main()
