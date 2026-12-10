#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the video's opening, before the tour (tools/demo_video.py makes the whole video and calls this).

  0 to 7 s     Rainbow mode's world: its friends as their 2D icons hop up to a portal of rainbow waves. Ducky jumps in,
               and the camera dives after it. (8-bit: Ducky through CRUSH)
  7 to 12      Rainbow Wave land, its rainbow lines rolling: Ducky pops out of the portal in 3D, sings and dances, then
               remembers: MY FRIENDS! and jumps back in
  12 to 19.8   Rainbow mode's world again: Ducky pops out among its friends, in 3D now. They gasp; it dances for them,
               calls COME ON IN!, and they jump into the portal one by one, Ducky last. The camera dives after them.
  19.8 to 30   Rainbow Wave land: they pour out one by one, each popping into 3D, more friends after them, and they all
               sing and dance together: a band of friends plays (Boombox the bass, Beat Bot the drums, Piano Pal the
               chords, Ducky the tune)
  30 to 31     a wipe of rainbow waves into the tour

Both worlds are drawn in layers that drift at their own speeds as the camera moves: Rainbow mode's a pixel moon, a
pixel rainbow, clouds, two rows of hills and flowers in the grass; Rainbow Wave land's a ringed planet, ribbons of
rainbow light and mountains traced in rainbow lines.

Every picture is drawn here (Pillow) at the size of each version, but for the 3D friends, which tools/intro_sprites.py
renders in Blender from their models; every sound is the host build playing the friends (audio_parts).
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

APP = Path(__file__).resolve().parents[1]
SPRITES = APP / "build" / "demo" / "sprites"
LENGTH = 31.0                            # seconds, the wipe's end: the tour starts here
CAST2D = ["OCTOPUS", "T-REX", "UNICORN", "FROG", "KITTY", "DUCKY"]   # in Rainbow mode's world, left to right
POUR = ["KITTY", "FROG", "UNICORN", "T-REX", "OCTOPUS", "DUCKY", "FLYTRAP", "BOOMBOX", "BUTTERFLY", "WHALE"]   # out in turn
SPOT = {"DUCKY": (0.46, 0.25), "KITTY": (0.25, 0.32), "FROG": (0.63, 0.10), "UNICORN": (0.12, 0.62),
        "T-REX": (0.33, 0.66), "OCTOPUS": (0.10, 0.08), "FLYTRAP": (0.56, 0.86), "BOOMBOX": (0.90, 0.22),
        "BUTTERFLY": (0.40, 0.95), "WHALE": (0.90, 0.78)}   # where each lands: across, and how far back (0 near)
COLS = [(236, 52, 64), (255, 140, 30), (255, 216, 46), (80, 200, 90), (36, 196, 190), (56, 128, 244), (150, 88, 226),
        (255, 111, 181)]
DARK = (42, 22, 56)
BEAT = 0.5                               # 120 a minute
POUR_AT, PARTY, FINAL, WIPE = 20.2, 25.0, 29.0, 30.0
JUMP2D = [("KITTY", 16.2), ("FROG", 16.6), ("UNICORN", 17.0), ("T-REX", 17.4), ("OCTOPUS", 17.8)]   # into the portal


# --------------------------------------------------------------------------------------------- the sound ---
def audio_parts():
    """the host runs that make the opening's sound: (name, preset, pedals tapped first, [(seconds, command)])"""
    def notes(ev, t, k, dur):
        ev += [(t, f"key {k} down"), (t + dur, f"key {k} up")]
    a = []                               # Rainbow mode's world: Ducky, 8-bit through CRUSH
    for i, k in enumerate((7, 11, 14, 11, 7, 11, 14, 19, 16, 14, 11, 14, 9, 11, 7, 7)):
        notes(a, 0.4 + 0.25 * i, k, 0.2)
    a += [(4.3, "strum 0 15 25")]        # (Ducky's jump)
    for k in (7, 11, 14, 19):
        notes(a, 5.0, k, 0.6)
    notes(a, 5.6, 14, 0.25)
    notes(a, 5.95, 11, 0.3)
    a += [(6.4, "strum 0 15 35")]        # (the dive)
    for i, k in enumerate((7, 11, 14, 19)):   # (the gasp, Ducky back in 3D)
        notes(a, 12.35 + 0.07 * i, k, 0.07)
    for i, (_, t) in enumerate(JUMP2D):  # (each friend jumping in)
        notes(a, t + 0.05, 14 + 2 * i, 0.12)
        notes(a, t + 0.2, 19 + 2 * i, 0.12)
    a += [(19.2, "strum 0 15 35")]       # (the dive)
    b = []                               # Ducky in 3D: ECHO and CHORUS on
    notes(b, 7.45, 19, 0.15)
    notes(b, 8.2, 7, 0.3)
    for dt, k, dur in ((0, 11, 0.4), (0.5, 14, 0.4), (1.0, 16, 0.2), (1.25, 14, 0.2), (1.5, 19, 0.4), (2.0, 16, 0.4),
                       (2.5, 14, 0.4)):
        notes(b, 8.25 + dt, k, dur)
    for dt, k in ((0, 16), (0.2, 14), (0.4, 19)):   # MY FRIENDS!
        notes(b, 10.95 + dt, k, 0.18 if dt < 0.4 else 0.5)
    b += [(11.5, "strum 15 0 25")]       # (back into the portal)
    notes(b, 12.25, 19, 0.15)            # (out, in Rainbow mode's world)
    for dt, k in ((0, 11), (0.5, 14), (1.0, 16), (1.5, 19), (2.0, 16), (2.25, 14), (2.5, 11)):
        notes(b, 13.0 + dt, k, 0.4 if dt < 2.0 else 0.2)
    for t0 in (15.1, 15.9):              # COME ON IN!
        notes(b, t0, 14, 0.15)
        notes(b, t0 + 0.2, 14, 0.15)
        notes(b, t0 + 0.4, 19, 0.35)
    b += [(18.6, "strum 0 15 25")]       # (Ducky in last)
    for j, k in enumerate((14, 16, 14, 11, 9, 11, 7)):   # the band's tune
        notes(b, PARTY + BEAT * j, k, 0.42 if j < 6 else 0.9)
    notes(b, FINAL, 19, 1.5)
    pops = []                            # Pom-Pom: a pop as each friend comes out
    for i, k in enumerate((7, 9, 11, 14, 16, 19, 21, 23, 26, 28)):
        notes(pops, POUR_AT + 0.05 + 0.45 * i, k, 0.18)
    bass, drums, chords = [], [], []
    for j, k in enumerate((7, 7, 2, 2, 4, 4, 0, 0)):
        t = PARTY + BEAT * j
        notes(bass, t, k, 0.4)
        notes(drums, t, 0 if j % 2 == 0 else 12, 0.15)
        notes(drums, t + BEAT / 2, 23, 0.08)
        for c in ((7, 11, 14), (6, 9, 14), (7, 11, 16), (7, 12, 16))[j // 2]:
            notes(chords, t + BEAT / 2, c, 0.2)
    notes(bass, FINAL, 7, 1.2)
    notes(drums, FINAL, 0, 0.2)
    notes(drums, FINAL, 26, 0.3)
    for c in (7, 11, 14, 19):
        notes(chords, FINAL, c, 1.5)
    return [("a", 0, ["tap GLO"], a), ("b", 0, ["tap FX", "tap SEL"], b), ("pops", 2, [], pops),
            ("bass", 13, [], bass), ("drums", 54, [], drums), ("chords", 79, [], chords)]


# ------------------------------------------------------------------------------------------- the drawing ---
class Look:
    """the sizes of one version (16:9 or 4:5) of the opening"""

    def __init__(self, w, h):
        self.W, self.H = w, h
        wide = w > h
        self.ground = int(h * (0.80 if wide else 0.74))
        self.icon = 6 if wide else 4                     # Rainbow mode's icons, pixels a pixel
        self.line_x = [w * (0.075 + 0.11 * i) if wide else w * (0.07 + 0.118 * i) for i in range(6)]
        self.portal2 = (w * (0.85 if wide else 0.885), self.ground, 165 if wide else 95, 270 if wide else 190)
        self.hy = int(h * (0.42 if wide else 0.40))      # Rainbow Wave land's horizon
        self.near = 580 if wide else 480                 # a 3D friend's picture, near
        self.portal3 = (0.76 if wide else 0.74, 0.5)     # the portal in the land: across, how far back
        self.portal3_r = (230, 330) if wide else (165, 250)


def ease_back(p):
    c = 1.7
    return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2


def smooth(a, b, t):
    p = min(1.0, max(0.0, (t - a) / (b - a)))
    return p * p * (3 - 2 * p)


_ICONS, _SPR, _BG = {}, {}, {}


def icon(name, look):
    key = (name, look.icon)
    if key not in _ICONS:
        import re
        names = re.findall(r'F\("([^"]+)"', (APP / "dsp" / "crew_list.h").read_text())
        sheet = Image.open(APP / "site" / "img" / "friends.png").convert("RGBA")
        i = names.index(name)
        im = ImageOps.mirror(sheet.crop((i * 48, 0, i * 48 + 48, 48)))   # (facing the portal, on the right)
        _ICONS[key] = im.resize((int(48 * look.icon), int(48 * look.icon)), Image.NEAREST)
    return _ICONS[key]


def sprite(name, k, size, face=0):
    k %= 24
    key = (name, k, size, face)
    if key not in _SPR:
        path = SPRITES / f"{name}_{k:02d}_{face}.png"
        im = Image.open(path if path.exists() else SPRITES / f"{name}_{k:02d}_0.png").convert("RGBA")
        if len(_SPR) > 600:
            _SPR.clear()
        _SPR[key] = im.resize((size, size), Image.LANCZOS)
    return _SPR[key]


FACE_ANGLES = (22, 23, 0, 1, 2, 11, 12, 13)   # the sides the friends' faces move from (intro_sprites.py's)
SINGS = {"DUCKY": [(8.3, 10.9), (13.0, 15.1)]}
TALKS = {"DUCKY": [(10.95, 11.5), (15.05, 15.65), (15.85, 16.45)]}   # MY FRIENDS!, COME ON IN! twice


def face_for(name, t, k):
    """the face, as the FM-1 moves it: singing, the mouth wide at each new note, then a little open, then shut;
    talking, it chatters; now and then a blink (every 2.2 to 6 s, as screen.c). 0 as it is, 1 a little open, 2 wide,
    3 the eyes shut"""
    if k % 24 not in FACE_ANGLES:
        return 0
    for a, b in TALKS.get(name, ()):
        if a <= t < b:
            return (1, 2, 1, 0)[int((t - a) * 14) % 4]
    for a, b in SINGS.get(name, []) + ([(PARTY, FINAL + 1.5)] if name in SPOT else []):
        if a <= t < b:
            ph = (t - 8.0) % BEAT
            return 2 if ph < 0.13 else 1 if ph < 0.28 else 0
    seed = sum(ord(c) * (i + 1) for i, c in enumerate(name))
    rng = np.random.default_rng(seed)
    at = 0.8 + rng.random() * 2
    while at < t:
        if t < at + 0.15:
            return 3
        at += 2.2 + rng.random() * 3.8
    return 0


# the portal's colors, from its dark middle out: pink, violet, blue, cyan, green, yellow, orange
DOTS = np.array([(255, 96, 196), (170, 90, 255), (70, 110, 255), (40, 210, 230), (60, 220, 110), (240, 226, 60),
                 (255, 150, 40)], np.float32)


def portal(d, cx, cy, rx, ry, t, glow=1.0, grid=0):
    """a tunnel of glinting dots, as an old game's jukebox draws its music: rings of dots, a color each from pink in
    the dark middle out to orange, flowing in toward the middle while the whole shape breathes, pinches and twists.
    grid: snap the dots to Rainbow mode's pixels"""
    if grid:                             # the dark inside, in Rainbow mode's pixels
        for gy in range(int((cy - ry) // grid), int((cy + ry) // grid) + 1):
            for gx in range(int((cx - rx) // grid), int((cx + rx) // grid) + 1):
                u, v = (gx * grid + grid / 2 - cx) / rx, (gy * grid + grid / 2 - cy) / ry
                if u * u + v * v < 0.92:
                    d.rectangle((gx * grid, gy * grid, gx * grid + grid - 1, gy * grid + grid - 1), fill=(8, 5, 14))
    else:
        d.ellipse((cx - rx * 0.96, cy - ry * 0.96, cx + rx * 0.96, cy + ry * 0.96), fill=(8, 5, 14))
    beat = 0.85 + 0.15 * math.sin(t * 2 * math.pi / 0.5)
    for k in range(12, 0, -1):           # the warm light at the far end of the tunnel, shining out
        f = k / 12
        c = (255, int(150 + 95 * (1 - f)), int(70 + 150 * (1 - f) ** 2))
        c = tuple(int(min(255, 8 + (v - 8) * (1 - f) ** 0.8 * glow * beat)) for v in c)
        if grid:
            for gy in range(int((cy - ry * 0.5 * f) // grid), int((cy + ry * 0.5 * f) // grid) + 1):
                for gx in range(int((cx - rx * 0.5 * f) // grid), int((cx + rx * 0.5 * f) // grid) + 1):
                    u, v = (gx * grid + grid / 2 - cx) / (rx * 0.5 * f), (gy * grid + grid / 2 - cy) / (ry * 0.5 * f)
                    if u * u + v * v < 1:
                        d.rectangle((gx * grid, gy * grid, gx * grid + grid - 1, gy * grid + grid - 1), fill=c)
        else:
            d.ellipse((cx - rx * 0.5 * f, cy - ry * 0.5 * f, cx + rx * 0.5 * f, cy + ry * 0.5 * f), fill=c)
    n = 12 if grid else 20
    pinch = 0.13 + 0.06 * math.sin(t * 1.1)          # the sides drawn in, the corners out
    turn = 0.35 * math.sin(t * 0.7)                   # the whole shape rocking round
    breath = 1.0 + 0.04 * math.sin(t * 2 * math.pi / 0.5)   # a beat
    for j in range(n):
        f = 1.0 - ((j + t * 2.0) % n) / n             # 1 the rim .. 0 the middle, each ring flowing in
        r = 0.4 + 0.85 * f
        m = int((40 + 80 * f) * (rx / grid / 34 if grid else 1.0))   # (in pixels: as many as fit)
        a = np.linspace(0, 2 * np.pi, m, endpoint=False) + j * 0.37 + 0.5 * f * math.sin(t * 0.9 + j * 0.2)
        w = (1 - pinch * np.cos(4 * (a - turn))) * (1 + 0.06 * np.sin(3 * a + t * 2.3 + f * 4)) * breath
        xs = cx + rx * r * w * np.cos(a)
        ys = cy + ry * r * w * np.sin(a)
        ci = min(5.999, f * 6.0)
        col = DOTS[int(ci)] + (DOTS[int(ci) + 1] - DOTS[int(ci)]) * (ci - int(ci))
        fade = min(1.0, f * 8.0) * min(1.0, (1.08 - f) * 5.0)   # out of the dark middle; thinning at the rim
        col = tuple(int(min(255, c * fade * glow)) for c in col)
        sz = max(2.0, rx / 62 * (0.7 + 1.1 * f))
        for k, (x, y) in enumerate(zip(xs, ys)):
            if grid:
                x, y = (x // grid) * grid, (y // grid) * grid
                d.rectangle((x, y, x + grid - 1, y + grid - 1), fill=col)
                continue
            d.ellipse((x - sz / 2, y - sz / 2, x + sz / 2, y + sz / 2), fill=col)
            if (k * 7 + j * 3 + int(t * 10)) % 9 == 0:   # a glint: a little cross, twinkling round the rings
                g = sz * 1.9
                d.line((x - g, y, x + g, y), fill=col, width=1)
                d.line((x, y - g, x, y + g), fill=col, width=1)


_GLOW = {}


def portal_glow(im, cx, cy, rx, ry, t, amt=1.0, grid=0):
    """the warm rainbow light the portal gives off: bands of red, orange, gold and pink rippling out from its rim,
    with slow rays turning, added onto what is behind it (in Rainbow mode's world, in its pixels)"""
    if rx < 4 or amt <= 0:
        return
    n = 96                               # worked out small, then stretched: the light is soft anyway
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (x - n / 2 + 0.5) / (n / 2) * 2.6, (y - n / 2 + 0.5) / (n / 2) * 2.6   # in portal radii
    r = np.sqrt(u * u + v * v)
    a = np.arctan2(v, u)
    out = np.clip(r - 0.9, 0, None)
    fall = np.exp(-out * 1.35) * np.clip((r - 0.75) * 6, 0, 1) * np.clip((2.5 - r) / 0.9, 0, 1) ** 2   # (to nothing before its box's edge)
    rays = 0.75 + 0.25 * np.sin(9 * a + t * 0.8) * np.sin(5 * a - t * 1.3)
    band = (out * 2.2 - t * 0.9) % 1.0   # rings of color moving outward
    warm = np.array([(255, 70, 60), (255, 140, 40), (255, 210, 70), (255, 110, 170)], np.float32)
    k = band * 4
    i0 = k.astype(int) % 4
    col = warm[i0] + (warm[(i0 + 1) % 4] - warm[i0]) * (k - k.astype(int))[..., None]
    glow = col * (fall * rays * 0.95 * amt * (1 + 0.12 * math.sin(t * 2 * math.pi / 0.5)))[..., None]
    w, h = int(rx * 5.2), int(ry * 5.2)
    g = Image.fromarray(np.clip(glow, 0, 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    if grid:
        g = g.resize((max(1, w // grid), max(1, h // grid)), Image.BILINEAR).resize((w, h), Image.NEAREST)
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(im.size[0], x0 + w), min(im.size[1], y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    if grid:                             # (on the pixels' grid, as the portal's dots are)
        x0 -= x0 % grid
        y0 -= y0 % grid
    ga = np.asarray(g, np.uint16)[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    bg = np.asarray(im.crop((X0, Y0, X0 + ga.shape[1], Y0 + ga.shape[0])), np.uint16)
    im.paste(Image.fromarray(np.minimum(bg + ga, 255).astype(np.uint8)), (X0, Y0))


def stars(d, look, t, n=70, top=0.6):
    rng = np.random.default_rng(7)
    xs, ys, ph = rng.random(n) * look.W, rng.random(n) * look.H * top, rng.random(n) * 6.28
    for x, y, p in zip(xs, ys, ph):
        b = 0.5 + 0.5 * math.sin(t * 2.5 + p)
        s = 3 if b > 0.6 else 2
        c = int(120 + 135 * b)
        d.rectangle((x, y, x + s, y + s), fill=(c, c, min(255, c + 30)))


def note_glyph(d, x, y, s, col):
    for c, g in ((DARK, 3), (col, 0)):
        d.ellipse((x - s * 0.55 - g, y - s * 0.4 - g, x + s * 0.55 + g, y + s * 0.4 + g), fill=c)
        d.rectangle((x + s * 0.4 - g, y - s * 2.0 - g, x + s * 0.55 + 2 + g, y + g), fill=c)
        d.polygon([(x + s * 0.5, y - s * 2.0), (x + s * 1.3, y - s * 1.4), (x + s * 1.2, y - s * 1.0),
                   (x + s * 0.5, y - s * 1.45)], fill=c)


def kid(d, x, y, s, sc, cols=None, bob=None):
    from demo_video import pixel_text
    pixel_text(d, x, y, s, sc, cols, bob)


def kid_w(s, sc):
    return (len(s) * 6 - 1) * sc


def zoom(im, cx, cy, z):
    W, H = im.size
    w, h = W / z, H / z
    x0 = min(max(cx - w / 2, 0), W - w)
    y0 = min(max(cy - h / 2, 0), H - h)
    return im.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.BILINEAR)


def flash(im, a):
    if a <= 0:
        return im
    return Image.blend(im, Image.new("RGB", im.size, (255, 255, 255)), min(1.0, a))


def bubble(d, look, x, y, text, sc):
    w, h = kid_w(text, sc), 7 * sc
    bx0, by0 = int(min(max(x - w / 2 - 2 * sc, 10), look.W - w - 4 * sc - 10)), int(y - h - 6 * sc)
    d.rounded_rectangle((bx0, by0, bx0 + w + 4 * sc, by0 + h + 4 * sc), 3 * sc, fill=(255, 255, 255), outline=DARK,
                        width=max(3, sc // 2))
    d.polygon([(x - sc, by0 + h + 4 * sc - 2), (x + sc * 2, by0 + h + 4 * sc - 2), (x, y)], fill=(255, 255, 255))
    kid(d, bx0 + 2 * sc, by0 + 2 * sc, text, sc, [DARK])


def notes_from(d, x, y, t, starts, s):
    for j, ts in enumerate(starts):
        a = t - ts
        if 0 <= a < 1.3:
            nx, ny = x + 40 * math.sin(a * 3 + j) + (j % 3 - 1) * s, y - a * 150 - s
            note_glyph(d, nx, ny, s * (1 - 0.3 * a / 1.3), COLS[j % 8])


def shooting(d, look, t, when):
    """a shooting star across the sky now and then: (when, from across, from down), going down to the left"""
    for t0, x0, y0 in when:
        a = (t - t0) / 0.9
        if 0 <= a < 1:
            hx, hy_ = look.W * (x0 - 0.35 * a), look.H * (y0 + 0.12 * a)
            for k in range(12):                  # its tail, fading
                f = k / 12
                tx, ty = hx + look.W * 0.012 * k, hy_ - look.H * 0.0042 * k
                c = int(255 * (1 - f) * (1 - a * 0.6))
                d.ellipse((tx - 3 * (1 - f) - 1, ty - 3 * (1 - f) - 1, tx + 3 * (1 - f) + 1, ty + 3 * (1 - f) + 1),
                          fill=(c, c, min(255, c + 20)))


def sparkle(d, x, y, r, col):
    """a four-pointed twinkle"""
    d.polygon([(x, y - r), (x + r * 0.25, y - r * 0.25), (x + r, y), (x + r * 0.25, y + r * 0.25), (x, y + r),
               (x - r * 0.25, y + r * 0.25), (x - r, y), (x - r * 0.25, y - r * 0.25)], fill=col)


def burst(d, x, y, age, size):
    """sparkles flying out of a portal as a friend pops through"""
    if not 0 <= age < 0.7:
        return
    for j in range(12):
        a = j / 12 * 2 * math.pi + j * 0.3
        dist = size * (0.3 + 1.6 * age)
        r = size * 0.14 * (1 - age / 0.7)
        sparkle(d, x + dist * math.cos(a), y + dist * math.sin(a) * 0.8, r, COLS[j % 8] if j % 3 else (255, 255, 255))


def puff(d, x, y, age, size):
    """a little puff of dust where a friend lands"""
    if not 0 <= age < 0.5:
        return
    for j, sgn in enumerate((-1, 1, -0.5, 0.5)):
        cx, r = x + sgn * size * (0.25 + 0.6 * age), size * (0.06 + 0.12 * age)
        a = int(150 * (1 - age / 0.5))
        d.ellipse((cx - r, y - r * 0.8 - size * 0.05 * j, cx + r, y + r * 0.8 - size * 0.05 * j), fill=(200, 190, 230, a))


def confetti(d, look, t, t0):
    """the confetti the FM-1's games throw at a win"""
    a = t - t0
    if not 0 <= a < 2.2:
        return
    rng = np.random.default_rng(3)
    for j in range(90):
        x0, sp, ph = rng.random() * look.W, 0.5 + rng.random() * 0.6, rng.random() * 6.28
        y = -20 + a * look.H * sp - rng.random() * look.H * 0.3
        x = x0 + 30 * math.sin(a * 4 + ph)
        w, h = 7 + 4 * (j % 3), 12 + 3 * (j % 2)
        if math.sin(a * 9 + ph) < 0:
            w, h = h, w
        d.rectangle((x, y, x + w, y + h), fill=COLS[j % 8])


def heart(d, x, y, P, col):
    """a pixel heart, P pixels a pixel"""
    for gy, row in enumerate(("0110110", "1111111", "1111111", "0111110", "0011100", "0001000")):
        for gx, c in enumerate(row):
            if c == "1":
                d.rectangle((x + (gx - 3.5) * P, y + gy * P, x + (gx - 2.5) * P - 1, y + (gy + 1) * P - 1), fill=col)


def sprite_on(im, name, k, size, fx, fy, lift=0.0, squash=1.0, reveal=1.0, alpha=1.0, shadow=True, face=0):
    """a 3D friend's picture with its feet at (fx, fy) on the screen: its shadow, then it, the lines first as it
    pops in; where its head is"""
    spr = sprite(name, k, size, face)
    if squash != 1.0:
        spr = spr.resize((max(1, int(size / squash ** 0.5)), max(1, int(size * squash))), Image.LANCZOS)
    a = np.asarray(spr)[:, :, 3].astype(np.float32) / 255.0 * alpha
    if reveal < 1.0:                     # popping in: the lines of rainbow first, then the rest fills in
        rows = (np.arange(a.shape[0]) % max(4, size // 40)) < max(1, size // 120)
        body = max(0.0, (reveal - 0.35) / 0.65)
        a = a * np.maximum(rows[:, None] * min(1.0, reveal * 3), body)
    if shadow:
        d = ImageDraw.Draw(im, "RGBA")
        sw = spr.size[0] * 0.34 * max(0.4, 1 - lift / (im.size[1] * 0.3))
        d.ellipse((fx - sw, fy - sw * 0.18, fx + sw, fy + sw * 0.18), fill=(0, 0, 0, int(110 * alpha * min(1, reveal * 2))))
    mask = Image.fromarray((a * 255).astype(np.uint8))
    ax, ay = spr.size[0] / 2, spr.size[1] * 0.81
    im.paste(spr.convert("RGB"), (int(fx - ax), int(fy - lift - ay)), mask)
    return fx, fy - lift - spr.size[1] * 0.62


# --------------------------------------------------------------------- Rainbow mode's world, in 2D ---
def pixel_disc(d, cx, cy, r, P, col, half=False):
    for by in range(int((cy - r) // P), int((cy + r) // P) + 1):
        if half and by * P > cy:
            break
        for bx in range(int((cx - r) // P), int((cx + r) // P) + 1):
            if (bx * P + P / 2 - cx) ** 2 + (by * P + P / 2 - cy) ** 2 < r * r:
                d.rectangle((bx * P, by * P, bx * P + P - 1, by * P + P - 1), fill=col)


def back2d(look, cam):
    """the layers behind Rainbow mode's world: sky, the moon in a moonbow, a bank of clouds, hills; each shifted by
    its share of cam"""
    key = (look.W, look.H, int(cam))
    if key in _BG:
        return _BG[key].copy()
    W, H, G = look.W, look.H, look.ground
    P = max(5, int(look.icon * 2))
    im = Image.new("RGB", (W, H), (36, 24, 48))
    d = ImageDraw.Draw(im)
    for y in range(0, G, P):             # the sky: deeper at the top, in pixel steps
        f = y / G
        d.rectangle((0, y, W, y + P), fill=(int(28 + 22 * f), int(18 + 14 * f), int(44 + 26 * f)))
    mx, my, mr = W * 0.16 - cam * 0.05, H * 0.2, look.icon * 14   # far: the moon in its moonbow
    sky = lambda y: (int(28 + 22 * y / G), int(18 + 14 * y / G), int(44 + 26 * y / G))
    for by in range(int((my - mr * 2.5) // P), int((my + mr * 2.5) // P) + 1):
        for bx in range(int((mx - mr * 2.5) // P), int((mx + mr * 2.5) // P) + 1):
            dd = math.hypot(bx * P + P / 2 - mx, by * P + P / 2 - my) / mr
            if 1.55 <= dd < 2.3:         # the moonbow: Rainbow mode's colors, pale in the moonlight
                col = COLS[min(6, int((2.3 - dd) / 0.75 * 7))]
                c = tuple(int(s_ + (c_ * 0.75 + 60 - s_) * 0.42) for c_, s_ in zip(col, sky(by * P)))
                d.rectangle((bx * P, by * P, bx * P + P - 1, by * P + P - 1), fill=c)
            elif 1.0 < dd < 1.55:        # and a glow round the moon inside it
                f = (1.55 - dd) / 0.55 * 0.22
                c = tuple(int(s_ + (230 - s_) * f) for s_ in sky(by * P))
                d.rectangle((bx * P, by * P, bx * P + P - 1, by * P + P - 1), fill=c)
    pixel_disc(d, mx, my, mr, P, (240, 232, 214))
    pixel_disc(d, mx + look.icon * 5, my - look.icon * 3, look.icon * 3, P, (214, 204, 186))
    pixel_disc(d, mx - look.icon * 4, my + look.icon * 5, look.icon * 2, P, (222, 212, 194))
    for j in range(6):                   # a far bank of clouds, slow
        x = W * (0.08 + 0.19 * j) - cam * 0.08
        y = H * (0.30 + 0.05 * (j % 3))
        for dx, dy, r in ((0, 0, 6), (7, 1.5, 5), (-7, 1.5, 5), (3, -3, 4.5), (13, 2.5, 3.5)):
            pixel_disc(d, x + dx * look.icon * 2, y + dy * look.icon * 2, r * look.icon * 2.2, P, (62, 48, 90))
    for row, (col, k, amp, par) in enumerate((((50, 116, 100), 0.005, 0.08, 0.4),)):
        for bx in range(-2, W // P + 3):  # a row of green hills
            x = bx * P + cam * par
            top = G - H * (0.05 + amp * (0.6 + 0.4 * math.sin(x * k + row * 2.0) * math.sin(x * k * 0.37 + 1)))
            top = top // P * P
            d.rectangle((bx * P, top, bx * P + P - 1, G), fill=col)
    d.rectangle((0, G, W, H), fill=(52, 34, 70))
    for k, y in enumerate(range(G + P * 5, H, P * 4)):   # the soil: darker bands, and stones in them
        d.rectangle((0, y, W, y + P - 1), fill=(44, 28, 60))
        for bx in range(k * 3 % 7, W // P, 9 + k % 4):
            x = bx * P
            d.rectangle((x, y + P * 2, x + P * 2 - 1, y + P * 3 - 1), fill=(84, 64, 104))
            d.rectangle((x + P // 2, y + P * 2, x + P * 2 - 1, y + P * 2 + P // 2), fill=(110, 90, 132))
    if len(_BG) > 6:                     # (the camera moves: keep only the last few)
        _BG.clear()
    _BG[key] = im
    return im.copy()


def clouds2d(d, look, t, cam):
    """clouds drifting across the sky, some passing in front of the moon"""
    P = max(5, int(look.icon * 2))
    for j in range(7):
        x = (look.W * (0.05 + 0.19 * j) + t * (10 + 4 * j) - cam * 0.2) % (look.W * 1.3) - look.W * 0.15
        y = look.H * (0.08 + 0.06 * (j % 3))
        sz = (1.0, 0.7, 1.25, 0.8, 1.1, 0.6, 0.9)[j]
        col = ((92, 78, 128), (106, 92, 142), (80, 66, 114))[j % 3]
        for dx, dy, r in ((0, 0, 4.5), (5, 1, 3.5), (-5, 1, 3.5), (2, -2.5, 3), (8, 2, 2.5)):
            pixel_disc(d, x + dx * look.icon * 2 * sz, y + dy * look.icon * 2 * sz, r * look.icon * 2.2 * sz, P, col)


def ground2d(d, look, cam):
    W, G = look.W, look.ground
    P = max(4, int(look.icon * 2))
    for bx in range(-1, W // P + 2):     # the grass, then the soil
        x = bx * P - (cam % P)
        h = P * (2 + ((bx + int(cam // P)) * 7 % 3))
        d.rectangle((x, G - h // 2, x + P - 1, G + P * 2), fill=(80, 200, 90))
        d.rectangle((x, G + P * 2, x + P - 1, G + P * 3), fill=(32, 129, 65))
    for j in range(9):                   # flowers in the grass
        x = (W * (0.05 + 0.11 * j) * 1.7 - cam) % (W * 1.1) - W * 0.05
        col = COLS[(j * 3) % 8]
        s = P
        d.rectangle((x, G - s * 3, x + s - 1, G), fill=(32, 129, 65))
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            d.rectangle((x + dx * s, G - s * 4 + dy * s, x + dx * s + s - 1, G - s * 4 + dy * s + s - 1), fill=col)
        d.rectangle((x, G - s * 4, x + s - 1, G - s * 3 - 1), fill=(255, 244, 200))


def cam2d(t):
    return 90 * smooth(0, 6.4, t) if t < 12 else 90 - 60 * smooth(12, 19.2, t)


def world2d(t, look):
    W, H = look.W, look.H
    cam = cam2d(t)
    im = back2d(look, int(cam))
    d = ImageDraw.Draw(im)
    stars(d, look, t, 60, 0.45)
    shooting(d, look, t, ((2.2, 0.75, 0.05), (14.6, 0.55, 0.08)))
    clouds2d(d, look, t, cam)
    ground2d(d, look, cam)
    px, py, rx, ry = look.portal2
    px -= cam
    grow = min(1.0, max(0.0, (t - 0.8) / 1.0))
    if grow > 0:
        g = ease_back(grow)
        bright = 1.0 + (0.6 if 4.9 < t < 6.6 or 11.9 < t < 12.6 or t > 16 else 0.0)
        portal_glow(im, px, py - ry * g, rx * g, ry * g, t, grow * (0.7 + 0.3 * bright), grid=look.icon)
        portal(d, px, py - ry * g, rx * g, ry * g, t, bright, grid=look.icon)
    if 0.4 < t < 3.3:                    # MEANWHILE IN RAINBOW MODE
        sc = 11 if W > H else 8
        for n, line in enumerate(("MEANWHILE IN", "RAINBOW MODE...") if W <= H else ("MEANWHILE IN RAINBOW MODE...",)):
            kid(d, (W - kid_w(line, sc)) // 2, int(H * 0.08) + n * sc * 10, line, sc, COLS,
                lambda i: int(sc * 0.8 * math.sin(t * 5 + i * 0.6)))
    s = icon("DUCKY", look).size[0]
    jumped = dict(JUMP2D)
    for i, name in enumerate(CAST2D):
        x = look.line_x[i] - cam
        arrive = 1.6 + 0.12 * i
        y, ang, sc_ = look.ground, 0.0, 1.0
        if name == "DUCKY" and t >= 4.2:     # Ducky's jump into the portal (and from 12 s on, it's 3D)
            if t >= 5.0:
                continue
            p = min(1.0, (t - 4.2) / 0.8)
            x = x + (px - x) * p
            y = y + (py - ry - y) * p - math.sin(math.pi * p) * H * 0.18
            ang, sc_ = -400 * p, 1 - 0.85 * p
        elif t < arrive:                 # hopping in from the left
            p = t / arrive
            x = x - W * 0.75 * (1 - p)
            y -= abs(math.sin(t * 9 + i)) * s * 0.22
        elif name in jumped and t >= jumped[name]:   # into the portal after Ducky
            p = min(1.0, (t - jumped[name]) / 0.7)
            if p >= 1.0:
                continue
            x = x + (px - x) * p
            y = y + (py - ry - y) * p - math.sin(math.pi * p) * H * 0.22
            ang, sc_ = -400 * p, 1 - 0.85 * p
        elif 5.3 < t < 6.6 or 12.3 < t < 13.0:   # excited (Ducky gone in; Ducky back, in 3D)
            y -= abs(math.sin((t - 5.3) * 12 + i * 1.3)) * s * 0.18
        else:
            y -= abs(math.sin(t * 3 + i)) * s * 0.03
        ic = icon(name, look)
        if sc_ != 1.0 or ang:
            ic = ic.resize((max(1, int(s * sc_)),) * 2, Image.NEAREST).rotate(ang, expand=True)
        im.paste(ic, (int(x - ic.size[0] / 2), int(y - ic.size[1] * (0.95 if sc_ == 1.0 else 0.5))), ic)
        if name != "DUCKY" and 13.3 <= t < 15.6 and name not in jumped or name in jumped and 13.3 <= t < jumped[name]:
            a = (t - 13.3 - 0.37 * i) % 1.4      # hearts for Ducky, floating up from each of its friends
            if a < 1.0 and t < 15.6:
                heart(d, x + math.sin(a * 5 + i) * s * 0.1, y - s * 1.05 - a * s * 0.8, max(3, int(look.icon * 0.9)),
                      (255, 111, 181) if i % 2 else (236, 52, 64))
        bang = (2.9 < t < 3.9 and name != "DUCKY") or (name == "DUCKY" and 2.9 < t < 4.15) or \
            (12.35 < t < 13.4 and name != "DUCKY")
        if bang:
            sc2 = max(3, int(look.icon * 1.6))
            kid(d, int(x - kid_w("!", sc2) / 2), int(y - s * 1.25), "!", sc2, [(255, 216, 46)])
    if t >= 12.0:                        # Ducky, back in 3D
        duck3d(im, d, look, t, px, py, ry, cam, s)
    if t < 12.0:
        im = flash(im, 0.75 * math.exp(-(t - 5.0) / 0.25) if t >= 5.0 else 0)
    else:
        im = flash(im, max(0.0, 1 - (t - 12.0) / 0.4))
    dive = 6.4 if t < 12 else 19.2
    if t > dive:                         # the dive
        p = (t - dive) / 0.6
        im = zoom(im, px, py - ry, 1 + 5 * p * p)
        im = flash(im, max(0.0, (t - dive - 0.3) / 0.3))
    return im


def duck3d(im, d, look, t, px, py, ry, cam, s):
    """12 to 19.8 s: Ducky in 3D among its friends in 2D: out of the portal, a dance, COME ON IN!, then in, last"""
    size = int(s * 2.1)
    spot = look.line_x[5] - cam + s * 0.3
    if t < 12.15:
        return
    dd = ImageDraw.Draw(im, "RGBA")
    burst(dd, px, py - ry, t - 12.15, ry)
    puff(dd, spot, look.ground, t - 12.9, size * 0.8)
    if t < 12.9:                         # out of the portal, spinning, the lines first
        p = (t - 12.15) / 0.75
        x = px + (spot - px) * p
        lift = (look.ground - (py - ry)) * (1 - p) + math.sin(math.pi * p) * look.H * 0.16
        sprite_on(im, "DUCKY", int(24 * p), max(8, int(size * (0.3 + 0.7 * ease_back(p)))), x, look.ground, lift,
                  reveal=min(1.0, (t - 12.15) / 0.75))
        return
    x, lift, k, squash = spot, 0.0, 0, 1.0
    if t < 16.0:                         # singing and dancing for its friends
        b = (t - 13.0) / BEAT
        if t >= 13.0:
            lift = abs(math.sin(math.pi * b)) * s * 0.18
            squash = 1 + 0.06 * math.cos(2 * math.pi * b)
            k = int(round(2 * math.sin(2 * math.pi * (t - 13.0) / 2.0)))
            if 14.0 <= t < 14.5:
                k += int(24 * (t - 14.0) / 0.5)
    elif t < 18.6:                       # turned to the portal, cheering them in
        k = 12
        lift = abs(math.sin(math.pi * (t - 16.0) / 0.4)) * s * 0.08
    else:                                # in, last
        p = min(1.0, (t - 18.6) / 0.6)
        if p >= 1.0:
            return
        x = spot + (px - spot) * p
        lift = (look.ground - (py - ry)) * p + math.sin(math.pi * p) * look.H * 0.18
        k = 12 + int(24 * p)
        size = max(8, int(size * (1 - 0.8 * p)))
    head = sprite_on(im, "DUCKY", k, size, x, look.ground, lift, squash, reveal=min(1.0, (t - 12.15) / 0.75),
                     face=face_for("DUCKY", t, k))
    d = ImageDraw.Draw(im)
    if 13.0 <= t < 15.2:
        notes_from(d, head[0], head[1], t, [13.0 + 0.5 * j for j in range(5)], int(look.W / 48) if look.W > look.H
                   else int(look.W / 36))
    if 15.0 <= t < 16.6:
        bubble(d, look, head[0] - 20, head[1] - 10, "COME ON IN!", 9 if look.W > look.H else 7)


# --------------------------------------------------------- Rainbow Wave land, the friends in 3D ---
def back3d(look, t):
    """the layers behind Rainbow Wave land: sky, ribbons of rainbow light, a ringed planet, a ridge of mountains in lines"""
    W, H, hy = look.W, look.H, look.hy
    cam = 22 * t
    im = Image.new("RGB", (W, H), (20, 12, 34))
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, hy, 3):            # the sky, deepening down to the horizon
        f = y / hy
        d.rectangle((0, y, W, y + 3), fill=(int(20 + 30 * f), int(12 + 10 * f), int(34 + 40 * f)))
    stars(d, look, t, 60, 0.42)
    for j in range(3):                   # ribbons of rainbow light, drifting, far behind the planet
        col = COLS[(2 + 2 * j) % 8]
        base = hy * (0.18 + 0.16 * j)
        pts = [(x, base + 26 * math.sin(x / (240 + 60 * j) + t * 0.6 + j) - cam * 0.0) for x in range(-20, W + 30, 20)]
        for w, a in ((26, 28), (12, 50), (4, 110)):
            d.line(pts, fill=col + (a,), width=w, joint="curve")
    px, py, pr = W * 0.18 - cam * 0.04, hy * 0.38, min(W, H) * 0.11   # far: a planet and its ring of rainbow

    def ring(a0, a1):                    # (PIL's angles: 180 to 360 the far half, above; 0 to 180 the near, below)
        for j, col in enumerate(COLS):
            rr = pr * (1.55 + 0.06 * j)
            d.arc((px - rr, py - rr * 0.28, px + rr, py + rr * 0.28), a0, a1, fill=col + (200,), width=3)

    def moon(front):                     # a little moon going round it, behind it, then in front
        a = t * 0.9
        if (math.sin(a) > 0) == front:
            mx, my, mr = px + pr * 2.1 * math.cos(a), py + pr * 0.5 * math.sin(a), pr * 0.16
            d.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(200, 196, 220))
            d.ellipse((mx - mr * 0.2, my - mr * 0.5, mx + mr * 0.4, my + mr * 0.1), fill=(170, 164, 196))
    ring(180, 360)
    moon(False)
    for r in range(int(pr), 0, -3):
        f = r / pr
        d.ellipse((px - r, py - r, px + r, py + r), fill=(int(70 + 90 * (1 - f)), int(40 + 50 * (1 - f)), int(110 + 80 * (1 - f))))
    ring(0, 180)
    moon(True)
    shooting(d, look, t, ((9.4, 0.62, 0.05), (23.2, 0.35, 0.12)))
    for row, (par, hgt, colr) in enumerate(((0.18, 0.28, 5),)):   # a ridge of mountains in rainbow lines
        off = -cam * par
        ridge = []
        for x in range(-40, W + 60, 30):
            u = (x - off) / W
            h = hgt * hy * (0.45 + 0.35 * math.sin(u * 7.3 + row) + 0.2 * math.sin(u * 17.1 + row * 3))
            ridge.append((x, hy - abs(h)))
        d.polygon(ridge + [(W + 60, hy + 4), (-40, hy + 4)], fill=(14, 8, 26, 255))
        for k in range(4):
            col = COLS[(colr + k) % 8]
            d.line([(x, y + k * 7) for x, y in ridge], fill=col + (230 - 45 * k,), width=3, joint="curve")
    land_lines(d, look, t)
    return im


def level(t):
    """how loud: the ripples swell with it, as on the FM-1 (a lift on each beat while the friends sing)"""
    if 8.3 <= t < 10.9 or PARTY <= t < FINAL + 1.5:
        return 0.35 + 0.65 * math.exp(-((t - 8.0) % BEAT) / 0.18)
    return 0.25


def ripple(u, g):
    """a line's wave, as the FM-1 takes it from the friend's table: the front line the first wave (round), the back
    line the last (brighter)"""
    return ((1 - 0.4 * g) * math.sin(2 * math.pi * u) + g * (0.45 * math.sin(4 * math.pi * u + 1.0)
                                                          + 0.25 * math.sin(6 * math.pi * u + 0.5)))


def land_lines(d, look, t):
    """Rainbow Wave land's lines as the firmware draws its screen (screen.c): every line the same rolling wave, each
    one a little further on than the one in front (g * 0.35), all rolling on together (the flow); the ripples fading
    to the sides; a slow swell running back; the colors from the front's to the back's"""
    W, H, hy = look.W, look.H, look.hy
    n, lv, flow = 30, level(t), 0.18 * t
    swell = (t % 3.2) / 3.2
    for i in range(n):                   # back to front
        g = 1 - i / (n - 1)              # (1 the back line, 0 the front, as screen.c's g)
        f = (i + 1) / n
        y0 = hy + (H - hy) * f ** 1.7 + (2.5 + 4 * lv) * f * math.sin(2 * math.pi * (swell - g * 1.5)) * H / 240
        amp = (3.5 + 22 * lv) * (0.3 + 0.7 * f) * H / 240
        pos = g * (len(COLS) - 1)        # the front red, through the rainbow, to the back's violet and pink
        c0, c1 = COLS[int(pos)], COLS[min(len(COLS) - 1, int(pos) + 1)]
        col = tuple(int(a + (b - a) * (pos - int(pos))) for a, b in zip(c0, c1))
        pts = []
        for x in range(-20, W + 30, 14):
            u = min(1.0, max(0.0, x / W))
            taper = math.sqrt(max(0.0, math.sin(math.pi * u)))
            pts.append((x, y0 - amp * taper * ripple(u * 1.0 + flow + g * 0.35, 1 - g)))
        d.line(pts, fill=col, width=int(2 + 6 * f), joint="curve")


def feet(look, x, depth):
    """where on the screen a friend standing at (x across, depth back) has its feet, and its size"""
    return look.W * x, look.hy + (look.H - look.hy) * (0.88 - 0.72 * depth), 1.0 - 0.55 * depth


def put(im, look, name, k, x, depth, lift=0.0, scale=1.0, squash=1.0, reveal=1.0, t=0.0):
    fx, fy, s = feet(look, x, depth)
    return sprite_on(im, name, k, max(8, int(look.near * s * scale)), fx, fy, lift, squash, reveal,
                     face=face_for(name, t, k) if reveal >= 1.0 else 0)


def arc_out(look, t, t0, dest, dur=0.8):
    """a friend flying out of the portal to dest: (x, depth, lift, scale, angle step, reveal), or None before"""
    if t < t0:
        return None
    p = min(1.0, (t - t0) / dur)
    px, pd = look.portal3
    _, fy, s = feet(look, px, pd)
    r = look.portal3_r[1] * s
    x, depth = px + (dest[0] - px) * p, pd + (dest[1] - pd) * p
    lift = r * (1 - p) + math.sin(math.pi * p) * look.H * 0.22
    return x, depth, lift, 0.25 + 0.75 * ease_back(p), int(24 * p), min(1.0, (t - t0) / dur)


def world3d(t, look):
    W, H = look.W, look.H
    im = back3d(look, t)
    d = ImageDraw.Draw(im)
    px, pd = look.portal3
    fx, fy, s = feet(look, px, pd)
    rx, ry = look.portal3_r[0] * s, look.portal3_r[1] * s
    glow = 1.0 + (0.5 if 11.3 < t < 12.0 or 19.8 < t < 24.6 else 0.0)
    portal_glow(im, fx, fy - ry, rx, ry, t, 0.7 + 0.3 * glow)
    portal(d, fx, fy - ry, rx, ry, t, glow)
    actors, sc = [], (9 if W > H else 7)
    if t < 12.0:                         # Ducky's first visit
        out = arc_out(look, t, 7.4, (0.40, 0.25))
        if out:
            x, depth, lift, scale, k, rev = out
            squash = 1.0
            if t >= 8.2:
                x, depth, lift, scale, k = 0.40, 0.25, 0.0, 1.0, 0
                if t < 8.35:
                    squash = 0.85
                if 8.3 <= t < 10.9:      # singing and dancing on the beat
                    b = (t - 8.0) / BEAT
                    lift = abs(math.sin(math.pi * b)) * 38
                    squash = 1 + 0.06 * math.cos(2 * math.pi * b)
                    k = int(round(2 * math.sin(2 * math.pi * (t - 8.0) / 2.0)))
                    if 9.75 <= t < 10.25:
                        k += int(24 * (t - 9.75) / 0.5)
                elif t < 11.5:           # remembering its friends
                    k = int(min(1.0, (t - 10.9) / 0.25) * 12)
                else:                    # and back into the portal
                    p = min(1.0, (t - 11.5) / 0.5)
                    x, depth = 0.40 + (px - 0.40) * p, 0.25 + (pd - 0.25) * p
                    lift = ry * p + math.sin(math.pi * p) * H * 0.18
                    scale, k = 1 - 0.75 * p, 12 + int(24 * p)
            actors.append((depth, "DUCKY", k, x, lift, scale, squash, rev))
            if 8.3 <= t < 10.9:
                actors.append((-1, "NOTES", x, depth, lift, [8.3 + 0.5 * j for j in range(5)]))
            if 10.9 <= t < 11.55:
                actors.append((-2, "BUBBLE", x, depth, lift, "MY FRIENDS!"))
    else:                                # everyone, out in turn
        for i, name in enumerate(POUR):
            t0 = POUR_AT + 0.45 * i
            out = arc_out(look, t, t0, SPOT[name])
            if not out:
                continue
            x, depth, lift, scale, k, rev = out
            squash = 1.0
            if t >= t0 + 0.8:
                x, depth = SPOT[name]
                lift, scale, k = 0.0, 1.0, 0
                if t < t0 + 0.95:
                    squash = 0.85
                if t >= PARTY:           # the party
                    b = (t - PARTY) / BEAT + i * 0.13
                    lift = abs(math.sin(math.pi * b)) * (30 + 8 * (i % 3))
                    squash = 1 + 0.05 * math.cos(2 * math.pi * b)
                    k = int(round(2 * math.sin(2 * math.pi * ((t - PARTY) / 2.0 + i * 0.2))))
                    spin = PARTY + 0.6 + 0.35 * i
                    if spin <= t < spin + 0.5:
                        k += int(24 * (t - spin) / 0.5)
                    if t >= FINAL:
                        p = min(1.0, (t - FINAL - 0.04 * i) / 0.6)
                        lift += max(0.0, math.sin(math.pi * p)) * 110
                else:
                    lift = abs(math.sin((t - t0) * 5)) * 10
            actors.append((depth, name, k, x, lift, scale, squash, rev))
            if t >= PARTY and i % 2 == 0:
                actors.append((-1, "NOTES", x, depth, lift, [PARTY + i * 0.2 + j for j in range(4)]))
    dd = ImageDraw.Draw(im, "RGBA")
    pops = [(7.4, (0.40, 0.25))] if t < 12.0 else [(POUR_AT + 0.45 * i, SPOT[n]) for i, n in enumerate(POUR)]
    for t0, (lx, ld) in pops:            # where each lands, a puff of dust
        lfx, lfy, ls = feet(look, lx, ld)
        puff(dd, lfx, lfy, t - t0 - 0.8, look.near * ls * 0.8)
    heads = {}
    for a in sorted([a for a in actors if a[0] >= 0], key=lambda a: -a[0]):
        _, name, k, x, lift, scale, squash, rev = a
        heads[name] = put(im, look, name, k, x, _, lift, scale, squash, rev, t)
    d = ImageDraw.Draw(im)
    dd = ImageDraw.Draw(im, "RGBA")
    for t0, _ in pops:                   # each out of the portal in a burst of sparkles
        burst(dd, fx, fy - ry, t - t0, ry)
    confetti(d, look, t, FINAL)
    for a in actors:
        if a[1] == "NOTES":
            hx, hy_, sz = feet(look, a[2], a[3])
            notes_from(d, hx, hy_ - a[4] - look.near * sz * 0.55, t, a[5], int(W / 48) if W > H else int(W / 36))
        elif a[1] == "BUBBLE" and "DUCKY" in heads:
            hx, hy_ = heads["DUCKY"]
            bubble(d, look, hx + 20, hy_ - 10, a[5], sc)
    if PARTY + 0.3 <= t < WIPE:          # WELCOME TO RAINBOW WAVE
        lines = ("WELCOME TO RAINBOW WAVE!",) if W > H else ("WELCOME TO", "RAINBOW WAVE!")
        sc2 = 12 if W > H else 9
        a = min(1.0, (t - PARTY - 0.3) / 0.3)
        for n, line in enumerate(lines):
            kid(d, (W - kid_w(line, sc2)) // 2, int(H * 0.07) + n * sc2 * 10 - int((1 - a) * 40), line, sc2, COLS,
                lambda i: int(sc2 * 0.8 * math.sin(t * 5 + i * 0.5)))
    start = 7.0 if t < 12.0 else 19.8
    if t >= 11.7 and t < 12.0:           # (Ducky gone back through: the flash)
        im = flash(im, (t - 11.7) / 0.3)
    return flash(im, max(0.0, 1 - (t - start) / 0.4))


def wipe(intro, tour, t):
    """a band of rainbow waves sweeps down, the tour behind it"""
    W, H = intro.size
    p = (t - WIPE) / 1.0
    out = intro.copy()
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    edge = -0.15 * H + 1.3 * H * p
    pts = [(x, edge + 30 * math.sin(x / 160 + t * 3)) for x in range(-10, W + 20, 20)]
    md.polygon([(-10, -10), (W + 20, -10)] + pts[::-1], fill=255)
    out.paste(tour, (0, 0), mask)
    d = ImageDraw.Draw(out)
    for j, col in enumerate(COLS):
        d.line([(x, y + 14 * j + 8) for x, y in pts], fill=col, width=14, joint="curve")
    return out


def frame(t, look, tour_first=None):
    if t < 7.0 or 12.0 <= t < 19.8:
        return world2d(t, look)
    im = world3d(min(t, WIPE), look)
    if t >= WIPE and tour_first is not None:
        return wipe(im, tour_first, t)
    return im
