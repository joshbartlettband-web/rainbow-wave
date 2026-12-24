#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: an expansion pack (app/pack.c), made from app/packs/NAME.json and NAME.py.

NAME.json: the pack's "name" (ASCII, 15 letters at most), its "title" and "blurb" for the installer's shop, and its
"friends", each with:
  key      the picture's key in NAME.py's PICTURES (and MODELS, if it has a model of its own)
  name     its name on the band (capitals, 15 letters at most)
  sound    "shape" (one of SHAPES) or "spec" (one of SPECS), "p" (its numbers, 16 at most), "env" [attack, decay,
           sustain, release, shape0, sweep, wiggle_hz, wiggle], "octave", and if wanted "engine" (TABLE FM CHIP AIR)
           and "e" [its two numbers]: dsp/crew.c's recipes, written out
  buddy    as a line of buddies.txt: [WITH, OCTAVE, LEVEL, MOVES, DETUNE] and if wanted PACE and PLACE (WITH: a
           built-in friend)
  sequence if wanted, the riff it plays while a key is held: a NAME in app/sequences.txt
  waves    its 16 waves' names, as wave_names.txt's (14 letters at most, no word over 9)
NAME.py: PICTURES {key: a function drawing it with Rainbow mode's gen_kid_art.Pic, as the built-in friends are drawn},
and if wanted MODELS {key: a function giving its Blender parts, as blender_crew.py's}; a friend without one is made
from its picture as a plush (blender_friends.py plush).

Writes app/packs/NAME.rwpk (what the installer sends) and NAME.png (the pictures, for the shop), both committed so
the site's build needs no Blender, and build/packs/NAME_turntable.png (the models, to look at). Needs Rainbow mode for the pictures (RAINBOW_DIR, as crew_art.py does)
and Blender as a Python module (pip install bpy==5.3.0). From the top:

  RAINBOW_DIR=../felucca-rainbow python3 app/tools/make_pack.py christmas
"""
import importlib.util
import json
import multiprocessing
import os
import struct
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent
sys.path.insert(0, str(HERE))
import numpy as np                       # noqa: E402
import sequences                         # noqa: E402
import crew_art                          # noqa: E402  (RAINBOW_DIR; Rainbow mode's gen_kid_art as crew_art.g)
OUTLINE = crew_art.rgb565(52, 26, 58)    # (gen_kid_art's OUT: never a band's colour)

SHAPES = ["sine", "pulse", "fold", "sync", "steps", "hoover"]                 # dsp/crew.c CREW_SHAPES, in its order
SPECS = ["saw", "bell", "organ", "vowel", "comb", "metal", "chord"]           # CREW_SPECS
ENGINES = ["TABLE", "FM", "CHIP", "AIR"]
MOVES = ["TOGETHER", "OWN PACE", "OPPOSITE", "STILL"]
PACK_MAX, ROOM, HEAD = 8, 16 * 4096, 64
CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 #!-?.+")                     # what the band can draw (wave_names.py)
FRIEND = "<16sIBBBb10f16f7sB16H1152s256sf16HIII4I"                          # pack.c's pack_friend_t
assert struct.calcsize(FRIEND) == 1640


def crew_names():
    import re
    return re.findall(r'F\("([^"]+)"', (APP / "dsp" / "crew_list.h").read_text())


def text(s, n, what):
    b = s.encode("ascii")
    if len(b) >= n:
        raise SystemExit(f"make_pack.py: {what} {s!r}: {n - 1} letters at most")
    return b


def sound(snd, name):
    if ("shape" in snd) == ("spec" in snd):
        raise SystemExit(f"make_pack.py: {name}: a shape or a spec, one of them")
    shape = SHAPES.index(snd["shape"]) if "shape" in snd else 0xFF
    spec = SPECS.index(snd["spec"]) if "spec" in snd else 0xFF
    p = [float(v) for v in snd.get("p", [])]
    env = [float(v) for v in snd["env"]]
    if len(p) > 16 or len(env) != 8:
        raise SystemExit(f"make_pack.py: {name}: p has 16 numbers at most, env 8")
    e = [float(v) for v in snd.get("e", [0, 0])]
    return shape, spec, ENGINES.index(snd.get("engine", "TABLE")), int(snd.get("octave", 0)), env + e, p + [0.0] * (16 - len(p))


def buddy(b, names):
    w = b[0].upper()
    if w not in names:
        raise SystemExit(f"make_pack.py: no friend {w} for a buddy (a built-in one)")
    row = [names.index(w), int(b[1]) + 2, int(b[2]), MOVES.index(b[3]), int(b[4]),
           int(b[5]) if len(b) > 5 else 10, int(b[6]) if len(b) > 6 else 16]
    return bytes(row)


def sequence(fr):
    if "sequence" not in fr:
        return 0
    if fr["sequence"] not in sequences.names():
        raise SystemExit(f"make_pack.py: no sequence {fr['sequence']} in sequences.txt")
    return sequences.names().index(fr["sequence"]) + 1


def pack_module(key):
    spec = importlib.util.spec_from_file_location(f"pack_{key}", APP / "packs" / f"{key}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


KEEP = 2048                              # screen.c's SC_KEEP: a friend's blink, mouth and glow, on at once


def fx_points(b):
    """how many points a face patch paints (blender_friends.fx_bytes: runs of slice, piece, angle, count, colours)"""
    at = n = 0
    while at + 4 <= len(b):
        n += b[at + 3]
        at += 4 + (b[at + 3] + 1) // 2
    return n


def model(key, friend, name, idx_rgb):
    """the friend in Blender, sliced and packed as the built-in ones are (blender_friends.py): its sculpt, and its
    turntable's pictures. Run in a process of its own (main), a few friends at a time"""
    build = getattr(pack_module(key), "MODELS", {}).get(friend)
    import bpy
    import numpy as np
    import blender_friends as bf
    bf.ICONS[name] = idx_rgb
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bf.MOUTHS.clear()
    bf.FIT[:] = [np.zeros(3), 1.0, np.zeros(3), False]
    parts = bf.fit(build() if build else bf.plush(name))
    bf.paint_preview(parts)
    tiles = bf.turntable(name)
    sl = bf.slice_model(parts)
    st, pal, unit, fx4, size = bf.pack_one(name, *sl, list(bf.MOUTHS))
    return st, pal, unit, fx4, size, tiles


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    key = sys.argv[1]
    conf = json.loads((APP / "packs" / f"{key}.json").read_text(encoding="utf-8"))
    mod = pack_module(key)
    friends = conf["friends"]
    if not 1 <= len(friends) <= PACK_MAX:
        raise SystemExit(f"make_pack.py: 1 to {PACK_MAX} friends a pack")
    names = crew_names()
    out_dir = APP / "build" / "packs"
    out_dir.mkdir(parents=True, exist_ok=True)
    records, sheet, todo = [], [], []
    from PIL import Image
    for fr in friends:                   # everything written by hand checked first, before the slow part
        name = fr["name"].upper()
        if name in names:
            raise SystemExit(f"make_pack.py: {name} is a built-in friend's name")
        im = mod.PICTURES[fr["key"]]().im.convert("RGBA")
        pal, pix = crew_art.pack(im)
        rgb = [((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31) for v in pal]
        idx = np.array([[(pix[(y * 48 + x) // 2] >> (0 if x & 1 else 4)) & 15 for x in range(48)] for y in range(48)])
        best = sorted(range(1, 16), key=lambda i: -(idx == i).sum())
        band = next((pal[i] for i in best if 60 < ((pal[i] >> 11) * 8 + (pal[i] >> 5 & 63) * 4 + (pal[i] & 31) * 8) < 640
                     and pal[i] != OUTLINE), pal[best[0]])
        band_rgb = int(fr["band"], 16) if "band" in fr else (rgb[pal.index(band)][0] << 16 | rgb[pal.index(band)][1] << 8
                                                              | rgb[pal.index(band)][2])
        waves = [w.upper() for w in fr["waves"]]
        bad = [w for w in waves if not w or len(w) > 14 or any(len(x) > 9 for x in w.split()) or set(w) - CHARS]
        if len(waves) != 16 or bad:
            raise SystemExit(f"make_pack.py: {name}: {len(waves)} waves' names (16 wanted), these the band can't show: {bad}")
        text(name, 16, "a name"), sound(fr["sound"], name), buddy(fr["buddy"], names), sequence(fr)
        todo.append((fr, name, im, pal, pix, idx, rgb, band_rgb, waves))
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1), mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = [pool.submit(model, key, t[0]["key"], t[1], (t[5], t[6])) for t in todo]
        made = [j.result() for j in jobs]
    wrong = []                           # (all of them said at the end, the turntables there to look at)
    for (fr, name, im, pal, pix, idx, rgb, band_rgb, waves), (st, spal, unit, fx4, size, tiles) in zip(todo, made):
        pts = [fx_points(b) for b in fx4]
        print(f"{name}: {len(st)} B, {size} B unpacked; blink {pts[0]}, mouth {pts[1]} {pts[2]}, glow {pts[3]} points")
        if pts[0] + max(pts[1:3]) + pts[3] > KEEP:
            wrong.append(f"{name}'s blink, mouth and glow are over {KEEP} points: a smaller glow")
        if size > 49000:
            wrong.append(f"{name}'s sculpt is {size} B unpacked: 49,000 at most (blender_friends BUDGET)")
        sheet.append((name, im, tiles))
        records.append(dict(name=text(name, 16, "a name"), rgb=band_rgb, snd=sound(fr["sound"], name),
                            buddy=buddy(fr["buddy"], names), seq=sequence(fr), pal=pal, pix=pix,
                            waves=b"".join(text(w, 16, "a wave's name").ljust(16, b"\0") for w in waves),
                            unit=unit, spal=[(int(c[0]) >> 3) << 11 | (int(c[1]) >> 2) << 5 | (int(c[2]) >> 3) for c in spal]
                            + [0] * (16 - len(spal)), data=st, fx=fx4))
    tt = Image.new("RGB", (260 * 7, 260 * len(sheet)), (0, 0, 0))
    for j, (_, im, tiles) in enumerate(sheet):
        tt.paste(im.resize((240, 240), Image.NEAREST), (10, j * 260 + 10), im.resize((240, 240), Image.NEAREST))
        for k, t in enumerate(tiles):
            tt.paste(t, ((k + 1) * 260 + 2, j * 260 + 2))
    tt.save(out_dir / f"{key}_turntable.png")
    if wrong:
        raise SystemExit("make_pack.py: " + "\n  ".join(wrong))
    # the bytes: the head, the friends, then each one's sculpt and face patches
    at = HEAD
    offs = []
    for r in records:
        offs.append(at)
        at += struct.calcsize(FRIEND)
    tail = bytearray()
    for r in records:
        base = at + len(tail)
        r["data_at"], r["data_len"] = base, len(r["data"])
        tail += r["data"]
        while len(tail) % 4:
            tail.append(0)
        r["fx_at"] = at + len(tail)
        r["fx_len"] = [len(b) for b in r["fx"]]
        tail += b"".join(r["fx"])
        while len(tail) % 4:
            tail.append(0)
    body = bytearray()
    for r in records:
        shape, spec, eng, octv, env, p = r["snd"]
        body += struct.pack(FRIEND, r["name"], r["rgb"], shape, spec, eng, octv, *env, *p, r["buddy"], r["seq"], *r["pal"],
                            r["pix"], r["waves"], r["unit"], *r["spal"], r["data_at"], r["data_len"], r["fx_at"],
                            *r["fx_len"])
    body += tail
    size = HEAD + len(body)
    if size > ROOM:
        raise SystemExit(f"make_pack.py: {size} B: the pack's room is {ROOM}")
    head = struct.pack("<4sHHII16s8I", b"RWPK", 1, len(records), size, zlib.crc32(bytes(body)),
                       text(conf["name"].upper(), 17, "the pack's name").ljust(16, b"\0")[:16],
                       *(offs + [0] * (PACK_MAX - len(offs))))
    (APP / "packs" / f"{key}.rwpk").write_bytes(head + body)
    # the shop's picture: the friends side by side
    row = Image.new("RGBA", (48 * len(sheet), 48), (0, 0, 0, 0))
    for k, (_, im, _) in enumerate(sheet):
        row.paste(im, (48 * k, 0))
    row.save(APP / "packs" / f"{key}.png")
    print(f"app/packs/{key}.rwpk: {len(records)} friends, {size} B of {ROOM}")


if __name__ == "__main__":
    main()
