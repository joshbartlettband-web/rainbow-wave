#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: a friend sculpted in 3D, for the screen to slice into its lines and spin all the way round (a try).

The sculpt is made of smooth shapes (signed distances: ellipsoids, spheres, capsules, melted together) and painted
the 1970s black velvet way: flat fluorescent colour where the light falls, black velvet in the shadows and between
the colours. The screen draws the friend one horizontal slice per line, so the sculpt is kept as slices: for each of
ROWS heights and each of up to LOOPS pieces in it (the neck and the tail, say), the piece's centre and, at each of
ANG angles round it, how far its edge is and what colour is there.

    python3 app/tools/sculpt_art.py     (from the top; writes app/sculpt_art.h and app/build/sculpt_preview.png)
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

APP = Path(__file__).resolve().parents[1]
ROWS, ANG, LOOPS = 96, 96, 2           # LOOPS: pieces a slice can hold (the neck and the tail)
PAL = {"velvet": (10, 6, 16), "yellow": (255, 226, 30), "orange": (255, 122, 26), "red": (255, 46, 46),
       "white": (255, 255, 255), "pink": (255, 60, 170), "blue": (40, 90, 255), "green": (60, 230, 90)}


# ------------------------------------------------------------- the shapes ---
def ellipsoid(p, c, r):
    q = (p - c) / r
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / r, axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sphere(p, c, r):
    return np.linalg.norm(p - c, axis=-1) - r


def capsule(p, a, b, r):
    pa, ba = p - a, b - a
    h = np.clip((pa * ba).sum(-1) / (ba * ba).sum(), 0, 1)
    return np.linalg.norm(pa - ba * h[..., None], axis=-1) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


V = lambda *a: np.array(a, dtype=float)   # noqa: E731


def ducky(p):
    """Ducky facing left (-x), z toward you at the start: the distance to the surface, and which part is nearest"""
    body = ellipsoid(p, V(0.12, -0.36, 0), V(0.62, 0.40, 0.46))
    tail = capsule(p, V(0.50, -0.28, 0), V(0.80, 0.06, 0), 0.13)
    head = sphere(p, V(-0.26, 0.30, 0), 0.33)
    beak = ellipsoid(p, V(-0.62, 0.20, 0), V(0.26, 0.085, 0.17))
    wing = np.minimum(ellipsoid(p, V(0.22, -0.28, 0.40), V(0.40, 0.22, 0.11)),
                      ellipsoid(p, V(0.22, -0.28, -0.40), V(0.40, 0.22, 0.11)))
    eye = np.minimum(sphere(p, V(-0.40, 0.40, 0.21), 0.075), sphere(p, V(-0.40, 0.40, -0.21), 0.075))
    trunk = smin(smin(body, tail, 0.18), head, 0.16)
    parts = np.stack([trunk, beak, wing, eye], -1)
    d = smin(trunk, beak, 0.04)
    d = np.minimum(d, wing)
    d = np.minimum(d, eye)
    return d, parts.argmin(-1)


TRUNK, BEAK, WING, EYE = range(4)


def normal(f, p):
    e = 1e-3
    n = np.stack([f(p + V(*v))[0] - f(p - V(*v))[0] for v in ((e, 0, 0), (0, e, 0), (0, 0, e))], -1)
    return n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9)


def paint(p, part, n):
    """the 1970s velvet paint: flat colours, black between them (the screen adds the light and the black shadows)"""
    out = np.zeros(p.shape[:-1] + (3,))
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    col = np.where((part == TRUNK)[..., None], PAL["yellow"], PAL["yellow"])
    belly = (part == TRUNK) & (y < -0.52)
    col = np.where(belly[..., None], PAL["orange"], col)
    col = np.where((part == BEAK)[..., None], PAL["orange"], col)
    col = np.where((part == WING)[..., None], PAL["orange"], col)
    feather = (part == WING) & (np.sin((x - 0.22) * 34 + np.abs(y + 0.28) * 10) > 0.55)
    col = np.where(feather[..., None], PAL["yellow"], col)
    tailf = (part == TRUNK) & (x > 0.55) & (np.sin(y * 40) > 0.6)
    col = np.where(tailf[..., None], PAL["orange"], col)
    col = np.where((part == EYE)[..., None], PAL["white"], col)
    pupil = (part == EYE) & (np.abs(z) > 0.255)
    col = np.where(pupil[..., None], PAL["velvet"], col)
    cheek = (part == TRUNK) & (np.hypot(x + 0.36, y - 0.22) < 0.07) & (np.abs(z) > 0.2)
    col = np.where(cheek[..., None], PAL["pink"], col)
    out[:] = col
    edge = (part == BEAK) & (np.abs(y - 0.20) < 0.014)      # the beak's line
    belly_line = (part == TRUNK) & (np.abs(y + 0.52) < 0.018)
    out[edge | belly_line] = PAL["velvet"]   # (the light and its black shadows: the screen, as the friend turns)
    return out


def pieces(inside):
    """the slice's separate pieces, largest first: lists of (row, column) cells"""
    seen = np.zeros_like(inside)
    out = []
    for y0, x0 in zip(*np.where(inside)):
        if seen[y0, x0]:
            continue
        cells, stack = [], [(y0, x0)]
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            cells.append((y, x))
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < inside.shape[0] and 0 <= xx < inside.shape[1] and inside[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    stack.append((yy, xx))
        out.append(cells)
    return sorted(out, key=len, reverse=True)


def slices(f):
    """for each row and piece: the centre, and at each angle the edge's distance and colour"""
    ys = np.linspace(0.66, -0.78, ROWS)
    grid = np.linspace(-1.0, 1.0, 161)
    gx, gz = np.meshgrid(grid, grid)
    r = np.zeros((ROWS, LOOPS, ANG))
    cols = np.zeros((ROWS, LOOPS, ANG, 3))
    cen = np.zeros((ROWS, LOOPS, 2))
    phis = np.arange(ANG) * 2 * math.pi / ANG
    ts = np.linspace(0, 1.2, 241)
    for i, y in enumerate(ys):
        p = np.stack([gx, np.full_like(gx, y), gz], -1)
        d, _ = f(p)
        for l, cells in enumerate(pieces(d < 0)[:LOOPS]):
            cy_, cx_ = np.array(cells).T
            cx, cz = gx[cy_, cx_].mean(), gz[cy_, cx_].mean()
            cen[i, l] = cx, cz
            for k, ph in enumerate(phis):
                q = np.stack([cx + math.cos(ph) * ts, np.full_like(ts, y), cz + math.sin(ph) * ts], -1)
                dd, _ = f(q)
                out = np.where(dd > 0)[0]
                r[i, l, k] = ts[out[0]] if len(out) else ts[-1]
            pts = np.stack([cx + np.cos(phis) * r[i, l], np.full(ANG, y), cz + np.sin(phis) * r[i, l]], -1)
            _, part = f(pts)
            cols[i, l] = paint(pts, part, normal(f, pts))
    return ys, cen, r, cols


def main():
    ys, cen, r, cols = slices(ducky)
    rmax = max(float(np.abs(cen).max() + r.max()), 1e-3)
    hdr = ["/* Made by tools/sculpt_art.py: do not edit. A friend sculpted in 3D, kept as horizontal slices (a try): each",
           " * slice's centre (SCULPT_CX, _CZ, of SCULPT_UNIT) and, round it, its edge's distance (SCULPT_R) and colour. */",
           "#pragma once", "#include <stdint.h>", f"#define SCULPT_ROWS {ROWS}", f"#define SCULPT_ANG {ANG}",
           f"#define SCULPT_LOOPS {LOOPS}",
           "#define SCULPT_FOR 0u                    /* Ducky */",
           f"#define SCULPT_UNIT {rmax / 127:.6f}f          /* a CX, CZ step; an R step is SCULPT_UNIT * 127 / 255 */"]
    cx = np.round(cen[..., 0] / rmax * 127).astype(int)
    cz = np.round(cen[..., 1] / rmax * 127).astype(int)
    rr = np.round(r / rmax * 255).clip(0, 255).astype(int)
    hdr.append("static const int8_t SCULPT_CX[SCULPT_ROWS * SCULPT_LOOPS] = {" + ",".join(map(str, cx.ravel())) + "};")
    hdr.append("static const int8_t SCULPT_CZ[SCULPT_ROWS * SCULPT_LOOPS] = {" + ",".join(map(str, cz.ravel())) + "};")
    hdr.append("static const uint8_t SCULPT_R[SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG] = {   /* 0: no piece */")
    for i in range(ROWS):
        for l in range(LOOPS):
            hdr.append("    " + ",".join(map(str, rr[i, l])) + ",")
    hdr.append("};")
    hdr.append("static const uint16_t SCULPT_C[SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG] = {")
    for i in range(ROWS):
        for l in range(LOOPS):
            c = cols[i, l].astype(int)
            v = [(a >> 3) << 11 | (b >> 2) << 5 | (cc >> 3) for a, b, cc in c]
            hdr.append("    " + ",".join(f"0x{x:04X}" for x in v) + ",")
    hdr.append("};")
    (APP / "sculpt_art.h").write_text("\n".join(hdr) + "\n")
    # a preview: the sculpt from the front and from four sides, the plain way (no lines)
    views = []
    for ang in (0, 45, 90, 135, 180, 270):
        im = np.zeros((ROWS, 200, 3), dtype=np.uint8)
        a = math.radians(ang)
        for i in range(ROWS):
            zb = np.full(200, -9.0)
            for l in range(LOOPS):
                for k in range(ANG):
                    ph = k * 2 * math.pi / ANG
                    x = cen[i, l, 0] + math.cos(ph) * r[i, l, k]
                    z = cen[i, l, 1] + math.sin(ph) * r[i, l, k]
                    X = x * math.cos(a) + z * math.sin(a)
                    Z = -x * math.sin(a) + z * math.cos(a)
                    sx = int(100 + X * 95)
                    for s in (sx - 1, sx, sx + 1):
                        if 0 <= s < 200 and r[i, l, k] > 0 and Z > zb[s]:
                            zb[s] = Z
                            im[i, s] = cols[i, l, k]
        views.append(Image.fromarray(im).resize((400, ROWS * 2), Image.NEAREST))
    sheet = Image.new("RGB", (len(views) * 408, ROWS * 2 + 8))
    for k, v in enumerate(views):
        sheet.paste(v, (k * 408, 4))
    (APP / "build").mkdir(exist_ok=True)
    sheet.save(APP / "build" / "sculpt_preview.png")
    print("wrote app/sculpt_art.h and app/build/sculpt_preview.png")


if __name__ == "__main__":
    main()
