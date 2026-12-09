#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: a friend sculpted in 3D, for the screen to slice into its lines and spin all the way round (a try).

Two ways to make the sculpt:

  from a turnaround (none in use now): a model sheet of the friend from four sides (tools/sculpt/NAME_turnaround.png, made
  with Gemini: side facing right, front / side facing left, back, two by two on black). The shape is what the side
  and the front outlines agree on, each slice of it rounded (squarish ovals, so a beak survives) and then smoothed; the paint is each view laid
  back onto the surfaces that face it, so the big eyes sit where the sheet draws them.

  by hand (Ducky now: ducky_by_hand): smooth shapes (signed distances: ellipsoids, spheres, capsules, melted
  together) painted in the friend's own flat colours, with big eyes that have whites.

The screen adds the light as the friend turns: colour where it falls, black velvet in shadow. The screen draws the friend one horizontal slice per line, so the sculpt is kept as slices: for each of
ROWS heights and each of up to LOOPS pieces in it (the neck and the tail, say), the piece's centre and, at each of
ANG angles round it, how far its edge is and what colour is there.

    python3 app/tools/sculpt_art.py     (from the top; writes app/sculpt_art.h and app/build/sculpt_preview.png)

app/sculpt_art.h now comes from tools/blender_friends.py (the friends modelled in Blender), which uses this tool's
pieces() and write(). Running this one instead writes the signed-distance sculpts.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

APP = Path(__file__).resolve().parents[1]
ROWS, ANG, LOOPS = 80, 80, 6           # LOOPS: pieces a slice can hold (Ducky's neck and tail, Boombox's handle, a
                                       # train's wheels, a camel's legs: three dropped the fourth leg and wheel)
PAL = {"velvet": (10, 6, 16), "yellow": (255, 218, 41), "amber": (238, 165, 24), "orange": (255, 133, 32),
       "rust": (213, 89, 24), "white": (255, 255, 255), "pink": (255, 137, 197), "ink": (49, 24, 57),
       "pupil": (24, 20, 32)}                 # Ducky's own colours (its picture's), the velvet, white for the eyes
EYE_X, EYE_Y, EYE_Z, EYE_R = -0.40, 0.41, 0.20, 0.12   # the eyes: big, bulging a little from the head (z: either side)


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


def ducky_by_hand(p):
    """Ducky facing left (-x), z toward you at the start: the distance to the surface, and which part is nearest"""
    body = ellipsoid(p, V(0.12, -0.36, 0), V(0.62, 0.40, 0.46))
    tail = capsule(p, V(0.50, -0.28, 0), V(0.80, 0.06, 0), 0.13)
    head = sphere(p, V(-0.26, 0.30, 0), 0.33)
    beak = ellipsoid(p, V(-0.62, 0.20, 0), V(0.26, 0.085, 0.17))
    wing = np.minimum(ellipsoid(p, V(0.22, -0.28, 0.40), V(0.40, 0.22, 0.11)),
                      ellipsoid(p, V(0.22, -0.28, -0.40), V(0.40, 0.22, 0.11)))
    eye = np.minimum(sphere(p, V(EYE_X, EYE_Y, EYE_Z), EYE_R), sphere(p, V(EYE_X, EYE_Y, -EYE_Z), EYE_R))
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


def paint_by_hand(p, part, n):
    """Ducky's own flat colours, the way its picture has them; the eyes white with big pupils looking ahead, a glint,
    and a brow over each (the screen adds the light and the shade as Ducky turns)"""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    col = np.zeros(p.shape[:-1] + (3,))
    col[:] = PAL["yellow"]
    col[(part == TRUNK) & (y < -0.56)] = PAL["amber"]                  # the underside, a shade deeper
    col[part == BEAK] = PAL["orange"]
    col[(part == BEAK) & (y < 0.20)] = PAL["rust"]                      # the lower bill
    col[part == WING] = PAL["amber"]
    tips = (part == WING) & (np.sin((x - 0.22) * 22) > 0.7) & (y < -0.30)   # three feather tips
    col[tips] = PAL["rust"]
    tail = (part == TRUNK) & (x > 0.6) & (y > -0.1)
    col[tail] = PAL["amber"]
    cheek = (part == TRUNK) & (np.hypot(x + 0.38, y - 0.24) < 0.075) & (np.abs(z) > 0.18)
    col[cheek] = PAL["pink"]
    s = np.sign(z)
    e = np.stack([x - EYE_X, y - EYE_Y, z - s * EYE_Z], -1)
    e /= np.linalg.norm(e, axis=-1, keepdims=True) + 1e-9
    gaze = np.stack([np.full_like(x, -0.62), np.full_like(x, 0.06), s * 0.78], -1)
    gaze /= np.linalg.norm(gaze, axis=-1, keepdims=True)
    glint = np.stack([np.full_like(x, -0.45), np.full_like(x, 0.42), s * 0.79], -1)
    glint /= np.linalg.norm(glint, axis=-1, keepdims=True)
    eye = part == EYE
    col[eye] = PAL["white"]
    col[eye & ((e * gaze).sum(-1) > 0.74)] = PAL["pupil"]
    col[eye & ((e * glint).sum(-1) > 0.975)] = PAL["white"]
    rim = (part != EYE) & (np.abs(np.hypot(np.hypot(x - EYE_X, y - EYE_Y), np.abs(z) - EYE_Z) - EYE_R - 0.02) < 0.018)
    col[rim & (y > EYE_Y + 0.03)] = PAL["ink"]                          # the brows: a line over each eye
    col[(part == BEAK) & (np.abs(y - 0.20) < 0.012)] = PAL["ink"]       # the bill's line
    return col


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


def slices(f, paint=None):
    """for each row and piece: the centre, and at each angle the edge's distance and colour"""
    ys = np.linspace(0.66, -0.78, ROWS)
    grid = np.linspace(-1.0, 1.0, 161)
    gx, gz = np.meshgrid(grid, grid)
    r = np.zeros((ROWS, LOOPS, ANG))
    cols = np.zeros((ROWS, LOOPS, ANG, 3))
    nrm = np.zeros((ROWS, LOOPS, ANG, 3))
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
            nrm[i, l] = normal(f, pts)
            cols[i, l] = (paint or paint_by_hand)(pts, part, nrm[i, l])
    return ys, cen, r, cols, nrm


# ---------------------------------------------------------------- Boombox ---
def rbox(p, c, b, rr):
    q = np.abs(p - c) - b + rr
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - rr


BX_EYE = ((-0.38, -0.33, 0.22), (0.38, -0.33, 0.22))
BX_EYE_R = 0.22
B_BODY, B_EYE, B_HANDLE, B_KEYS = range(4)


def boombox(p):
    """Boombox, its speakers its eyes, facing you (+z) at the start"""
    body = rbox(p, V(0, -0.30, 0), V(0.78, 0.44, 0.30), 0.10)
    eye = np.minimum(sphere(p, V(*BX_EYE[0]), BX_EYE_R), sphere(p, V(*BX_EYE[1]), BX_EYE_R))
    handle = np.minimum(np.minimum(capsule(p, V(-0.52, 0.10, 0), V(-0.52, 0.50, 0), 0.06),
                                   capsule(p, V(0.52, 0.10, 0), V(0.52, 0.50, 0), 0.06)),
                        capsule(p, V(-0.52, 0.50, 0), V(0.52, 0.50, 0), 0.06))
    keys = rbox(p, V(0, 0.17, 0.05), V(0.30, 0.06, 0.10), 0.02)
    parts = np.stack([body, eye, handle, keys], -1)
    return parts.min(-1), parts.argmin(-1)


def paint_boombox(p, part, n):
    """Boombox's own colours: pink, grey handle and speaker rims, four coloured keys; the speakers white eyes with
    big pupils and a glint; a smile between them; a grille of holes on the back"""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    col = np.zeros(p.shape[:-1] + (3,))
    col[:] = (238, 64, 148)
    col[(part == B_BODY) & (y > -0.02)] = (255, 137, 197)            # the lighter band along the top
    col[(part == B_BODY) & (y < -0.66)] = (222, 93, 164)
    col[part == B_HANDLE] = (98, 97, 123)
    keys = [(255, 218, 41), (106, 230, 197), (255, 133, 32), (148, 206, 255)]
    for k, c in enumerate(keys):
        col[(part == B_KEYS) & (x >= -0.30 + k * 0.15) & (x < -0.15 + k * 0.15)] = c
    col[(part == B_KEYS) & (np.abs(((x + 0.30) / 0.15) % 1 - 0.0) < 0.12)] = (49, 24, 57)
    for ex, ey, ez in BX_EYE:
        d = np.hypot(x - ex, y - ey)
        col[(part == B_BODY) & (z > 0.2) & (d < BX_EYE_R + 0.07)] = (98, 97, 123)   # the speaker's rim
        e = np.stack([x - ex, y - ey, z - ez], -1)
        e /= np.linalg.norm(e, axis=-1, keepdims=True) + 1e-9
        eye = (part == B_EYE) & (np.sign(x) == np.sign(ex))
        col[eye] = (255, 255, 255)
        col[eye & (e[..., 2] > 0.93)] = (24, 20, 32)
        col[eye & ((e * V(-0.35, 0.40, 0.85)).sum(-1) > 0.97)] = (255, 255, 255)
    smile = (part == B_BODY) & (z > 0.25) & (np.abs(x) < 0.13) & (np.abs(y - (-0.60 + 2.2 * x * x)) < 0.025)
    col[smile] = (49, 24, 57)
    grille = (part == B_BODY) & (z < -0.25) & (np.sin(x * 40) > 0.6) & (np.sin(y * 40) > 0.6)
    col[grille] = (150, 30, 90)
    return col


# ---------------------------------------------------- from a turnaround ---
Y0, Y1 = -0.78, 0.66                      # the sculpt's feet and the top of its head
N = 128                                   # the shape's grid: N cells across x and z (-1..1), N up y


def views(path):
    """the sheet's four views, each (mask, picture), cropped to the figure, its feet at the bottom"""
    im = np.asarray(Image.open(path).convert("RGB"), dtype=float)
    h, w = im.shape[0] // 2, im.shape[1] // 2
    out = []
    for qy, qx in ((0, 0), (0, 1), (1, 0), (1, 1)):   # side facing right, front, side facing left, back
        q = im[qy * h:(qy + 1) * h, qx * w:(qx + 1) * w].copy()
        green = (q[..., 1] > 150) & (q[..., 0] < 120) & (q[..., 2] < 120)
        q[green.mean(1) > 0.4] = 0                     # the ground line
        dark = q.max(-1) < 50
        outside = np.zeros(dark.shape, bool)           # the velvet: dark and reachable from the edge
        stack = [(y, x) for y in range(h) for x in (0, w - 1)] + [(y, x) for x in range(w) for y in (0, h - 1)]
        while stack:
            y, x = stack.pop()
            if 0 <= y < h and 0 <= x < w and dark[y, x] and not outside[y, x]:
                outside[y, x] = True
                stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
        mask = ~outside
        for grow in (True, False):                     # close the black seams that reach the edge (beak, feet)
            for _ in range(4):
                nb = [np.roll(mask, d, a) for a in (0, 1) for d in (1, -1)]
                mask = (mask | nb[0] | nb[1] | nb[2] | nb[3]) if grow else (mask & nb[0] & nb[1] & nb[2] & nb[3])
        ps = pieces(mask)                              # the figure: its pieces, the crumbs dropped
        mask = np.zeros_like(mask)
        for cells in ps:
            if len(cells) > len(ps[0]) // 50:
                mask[tuple(np.array(cells).T)] = True
        ys, xs = np.where(mask)
        out.append((mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1], q[ys.min():ys.max() + 1, xs.min():xs.max() + 1]))
    return out


class Turnaround:
    def __init__(self, path):
        self.v = views(path)
        self.k = (Y1 - Y0) / max(m.shape[0] for m, _ in self.v)   # sculpt units per sheet pixel
        side, front = self.v[2][0], self.v[1][0]
        g = np.linspace(-1, 1, N)
        vol = np.zeros((N, N, N), np.float32)          # [y, z, x]
        for iy in range(N):
            y = Y0 + (Y1 - Y0) * iy / (N - 1)
            xs = self.segs(side, y, g)
            zs = self.segs(front, y, g)
            for x0, x1 in xs:
                for z0, z1 in zs:
                    cx, rx, cz, rz = (x0 + x1) / 2, (x1 - x0) / 2 + 1e-3, (z0 + z1) / 2, (z1 - z0) / 2 + 1e-3
                    ell = np.abs((g[None, :] - cx) / rx) ** 3 + np.abs((g[:, None] - cz) / rz) ** 3 <= 1.0   # rounded, not pinched
                    vol[iy] = np.maximum(vol[iy], ell)
        for _ in range(1):                             # smooth it: a box blur along each axis
            for ax in range(3):
                vol = (np.roll(vol, 1, ax) + vol + np.roll(vol, -1, ax)) / 3
        self.vol = vol

    def segs(self, mask, y, g):
        """the runs of a view's row at height y, in sculpt units centred on the view's middle"""
        hh, ww = mask.shape
        row = int(round((Y1 - y) / self.k - (max(m.shape[0] for m, _ in self.v) - hh)))
        if row < 0 or row >= hh:
            return []
        r = mask[row]
        out, x = [], 0
        while x < ww:
            if r[x]:
                x0 = x
                while x < ww and r[x]:
                    x += 1
                out.append(((x0 - ww / 2) * self.k, (x - ww / 2) * self.k))
            x += 1
        return out

    def __call__(self, p):
        """the distance-like value: below 0 inside (trilinear in the smoothed grid)"""
        fy = (p[..., 1] - Y0) / (Y1 - Y0) * (N - 1)
        fz = (p[..., 2] + 1) / 2 * (N - 1)
        fx = (p[..., 0] + 1) / 2 * (N - 1)
        out = np.full(p.shape[:-1], 0.5)
        ok = (fy >= 0) & (fy < N - 1) & (fz >= 0) & (fz < N - 1) & (fx >= 0) & (fx < N - 1)
        y0, z0, x0 = (np.floor(a[ok]).astype(int) for a in (fy, fz, fx))
        ty, tz, tx = fy[ok] - y0, fz[ok] - z0, fx[ok] - x0
        v = 0.0
        for dy in (0, 1):
            for dz in (0, 1):
                for dx in (0, 1):
                    w = (ty if dy else 1 - ty) * (tz if dz else 1 - tz) * (tx if dx else 1 - tx)
                    v = v + w * self.vol[y0 + dy, z0 + dz, x0 + dx]
        out[ok] = 0.5 - v
        return out, np.zeros(p.shape[:-1], int)

    def paint(self, p, part, n):
        """each surface point takes its colour from the view that faces it most"""
        out = np.zeros(p.shape[:-1] + (3,))
        H = max(m.shape[0] for m, _ in self.v)
        for i in range(len(p)):
            x, y, z = p[i]
            nx, nz = n[i, 0], n[i, 2]
            if abs(nz) >= 0.75 * abs(nx):              # a side: from +z the side facing left, from -z facing right
                vi, u = (2, x) if nz > 0 else (0, -x)
            else:                                      # the front (Ducky faces -x) or the back
                vi, u = (1, z) if nx < 0 else (3, -z)
            m, pic = self.v[vi]
            hh, ww = m.shape
            row = int(round((Y1 - y) / self.k - (H - hh)))
            col = int(round(u / self.k + ww / 2))
            row, col = min(max(row, 0), hh - 1), min(max(col, 0), ww - 1)
            out[i] = pic[row, col] if m[row, col] else PAL["velvet"]
        return out


FRIENDS = [(0, "DUCKY", ducky_by_hand, paint_by_hand), (13, "BOOMBOX", boombox, paint_boombox)]


def main():
    write([(f, name) + slices(shape, paint) for f, name, shape, paint in FRIENDS])


def write(made, preview=None):
    """app/sculpt_art.h from the friends' slices: [(friend, NAME, ys, cen, r, cols, nrm[, cols2])], each array as
    slices() gives them (cols2: LOOK 8's colours, the anime eyes; cols if not given); and a preview sheet of each"""
    made = [m if len(m) > 7 else tuple(m) + (m[5],) for m in made]
    n = len(made)
    hdr = ["/* Made by tools/sculpt_art.py: do not edit. Friends sculpted in 3D, kept as horizontal slices (a try): for",
           " * each slice and piece its centre (CX, CZ, in steps of the friend's UNIT) and, round it at each angle, its edge's",
           " * distance (R, in steps of UNIT * 127 / 255; 0: no piece), colour (C; C2 LOOK 8's, the anime eyes) and the",
           " * surface's direction there:",
           " * round the upright axis (NA, 256 to a turn, from +x toward +z) and up or down (NY, -127 down .. 127 up). */",
           "#pragma once", "#include <stdint.h>", f"#define SCULPT_ROWS {ROWS}", f"#define SCULPT_ANG {ANG}",
           f"#define SCULPT_LOOPS {LOOPS}", f"#define SCULPT_N {n}",
           "static const uint8_t SCULPT_FOR[SCULPT_N] = {" + ", ".join(str(m[0]) for m in made) + "};   /* " +
           ", ".join(m[1].title() for m in made) + " */"]
    units, arrays = [], {"CX": [], "CZ": [], "R": [], "C": [], "C2": [], "NA": [], "NY": []}
    for f, name, ys, cen, r, cols, nrm, cols2 in made:
        rmax = max(float(np.abs(cen).max() + r.max()), 1e-3)
        units.append(rmax / 127)
        arrays["CX"].append(np.round(cen[..., 0] / rmax * 127).astype(int).ravel())
        arrays["CZ"].append(np.round(cen[..., 1] / rmax * 127).astype(int).ravel())
        arrays["R"].append(np.round(r / rmax * 255).clip(0, 255).astype(int).reshape(-1, ANG))
        c = cols.astype(int).reshape(-1, ANG, 3)
        arrays["C"].append((c[..., 0] >> 3) << 11 | (c[..., 1] >> 2) << 5 | (c[..., 2] >> 3))
        c = cols2.astype(int).reshape(-1, ANG, 3)
        arrays["C2"].append((c[..., 0] >> 3) << 11 | (c[..., 1] >> 2) << 5 | (c[..., 2] >> 3))
        na = np.round(np.arctan2(nrm[..., 2], nrm[..., 0]) / (2 * math.pi) * 256).astype(int) % 256
        arrays["NA"].append(na.reshape(-1, ANG))
        arrays["NY"].append(np.round(nrm[..., 1] * 127).clip(-127, 127).astype(int).reshape(-1, ANG))
    hdr.append("static const float SCULPT_UNIT[SCULPT_N] = {" + ", ".join(f"{u:.6f}f" for u in units) + "};")
    kinds = {"CX": ("int8_t", "[SCULPT_N][SCULPT_ROWS * SCULPT_LOOPS]"), "CZ": ("int8_t", "[SCULPT_N][SCULPT_ROWS * SCULPT_LOOPS]"),
             "R": ("uint8_t", "[SCULPT_N][SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG]"),
             "C": ("uint16_t", "[SCULPT_N][SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG]"),
             "C2": ("uint16_t", "[SCULPT_N][SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG]"),
             "NA": ("uint8_t", "[SCULPT_N][SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG]"),
             "NY": ("int8_t", "[SCULPT_N][SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG]")}
    for key, (typ, dims) in kinds.items():
        hdr.append(f"static const {typ} SCULPT_{key}{dims} = {{")
        for a in arrays[key]:
            rows = a if a.ndim == 2 else a.reshape(1, -1)
            hdr.append("    {")
            for row in rows:
                hdr.append("        " + ",".join((f"0x{v:04X}" if key in ("C", "C2") else str(v)) for v in row) + ",")
            hdr.append("    },")
        hdr.append("};")
    (APP / "sculpt_art.h").write_text("\n".join(hdr) + "\n")
    # a preview: each friend from six sides, the plain way (no lines)
    sheet = Image.new("RGB", (6 * 408, n * (ROWS * 2 + 8)))
    for j, (f, name, ys, cen, r, cols, nrm, cols2) in enumerate(made):
        for v, ang in enumerate((0, 45, 90, 135, 180, 270)):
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
                        for s_ in (sx - 1, sx, sx + 1):
                            if 0 <= s_ < 200 and r[i, l, k] > 0 and Z > zb[s_]:
                                zb[s_] = Z
                                im[i, s_] = cols[i, l, k]
            sheet.paste(Image.fromarray(im).resize((400, ROWS * 2), Image.NEAREST), (v * 408, j * (ROWS * 2 + 8) + 4))
    (APP / "build").mkdir(exist_ok=True)
    out = preview or APP / "build" / "sculpt_preview.png"
    sheet.save(out)
    print(f"wrote app/sculpt_art.h and {out}")


if __name__ == "__main__":
    main()
