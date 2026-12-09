#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: each friend's model against what the screen's slices keep of it, to find what a model loses.

For every friend (or those named): its parts built and fitted as blender_friends.py does, the skin sliced the same
way, and each slice's pieces drawn back as the screen draws them (an outline round the piece's middle). Reports, a
line a friend in app/build/model_check/check.jsonl (or check_some.jsonl for named ones):

  miss, extra   the share of the model's cross-sections the drawn outlines leave out, and draw where it isn't
  dropped       the share in pieces past the LOOPS a slice keeps
  lost          parts of which most ends up nowhere on the screen (each with its colour, middle and size)
  clipped       parts outside the slices' box (above 0.66, below -0.78, or wider than 1)

and sil_NAME.png: the friend's outline from the front and the side, green where both are, red the model only, blue
the slices only. Needs Blender as a Python module, as blender_friends.py does.

    python3 app/tools/model_check.py [NAMES...]      (from the top)
"""

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np                          # noqa: E402
import bpy                                  # noqa: E402
from mathutils import Vector                # noqa: E402
from PIL import Image                       # noqa: E402

import blender_friends as BF                # noqa: E402
import sculpt_art as SA                     # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "build" / "model_check"
ROWS, LOOPS = SA.ROWS, SA.LOOPS
YS = np.linspace(0.66, -0.78, ROWS)
N = 121
GRID = np.linspace(-1.0, 1.0, N)
PHIS = BF.angles()


def decal_ids(parts):
    trees = BF.part_trees(parts)
    body = [q for q, p in enumerate(parts) if not p.eye]
    decal = set()
    for p in parts:
        if p.eye and p is p.group[0]:
            back = Vector(tuple(-p.axis))
            if any(trees[q].ray_cast(Vector(tuple(p.c)), back, 1.3 * p.rad)[0] is not None for q in body):
                decal.update(id(x) for x in p.group)
    return decal


def radial_fill(cx, cz, rs):
    """the cells a star outline (distance rs at PHIS round (cx, cz)) covers, as the screen draws it"""
    gx, gz = np.meshgrid(GRID, GRID)          # [z, x]
    dx, dz = gx - cx, gz - cz
    th = np.mod(np.arctan2(dz, dx), 2 * math.pi)
    ph = np.mod(PHIS, 2 * math.pi)
    order = np.argsort(ph)
    ph, r = ph[order], np.asarray(rs)[order]
    ph2 = np.concatenate([ph - 2 * math.pi, ph, ph + 2 * math.pi])
    r2 = np.concatenate([r, r, r])
    rr = np.interp(th, ph2, r2)
    return np.hypot(dx, dz) <= rr + 1e-9


def check(name, build):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    BF.MOUTHS.clear()
    BF.FIT[:] = [np.zeros(3), 1.0, np.zeros(3), False]
    parts = BF.fit(build())
    decal = decal_ids(parts)
    body = [p for p in parts if id(p) not in decal]
    skin = BF.fuse(body)
    true = np.zeros((ROWS, N, N), bool)       # [slice, z, x]
    recon = np.zeros((ROWS, N, N), bool)
    dropped = np.zeros((ROWS, N, N), bool)
    npieces = np.zeros(ROWS, int)
    sizes = []
    outside_c = 0
    for i, y in enumerate(YS):
        inside = np.zeros((N, N), bool)
        for j, z in enumerate(GRID):
            ts = BF.crossings(skin, (-1.6, y, z), (1, 0, 0))
            for a, b in zip(ts[0::2], ts[1::2]):
                inside[j, (GRID >= -1.6 + a) & (GRID <= -1.6 + b)] = True
        true[i] = inside
        pcs = sorted(SA.pieces(inside), key=lambda c: len(c) <= BF.CRUMB)   # (crumbs last, as the slicer leaves them)
        npieces[i] = len([c for c in pcs if len(c) > BF.CRUMB])
        sizes.append([len(c) for c in pcs])
        for l, cells in enumerate(pcs):
            jz, ix = np.array(cells).T
            if l >= LOOPS or len(cells) <= BF.CRUMB:
                dropped[i, jz, ix] = True
                continue
            cx, cz = GRID[ix].mean(), GRID[jz].mean()
            if not inside[int(round((cz + 1) / 2 * (N - 1))), int(round((cx + 1) / 2 * (N - 1)))]:
                outside_c += 1
            rs = []
            for ph in PHIS:
                d = Vector((math.cos(ph), 0.0, math.sin(ph)))
                hit = skin.ray_cast(Vector((cx, y, cz)), d, 2.0)
                rs.append(0.0 if hit[0] is None else (hit[0] - Vector((cx, y, cz))).length)
            recon[i] |= radial_fill(cx, cz, rs)
    area = true.sum()
    miss = (true & ~recon).sum()
    extra = (recon & ~true).sum()
    drop = dropped.sum()
    # each part: how much of it the slices keep (its surface points, within two cells of what is drawn)
    near = recon.copy()                       # (grown two cells each way, a slice above and below too)
    for _ in range(2):
        g = near.copy()
        g[:, 1:, :] |= near[:, :-1, :]; g[:, :-1, :] |= near[:, 1:, :]
        g[:, :, 1:] |= near[:, :, :-1]; g[:, :, :-1] |= near[:, :, 1:]
        near = g
    near[1:] |= near[:-1].copy(); near[:-1] |= near[1:].copy()
    dg = bpy.context.evaluated_depsgraph_get()
    lost, clipped = [], []
    for q, p in enumerate(parts):
        if id(p) in decal:
            continue
        me = p.obj.evaluated_get(dg).to_mesh()
        mw = p.obj.matrix_world
        pts = np.array([((mw @ v.co).x, (mw @ v.co).z, -(mw @ v.co).y) for v in me.vertices])
        if len(pts) > 400:
            pts = pts[np.linspace(0, len(pts) - 1, 400).astype(int)]
        oob = (pts[:, 1] > 0.67) | (pts[:, 1] < -0.79) | (np.abs(pts[:, 0]) > 1.0) | (np.abs(pts[:, 2]) > 1.0)
        si = np.clip(np.round((0.66 - pts[:, 1]) / (1.44 / (ROWS - 1))).astype(int), 0, ROWS - 1)
        xi = np.clip(np.round((pts[:, 0] + 1) / 2 * (N - 1)).astype(int), 0, N - 1)
        zi = np.clip(np.round((pts[:, 2] + 1) / 2 * (N - 1)).astype(int), 0, N - 1)
        kept = near[si, zi, xi] & ~oob
        cov = float(kept.mean())
        col = p.rgb(tuple(pts.mean(0))) if not callable(p.colour) else p.colour(*pts.mean(0))
        info = {"part": q, "kind": p.obj.name.split(".")[0], "rgb": [int(c) for c in col],
                "c": [round(float(v), 2) for v in pts.mean(0)], "size": [round(float(v), 2) for v in np.ptp(pts, 0)],
                "kept": round(cov, 2), "out": round(float(oob.mean()), 2), "eye": bool(p.eye)}
        if oob.mean() > 0.05:
            clipped.append(info)
        if cov < 0.6:
            lost.append(info)
    # the silhouettes, front (x across) and side (z across)
    img = np.zeros((ROWS, 2 * N + 4, 3), np.uint8)
    for k, ax in enumerate((1, 2)):
        t, r = true.any(axis=ax), recon.any(axis=ax)
        blk = np.zeros((ROWS, N, 3), np.uint8)
        blk[t & r] = (60, 200, 90)
        blk[t & ~r] = (240, 40, 40)
        blk[~t & r] = (60, 110, 255)
        img[:, k * (N + 4):k * (N + 4) + N] = blk
    Image.fromarray(img).resize(((2 * N + 4) * 2, ROWS * 2), Image.NEAREST).save(OUT / f"sil_{name}.png")
    worst = np.argsort(-(true & ~recon).sum(axis=(1, 2)))[:3]
    return {"name": name, "area": int(area), "miss": round(miss / max(area, 1), 3), "extra": round(extra / max(area, 1), 3),
            "dropped": round(drop / max(area, 1), 3), "max_pieces": int(npieces.max()),
            "slices_over": int((npieces > LOOPS).sum()), "centre_outside": outside_c,
            "sizes": sizes, "worst_rows": [round(float(YS[w]), 2) for w in worst], "lost": lost, "clipped": clipped}


def main():
    only = [a.upper() for a in sys.argv[1:]]
    OUT.mkdir(parents=True, exist_ok=True)
    out = open(OUT / ("check.jsonl" if not only else "check_some.jsonl"), "w")
    for f, name, build in BF.friends():
        if only and name not in only:
            continue
        r = check(name, build)
        out.write(json.dumps(r) + "\n")
        out.flush()
        print(name, r["miss"], r["extra"], r["dropped"], len(r["lost"]), flush=True)


if __name__ == "__main__":
    import blender_friends  # noqa: F401
    main()
