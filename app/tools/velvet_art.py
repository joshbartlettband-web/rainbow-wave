#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: high fantasy figures in black velvet poster colours, for the turning friend (a try).

Three ways of making a picture in code, one figure each, all drawn at 256 by 256 and then cut down to the screen's
64 by 64 and its few fluorescent colours (black is see-through: the velvet; the near-black ink between colours stays):

  dragon   (Boombox)  a hand-written SVG, tools/velvet/dragon.svg, turned into pixels by Chromium (Playwright)
  wizard   (Wobble)   sculpted in 3D from spheres, cones and capsules (signed distances), lit in bands of colour
  phoenix  (Peacock)  grown from formulas: fans of feathers, each filled with rings of colour

    python3 app/tools/velvet_art.py     (from the top; writes app/velvet_art.h and app/build/velvet_preview.png)
"""
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

APP = Path(__file__).resolve().parents[1]
BIG, W = 256, 64
KEY = 0xF81F

# the velvet palette: black (the velvet, see-through), the ink between colours, and the poster paints
PALETTE = {
    "black": "#000000", "ink": "#0A0610",
    "red": "#FF2E3A", "orange": "#FF8A1E", "yellow": "#FFF02E", "lime": "#A8FF2E", "green": "#2EE65A",
    "deepgreen": "#1FA84A", "cyan": "#1EE6FF", "blue": "#2E5BFF", "deepblue": "#1A2E9A", "purple": "#8A2EFF",
    "magenta": "#E020E0", "pink": "#FF2E9A", "white": "#FFFFFF", "skin": "#FFB48A", "brown": "#A8521E",
}


def hexc(s):
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


PAL = np.array([hexc(v) for v in PALETTE.values()], dtype=float)
NAMES = list(PALETTE)


def quantize(img):
    """every pixel to the nearest palette colour: an index image"""
    a = np.asarray(img.convert("RGB"), dtype=float)
    d = ((a[:, :, None, :] - PAL[None, None, :, :]) ** 2).sum(-1)
    return d.argmin(-1)


def shrink(idx):
    """256 -> 64: each 4 by 4 block to its commonest colour (black only when the block is mostly black)"""
    n = BIG // W
    out = np.zeros((W, W), dtype=int)
    for y in range(W):
        for x in range(W):
            blk = idx[y * n:(y + 1) * n, x * n:(x + 1) * n].ravel()
            counts = np.bincount(blk, minlength=len(NAMES))
            if counts[0] >= 10:          # mostly velvet
                out[y, x] = 0
            else:
                counts[0] = 0
                out[y, x] = counts.argmax()
    return out


# ------------------------------------------------------------ 1. the SVG ---
def from_svg(path):
    js = """
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 256, height: 256 } });
  const fs = require('fs');
  await p.setContent('<html><body style="margin:0;background:#000">' + fs.readFileSync(process.argv[2], 'utf8') + '</body></html>');
  await p.screenshot({ path: process.argv[3], clip: { x: 0, y: 0, width: 256, height: 256 } });
  await b.close();
})();
"""
    with tempfile.TemporaryDirectory() as t:
        Path(t, "r.js").write_text(js)
        png = Path(t, "out.png")
        subprocess.run(["node", str(Path(t, "r.js")), str(path), str(png)], check=True, cwd=t,
                       env={**__import__("os").environ, "NODE_PATH": subprocess.run(
                           ["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()})
        return Image.open(png).convert("RGB")


# ------------------------------------------------- 2. sculpted in 3D -------
def sd_sphere(p, c, r):
    return np.linalg.norm(p - c, axis=-1) - r


def sd_capsule(p, a, b, r):
    pa, ba = p - a, b - a
    h = np.clip((pa * ba).sum(-1) / (ba * ba).sum(), 0, 1)
    return np.linalg.norm(pa - ba * h[..., None], axis=-1) - r


def sd_cone(p, y0, r0, y1, r1, cx=0.0, cz=0.0):
    """a capped cone standing on the y axis (through cx, cz), radius r0 at y0 and r1 at y1"""
    q = np.stack([np.hypot(p[..., 0] - cx, p[..., 2] - cz), p[..., 1] - (y0 + y1) / 2], -1)
    h = (y1 - y0) / 2
    k1 = np.array([r1, h])
    k2 = np.array([r1 - r0, 2 * h])
    ca = np.stack([q[..., 0] - np.minimum(q[..., 0], np.where(q[..., 1] < 0, r0, r1)), np.abs(q[..., 1]) - h], -1)
    cb = q - k1 + k2 * np.clip(((k1 - q) * k2).sum(-1) / (k2 * k2).sum(), 0, 1)[..., None]
    s = np.where((cb[..., 0] < 0) & (ca[..., 1] < 0), -1.0, 1.0)
    return s * np.sqrt(np.minimum((ca * ca).sum(-1), (cb * cb).sum(-1)))


WIZ = ["robe", "head", "beard", "brim", "hat", "staff", "orb", "arm"]


def wizard_scene(p):
    parts = [
        sd_cone(p, -1.0, 0.56, 0.08, 0.2),
        sd_sphere(p, np.array([0.0, 0.2, 0.02]), 0.17),
        sd_cone(p, -0.5, 0.02, 0.13, 0.15, 0.0, 0.24),
        sd_cone(p, 0.3, 0.36, 0.34, 0.36),
        sd_cone(p, 0.33, 0.21, 0.98, 0.0, 0.05),
        sd_capsule(p, np.array([0.46, -0.98, 0.12]), np.array([0.46, 0.56, 0.12]), 0.035),
        sd_sphere(p, np.array([0.46, 0.66, 0.12]), 0.11),
        sd_capsule(p, np.array([0.14, 0.0, 0.06]), np.array([0.43, -0.06, 0.14]), 0.075),
    ]
    d = np.stack(parts, -1)
    return d.min(-1), d.argmin(-1)


def sculpt():
    n = BIG
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * 2.4 - 1.2
    y = 1.12 - (ys + 0.5) / n * 2.24
    o = np.stack([x, y, np.full_like(x, 2.0)], -1)
    t = np.zeros((n, n))
    hit = np.zeros((n, n), bool)
    for _ in range(120):                  # march straight in (no perspective, like the screen's own turning)
        p = o + np.stack([0 * t, 0 * t, -t], -1)
        d, _ = wizard_scene(p)
        hit |= d < 1e-3
        t = np.where(hit, t, t + d)
        if (t > 4).all():
            break
    p = o + np.stack([0 * t, 0 * t, -t], -1)
    _, mat = wizard_scene(p)
    e = 1e-3
    nrm = np.stack([wizard_scene(p + np.array(v))[0] - wizard_scene(p - np.array(v))[0]
                    for v in ((e, 0, 0), (0, e, 0), (0, 0, e))], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-9
    light = np.array([-0.55, 0.6, 0.6]) / np.linalg.norm([-0.55, 0.6, 0.6])
    lam = np.clip((nrm * light).sum(-1), 0, 1)
    rim = 1 - np.clip(nrm[..., 2], 0, 1)
    band = np.where(lam > 0.6, 2, np.where(lam > 0.25, 1, 0))
    ramps = {"robe": ["deepblue", "blue", "cyan"], "head": ["brown", "skin", "skin"], "beard": ["purple", "white", "white"],
             "brim": ["purple", "magenta", "pink"], "hat": ["deepblue", "purple", "magenta"],
             "staff": ["brown", "brown", "orange"], "orb": ["cyan", "white", "white"], "arm": ["deepblue", "blue", "blue"]}
    img = np.zeros((n, n, 3))
    rnd = np.random.default_rng(3)
    cells = rnd.random((40, 40, 40))
    for i, m in enumerate(WIZ):
        for b in range(3):
            sel = hit & (mat == i) & (band == b)
            img[sel] = hexc(PALETTE[ramps[m][b]])
        if m in ("robe", "hat"):          # stars and moons on the cloth
            q = np.clip(np.nan_to_num(p * 7.0), -1e3, 1e3)   # (no hit: far away)
            c = np.floor(q).astype(int) % 40
            f = q - np.floor(q) - 0.5
            star = (cells[c[..., 0], c[..., 1], c[..., 2]] > 0.78) & (np.abs(f[..., 0]) + np.abs(f[..., 1]) < 0.28)
            img[hit & (mat == i) & star] = hexc(PALETTE["yellow"])
    img[hit & (rim > 0.82) & (mat != WIZ.index("orb"))] = hexc(PALETTE["magenta"])
    ink = np.zeros((n, n), bool)               # ink where the part changes, or the figure ends
    for dy, dx in ((0, 1), (1, 0), (1, 1), (0, 2), (2, 0)):
        a = np.roll(np.roll(mat, dy, 0), dx, 1)
        h2 = np.roll(np.roll(hit, dy, 0), dx, 1)
        ink |= hit & ((a != mat) & h2 | ~h2)
    img[ink] = hexc(PALETTE["ink"])
    img[~hit] = 0
    yy, xx = np.mgrid[0:n, 0:n]                # the orb's glow, round it in the air
    oc = (0.46 + 1.2) / 2.4 * n, (1.12 - 0.66) / 2.24 * n
    r = np.hypot(xx - oc[0], yy - oc[1])
    img[~hit & (r < 34) & (r > 28)] = hexc(PALETTE["cyan"])
    return Image.fromarray(img.astype(np.uint8))


# --------------------------------------------------- 3. grown from formulas ---
def ringed(d, pts, colors, centre=None):
    """a polygon filled with rings of colour: drawn again and again, smaller each time, toward its centre"""
    cx = centre[0] if centre else sum(p[0] for p in pts) / len(pts)
    cy = centre[1] if centre else sum(p[1] for p in pts) / len(pts)
    d.polygon(pts, fill=hexc(PALETTE["ink"]))
    k = len(colors)
    for i, c in enumerate(colors):
        s = 0.86 * (1 - i / (k + 0.6))
        d.polygon([(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in pts], fill=hexc(PALETTE[c]))


def feather(base, ang, length, width, curl=0.0, steps=14):
    """a feather: a long leaf along a gently bending spine"""
    left, right = [], []
    x, y = base
    a = ang
    for i in range(steps + 1):
        u = i / steps
        w = width * math.sin(math.pi * min(1.0, u * 1.15)) ** 0.8
        nx, ny = -math.sin(a), math.cos(a)
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
        x += math.cos(a) * length / steps
        y += math.sin(a) * length / steps
        a += curl / steps
    return left + right[::-1]


def grow_phoenix():
    img = Image.new("RGB", (BIG, BIG), (0, 0, 0))
    d = ImageDraw.Draw(img)
    rnd = random.Random(6)
    fire = ["red", "orange", "yellow", "white"]
    cool = ["purple", "magenta", "pink", "orange", "yellow"]
    for i in range(6):                   # the tail, hanging and curling
        a = math.radians(70 + i * 9)
        ringed(d, feather((128, 168), a, 70 + rnd.random() * 18, 10, curl=(i - 2.5) * 0.25), cool)
    for side in (-1, 1):                 # the wings: two fans of feathers, longest in the middle
        for i in range(9):
            u = i / 8
            a = math.radians(-90 - side * (20 + u * 95))
            length = 60 + 42 * math.sin(math.pi * (0.3 + u * 0.7)) + rnd.random() * 6
            base = (128 + side * 12, 132)
            ringed(d, feather(base, a, length, 11, curl=side * 0.35), fire if i % 2 else ["red", "orange", "yellow"])
    ringed(d, [(128 + 24 * math.cos(t), 150 + 36 * math.sin(t) * (1 if math.sin(t) > 0 else 0.8))
               for t in [k * math.pi / 20 for k in range(40)]], ["red", "orange", "yellow", "white"])
    for i in range(3):                   # the crest
        ringed(d, feather((128, 92), math.radians(-90 + (i - 1) * 28), 26, 5, curl=(i - 1) * 0.4), fire)
    ringed(d, [(128 + 15 * math.cos(t), 104 + 15 * math.sin(t)) for t in [k * math.pi / 16 for k in range(32)]],
           ["orange", "yellow"])
    d.polygon([(116, 100), (100, 108), (116, 110)], fill=hexc(PALETTE["ink"]))
    d.polygon([(115, 102), (104, 107), (115, 108)], fill=hexc(PALETTE["yellow"]))
    d.ellipse([121, 97, 129, 105], fill=hexc(PALETTE["white"]))
    d.ellipse([122, 99, 126, 103], fill=hexc(PALETTE["ink"]))
    return img


FIGURES = [("DRAGON", 13, lambda: from_svg(APP / "tools" / "velvet" / "dragon.svg")),
           ("WIZARD", 3, sculpt),
           ("PHOENIX", 6, grow_phoenix)]


def main():
    out = ["/* Made by tools/velvet_art.py: do not edit. High fantasy figures in black velvet poster colours, for LOOK 4",
           " * (a try): the friends that have one (VELVET_FOR) turn as it; the others as their fantasy_art.h dress. */",
           "#pragma once", "#include <stdint.h>", f"#define VELVET_ART_W {W}", f"#define VELVET_N {len(FIGURES)}",
           "static const uint8_t VELVET_FOR[VELVET_N] = {" + ", ".join(str(f) for _, f, _ in FIGURES) + "};",
           f"static const uint16_t VELVET_ART[VELVET_N][{W} * {W}] = {{"]
    sheet = Image.new("RGB", (len(FIGURES) * (BIG + W * 4 + 24) + 8, BIG + 16), (0, 0, 0))
    for k, (name, friend, make) in enumerate(FIGURES):
        big = make()
        idx = shrink(quantize(big))
        small = Image.new("RGB", (W, W))
        vals = []
        for y in range(W):
            for x in range(W):
                n = NAMES[idx[y, x]]
                c = hexc(PALETTE[n])
                small.putpixel((x, y), c)
                v = KEY if n == "black" else (c[0] >> 3) << 11 | (c[1] >> 2) << 5 | c[2] >> 3
                vals.append(v)
        out.append(f"    {{ /* {name} */")
        for y in range(W):
            out.append("        " + ",".join(f"0x{v:04X}" for v in vals[y * W:(y + 1) * W]) + ",")
        out.append("    },")
        x0 = 8 + k * (BIG + W * 4 + 24)
        sheet.paste(big, (x0, 8))
        sheet.paste(small.resize((W * 4, W * 4), Image.NEAREST), (x0 + BIG + 8, 8))
    out.append("};")
    (APP / "velvet_art.h").write_text("\n".join(out) + "\n")
    (APP / "build").mkdir(exist_ok=True)
    sheet.save(APP / "build" / "velvet_preview.png")
    print("wrote app/velvet_art.h and app/build/velvet_preview.png")


if __name__ == "__main__":
    sys.exit(main())
