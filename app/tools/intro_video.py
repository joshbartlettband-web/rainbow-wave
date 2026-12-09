#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the video's opening, before the tour (tools/demo_video.py makes the whole video and calls this).

  0 to 7 s     Rainbow mode's world: its friends as their 2D icons hop up to a portal of rainbow waves. Ducky jumps in,
               and the camera dives after it. (8-bit: Ducky through CRUSH)
  7 to 14.5    Rainbow Wave land, its rainbow lines rolling: Ducky pops out of the portal in 3D, sings and dances, then
               turns to the portal: COME ON IN!
  14.5 to 23   the others pour out one by one, each popping into 3D, and they all sing and dance together: a band
               of friends plays (Boombox the bass, Beat Bot the drums, Piano Pal the chords, Ducky the tune)
  23 to 24     a wipe of rainbow waves into the tour

Every picture is drawn here (Pillow) at the size of each version, but for the 3D friends, which tools/intro_sprites.py
renders in Blender from their models; every sound is the host build playing the friends (audio_parts).
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

APP = Path(__file__).resolve().parents[1]
SPRITES = APP / "build" / "demo" / "sprites"
LENGTH = 24.0                            # seconds, the wipe's end: the tour starts here
CAST2D = ["OCTOPUS", "T-REX", "UNICORN", "FROG", "KITTY", "DUCKY"]   # in Rainbow mode's world, left to right
POUR = ["KITTY", "FROG", "UNICORN", "T-REX", "OCTOPUS", "FLYTRAP", "BOOMBOX", "BUTTERFLY", "WHALE"]   # out in turn
SPOT = {"DUCKY": (0.46, 0.25), "KITTY": (0.25, 0.32), "FROG": (0.63, 0.10), "UNICORN": (0.12, 0.62),
        "T-REX": (0.33, 0.66), "OCTOPUS": (0.10, 0.08), "FLYTRAP": (0.56, 0.86), "BOOMBOX": (0.90, 0.22),
        "BUTTERFLY": (0.40, 0.95), "WHALE": (0.90, 0.78)}   # where each lands: across, and how far back (0 near)
COLS = [(236, 52, 64), (255, 140, 30), (255, 216, 46), (80, 200, 90), (36, 196, 190), (56, 128, 244), (150, 88, 226),
        (255, 111, 181)]
DARK = (42, 22, 56)
BEAT = 0.5                               # 120 a minute


# --------------------------------------------------------------------------------------------- the sound ---
def audio_parts():
    """the host runs that make the opening's sound: (preset, pedals tapped first, [(seconds, command)])"""
    def notes(ev, t, k, dur):
        ev += [(t, f"key {k} down"), (t + dur, f"key {k} up")]
    a = []                               # Ducky, 8-bit through CRUSH
    for i, k in enumerate((7, 11, 14, 11, 7, 11, 14, 19, 16, 14, 11, 14, 9, 11, 7, 7)):
        notes(a, 0.4 + 0.25 * i, k, 0.2)
    a += [(4.3, "strum 0 15 25")]        # (Ducky's jump)
    for k in (7, 11, 14, 19):
        notes(a, 5.0, k, 0.6)
    notes(a, 5.6, 14, 0.25)
    notes(a, 5.95, 11, 0.3)
    a += [(6.4, "strum 0 15 35")]        # (the dive)
    b = []                               # Ducky in 3D: ECHO and CHORUS on
    notes(b, 7.45, 19, 0.15)
    notes(b, 8.2, 7, 0.3)
    for dt, k, dur in ((0, 11, 0.4), (0.5, 14, 0.4), (1.0, 16, 0.2), (1.25, 14, 0.2), (1.5, 19, 0.4), (2.0, 16, 0.4),
                       (2.5, 14, 0.4)):
        notes(b, 8.25 + dt, k, dur)
    for t0 in (11.25, 12.75):            # COME ON IN!
        notes(b, t0, 14, 0.2)
        notes(b, t0 + 0.25, 14, 0.2)
        notes(b, t0 + 0.5, 19, 0.6)
    for j, k in enumerate((14, 16, 14, 11, 9, 11, 7)):   # the band's tune
        notes(b, 18.0 + BEAT * j, k, 0.42 if j < 6 else 0.9)
    notes(b, 22.0, 19, 1.5)
    pops = []                            # Pom-Pom: a pop as each friend comes out
    for i, k in enumerate((7, 9, 11, 14, 16, 19, 21, 23, 26)):
        notes(pops, 14.55 + 0.45 * i, k, 0.18)
    bass, drums, chords = [], [], []
    for j, k in enumerate((7, 7, 2, 2, 4, 4, 0, 0)):
        t = 18.0 + BEAT * j
        notes(bass, t, k, 0.4)
        notes(drums, t, 0 if j % 2 == 0 else 12, 0.15)
        notes(drums, t + BEAT / 2, 23, 0.08)
        for c in ((7, 11, 14), (6, 9, 14), (7, 11, 16), (7, 12, 16))[j // 2]:
            notes(chords, t + BEAT / 2, c, 0.2)
    notes(bass, 22.0, 7, 1.2)
    notes(drums, 22.0, 0, 0.2)
    notes(drums, 22.0, 26, 0.3)
    for c in (7, 11, 14, 19):
        notes(chords, 22.0, c, 1.5)
    return [("a", 0, ["tap GLO"], a), ("b", 0, ["tap FX", "tap SEL"], b), ("pops", 2, [], pops),
            ("bass", 13, [], bass), ("drums", 54, [], drums), ("chords", 79, [], chords)]


# ------------------------------------------------------------------------------------------- the drawing ---
class Look:
    """the sizes of one version (16:9 or 4:5) of the opening"""

    def __init__(self, w, h):
        self.W, self.H = w, h
        wide = w > h
        self.ground = int(h * (0.80 if wide else 0.74))
        self.icon = 6 if wide else 4                   # Rainbow mode's icons, pixels a pixel
        self.line_x = [w * (0.075 + 0.11 * i) if wide else w * (0.07 + 0.118 * i) for i in range(6)]
        self.portal2 = (w * (0.85 if wide else 0.885), self.ground, 165 if wide else 95, 270 if wide else 190)
        self.hy = int(h * (0.42 if wide else 0.40))      # Rainbow Wave land's horizon
        self.near = 580 if wide else 480                 # a 3D friend's picture, near
        self.portal3 = (0.76 if wide else 0.74, 0.5)     # the portal in the land: across, how far back
        self.portal3_r = (230, 330) if wide else (165, 250)


def ease_back(p):
    c = 1.7
    return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2


_ICONS, _SPR = {}, {}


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


def sprite(name, k, size):
    k %= 24
    key = (name, k, size)
    if key not in _SPR:
        im = Image.open(SPRITES / f"{name}_{k:02d}_0.png").convert("RGBA")
        _SPR[key] = im.resize((size, size), Image.LANCZOS)
    return _SPR[key]


def portal(d, cx, cy, rx, ry, t, glow=1.0):
    """a ring of rainbow waves, turning, round a dark swirl"""
    for r in range(10, 0, -1):            # the swirl inside: rings closing in, each a color
        f = r / 10
        col = COLS[(r + int(t * 6)) % 8]
        col = tuple(int(c * (0.25 + 0.35 * f) * glow) for c in col)
        pts = [(cx + rx * f * 0.86 * math.cos(a) * (1 + 0.05 * math.sin(5 * a + t * 5 + r)),
                cy + ry * f * 0.86 * math.sin(a) * (1 + 0.05 * math.sin(5 * a + t * 5 + r)))
               for a in np.linspace(0, 2 * math.pi, 64)]
        d.polygon(pts, fill=col)
    for j in range(8):                    # the ring: eight waves round the edge, turning
        col = COLS[j]
        pts = [(cx + rx * (1 + 0.07 * j / 8 + 0.035 * math.sin(9 * a + t * 7 + j)) * math.cos(a),
                cy + ry * (1 + 0.07 * j / 8 + 0.035 * math.sin(9 * a + t * 7 + j)) * math.sin(a))
               for a in np.linspace(0, 2 * math.pi, 96)]
        d.line(pts + [pts[0]], fill=col, width=max(3, int(rx / 30)), joint="curve")


def stars(d, look, t, n=70):
    rng = np.random.default_rng(7)
    xs, ys, ph = rng.random(n) * look.W, rng.random(n) * look.H * 0.6, rng.random(n) * 6.28
    for x, y, p in zip(xs, ys, ph):
        b = 0.5 + 0.5 * math.sin(t * 2.5 + p)
        s = 3 if b > 0.6 else 2
        c = int(120 + 135 * b)
        d.rectangle((x, y, x + s, y + s), fill=(c, c, min(255, c + 30)))


def note_glyph(d, x, y, s, col):
    for pas, c, g in ((0, DARK, 3), (1, col, 0)):
        d.ellipse((x - s * 0.55 - g, y - s * 0.4 - g, x + s * 0.55 + g, y + s * 0.4 + g), fill=c)
        d.rectangle((x + s * 0.4 - g, y - s * 2.0 - g, x + s * 0.55 + 2 + g, y + g), fill=c)
        d.polygon([(x + s * 0.5, y - s * 2.0), (x + s * 1.3, y - s * 1.4), (x + s * 1.2, y - s * 1.0),
                   (x + s * 0.5, y - s * 1.45)], fill=c, outline=c if g == 0 else c, width=g)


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


# ------------------------------------------------------------ 0 to 7 s: Rainbow mode's world, in 2D ---
def world2d(t, look):
    W, H = look.W, look.H
    im = Image.new("RGB", (W, H), (36, 24, 48))
    d = ImageDraw.Draw(im)
    stars(d, look, t)
    P = max(4, int(look.icon * 2))                       # the ground: pixel grass, then soil
    d.rectangle((0, look.ground, W, H), fill=(52, 34, 70))
    for x in range(0, W, P):
        h = P * (2 + ((x // P) * 7 % 3))
        d.rectangle((x, look.ground - h // 2, x + P - 1, look.ground + P * 2), fill=(80, 200, 90))
        d.rectangle((x, look.ground + P * 2, x + P - 1, look.ground + P * 3), fill=(32, 129, 65))
    px, py, rx, ry = look.portal2
    grow = min(1.0, max(0.0, (t - 0.8) / 1.0))
    if grow > 0:
        g = ease_back(grow)
        bright = 1.0 + (0.6 if 4.9 < t < 6.6 else 0.0)
        portal(d, px, py - ry * g, rx * g, ry * g, t, bright)
    if 0.4 < t < 3.3:                    # MEANWHILE IN RAINBOW MODE
        sc = 11 if W > H else 8
        for n, line in enumerate(("MEANWHILE IN", "RAINBOW MODE...") if W <= H else ("MEANWHILE IN RAINBOW MODE...",)):
            kid(d, (W - kid_w(line, sc)) // 2, int(H * 0.08) + n * sc * 10, line, sc, COLS,
                lambda i: int(sc * 0.8 * math.sin(t * 5 + i * 0.6)))
    s = icon("DUCKY", look).size[0]
    for i, name in enumerate(CAST2D):
        x = look.line_x[i]
        arrive = 1.6 + 0.12 * i
        y, ang, sc_, alpha = look.ground, 0.0, 1.0, 1.0
        if t < arrive:                   # hopping in from the left
            p = t / arrive
            x = x - W * 0.75 * (1 - p)
            y -= abs(math.sin(t * 9 + i)) * s * 0.22
        elif name == "DUCKY" and t >= 4.2:   # the jump into the portal
            p = min(1.0, (t - 4.2) / 0.8)
            x = x + (px - x) * p
            y = y + (py - ry - y) * p - math.sin(math.pi * p) * H * 0.18
            ang, sc_ = -400 * p, 1 - 0.85 * p
            if p >= 1.0:
                continue
        elif 5.3 < t < 6.6:              # the others, excited
            y -= abs(math.sin((t - 5.3) * 12 + i * 1.3)) * s * 0.18
        else:
            y -= abs(math.sin(t * 3 + i)) * s * 0.03
        ic = icon(name, look)
        if sc_ != 1.0 or ang:
            ic = ic.resize((max(1, int(s * sc_)),) * 2, Image.NEAREST).rotate(ang, expand=True)
        im.paste(ic, (int(x - ic.size[0] / 2), int(y - ic.size[1] * (0.95 if sc_ == 1.0 else 0.5))), ic)
        if 2.9 < t < 3.9 and name != "DUCKY" or (name == "DUCKY" and 2.9 < t < 4.15):
            sc2 = max(3, int(look.icon * 1.6))
            kid(d, int(x - kid_w("!", sc2) / 2), int(y - s * 1.25), "!", sc2, [(255, 216, 46)])
    im = flash(im, 0.75 * math.exp(-(t - 5.0) / 0.25) if t >= 5.0 else 0)
    if t > 6.4:                          # the dive
        p = (t - 6.4) / 0.6
        im = zoom(im, px, py - ry, 1 + 5 * p * p)
        im = flash(im, max(0.0, (t - 6.7) / 0.3))
    return im


# ------------------------------------------------- 7 to 23 s: Rainbow Wave land, the friends in 3D ---
def land(look, t):
    W, H, hy = look.W, look.H, look.hy
    im = Image.new("RGB", (W, H), (20, 12, 34))
    d = ImageDraw.Draw(im)
    for y in range(hy):                  # the sky, deepening down to the horizon
        f = y / hy
        d.line((0, y, W, y), fill=(int(20 + 30 * f), int(12 + 10 * f), int(34 + 40 * f)))
    stars(d, look, t, 50)
    n = 26
    for i in range(n):                   # the lines, far to near, each a wave rolling
        f = (i + 1) / n
        y0 = hy + (H - hy) * f ** 1.7
        amp, per = 3 + 30 * f, 260 + 520 * f
        col = COLS[::-1][i % 8]
        pts = [(x, y0 + amp * math.sin(2 * math.pi * (x / per + t * 0.35 + i * 0.37))) for x in range(-20, W + 30, 18)]
        d.line(pts, fill=col, width=int(2 + 6 * f), joint="curve")
    return im


def feet(look, x, depth):
    """where on the screen a friend standing at (x across, depth back) has its feet, and its size"""
    return look.W * x, look.hy + (look.H - look.hy) * (0.88 - 0.72 * depth), 1.0 - 0.55 * depth


def put(im, look, name, k, x, depth, lift=0.0, scale=1.0, squash=1.0, reveal=1.0, alpha=1.0):
    """a 3D friend on the land: its shadow, then it, its feet at (x, depth), lifted, the lines first as it pops in"""
    fx, fy, s = feet(look, x, depth)
    size = max(8, int(look.near * s * scale))
    spr = sprite(name, k, size)
    if squash != 1.0:
        spr = spr.resize((max(1, int(size / squash ** 0.5)), max(1, int(size * squash))), Image.LANCZOS)
    a = np.asarray(spr)[:, :, 3].astype(np.float32) / 255.0 * alpha
    if reveal < 1.0:                     # popping in: the lines of rainbow first, then the rest fills in
        rows = (np.arange(a.shape[0]) % max(4, size // 40)) < max(1, size // 120)
        body = max(0.0, (reveal - 0.35) / 0.65)
        a = a * np.maximum(rows[:, None] * min(1.0, reveal * 3), body)
    d = ImageDraw.Draw(im, "RGBA")
    sw = spr.size[0] * 0.34 * max(0.4, 1 - lift / (look.H * 0.3))
    d.ellipse((fx - sw, fy - sw * 0.18, fx + sw, fy + sw * 0.18), fill=(0, 0, 0, int(110 * alpha * min(1, reveal * 2))))
    mask = Image.fromarray((a * 255).astype(np.uint8))
    ax, ay = spr.size[0] / 2, spr.size[1] * 0.81
    im.paste(spr.convert("RGB"), (int(fx - ax), int(fy - lift - ay)), mask)
    return fx, fy - lift - spr.size[1] * 0.62           # (its head, for the notes and the words)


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
    return x, depth, lift, 0.25 + 0.75 * ease_back(p), int(24 * p), min(1.0, (t - t0) / 1.1)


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


def world3d(t, look):
    W, H = look.W, look.H
    im = land(look, t)
    d = ImageDraw.Draw(im)
    px, pd = look.portal3
    fx, fy, s = feet(look, px, pd)
    rx, ry = look.portal3_r[0] * s, look.portal3_r[1] * s
    glow = 1.0 + (0.5 if 13.0 < t < 18.5 else 0.0)
    jitter = 4 * math.sin(t * 40) if 13.2 < t < 14.5 else 0.0
    d.ellipse((fx - rx, fy - ry * 0.12, fx + rx, fy + ry * 0.12), fill=(10, 6, 16))
    portal(d, fx + jitter, fy - ry, rx, ry, t, glow)
    sc = 9 if W > H else 7
    actors = []                          # (depth, draw): far first
    # Ducky
    out = arc_out(look, t, 7.4, (0.40, 0.25))
    if out:
        x, depth, lift, scale, k, rev = out
        squash = 1.0
        hops = [(11.6, 0.06), (12.6, 0.0)]
        if t >= 8.2:
            x, depth, lift, scale, k = 0.40, 0.25, 0.0, 1.0, 0
            for th, dx in hops:          # two hops toward the portal
                if t >= th:
                    p = min(1.0, (t - th) / 0.4)
                    x += 0.03 * p if dx else 0.03 * p
                    lift = max(lift, math.sin(math.pi * p) * 60 if p < 1 else 0)
            if 8.2 <= t < 8.35:
                squash = 0.85
            if 8.3 <= t < 11.0 or t >= 17.6:   # singing and dancing on the beat
                b = (t - 8.0) / BEAT
                lift += abs(math.sin(math.pi * b)) * 38
                squash = 1 + 0.06 * math.cos(2 * math.pi * b)
                k = int(round(2 * math.sin(2 * math.pi * (t - 8.0) / 2.0)))
                if 9.75 <= t < 10.25 or 20.0 <= t < 20.5:
                    k += int(24 * ((t - (9.75 if t < 11 else 20.0)) / 0.5))
            elif 11.0 <= t < 17.6:       # turned to the portal, calling the others
                k = int(min(1.0, (t - 11.0) / 0.3) * 12)
                if 13.0 <= t < 13.6:
                    k += int(round(math.sin((t - 13.0) * 20)))
                if t >= 14.2:
                    k = 12
            if t >= 22.0:                # the last chord: a big jump
                p = min(1.0, (t - 22.0) / 0.6)
                lift += math.sin(math.pi * p) * 120
        actors.append((depth, "DUCKY", k, x, lift, scale, squash, rev))
        if 8.3 <= t < 11.0:
            actors.append((-1, "NOTES", x, depth, lift, [8.3 + 0.5 * j for j in range(6)]))
        if 11.2 <= t < 14.3:
            actors.append((-2, "BUBBLE", x, depth, lift))
    for i, name in enumerate(POUR):      # the others, out in turn
        t0 = 14.5 + 0.45 * i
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
            if t >= 18.0:                # the party
                b = (t - 18.0) / BEAT + i * 0.13
                lift = abs(math.sin(math.pi * b)) * (30 + 8 * (i % 3))
                squash = 1 + 0.05 * math.cos(2 * math.pi * b)
                k = int(round(2 * math.sin(2 * math.pi * ((t - 18.0) / 2.0 + i * 0.2))))
                spin = 18.6 + 0.4 * i
                if spin <= t < spin + 0.5:
                    k += int(24 * (t - spin) / 0.5)
                if t >= 22.0:
                    p = min(1.0, (t - 22.0 - 0.04 * i) / 0.6)
                    lift += max(0.0, math.sin(math.pi * p)) * 110
            else:
                lift = abs(math.sin((t - t0) * 5)) * 10
        actors.append((depth, name, k, x, lift, scale, squash, rev))
        if t >= 18.0 and i % 2 == 0:
            actors.append((-1, "NOTES", x, depth, lift, [18.0 + i * 0.2 + j for j in range(4)]))
    if 18.0 <= t:
        pass
    heads = {}
    for a in sorted([a for a in actors if a[0] >= 0], key=lambda a: -a[0]):
        _, name, k, x, lift, scale, squash, rev = a
        heads[name] = put(im, look, name, k, x, _, lift, scale, squash, rev)
    d = ImageDraw.Draw(im)
    for a in actors:
        if a[1] == "NOTES":
            hx, hy_ = feet(look, a[2], a[3])[0], feet(look, a[2], a[3])[1] - a[4] - look.near * feet(look, a[2], a[3])[2] * 0.55
            notes_from(d, hx, hy_, t, a[5], int(W / 48) if W > H else int(W / 36))
        elif a[1] == "BUBBLE" and "DUCKY" in heads:
            hx, hy_ = heads["DUCKY"]
            bubble(d, look, hx + 20, hy_ - 10, "COME ON IN!", sc)
    if 18.3 <= t < 23.0:                 # WELCOME TO RAINBOW WAVE
        lines = ("WELCOME TO RAINBOW WAVE!",) if W > H else ("WELCOME TO", "RAINBOW WAVE!")
        sc2 = 12 if W > H else 9
        a = min(1.0, (t - 18.3) / 0.3)
        for n, line in enumerate(lines):
            kid(d, (W - kid_w(line, sc2)) // 2, int(H * 0.07) + n * sc2 * 10 - int((1 - a) * 40), line, sc2, COLS,
                lambda i: int(sc2 * 0.8 * math.sin(t * 5 + i * 0.5)))
    im = flash(im, max(0.0, 1 - (t - 7.0) / 0.4) if t < 7.4 else 0)
    return im


def wipe(intro, tour, t):
    """23 to 24 s: a band of rainbow waves sweeps down, the tour behind it"""
    W, H = intro.size
    p = (t - 23.0) / 1.0
    out = intro.copy()
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    edge = -0.15 * H + 1.3 * H * p
    pts = [(x, edge + 30 * math.sin(x / 160 + t * 3)) for x in range(-10, W + 20, 20)]
    md.polygon([(-10, -10), (W + 20, -10)] + pts[::-1], fill=255)
    out.paste(tour, (0, 0), mask)
    d = ImageDraw.Draw(out)
    for j, col in enumerate(COLS):
        band = [(x, y + 14 * j + 8) for x, y in pts]
        d.line(band, fill=col, width=14, joint="curve")
    return out


def frame(t, look, tour_first=None):
    if t < 7.0:
        return world2d(t, look)
    im = world3d(min(t, 23.0), look)
    if t >= 23.0 and tour_first is not None:
        return wipe(im, tour_first, t)
    return im
