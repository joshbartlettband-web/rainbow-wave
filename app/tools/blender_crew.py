#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the rest of the crew modelled by hand in Blender, after their Rainbow mode icons (a try).

blender_friends.py has the first fourteen and the tools (blob, rod, box, ring, eye, eye_white, painted, smile); these
are the other 88, in PRESET's order, built the same way from those parts. Each is faithful to its icon: its shape,
its colours (the icon's own, from crew_art.h) and its eyes as the icon draws them, black with a glint, or with whites
where the icon has whites. The screen's coordinates: x to the right, y up (the slices run from 0.66 down to -0.78), z
toward you.
"""
import math

import numpy as np

from blender_friends import (BLACK, BLUE, BROWN, CREAM, DBLUE, DGREEN, DPURPLE, GREEN, INK, LILAC,
                             LIGHTPINK, LIME, MIDBROWN, ORANGE, PINK, PURPLE, RED, ROSE, RUST, SILVER, SKY, TAN,
                             TEAL, WHITE, YELLOW, AMBER, GOLD, blob, box, duck_shape, eye, eye_white, eyes, painted,
                             ring, rod, smile, unit, B, finish, place, sing_at, as_eye, glows)
import bpy

# more of the icons' colours
HOTPINK, BERRY, CRIMSON, NAVY, LBLUE = (222, 93, 164), (172, 24, 49), (172, 24, 49), (24, 36, 90), (98, 161, 238)
SLATE, PALE, DARK = (98, 97, 123), (205, 214, 238), (24, 20, 32)


def whites(cs, r, pupil, spread=0.2, up=0.0):
    """a pair of eyes with whites facing you, each looking a little outward"""
    out = []
    for c in cs:
        out += eye_white(c, r, (np.sign(c[0]) * spread, up, 1.0), pupil)
    return out


def mouth(c, w, h, colour=INK, tongue=ROSE, teeth=0):
    """an open mouth on a face toward you: a dark half-moon, a tongue at its bottom, and teeth hanging from its top"""
    x, y, z = c
    sing_at((x, y + h * 0.4, z), w)
    parts = [blob((x, y, z), (w, h, 0.05), colour)]
    if tongue:
        parts.append(blob((x, y - h * 0.45, z + 0.02), (w * 0.55, h * 0.4, 0.04), tongue))
    for k in range(teeth):
        tx = x + (k - (teeth - 1) / 2) * w * 0.55
        parts.append(box((tx, y + h * 0.62, z + 0.03), (w * 0.14, h * 0.28, 0.025), 0.01, WHITE))
    return parts


def iris(c, r, gaze, pupil, colour, white=WHITE):
    """an eye with a white and a coloured pupil (Robot's blue, Owl's cream rim): like eye_white, any colours"""
    g, c = unit(gaze), np.array(c, float)
    side = unit(np.cross([0, 1, 0], g)) if abs(g[1]) < 0.9 else np.array([1.0, 0, 0])
    up = unit(np.cross(g, side))
    pc = c + g * (r - pupil * 0.6)
    hi = unit(g + 0.55 * up - 0.45 * side)
    return as_eye([blob(tuple(c), (r, r, r), white), blob(tuple(pc), (pupil,) * 3, colour, rough=0.08),
                   blob(tuple(pc + hi * (pupil * 0.95)), (pupil * 0.3,) * 3, WHITE)], g)


def prism(c, r, depth, colour, ang=0.0, sides=3, to=(0, 0, 1)):
    """a flat polygon slab (a triangle, by default) at c, its face along `to`, turned by ang in its own plane (at
    0, with `to` toward you, a corner points up)"""
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=r, radius2=r, depth=depth, location=B(*c),
                                    rotation=(0, 0, ang))
    o = bpy.context.object
    bpy.ops.object.transform_apply(rotation=True)
    place(o, to=to)
    return finish(o, colour, None, 0.45)


def cross(c, r, colour=INK):
    """a little x for an eye (Rainbow's clouds)"""
    x, y, z = c
    return [rod((x - r, y - r, z), (x + r, y + r, z), r * 0.3, colour), rod((x - r, y + r, z), (x + r, y - r, z), r * 0.3, colour)]


def cheeks(xs, y, z, colour=PINK, r=0.07):
    return [blob((x, y, z), (r, r * 0.6, 0.035), colour) for x in xs]


# ------------------------------------------------------------- 14..25 ---
def pinkducky():
    """Pink Ducky: Ducky's shape in pink, with a red bow"""
    parts, hc, hr = duck_shape(painted(PINK, (lambda x, y, z: y < -0.60, HOTPINK)), HOTPINK, ORANGE, RUST, ROSE)
    for s in (1, -1):
        parts.append(blob((-0.24 + s * 0.11, 0.56, 0), (0.10, 0.07, 0.05), RED, axis=(0, 0, 1), ang=-s * 0.35))
    parts.append(blob((-0.24, 0.56, 0), (0.05, 0.05, 0.05), RED))
    return parts


def giraffe():
    """Giraffe: a long spotted neck, a head looking left that runs into a tan muzzle, little horns"""
    spots = painted(YELLOW, (lambda x, y, z: math.sin(y * 17 + 1) * math.sin(x * 14 + z * 9) > 0.55, MIDBROWN))
    parts = [rod((0.18, -0.80, 0), (0.12, 0.18, 0), 0.19, spots, r2=0.16),
             blob((-0.08, 0.30, 0), (0.40, 0.22, 0.22), spots),
             blob((-0.40, 0.24, 0), (0.19, 0.15, 0.16), painted(TAN, (smile(-0.47, 0.17, 0.08, 0.06), INK))),
             rod((0.34, -0.70, -0.02), (0.28, 0.20, -0.02), 0.05, MIDBROWN)]                # the mane
    for k in range(7):                                                                       # its tufts
        t = k / 6
        parts.append(blob((0.35 - 0.07 * t, -0.62 + 0.80 * t, -0.02), (0.07, 0.06, 0.05), MIDBROWN))
    for s in (1, -1):
        parts.append(blob((-0.54, 0.27, s * 0.07), (0.03, 0.025, 0.03), MIDBROWN))           # nostrils
        parts.append(rod((0.0, 0.46, s * 0.08), (0.02, 0.62, s * 0.1), 0.03, MIDBROWN))      # the horns
        parts.append(blob((0.02, 0.64, s * 0.1), (0.055, 0.055, 0.055), BROWN))
        parts.append(blob((0.22, 0.42, s * 0.12), (0.12, 0.05, 0.05), AMBER, axis=(0, 0, 1), ang=0.5))   # the ears
        parts += eye_white((-0.10, 0.36, s * 0.15), 0.08, (-0.3, 0.05, s * 0.9), 0.05)
    return parts


def goo_shape(body, light, cheek):
    """Goo and Goobert: one soft blob on four little legs, a big open smile set into the face"""
    parts = [blob((0, -0.02, 0), (0.60, 0.58, 0.48), painted(body, (lambda x, y, z: x < -0.25 and y > 0.3, light)))]
    for x in (-0.40, -0.14, 0.14, 0.40):
        parts.append(blob((x, -0.58, 0.05), (0.11, 0.16, 0.11), body))
    parts += mouth((0, -0.20, 0.42), 0.23, 0.13)
    parts += cheeks((-0.40, 0.40), -0.06, 0.34, cheek)
    parts += eyes([(-0.22, 0.12, 0.38), (0.22, 0.12, 0.38)], 0.13)
    return parts


def goo():
    """Goo: drips running down its front"""
    parts = goo_shape(PINK, LIGHTPINK, ROSE)
    for x, y, h in ((-0.42, -0.30, 0.13), (0.30, -0.36, 0.10), (0.05, -0.48, 0.08)):
        z = 0.48 * math.sqrt(max(0.0, 1 - (x / 0.60) ** 2 - ((y + 0.02) / 0.58) ** 2)) - 0.03
        parts.append(blob((x, y, z), (0.06, h, 0.06), PINK))
        parts.append(blob((x, y - h, z + 0.01), (0.075, 0.075, 0.07), PINK))
    return parts


def goobert():
    """Goobert: a shiny bubble on top, as its icon has"""
    parts = goo_shape(LBLUE, SKY, PINK)
    parts += [blob((-0.20, 0.56, 0.05), (0.15, 0.15, 0.15), SKY), blob((0.06, 0.62, 0.0), (0.08, 0.08, 0.08), SKY)]
    return parts


def spottypup():
    """Spotty Pup: a white pup's face, floppy brown ears, a tan patch round one eye, a pink tongue"""
    face = painted(WHITE, (lambda x, y, z: ((x - 0.22) / 0.2) ** 2 + ((y - 0.08) / 0.18) ** 2 < 1 and z > 0, TAN),
                   (lambda x, y, z: z > 0.25 and y < -0.22 and abs(abs(x) - 0.24) < 0.03 and abs(y + 0.3) < 0.03, BROWN))
    parts = [blob((0, 0.0, 0), (0.60, 0.52, 0.45), face),
             blob((0, -0.26, 0.28), (0.30, 0.20, 0.18), painted(CREAM, (smile(0, -0.34, 0.4, 0.1), INK))),
             blob((0, -0.13, 0.46), (0.09, 0.06, 0.05), BLACK, rough=0.15),
             blob((0, -0.46, 0.33), (0.07, 0.09, 0.04), ROSE)]
    for s in (1, -1):
        parts.append(blob((s * 0.62, 0.02, -0.02), (0.15, 0.36, 0.14), MIDBROWN, axis=(0, 0, 1), ang=s * 0.25))
    parts += [ring((0, -0.50, -0.02), 0.34, 0.05, RED), blob((0, -0.58, 0.36), (0.06, 0.07, 0.03), GOLD)]   # its collar
    parts += eyes([(-0.22, 0.08, 0.38), (0.22, 0.08, 0.38)], 0.10)
    return parts


def fuzzy():
    """Fuzzy: a red fuzzball, one big eye, two horns, a wide toothy grin"""
    fur = painted(RED, (lambda x, y, z: y < -0.45 or (z < 0 and math.sin(x * 25) * math.sin(y * 25) > 0.6), BERRY))
    parts = [blob((0, -0.05, 0), (0.56, 0.54, 0.48), fur)]
    for k in range(12):                                          # the fuzz round its edge
        a = 2 * math.pi * k / 12
        parts.append(blob((0.58 * math.cos(a), -0.05 + 0.55 * math.sin(a), -0.05), (0.13, 0.13, 0.13), fur))
    for s in (1, -1):
        parts.append(rod((s * 0.26, 0.38, 0), (s * 0.36, 0.66, 0), 0.10, CREAM, r2=0.01))
    parts += eye_white((0, 0.12, 0.36), 0.20, (0, 0.05, 1), 0.11)
    parts += mouth((0, -0.28, 0.40), 0.24, 0.12, DARK, tongue=None, teeth=3)
    parts += cheeks((-0.36, 0.36), -0.12, 0.38)
    return parts


def bigblue():
    """Big Blue: a round blue monster with a dark tuft, cream horns, a light belly, two teeth"""
    body = painted(LBLUE, (lambda x, y, z: y < -0.38 and z > 0, SKY), (lambda x, y, z: y > 0.30, NAVY))
    parts = [blob((0, -0.08, 0), (0.58, 0.62, 0.50), body)]
    for x in (-0.2, 0.0, 0.2):
        parts.append(rod((x * 0.8, 0.38, 0.05), (x, 0.60, 0.1), 0.08, NAVY, r2=0.01))
    for s in (1, -1):
        parts.append(rod((s * 0.34, 0.36, 0), (s * 0.62, 0.66, 0), 0.10, CREAM, r2=0.01))
    parts += whites([(-0.20, 0.08, 0.45), (0.20, 0.08, 0.45)], 0.13, 0.08)
    parts += mouth((0, -0.20, 0.45), 0.20, 0.13, NAVY, tongue=None, teeth=2)
    return parts


def scissors():
    """Scissors: pink finger rings and silver blades crossed in a V"""
    parts = [ring((-0.42, 0.30, 0), 0.20, 0.07, ROSE, to=(0, 0, 1)), ring((-0.42, -0.36, 0), 0.20, 0.07, ROSE, to=(0, 0, 1)),
             rod((-0.24, 0.20, 0), (0.0, 0.0, 0), 0.06, ROSE), rod((-0.24, -0.26, 0), (0.0, -0.06, 0), 0.06, ROSE),
             rod((0.0, 0.0, 0.03), (0.78, 0.58, 0.03), 0.06, PALE, r2=0.015),
             rod((0.0, -0.06, -0.03), (0.78, -0.66, -0.03), 0.06, PALE, r2=0.015),
             rod((0.0, -0.03, -0.09), (0.0, -0.03, 0.09), 0.06, SLATE)]
    return parts


def ghost():
    """Ghost: a tall white sheet with a scalloped hem, little arms, a curl of tail, an open "oo" mouth"""
    sheet = painted(WHITE, (lambda x, y, z: y < -0.50 or x > 0.40, PALE))
    parts = [blob((-0.06, -0.04, 0), (0.44, 0.64, 0.38), sheet),
             blob((0.34, -0.56, -0.06), (0.30, 0.11, 0.18), sheet, axis=(0, 0, 1), ang=0.25)]   # the tail
    for k in range(8):                                           # the hem, in scallops all round
        a = 2 * math.pi * k / 8
        parts.append(blob((-0.06 + 0.30 * math.cos(a), -0.60, 0.25 * math.sin(a)), (0.14, 0.12, 0.14), sheet))
    for s in (1, -1):
        parts.append(blob((-0.06 + s * 0.46, -0.06, 0), (0.15, 0.09, 0.11), sheet, axis=(0, 0, 1), ang=-s * 0.5))
    parts += eyes([(-0.22, 0.14, 0.33), (0.10, 0.14, 0.34)], 0.09)
    parts += [blob((-0.06, -0.14, 0.34), (0.07, 0.08, 0.04), INK), blob((-0.06, -0.14, 0.37), (0.05, 0.06, 0.03), RED)]
    parts += cheeks((-0.36, 0.24), -0.02, 0.32)
    sing_at((-0.06, -0.10, 0.34), 0.08)                          # (its mouth, to sing with)
    return parts


def spider():
    """Spider: a round purple spider on its thread, eight bent legs, big eyes with whites"""
    body = painted(PURPLE, (lambda x, y, z: y > 0.05 and x < 0.1, LILAC), (lambda x, y, z: y < -0.45, DPURPLE))
    parts = [blob((0, -0.20, 0), (0.42, 0.40, 0.38), body), rod((0, 0.18, 0), (0, 0.66, 0), 0.012, PALE)]
    for s in (1, -1):
        for k in range(4):
            ky = 0.0 - 0.17 * k
            knee = (s * (0.60 + 0.04 * k), ky + 0.22, 0.02 * (k - 1.5))
            foot = (s * (0.80 + 0.02 * k), ky - 0.28, 0.06 * (k - 1.5))
            parts.append(rod((s * 0.30, -0.15 - 0.08 * k, 0), knee, 0.025, DPURPLE))
            parts.append(rod(knee, foot, 0.025, DPURPLE))
    parts += whites([(-0.15, -0.10, 0.32), (0.15, -0.10, 0.32)], 0.11, 0.07)
    parts += cheeks((-0.28, 0.28), -0.30, 0.30)
    parts.append(blob((0, -0.36, 0.35), (0.07, 0.02, 0.03), INK))
    sing_at((0, -0.34, 0.33), 0.08)                          # (its mouth, to sing with)
    return parts


def butterfly():
    """Butterfly: purple upper wings with lilac spots, pink lower wings with yellow dots, a brown body"""
    def upper(s):
        return lambda x, y, z: LILAC if ((x - s * 0.46) / 0.2) ** 2 + ((y - 0.25) / 0.2) ** 2 < 1 else PURPLE

    def lower(s):
        return lambda x, y, z: YELLOW if ((x - s * 0.36) / 0.09) ** 2 + ((y + 0.42) / 0.09) ** 2 < 1 else ROSE
    parts = [blob((0, -0.16, 0.05), (0.07, 0.56, 0.07), BROWN), blob((0, 0.38, 0.05), (0.09, 0.08, 0.08), BROWN)]
    for s in (1, -1):
        # (the wings a hair apart from the body: one piece each, so the screen keeps each one's shape; joined to the
        # body they were one long thin piece, its ends lost)
        parts.append(blob((s * 0.48, 0.22, -0.02), (0.38, 0.34, 0.06), upper(s), axis=(0, 0, 1), ang=-s * 0.2))
        parts.append(blob((s * 0.38, -0.42, -0.02), (0.28, 0.24, 0.06), lower(s)))
        parts.append(rod((s * 0.03, 0.44, 0.05), (s * 0.22, 0.60, 0.05), 0.014, BROWN))
        parts.append(blob((s * 0.24, 0.62, 0.05), (0.05, 0.05, 0.05), ROSE))
        parts.append(blob((s * 0.035, 0.40, 0.12), (0.022, 0.022, 0.02), WHITE))
    return parts


def frog():
    """Frog: a round green frog, eyes on top with whites, a lime belly, dark green feet"""
    body = painted(GREEN, (lambda x, y, z: z > 0.15 and y < -0.12 and (x / 0.4) ** 2 + ((y + 0.38) / 0.28) ** 2 < 1, LIME))
    parts = [blob((0, -0.25, 0), (0.62, 0.44, 0.46), body)]
    for s in (1, -1):
        parts.append(blob((s * 0.30, 0.20, 0.08), (0.24, 0.22, 0.20), GREEN))
        parts += eye_white((s * 0.30, 0.22, 0.20), 0.15, (s * 0.15, 0, 1), 0.08)
        parts.append(blob((s * 0.48, -0.70, 0.12), (0.18, 0.06, 0.16), DGREEN))
    parts += cheeks((-0.45, 0.45), -0.12, 0.36)
    parts.append(rod((-0.30, -0.10, 0.42), (0.30, -0.10, 0.42), 0.015, INK))
    sing_at((0, -0.08, 0.40), 0.22)                          # (its mouth, to sing with)
    return parts


# ------------------------------------------------------------- 26..37 ---
def robot():
    """Robot: a grey head with a sky-blue screen for a face, blue eyes, coloured buttons, a pink heart light"""
    screen = painted(SKY, *[(lambda x, y, z, x0=x0: z > 0.2 and abs(x - x0) < 0.045 and abs(y + 0.02) < 0.045, col)
                            for x0, col in ((-0.24, RED), (-0.12, YELLOW), (0.0, GREEN), (0.12, BLUE), (0.24, PURPLE))])
    parts = [box((0, 0.10, 0), (0.48, 0.38, 0.30), 0.07, SILVER), box((0, 0.10, 0.22), (0.38, 0.29, 0.10), 0.04, screen),
             box((0, -0.55, 0), (0.30, 0.20, 0.24), 0.05, PALE), rod((0, -0.36, 0), (0, -0.28, 0), 0.22, SLATE),
             blob((0, -0.55, 0.24), (0.08, 0.08, 0.04), ROSE), rod((0, 0.48, 0), (0, 0.58, 0), 0.03, SLATE),
             blob((0, 0.62, 0), (0.08, 0.06, 0.06), RED)]
    for s in (1, -1):
        parts.append(box((s * 0.52, 0.10, 0), (0.05, 0.16, 0.16), 0.02, SLATE))
        parts += iris((s * 0.17, 0.20, 0.30), 0.09, (s * 0.1, 0, 1), 0.06, BLUE)
    sing_at((0, 0.075, 0.32), 0.08)                          # (its mouth, on the screen between eyes and buttons)
    return parts


def rainbow():
    """Rainbow: a thick rainbow arch on two smiling clouds"""
    bands = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE]

    def arch(x, y, z):
        r = math.hypot(x, y + 0.30)
        return bands[min(5, max(0, int((0.80 - r) / 0.075)))]
    parts = []
    for k in range(25):                                          # the arch, as a run of balls
        a = math.pi * k / 24
        parts.append(blob((0.57 * math.cos(a), -0.30 + 0.57 * math.sin(a), 0), (0.24, 0.24, 0.14), arch))
    for s in (1, -1):
        for dx, dy, r in ((0, -0.48, 0.18), (-0.15, -0.55, 0.14), (0.15, -0.55, 0.14), (0, -0.36, 0.13)):
            parts.append(blob((s * 0.57 + dx, dy, 0.04), (r, r, r * 0.9), WHITE))
        parts += cross((s * 0.57 - 0.07, -0.46, 0.20), 0.03) + cross((s * 0.57 + 0.07, -0.46, 0.20), 0.03)
        parts.append(blob((s * 0.57, -0.55, 0.19), (0.025, 0.02, 0.02), ROSE))
    sing_at((0.57, -0.53, 0.19), 0.04)
    sing_at((-0.57, -0.53, 0.19), 0.04)                          # (its mouth, to sing with)
    return parts


def princessducky():
    """Princess Ducky: Ducky's shape in lilac, a golden crown with red and blue gems"""
    lav = (205, 165, 255)
    parts, hc, hr = duck_shape(painted(lav, (lambda x, y, z: y < -0.60, PURPLE)), PURPLE, ORANGE, RUST, PINK)
    parts.append(rod((-0.24, 0.50, 0), (-0.24, 0.60, 0), 0.15, (255, 178, 24), r2=0.17))
    for k in range(5):
        a = 2 * math.pi * k / 5
        parts.append(rod((-0.24 + 0.15 * math.cos(a), 0.58, 0.15 * math.sin(a)),
                         (-0.24 + 0.16 * math.cos(a), 0.70, 0.16 * math.sin(a)), 0.035, (255, 178, 24), r2=0.005))
    parts += [blob((-0.40, 0.56, 0), (0.035, 0.035, 0.03), RED), blob((-0.34, 0.56, 0.12), (0.03, 0.03, 0.03), SKY),
              blob((-0.34, 0.56, -0.12), (0.03, 0.03, 0.03), SKY)]
    return parts


def fox():
    """Fox: an orange fox's face, pointed ears, a white snout coming forward to a black nose, white cheek ruffs"""
    parts = [blob((0, 0.06, 0), (0.56, 0.44, 0.42), ORANGE),
             rod((0, -0.06, 0.14), (0, -0.30, 0.42), 0.22, WHITE, r2=0.08),            # the snout
             blob((0, -0.32, 0.45), (0.08, 0.06, 0.05), BLACK, rough=0.15)]
    for s in (1, -1):
        parts.append(rod((s * 0.36, 0.30, 0), (s * 0.60, 0.70, 0), 0.20, ORANGE, r2=0.01))
        parts.append(rod((s * 0.37, 0.34, 0.08), (s * 0.55, 0.64, 0.06), 0.09, RUST, r2=0.01))
        parts.append(blob((s * 0.30, -0.16, 0.16), (0.20, 0.14, 0.18), WHITE))           # the cheek ruffs, tucked in
        parts += eye_white((s * 0.22, 0.12, 0.34), 0.10, (s * 0.2, 0, 1), 0.065)
    parts += [blob((0.42, -0.42, -0.36), (0.16, 0.30, 0.15), ORANGE, axis=(0, 0, 1), ang=-0.6),   # the tail, behind
              blob((0.62, -0.18, -0.42), (0.11, 0.13, 0.11), WHITE)]
    sing_at((0, -0.40, 0.43), 0.07, n=(0, -0.6, 0.8))        # (its mouth, just under the nose on the snout's end)
    return parts


def chick():
    """Chick: a yellow chick hatching from a cream egg with a zigzag rim, little wings, a tuft, an orange beak"""
    shell = painted(CREAM, (lambda x, y, z: z > 0.3 and abs(abs(x) - 0.22) < 0.05 and abs(y + 0.50) < 0.03, TAN))
    parts = [blob((0, -0.46, 0), (0.50, 0.34, 0.44), shell), blob((0, 0.12, 0), (0.46, 0.42, 0.38), YELLOW)]
    for k in range(14):                                          # the broken rim, all round
        a = 2 * math.pi * k / 14
        parts.append(rod((0.40 * math.cos(a), -0.26, 0.35 * math.sin(a)),
                         (0.42 * math.cos(a), -0.12 if k % 2 else -0.18, 0.37 * math.sin(a)), 0.07, CREAM, r2=0.01))
    for s in (1, -1):
        parts.append(blob((s * 0.46, 0.0, 0), (0.14, 0.20, 0.12), AMBER, axis=(0, 0, 1), ang=s * 0.6))
    parts += [rod((0, 0.48, 0), (-0.06, 0.66, 0), 0.05, YELLOW, r2=0.01), rod((0, 0.48, 0), (0.08, 0.64, 0), 0.04, YELLOW, r2=0.01),
              rod((0, -0.02, 0.34), (0, -0.04, 0.50), 0.07, ORANGE, r2=0.005)]
    parts += whites([(-0.18, 0.12, 0.31), (0.18, 0.12, 0.31)], 0.10, 0.065)
    parts += cheeks((-0.32, 0.32), -0.04, 0.29)
    sing_at((0, -0.03, 0.46), 0.06, front=0.0)                          # (its mouth, to sing with)
    return parts


def pumpkin():
    """Pumpkin: a ribbed orange pumpkin, a jack-o'-lantern face cut in yellow, a green stem and leaf"""
    def tri(cx, cy, w, h):
        return lambda x, y, z: z > 0.25 and abs(y - cy) < h and abs(x - cx) < w * (cy + h - y) / (2 * h)

    def grin(x, y, z):
        if z < 0.25 or abs(x) > 0.34:
            return False
        lo, hi = -0.38 + 0.9 * x * x, -0.20 + 0.5 * x * x
        tooth = abs(abs(x) - 0.12) < 0.04 and y > hi - 0.07
        return lo < y < hi and not tooth
    cut = lambda x, y, z: tri(-0.22, 0.08, 0.12, 0.09)(x, y, z) or tri(0.22, 0.08, 0.12, 0.09)(x, y, z) or grin(x, y, z)
    face = painted(ORANGE, (cut, AMBER), (lambda x, y, z: math.sin(math.atan2(x, z) * 8) > 0.85, RUST))
    candle = lambda x, y, z: (255, 244, 140) if cut(x, y, z) else None   # (lit while it sings, flickering)
    parts = []
    for k in range(8):                                           # the ribs
        a = 2 * math.pi * k / 8
        parts.append(glows(blob((0.30 * math.sin(a), -0.18, 0.30 * math.cos(a)), (0.36, 0.44, 0.36), face), candle))
    parts += [glows(blob((0, -0.18, 0), (0.62, 0.46, 0.54), face), candle), rod((0, 0.24, 0), (-0.04, 0.54, 0), 0.07, DGREEN),
              blob((0.18, 0.46, 0), (0.15, 0.07, 0.04), GREEN, axis=(0, 0, 1), ang=0.2)]
    return parts


def bunny():
    """Bunny: a white bunny's face, tall ears lined pink, a pink nose, two front teeth"""
    parts = [blob((0, -0.20, 0), (0.50, 0.44, 0.42), painted(WHITE, (smile(0, -0.38, 0.35, 0.08), INK), (lambda x, y, z: y < -0.5, PALE))),
             blob((0, -0.28, 0.40), (0.07, 0.05, 0.04), ROSE), box((0, -0.47, 0.37), (0.05, 0.05, 0.02), 0.01, WHITE)]
    for s in (1, -1):
        parts.append(blob((s * 0.20, 0.36, -0.02), (0.11, 0.32, 0.09), WHITE))
        parts.append(blob((s * 0.20, 0.36, 0.05), (0.055, 0.25, 0.04), LIGHTPINK))
        parts += eye((s * 0.22, -0.10, 0.34), 0.10, (s * 0.25, 0.05, 1))
    parts += cheeks((-0.34, 0.34), -0.30, 0.30)
    return parts


def panda():
    """Panda: a white face, black ears and eye patches, eyes with whites, a black nose"""
    parts = [blob((0, -0.08, 0), (0.60, 0.52, 0.46), painted(WHITE, (smile(0, -0.36, 0.3, 0.08), INK)))]
    for s in (1, -1):
        parts.append(blob((s * 0.50, 0.40, -0.05), (0.18, 0.18, 0.14), BLACK))
        parts.append(blob((s * 0.24, 0.0, 0.37), (0.21, 0.17, 0.08), BLACK, axis=(0, 0, 1), ang=s * 0.4))
        parts += eye_white((s * 0.24, 0.01, 0.43), 0.075, (s * 0.1, 0, 1), 0.05)
    parts.append(blob((0, -0.22, 0.44), (0.09, 0.06, 0.05), BLACK, rough=0.15))
    parts += cheeks((-0.42, 0.42), -0.22, 0.34)
    parts += [rod((0.10, -0.42, 0.34), (0.62, -0.10, 0.36), 0.035, GREEN),        # a bamboo sprig to chew
              ring((0.36, -0.26, 0.35), 0.035, 0.012, DGREEN, to=(0.85, 0.53, 0)),
              blob((0.66, -0.02, 0.36), (0.12, 0.04, 0.03), LIME, axis=(0, 0, 1), ang=0.9),
              blob((0.58, -0.08, 0.40), (0.10, 0.035, 0.03), LIME, axis=(0, 0, 1), ang=0.2)]
    return parts


def penguin():
    """Penguin: a navy penguin, a white face and belly, an orange beak and feet, flippers"""
    body = painted(NAVY, (lambda x, y, z: z > 0.12 and (x / 0.36) ** 2 + ((y + 0.2) / 0.62) ** 2 < 1, WHITE))
    parts = [blob((0, -0.10, 0), (0.48, 0.66, 0.42), body),
             rod((0, 0.10, 0.40), (0, 0.06, 0.54), 0.07, ORANGE, r2=0.005)]
    for s in (1, -1):
        parts.append(blob((s * 0.50, -0.15, 0), (0.12, 0.38, 0.14), NAVY, axis=(0, 0, 1), ang=s * 0.3))
        parts.append(blob((s * 0.20, -0.76, 0.12), (0.16, 0.05, 0.14), ORANGE))
        parts += eye((s * 0.16, 0.22, 0.36), 0.08, (s * 0.25, 0.05, 1))
    parts += cheeks((-0.30, 0.30), 0.06, 0.34)
    sing_at((0, 0.08, 0.50), 0.06, front=0.0)                          # (its mouth, to sing with)
    return parts


def owl():
    """Owl: a brown owl with ear tufts, big cream eye discs, an orange beak, a tan belly with little Vs"""
    belly = painted((230, 178, 115), (lambda x, y, z: math.sin(x * 18) > 0.5 and math.sin(y * 16) > 0.85, MIDBROWN))
    parts = [blob((0, -0.10, 0), (0.56, 0.66, 0.46), MIDBROWN), blob((0, -0.32, 0.20), (0.36, 0.40, 0.28), belly),
             rod((0, 0.05, 0.42), (0, -0.04, 0.50), 0.05, ORANGE, r2=0.005)]
    for s in (1, -1):
        parts.append(rod((s * 0.34, 0.40, 0), (s * 0.48, 0.68, 0), 0.13, MIDBROWN, r2=0.01))
        parts.append(blob((s * 0.48, -0.25, 0.05), (0.14, 0.40, 0.22), BROWN))
        parts.append(blob((s * 0.22, 0.16, 0.38), (0.23, 0.23, 0.08), CREAM))      # the big cream eye discs
        parts += iris((s * 0.22, 0.16, 0.36), 0.13, (s * 0.1, 0, 1), 0.10, BLACK, white=CREAM)
    sing_at((0, 0.0, 0.46), 0.05, front=0.0)                          # (its mouth, to sing with)
    return parts


def bee():
    """Bee: a round striped bee, its head at the front end with a happy face, light blue wings, a stinger"""
    stripes = painted(YELLOW, (lambda x, y, z: x > -0.12 and math.sin((x + 0.05) * 15) > 0.3, BLACK))
    parts = [blob((0.14, -0.25, 0), (0.54, 0.44, 0.42), stripes),
             blob((-0.40, -0.22, 0.06), (0.32, 0.30, 0.30), YELLOW),
             rod((0.66, -0.25, 0), (0.86, -0.25, 0), 0.05, BLACK, r2=0.005)]
    for x in (-0.02, 0.32):
        parts.append(blob((x, 0.36, -0.10), (0.18, 0.20, 0.04), SKY, axis=(0, 0, 1), ang=0.2 if x > 0 else -0.2))
    parts += whites([(-0.50, -0.14, 0.30), (-0.28, -0.14, 0.32)], 0.08, 0.05)
    parts += cheeks((-0.60,), -0.30, 0.26)
    parts.append(blob((-0.40, -0.34, 0.35), (0.05, 0.015, 0.02), INK))
    sing_at((-0.40, -0.32, 0.34), 0.07)                          # (its mouth, to sing with)
    return parts


def ladybug():
    """Ladybug: a red shell with black spots and a centre line, a black head with eyes with whites, antennae"""
    def shell(x, y, z):
        if abs(x) < 0.025 and z > 0:
            return BLACK
        for sx, sy in ((0.22, -0.05), (0.40, -0.30), (0.20, -0.55), (0.42, -0.62), (0.0, -0.72)):
            if (abs(x) - sx) ** 2 + (y - sy) ** 2 < 0.012:
                return BLACK
        return RED if y > -0.62 else BERRY
    parts = [blob((0, -0.32, 0), (0.56, 0.48, 0.42), shell), blob((0, 0.24, 0.05), (0.36, 0.26, 0.28), BLACK)]
    for s in (1, -1):
        parts.append(rod((s * 0.18, 0.44, 0), (s * 0.30, 0.62, 0), 0.02, BLACK))
        parts.append(blob((s * 0.31, 0.64, 0), (0.06, 0.06, 0.06), BLACK))
        parts += eye_white((s * 0.13, 0.26, 0.26), 0.10, (s * 0.15, 0, 1), 0.06)
    return parts


# ------------------------------------------------------------- 38..61 ---
LAV, OLIVE, PEACH, LEAF = (205, 165, 255), (115, 182, 41), (230, 178, 115), (213, 255, 172)


def dino():
    """Dino: a green dino looking left, a toothy grin at the end of its snout, a lime belly, orange spikes"""
    body = painted(GREEN, (lambda x, y, z: z > 0.15 and ((x + 0.02) / 0.28) ** 2 + ((y + 0.32) / 0.28) ** 2 < 1, LIME))
    parts = [blob((0.02, -0.28, 0), (0.44, 0.44, 0.38), body), blob((-0.12, 0.22, 0), (0.42, 0.36, 0.34), GREEN),
             blob((0.50, -0.55, 0), (0.34, 0.12, 0.14), DGREEN, axis=(0, 0, 1), ang=-0.4),
             blob((-0.40, 0.06, 0.10), (0.22, 0.11, 0.16), DARK)]                          # the mouth, set in
    for x in (-0.50, -0.38, -0.26):                              # its teeth
        parts.append(rod((x, 0.15, 0.25), (x, 0.05, 0.27), 0.04, WHITE, r2=0.005))
    for k, (x, y) in enumerate(((0.12, 0.58), (0.30, 0.42), (0.40, 0.22))):
        parts.append(rod((x - 0.08, y - 0.1, 0), (x + 0.06, y + 0.06, 0), 0.07, ORANGE, r2=0.005))
    for sz in (1, -1):
        parts.append(blob((-0.10, -0.70, sz * 0.18), (0.16, 0.08, 0.12), DGREEN))
        parts += eye_white((-0.22, 0.32, sz * 0.24), 0.12, (-0.4, 0.05, sz), 0.075)
    sing_at((-0.40, 0.10, 0.16), 0.18)                          # (its mouth, to sing with)
    return parts


def whale():
    """Whale: a blue whale looking left, a pale belly, a splash of a spout, a tail fin"""
    body = painted(BLUE, (lambda x, y, z: y < -0.28, SKY), (lambda x, y, z: y < -0.52, DBLUE))
    parts = [blob((-0.12, -0.25, 0), (0.62, 0.38, 0.38), body),
             rod((0.40, -0.25, 0), (0.70, -0.10, 0), 0.20, BLUE, r2=0.06),
             blob((0.80, -0.08, 0), (0.08, 0.26, 0.05), BLUE, axis=(0, 0, 1), ang=-0.2),
             rod((-0.12, 0.10, 0), (-0.12, 0.34, 0), 0.03, SKY)]
    for x, y in ((-0.24, 0.40), (0.0, 0.40), (-0.12, 0.48)):     # the spout's splash
        parts.append(blob((x, y, 0), (0.11, 0.08, 0.09), SKY))
    for s in (1, -1):
        parts += eye_white((-0.40, -0.10, s * 0.27), 0.10, (-0.3, 0.05, s * 1), 0.06)
        parts.append(blob((-0.32, -0.22, s * 0.32), (0.06, 0.04, 0.03), PINK))
        parts.append(blob((-0.12, -0.48, s * 0.30), (0.16, 0.05, 0.10), DBLUE, axis=(0, 0, 1), ang=0.3))
    sing_at((-0.66, -0.26, 0), 0.12, n=(-1, 0, 0), front=0.0)                          # (its mouth, to sing with)
    return parts


def octopus():
    """Octopus: a round purple head with a pale spot, eyes with whites, a smile, and its eight arms curling out
    beneath it in four pairs, side by side, as the icon's four bumps (eight apart were more than a slice can keep: the
    screen dropped two at a time)"""
    head = painted(PURPLE, (lambda x, y, z: ((x + 0.25) / 0.14) ** 2 + ((y - 0.40) / 0.10) ** 2 < 1, LAV),
                   (smile(0, -0.14, 0.3, 0.1), INK))
    parts = [blob((0, 0.08, 0), (0.48, 0.50, 0.44), head), blob((0, -0.32, 0), (0.40, 0.14, 0.36), PURPLE)]
    for k in range(8):
        a = 2 * math.pi * (k // 2 + 0.5) / 4 + (0.15 if k % 2 else -0.15)
        dx, dz = math.sin(a), math.cos(a)
        parts.append(rod((0.26 * dx, -0.30, 0.22 * dz), (0.58 * dx, -0.64, 0.48 * dz), 0.11, PURPLE, r2=0.08))
        parts.append(blob((0.64 * dx, -0.66, 0.53 * dz), (0.10, 0.08, 0.10), DPURPLE))
    parts += whites([(-0.18, 0.04, 0.38), (0.18, 0.04, 0.38)], 0.11, 0.07)
    parts += cheeks((-0.34, 0.34), -0.06, 0.34)
    return parts


def fish():
    """Fish: an orange clownfish looking left, white stripes, a tail and a top fin"""
    body = painted(ORANGE, (lambda x, y, z: abs(x - 0.05) < 0.06 or abs(x - 0.32) < 0.05, WHITE))
    parts = [blob((-0.05, -0.12, 0), (0.56, 0.38, 0.28), body),
             rod((0.45, -0.12, 0), (0.62, -0.12, 0), 0.10, ORANGE, r2=0.06),
             blob((0.74, -0.12, 0), (0.12, 0.30, 0.04), ORANGE),
             blob((0.10, 0.28, 0), (0.22, 0.14, 0.04), RUST, axis=(0, 0, 1), ang=-0.3)]
    for s in (1, -1):
        parts += eye_white((-0.36, 0.0, s * 0.18), 0.10, (-0.35, 0.05, s), 0.07)
        parts.append(blob((-0.34, -0.16, s * 0.20), (0.05, 0.04, 0.03), PINK))
    sing_at((-0.58, -0.14, 0), 0.06, n=(-1, 0, 0), front=0.0)                          # (its mouth, to sing with)
    return parts


def turtle():
    """Turtle: a green shell with dark plates and a lime rim, a head looking left, lime feet"""
    shell = painted(GREEN, (lambda x, y, z: math.sin(x * 11) * math.sin(z * 11 + 1) * math.sin((y + 0.1) * 9) > 0.15, DGREEN),
                    (lambda x, y, z: y < -0.34, OLIVE))
    parts = [blob((0.10, -0.25, 0), (0.56, 0.38, 0.46), shell), blob((0.10, -0.40, 0), (0.62, 0.06, 0.50), OLIVE),
             blob((-0.60, -0.10, 0), (0.27, 0.23, 0.22), GREEN)]
    for x in (-0.20, 0.40):
        for sz in (1, -1):
            parts.append(blob((x, -0.56, sz * 0.30), (0.12, 0.12, 0.12), LIME))
    for sz in (1, -1):
        parts += eye_white((-0.72, -0.02, sz * 0.13), 0.09, (-0.6, 0.05, sz), 0.05)
    parts.append(rod((-0.85, -0.17, -0.08), (-0.85, -0.17, 0.08), 0.010, INK))
    sing_at((-0.86, -0.16, 0), 0.08, n=(-1, 0, 0), front=0.0)                          # (its mouth, to sing with)
    return parts


VANILLA = (255, 230, 168)


def icecream():
    """Ice Cream: a waffle cone, a pink scoop, a cream scoop with a face, a cherry on top"""
    cone = painted(PEACH, (lambda x, y, z: math.sin((x + y) * 26) > 0.85 or math.sin((x - y) * 26) > 0.85, (189, 129, 65)))
    parts = [rod((0, -0.80, 0), (0, -0.12, 0), 0.0, cone, r2=0.30),
             blob((0, -0.10, 0), (0.42, 0.16, 0.38), LIGHTPINK)]
    for k in range(6):
        a = 2 * math.pi * k / 6
        parts.append(blob((0.36 * math.cos(a), -0.18, 0.32 * math.sin(a)), (0.10, 0.08, 0.10), LIGHTPINK))
    parts += [blob((0, 0.20, 0), (0.34, 0.30, 0.30), painted(VANILLA, (smile(0, 0.06, 0.25, 0.06), INK))),
              blob((0, 0.56, 0), (0.08, 0.08, 0.08), RED)]
    for x, y, col in ((0.12, 0.42, ROSE), (-0.20, 0.36, PINK), (0.24, 0.26, ROSE)):
        parts.append(blob((x, y, 0.22), (0.03, 0.012, 0.02), col, axis=(0, 0, 1), ang=0.5))
    parts += whites([(-0.12, 0.20, 0.25), (0.12, 0.20, 0.25)], 0.08, 0.05)
    parts += cheeks((-0.24, 0.24), 0.10, 0.22, r=0.04)
    return parts


def cupcake():
    """Cupcake: a blue striped wrapper with a face, pink frosting, sprinkles, a cherry"""
    wrap = painted(SKY, (lambda x, y, z: math.sin(math.atan2(x, z) * 9) > 0.6, LBLUE))
    parts = [rod((0, -0.78, 0), (0, -0.20, 0), 0.32, wrap, r2=0.40)]
    for y, r in ((-0.10, 0.48), (0.10, 0.38), (0.28, 0.24)):
        parts.append(blob((0, y, 0), (r, 0.14, r), painted(PINK, (lambda x, y, z: y < -0.16, HOTPINK),
                                                         (lambda x, y, z: math.sin(x * 37) * math.sin(z * 31 + y * 20) > 0.9, YELLOW))))
    parts.append(blob((0, 0.46, 0), (0.09, 0.09, 0.09), RED))
    parts += whites([(-0.14, -0.40, 0.33), (0.14, -0.40, 0.33)], 0.10, 0.065)
    parts.append(blob((0, -0.58, 0.36), (0.05, 0.015, 0.02), INK))
    sing_at((0, -0.56, 0.36), 0.07)                          # (its mouth, to sing with)
    return parts


def rocket():
    """Rocket: a white rocket, a red nose, a porthole, red fins, a flame"""
    body = painted(WHITE, (lambda x, y, z: x > 0.15, PALE))
    pilot = painted(PEACH, (lambda x, y, z: z > 0.24 and abs(abs(x) - 0.03) < 0.014 and abs(y - 0.02) < 0.016, BLACK),
                    (lambda x, y, z: z > 0.24 and abs(abs(x) - 0.05) < 0.016 and abs(y + 0.012) < 0.01, PINK),
                    (smile(0, -0.035, 0.24, 0.03), INK))     # a little pilot in the porthole (as in Rainbow mode)
    parts = [rod((0, -0.46, 0), (0, 0.28, 0), 0.24, body), rod((0, 0.28, 0), (0, 0.62, 0), 0.24, RED, r2=0.01),
             ring((0, 0.0, 0.22), 0.11, 0.03, DBLUE, to=(0, 0, 1)), blob((0, 0.0, 0.22), (0.10, 0.10, 0.03), SKY),
             blob((0, 0.0, 0.235), (0.075, 0.075, 0.03), pilot),
             rod((0, -0.46, 0), (0, -0.56, 0), 0.12, SLATE, r2=0.08),
             glows(rod((0, -0.56, 0), (0, -0.78, 0), 0.11, painted(YELLOW, (lambda x, y, z: y > -0.64, ORANGE)), r2=0.01),
                   lambda x, y, z: (255, 250, 205) if y < -0.62 else YELLOW)]   # (its flame flares while it sings)
    for a in range(4):
        ang = a * math.pi / 2
        dx, dz = math.sin(ang), math.cos(ang)
        parts.append(rod((0.20 * dx, -0.22, 0.20 * dz), (0.44 * dx, -0.58, 0.44 * dz), 0.06, RED, r2=0.03))
    return parts


def strawberry():
    """Strawberry: a red berry, broad at the top and coming to a point, yellow seeds, green leaves, a face"""
    berry = painted(RED, (lambda x, y, z: math.sin(x * 19) * math.sin(y * 19) * math.sin(z * 19 + 1) > 0.5, YELLOW),
                    (lambda x, y, z: y < -0.55, BERRY), (smile(0, -0.20, 0.3, 0.08), INK))
    parts = [blob((0, -0.02, 0), (0.52, 0.38, 0.48), berry), rod((0, -0.14, 0), (0, -0.80, 0), 0.48, berry, r2=0.03)]
    for k in range(6):
        a = 2 * math.pi * k / 6
        parts.append(blob((0.18 * math.cos(a), 0.36, 0.18 * math.sin(a)), (0.16, 0.05, 0.08), GREEN, to=(math.sin(a), 0.4, math.cos(a))))
    parts.append(rod((0, 0.36, 0), (0, 0.56, 0), 0.04, DGREEN))
    parts += whites([(-0.17, 0.02, 0.40), (0.17, 0.02, 0.40)], 0.10, 0.06)
    return parts


def star():
    """Star: a puffy yellow five-pointed star, eyes with whites, rosy cheeks"""
    parts = [blob((0, -0.10, 0), (0.40, 0.40, 0.26), painted(YELLOW, (smile(0, -0.24, 0.2, 0.08), INK)))]
    for k in range(5):
        a = math.pi / 2 + 2 * math.pi * k / 5
        tip = (0.78 * math.cos(a), -0.10 + 0.74 * math.sin(a), 0)
        parts.append(rod((0.2 * math.cos(a), -0.10 + 0.2 * math.sin(a), 0), tip, 0.26, painted(YELLOW, (lambda x, y, z: y < -0.5, AMBER)), r2=0.04))
    parts += whites([(-0.13, -0.02, 0.22), (0.13, -0.02, 0.22)], 0.09, 0.055)
    parts += cheeks((-0.26, 0.26), -0.16, 0.20, r=0.05)
    return parts


def trex():
    """T-Rex: an orange T-rex looking left, a big head with a wide toothy mouth, a cream belly, little arms, a tail"""
    body = painted(ORANGE, (lambda x, y, z: z > 0.15 and ((x - 0.08) / 0.20) ** 2 + ((y + 0.30) / 0.22) ** 2 < 1, CREAM),
                   (lambda x, y, z: y < -0.55 or z < -0.2, RUST))
    parts = [blob((0.10, -0.30, 0), (0.38, 0.42, 0.32), body), blob((-0.18, 0.32, 0), (0.42, 0.28, 0.28), ORANGE),
             rod((0.40, -0.45, 0), (0.80, -0.62, 0), 0.18, ORANGE, r2=0.03),
             blob((-0.41, 0.17, 0), (0.21, 0.13, 0.23), CRIMSON), blob((-0.45, 0.12, 0), (0.11, 0.05, 0.13), ROSE)]
    for k in range(5):                                           # the teeth round the open mouth, top and bottom (the
        t = math.radians(-60 + 30 * k)                           # icon's big grin; they were small and few)
        x, z = -0.41 - 0.18 * math.cos(t), 0.21 * math.sin(t)
        parts.append(rod((x, 0.29, z), (x, 0.14, z), 0.045, WHITE, r2=0.006))
        parts.append(rod((x, 0.05, z), (x, 0.18, z), 0.04, WHITE, r2=0.006))
    for sz in (1, -1):
        parts.append(rod((-0.15, -0.20, sz * 0.18), (-0.30, -0.24, sz * 0.22), 0.04, ORANGE))
        parts.append(blob((0.05, -0.70, sz * 0.18), (0.13, 0.10, 0.12), RUST))
        parts += eye_white((-0.06, 0.44, sz * 0.20), 0.11, (-0.3, 0.05, sz), 0.07)
    sing_at((-0.52, 0.18, 0), 0.16, n=(-1, 0, 0), front=-0.08)                          # (its mouth, to sing with)
    return parts


def bat():
    """Bat: a round navy bat, a purple head with tall ears, wide purple wings with points round their edges, a lilac
    face with little fangs"""
    parts = [blob((0, -0.32, 0), (0.36, 0.36, 0.32), painted(DPURPLE, (lambda x, y, z: z > 0.12 and y < -0.18, LAV))),
             blob((0, 0.02, 0.02), (0.36, 0.26, 0.30), PURPLE),
             blob((0, -0.20, 0.25), (0.18, 0.12, 0.08), LAV)]
    for s in (1, -1):
        c = np.array([s * 0.58, 0.0, -0.05])
        parts.append(rod((s * 0.18, 0.18, 0), (s * 0.26, 0.48, 0), 0.10, DPURPLE, r2=0.01))
        parts.append(blob(tuple(c), (0.34, 0.22, 0.04), PURPLE, axis=(0, 0, 1), ang=-s * 0.25))
        for tx, ty in ((0.94, 0.32), (0.92, -0.10), (0.70, -0.28), (0.44, -0.24)):    # the points, from its edge
            tip = np.array([s * tx, ty, -0.05])
            parts.append(rod(tuple(c + 0.55 * (tip - c)), tuple(tip), 0.07, PURPLE, r2=0.01))
        parts.append(rod((s * 0.06, -0.24, 0.31), (s * 0.06, -0.32, 0.30), 0.025, WHITE, r2=0.004))
        parts += eye_white((s * 0.14, 0.04, 0.28), 0.09, (s * 0.15, 0, 1), 0.055)
    parts += cheeks((-0.26, 0.26), -0.10, 0.26)
    sing_at((0, -0.22, 0.31), 0.09)                          # (its mouth, to sing with)
    return parts


def grin(cx, cy, z, width, colour=INK, r=0.018, n=7, depth=None):
    """a little smile drawn as a row of beads round a face toward you (cleaner than paint on a curve)"""
    out = []
    sing_at((cx, cy, z if depth is None else depth(cx)), width)
    for i in range(n):
        x = cx - width + 2 * width * i / (n - 1)
        out.append(blob((x, cy + 0.9 * (x - cx) ** 2 / width, z if depth is None else depth(x)), (r, r, r), colour))
    return out


def horse():
    """Horse: a long brown face with a white blaze, a tan muzzle, ears up, a neck behind, and a dark mane from the
    forelock over the top of the head and down the back of the neck, falling to its right"""
    face = painted(MIDBROWN, (lambda x, y, z: z > 0.1 and abs(x) < 0.045 + 0.02 * (y - 0.2) and 0.18 < y < 0.48, WHITE))
    parts = [blob((0, 0.14, 0), (0.32, 0.40, 0.30), face),                          # the head, long
             blob((0, -0.26, 0.08), (0.30, 0.22, 0.27), PEACH),                     # the muzzle, part of it
             rod((0, -0.05, -0.18), (0, -0.80, -0.30), 0.24, MIDBROWN, r2=0.30),    # the neck
             blob((-0.10, -0.28, 0.33), (0.045, 0.06, 0.03), BROWN), blob((0.10, -0.28, 0.33), (0.045, 0.06, 0.03), BROWN)]
    parts += grin(0, -0.42, 0, 0.09, depth=lambda x: 0.29 - 1.2 * x * x)
    mane = [(0.0, 0.52, 0.10, 0.10), (0.03, 0.54, -0.05, 0.12), (0.07, 0.48, -0.20, 0.14), (0.12, 0.34, -0.30, 0.15),
            (0.17, 0.16, -0.36, 0.16), (0.20, -0.04, -0.40, 0.17), (0.22, -0.26, -0.44, 0.17), (0.23, -0.48, -0.47, 0.17),
            (0.23, -0.68, -0.50, 0.16)]
    for x, y, z, r in mane:                                                          # the mane, one dark mass
        parts.append(blob((x, y, z), (r * 0.9, r, r), BROWN))
    for s in (1, -1):
        parts.append(rod((s * 0.17, 0.44, -0.04), (s * 0.24, 0.68, -0.06), 0.08, MIDBROWN, r2=0.01))   # the ears
        parts.append(rod((s * 0.17, 0.45, 0.01), (s * 0.23, 0.64, -0.01), 0.04, BROWN, r2=0.005))
        parts += eye_white((s * 0.17, 0.20, 0.25), 0.10, (s * 0.25, 0, 1), 0.06)
    return parts


def cactus():
    """Cactus: a green cactus waving its arms, a brown hat with a red band, a pink flower, a brown pot"""
    skin = painted(GREEN, (lambda x, y, z: math.sin(x * 29 + 1) * math.sin(y * 23) > 0.92, LEAF), (smile(0, -0.12, 0.2, 0.06), INK))
    parts = [rod((0, -0.66, 0), (0, 0.10, 0), 0.24, skin), blob((0, 0.10, 0), (0.24, 0.20, 0.24), skin),
             rod((-0.24, -0.25, 0), (-0.44, -0.25, 0), 0.08, skin), rod((-0.44, -0.25, 0), (-0.44, 0.12, 0), 0.08, skin),
             blob((-0.44, 0.12, 0), (0.08, 0.08, 0.08), skin),
             rod((0.24, -0.15, 0), (0.42, -0.15, 0), 0.08, skin), rod((0.42, -0.15, 0), (0.42, 0.20, 0), 0.08, skin),
             blob((0.42, 0.20, 0), (0.08, 0.08, 0.08), skin),
             rod((0, 0.24, 0), (0, 0.27, 0), 0.40, MIDBROWN), rod((0, 0.27, 0), (0, 0.32, 0), 0.24, RED),
             blob((0, 0.36, 0), (0.22, 0.14, 0.22), MIDBROWN),
             rod((0, -0.80, 0), (0, -0.66, 0), 0.34, (189, 129, 65)),
             blob((0.18, 0.18, 0.18), (0.08, 0.08, 0.03), PINK), blob((0.18, 0.18, 0.21), (0.03, 0.03, 0.02), YELLOW)]
    parts += whites([(-0.09, 0.02, 0.20), (0.09, 0.02, 0.20)], 0.08, 0.05)
    return parts


def vacuum():
    """Vacuum: a purple round canister with a lighter face, a T handle, a grey base with a red stripe, wheels, a nozzle"""
    parts = [blob((0, 0.08, 0), (0.42, 0.40, 0.38), painted(PURPLE, (lambda x, y, z: z > 0.1 and (x / 0.28) ** 2 + ((y - 0.04) / 0.26) ** 2 < 1, LAV),
                                                         (smile(0, -0.10, 0.3, 0.07), INK))),
             rod((0, 0.46, 0), (0, 0.58, 0), 0.05, SLATE), rod((-0.22, 0.60, 0), (0.22, 0.60, 0), 0.05, SLATE),
             box((0, -0.44, 0), (0.58, 0.12, 0.34), 0.04, painted(SILVER, (lambda x, y, z: y > -0.36, RED))),
             rod((-0.58, -0.44, 0), (-0.80, -0.56, 0), 0.05, (180, 182, 205)), blob((-0.82, -0.58, 0), (0.07, 0.07, 0.07), SLATE)]
    for x in (-0.38, 0.38):
        for sz in (1, -1):
            parts.append(rod((x, -0.62, sz * 0.30), (x, -0.62, sz * 0.38), 0.12, BLACK))
    parts += whites([(-0.14, 0.10, 0.34), (0.14, 0.10, 0.34)], 0.09, 0.055)
    parts += cheeks((-0.28, 0.28), -0.02, 0.32)
    return parts


def alien():
    """Alien: a lime head with huge black eyes and pink-tipped antennae, sitting in a pale cup"""
    parts = [blob((0, 0.08, 0), (0.48, 0.44, 0.40), painted(LIME, (smile(0, -0.20, 0.3, 0.06), INK), (lambda x, y, z: y < -0.2, OLIVE))),
             rod((0, -0.80, 0), (0, -0.38, 0), 0.36, painted(PALE, (lambda x, y, z: y > -0.46, SKY))),
             blob((0, -0.60, 0.33), (0.10, 0.10, 0.04), PINK)]
    for s in (1, -1):
        parts.append(rod((s * 0.18, 0.44, 0), (s * 0.34, 0.60, 0), 0.025, OLIVE))
        parts.append(blob((s * 0.36, 0.62, 0), (0.08, 0.08, 0.08), PINK))
        parts += eye((s * 0.20, 0.08, 0.28), 0.15, (s * 0.15, 0, 1))
    return parts


def beatbot():
    """Beat Bot: a grey drum machine, a green screen with a face, eight coloured pads, a red light"""
    pads = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, ROSE, TEAL]
    parts = [box((0, -0.18, 0), (0.62, 0.50, 0.20), 0.05, SLATE), box((0, 0.10, 0.16), (0.40, 0.14, 0.06), 0.02, LEAF),
             box((0, 0.36, 0), (0.62, 0.04, 0.20), 0.02, (180, 182, 205)),
             rod((0, 0.36, 0), (0, 0.52, 0), 0.03, SLATE), blob((0, 0.58, 0), (0.08, 0.06, 0.06), RED)]
    for k, col in enumerate(pads):
        parts.append(box((-0.39 + 0.26 * (k % 4), -0.20 - 0.24 * (k // 4), 0.18), (0.09, 0.08, 0.04), 0.015, col))
    for s in (1, -1):
        parts += eye((s * 0.17, 0.12, 0.20), 0.05, (s * 0.1, 0, 1))
    parts.append(rod((-0.06, 0.04, 0.22), (0.06, 0.04, 0.22), 0.01, DGREEN))
    sing_at((0, 0.05, 0.21), 0.07)                          # (its mouth, to sing with)
    return parts


def toydrum():
    """Toy Drum: a red drum with a yellow zigzag, blue rims, a cream skin, two drumsticks, a face"""
    side = painted(RED, (lambda x, y, z: abs(y + 0.25 - 0.10 * math.asin(math.sin(math.atan2(x, z) * 8))) < 0.02, YELLOW),
                   (smile(0, -0.38, 0.4, 0.07), INK))
    parts = [rod((0, -0.62, 0), (0, 0.10, 0), 0.52, side), rod((0, -0.68, 0), (0, -0.56, 0), 0.54, BLUE),
             rod((0, 0.04, 0), (0, 0.16, 0), 0.54, BLUE), rod((0, 0.16, 0), (0, 0.20, 0), 0.50, CREAM)]
    for s in (1, -1):
        parts.append(rod((s * 0.10, 0.22, 0.1), (s * 0.50, 0.58, 0.1), 0.025, PEACH))
        parts.append(blob((s * 0.52, 0.60, 0.1), (0.07, 0.07, 0.07), WHITE))
    parts += whites([(-0.15, -0.22, 0.50), (0.15, -0.22, 0.50)], 0.10, 0.06)
    return parts


def bongo():
    """Bongo: two brown hand drums side by side, cream skins, the big one with a face"""
    parts = [rod((-0.25, -0.78, 0), (-0.25, 0.20, 0), 0.30, MIDBROWN, r2=0.36), rod((-0.25, 0.20, 0), (-0.25, 0.26, 0), 0.37, CREAM),
             blob((-0.25, 0.26, 0), (0.37, 0.08, 0.37), CREAM),
             rod((-0.25, 0.0, 0), (-0.25, 0.06, 0), 0.35, BROWN),
             rod((0.40, -0.78, -0.05), (0.40, 0.04, -0.05), 0.22, MIDBROWN, r2=0.28), rod((0.40, 0.04, -0.05), (0.40, 0.09, -0.05), 0.29, CREAM),
             blob((0.40, 0.09, -0.05), (0.29, 0.07, 0.29), CREAM),
             rod((0.40, -0.12, -0.05), (0.40, -0.07, -0.05), 0.27, BROWN), rod((0.0, -0.25, 0), (0.16, -0.25, 0), 0.05, BROWN)]
    parts += whites([(-0.37, -0.22, 0.30), (-0.13, -0.22, 0.30)], 0.08, 0.05)
    parts += cheeks((-0.48, -0.02), -0.34, 0.31, r=0.05)
    parts.append(blob((-0.25, -0.40, 0.32), (0.05, 0.015, 0.02), INK))
    sing_at((-0.25, -0.38, 0.31), 0.07)                          # (its mouth, to sing with)
    return parts


def monkey():
    """Monkey: a brown monkey with a tan face, a red hat, a red waistcoat, a golden cymbal in each hand"""
    parts = [blob((0, 0.12, 0), (0.40, 0.36, 0.34), MIDBROWN),
             blob((0, 0.04, 0.18), (0.28, 0.26, 0.20), PEACH),
             blob((0, -0.12, 0.34), (0.06, 0.04, 0.04), ROSE),
             rod((0, 0.44, 0), (0, 0.60, 0), 0.15, RED, r2=0.13), blob((0, 0.62, 0), (0.06, 0.04, 0.06), RED),
             box((0, -0.50, 0), (0.30, 0.24, 0.22), 0.06, RED)]
    for s in (1, -1):
        parts.append(blob((s * 0.42, 0.18, 0), (0.12, 0.13, 0.08), PEACH))
        parts.append(rod((s * 0.28, -0.40, 0), (s * 0.64, -0.40, 0), 0.06, MIDBROWN))
        parts.append(rod((s * 0.66, -0.40, 0), (s * 0.72, -0.40, 0), 0.28, (255, 178, 24), r2=0.06))
        parts.append(blob((s * 0.70, -0.40, 0), (0.04, 0.09, 0.09), RUST))
        parts += eye_white((s * 0.13, 0.14, 0.32), 0.09, (s * 0.15, 0, 1), 0.055)
    sing_at((0, -0.10, 0.34), 0.08)                          # (its mouth, to sing with)
    return parts


def elephant():
    """Elephant: a grey elephant's head, big ears lined pink, a trunk, two cream tusks"""
    parts = [blob((0, 0.12, 0), (0.38, 0.42, 0.36), (180, 182, 205)),
             rod((0, -0.10, 0.22), (0, -0.66, 0.30), 0.14, (180, 182, 205), r2=0.10)]
    for s in (1, -1):
        parts.append(blob((s * 0.52, 0.05, -0.06), (0.32, 0.38, 0.09), (180, 182, 205)))   # (thick enough to keep)
        parts.append(blob((s * 0.52, 0.05, 0.02), (0.22, 0.28, 0.03), LIGHTPINK))
        parts.append(rod((s * 0.16, -0.24, 0.24), (s * 0.20, -0.52, 0.32), 0.05, CREAM, r2=0.022))   # (tusks: kept whole)
        parts += eye_white((s * 0.16, 0.18, 0.30), 0.09, (s * 0.15, 0, 1), 0.055)
    parts += cheeks((-0.24, 0.24), 0.0, 0.28)
    sing_at((0, -0.70, 0.36), 0.07, n=(0, -0.5, 1))          # (it sings out of the end of its trunk)
    return parts


def racecar():
    """Race Car: a teal racer with a white stripe, a driver in a yellow helmet, a spoiler, black tyres"""
    body = painted(TEAL, (lambda x, y, z: abs(y + 0.25) < 0.05, WHITE))
    parts = [box((0, -0.30, 0), (0.70, 0.16, 0.30), 0.10, body), box((0.10, -0.06, 0), (0.36, 0.12, 0.24), 0.08, TEAL),
             blob((0.08, 0.14, 0), (0.16, 0.15, 0.15), YELLOW), blob((-0.04, 0.14, 0), (0.06, 0.06, 0.10), NAVY),
             rod((0.62, -0.14, 0), (0.62, 0.12, 0), 0.04, NAVY), box((0.66, 0.14, 0), (0.08, 0.03, 0.28), 0.01, NAVY)]
    for x in (-0.42, 0.42):
        for sz in (1, -1):
            parts.append(rod((x, -0.52, sz * 0.24), (x, -0.52, sz * 0.36), 0.22, BLACK))
            parts.append(rod((x, -0.52, sz * 0.36), (x, -0.52, sz * 0.38), 0.11, PALE))
    return parts


def jellyfish():
    """Jellyfish: a lilac bell with pink spots and a face, purple and pink tentacles"""
    bell = painted(LAV, (lambda x, y, z: math.sin(x * 12) * math.sin(y * 12 + 1) * math.sin(z * 12) > 0.4, LIGHTPINK),
                   (smile(0, 0.0, 0.3, 0.07), INK))
    parts = [blob((0, 0.12, 0), (0.56, 0.48, 0.48), bell), blob((0, -0.12, 0), (0.60, 0.12, 0.50), LAV)]
    for k in range(8):
        a = 2 * math.pi * k / 8
        dx, dz = 0.40 * math.sin(a), 0.32 * math.cos(a)
        col = PINK if k % 2 else PURPLE
        parts.append(rod((dx, -0.20, dz), (dx * 1.1 + 0.04, -0.50, dz), 0.035, col))
        parts.append(rod((dx * 1.1 + 0.04, -0.50, dz), (dx, -0.78, dz), 0.03, col))
    parts += whites([(-0.18, 0.14, 0.42), (0.18, 0.14, 0.42)], 0.10, 0.065)
    parts += cheeks((-0.34, 0.34), 0.04, 0.38)
    return parts


def bear():
    """Bear: a round brown bear's face, round ears, a tan muzzle, a black nose"""
    parts = [blob((0, -0.08, 0), (0.58, 0.56, 0.46), MIDBROWN),
             blob((0, -0.32, 0.32), (0.28, 0.20, 0.18), painted(PEACH, (smile(0, -0.42, 0.4, 0.08), INK))),
             blob((0, -0.22, 0.48), (0.09, 0.07, 0.05), BLACK, rough=0.15)]
    for s in (1, -1):
        parts.append(blob((s * 0.44, 0.44, -0.04), (0.18, 0.18, 0.12), MIDBROWN))
        parts.append(blob((s * 0.44, 0.44, 0.06), (0.10, 0.10, 0.05), PEACH))
        parts.append(rod((s * 0.05, 0.40, 0.10), (s * 0.14, 0.60, 0.14), 0.04, MIDBROWN, r2=0.01))   # a tuft
        parts += eye_white((s * 0.22, 0.06, 0.38), 0.09, (s * 0.15, 0, 1), 0.055)
    parts += cheeks((-0.40, 0.40), -0.18, 0.36)
    return parts


# ------------------------------------------------------------- 62..85 ---
SKIN, HAIR, LGREY = (230, 178, 115), (82, 48, 32), (180, 182, 205)
RAINBOW6 = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE]


def arch(c, r_out, width, depth=0.10, n=21):
    """a rainbow arch round c (seen from the front), its bands from red outside to purple inside"""
    def col(x, y, z):
        r = math.hypot(x - c[0], y - c[1])
        return RAINBOW6[min(5, max(0, int((r_out - r) / (width / 6))))]
    rm = r_out - width / 2
    return [blob((c[0] + rm * math.cos(math.pi * k / (n - 1)), c[1] + rm * math.sin(math.pi * k / (n - 1)), c[2]),
                 (width / 2, width / 2, depth), col) for k in range(n)]


def snowman():
    """Snowman: two snowballs, a top hat with a red band, a carrot nose, a red scarf, stick arms, button crosses"""
    parts = [blob((0, -0.50, 0), (0.44, 0.30, 0.40), painted(WHITE, (lambda x, y, z: y < -0.68, PALE))),
             blob((0, 0.0, 0), (0.30, 0.26, 0.28), painted(WHITE, (smile(0, -0.08, 0.2, 0.06), INK))),
             ring((0, -0.20, 0), 0.24, 0.07, RED), blob((0.18, -0.34, 0.22), (0.07, 0.12, 0.04), CRIMSON),
             rod((0, 0.22, 0), (0, 0.27, 0), 0.30, BLACK), rod((0, 0.27, 0), (0, 0.36, 0), 0.20, RED),
             rod((0, 0.36, 0), (0, 0.60, 0), 0.20, BLACK),
             rod((0, 0.02, 0.26), (0.22, -0.02, 0.32), 0.04, ORANGE, r2=0.005)]
    for s in (1, -1):
        parts.append(rod((s * 0.36, -0.36, 0), (s * 0.82, -0.12, 0), 0.025, HAIR))
        parts.append(rod((s * 0.68, -0.19, 0), (s * 0.74, -0.04, 0), 0.02, HAIR))
        parts.append(blob((s * 0.11, 0.08, 0.25), (0.05, 0.02, 0.03), BLACK, axis=(0, 0, 1), ang=s * 0.4))
    parts += cross((0, -0.42, 0.40), 0.03, BLACK) + cross((0, -0.58, 0.38), 0.03, BLACK)
    return parts


def crab():
    """Crab: a red crab, eyes with whites up on stalks, two big claws, little legs"""
    parts = [blob((0, -0.30, 0), (0.50, 0.28, 0.38), painted(RED, (smile(0, -0.34, 0.3, 0.1), INK), (lambda x, y, z: y < -0.48, BERRY)))]
    for s in (1, -1):
        parts.append(rod((s * 0.14, -0.06, 0.1), (s * 0.18, 0.30, 0.1), 0.03, BERRY))
        parts += eye_white((s * 0.18, 0.40, 0.1), 0.11, (s * 0.1, 0, 1), 0.06)
        parts.append(rod((s * 0.40, -0.18, 0), (s * 0.62, 0.10, 0), 0.06, RED))
        parts.append(blob((s * 0.66, 0.22, 0), (0.14, 0.12, 0.08), RED, axis=(0, 0, 1), ang=-s * 0.4))
        parts.append(rod((s * 0.62, 0.30, 0), (s * 0.54, 0.44, 0), 0.05, RED, r2=0.01))
        for k in range(3):
            parts.append(rod((s * (0.24 + 0.12 * k), -0.48, 0.05), (s * (0.34 + 0.14 * k), -0.72, 0.1), 0.03, BERRY))
    parts += cheeks((-0.30, 0.30), -0.26, 0.32)
    return parts


def wolf():
    """Wolf: a grey wolf's face, tall ears lined pink, a cream muzzle, an open smile"""
    face = painted(LGREY, (lambda x, y, z: y > 0.30 and abs(x) < 0.30, SLATE), (lambda x, y, z: y < -0.42, PALE))
    parts = [blob((0, 0.02, 0), (0.56, 0.48, 0.44), face),
             blob((0, -0.28, 0.22), (0.30, 0.26, 0.24), CREAM),
             blob((0, -0.48, 0.12), (0.20, 0.14, 0.18), PALE),                       # the chin, soft
             blob((0, -0.10, 0.45), (0.10, 0.07, 0.05), BLACK, rough=0.15)]
    parts += mouth((0, -0.33, 0.42), 0.12, 0.08, INK, tongue=ROSE)
    for s in (1, -1):
        parts.append(rod((s * 0.34, 0.30, 0), (s * 0.52, 0.72, 0), 0.20, LGREY, r2=0.01))
        parts.append(rod((s * 0.35, 0.34, 0.08), (s * 0.48, 0.64, 0.06), 0.09, LIGHTPINK, r2=0.01))
        for dy in (0.02, -0.16, -0.32):                                          # the ruff at its cheeks
            parts.append(rod((s * 0.40, dy, 0.10), (s * 0.66, dy - 0.10, 0.06), 0.09, LGREY, r2=0.01))
        parts += eye_white((s * 0.22, 0.06, 0.36), 0.10, (s * 0.15, 0, 1), 0.065)
    return parts


def camel():
    """Camel: a tan camel looking left, two humps, a cream muzzle, long legs"""
    light = (240, 200, 150)
    parts = [blob((0.25, -0.18, 0), (0.48, 0.26, 0.28), SKIN),
             blob((0.08, 0.18, 0), (0.18, 0.22, 0.18), painted(SKIN, (lambda x, y, z: y > 0.24 and x < 0.08, light))),
             blob((0.42, 0.18, 0), (0.18, 0.22, 0.18), painted(SKIN, (lambda x, y, z: y > 0.24 and x < 0.42, light))),
             rod((-0.18, -0.10, 0), (-0.40, 0.30, 0), 0.13, SKIN),
             blob((-0.44, 0.42, 0), (0.24, 0.17, 0.17), SKIN),
             blob((-0.62, 0.36, 0), (0.14, 0.11, 0.13), painted(CREAM, (smile(-0.66, 0.30, 0.0, 0.05), INK))),
             blob((-0.30, 0.58, 0), (0.08, 0.06, 0.05), (189, 129, 65)),
             rod((0.72, -0.10, 0), (0.80, -0.40, 0), 0.025, HAIR)]
    for x in (0.0, 0.48):
        for sz in (1, -1):
            parts.append(rod((x, -0.30, sz * 0.14), (x, -0.76, sz * 0.14), 0.06, (189, 129, 65)))
            parts.append(rod((x, -0.72, sz * 0.14), (x, -0.80, sz * 0.14), 0.065, HAIR))
    for sz in (1, -1):
        parts += eye_white((-0.46, 0.46, sz * 0.15), 0.08, (-0.3, 0.05, sz), 0.05)
        parts.append(blob((-0.52, 0.34, sz * 0.15), (0.04, 0.03, 0.02), PINK))
    return parts


def scientist():
    """Scientist: brown hair, big round goggles, a white lab coat with a teal tie, a flask of green bubbling stuff"""
    parts = [blob((0, 0.20, 0), (0.32, 0.32, 0.28), painted(SKIN, (smile(0, 0.04, 0.2, 0.06), INK))),
             blob((0, 0.34, -0.04), (0.36, 0.24, 0.31), HAIR),
             rod((0, -0.02, 0), (0, -0.22, 0), 0.13, SKIN),                                # the neck
             blob((0, -0.52, 0), (0.44, 0.32, 0.28), painted(WHITE, (lambda x, y, z: x > 0.3, PALE),
                                                              (lambda x, y, z: z > 0.1 and -0.34 < x < -0.14 and -0.60 < y < -0.46, PALE))),   # (a pocket)
             rod((-0.24, -0.44, 0.24), (-0.24, -0.52, 0.26), 0.018, TEAL),                  # a pen in it
             blob((-0.09, -0.24, 0.20), (0.07, 0.10, 0.04), PALE, axis=(0, 0, 1), ang=0.5),  # the collar
             blob((0.09, -0.24, 0.20), (0.07, 0.10, 0.04), PALE, axis=(0, 0, 1), ang=-0.5),
             rod((-0.40, -0.36, 0.0), (-0.50, -0.70, 0.08), 0.09, WHITE), blob((-0.50, -0.74, 0.08), (0.07, 0.06, 0.07), SKIN),
             rod((0.38, -0.36, 0.0), (0.42, -0.48, 0.14), 0.09, WHITE),
             rod((0, -0.20, 0.25), (0, -0.40, 0.27), 0.04, TEAL, r2=0.015),
             glows(rod((0.52, -0.66, 0.1), (0.52, -0.40, 0.1), 0.15, painted(ICE, (lambda x, y, z: y < -0.50, LIME))),
                   lambda x, y, z: (225, 255, 140) if y < -0.50 else None),    # (it glows while it sings)
             blob((0.56, 0.02, 0.1), (0.035, 0.035, 0.035), LIME), blob((0.50, 0.10, 0.1), (0.025, 0.025, 0.025), LIME),
             rod((0.52, -0.40, 0.1), (0.52, -0.14, 0.1), 0.05, ICE),
             blob((0.58, -0.06, 0.1), (0.04, 0.04, 0.04), LEAF), blob((0.40, -0.48, 0.20), (0.08, 0.07, 0.07), SKIN)]
    for s in (1, -1):
        parts += iris((s * 0.14, 0.20, 0.24), 0.11, (s * 0.1, 0, 1), 0.05, BLACK, white=ICE)
        parts.append(ring((s * 0.14, 0.20, 0.27), 0.11, 0.02, PALE, to=(0, 0, 1)))
    parts += cheeks((-0.26, 0.26), 0.08, 0.24, r=0.05)
    return parts


def sunflower():
    """Sunflower: a ring of yellow petals round a brown face, a green stem and two leaves"""
    parts = [blob((0, 0.24, 0.02), (0.20, 0.20, 0.10), painted(MIDBROWN, (smile(0, 0.16, 0.08, 0.06), INK))),
             rod((0, 0.04, 0), (0, -0.80, 0), 0.04, DGREEN)]
    for k in range(10):
        a = 2 * math.pi * k / 10
        col = YELLOW if k % 2 else (255, 178, 24)
        parts.append(blob((0.30 * math.cos(a), 0.24 + 0.30 * math.sin(a), -0.02), (0.15, 0.08, 0.04), col, axis=(0, 0, 1), ang=a))
    for s in (1, -1):
        parts.append(blob((s * 0.22, -0.48, 0), (0.20, 0.08, 0.04), GREEN, axis=(0, 0, 1), ang=-s * 0.25))
        parts += eye_white((s * 0.08, 0.27, 0.10), 0.055, (s * 0.15, 0, 1), 0.035)
    parts += cheeks((-0.13, 0.13), 0.20, 0.10, r=0.03)
    return parts


def rainbowmom():
    """Rainbow Mom: a friendly face, long brown hair over the top and falling past her shoulders, a rainbow over her
    head like a headband"""
    face = painted(SKIN, (smile(0, -0.20, 0.2, 0.08), INK), (lambda x, y, z: y > 0.20, MIDBROWN))   # (the fringe)
    parts = [blob((0, -0.02, 0.06), (0.32, 0.36, 0.30), face),
             blob((0, 0.08, -0.06), (0.40, 0.42, 0.34), MIDBROWN),                              # the hair over the top
             blob((0, -0.38, -0.18), (0.38, 0.42, 0.16), MIDBROWN)]                              # and down the back
    for s in (1, -1):
        parts.append(blob((s * 0.33, -0.36, -0.02), (0.13, 0.42, 0.20), painted(MIDBROWN, (lambda x, y, z: x > 0.3, HAIR))))
    parts += arch((0, 0.04, -0.02), 0.52, 0.15, depth=0.09)
    parts += whites([(-0.12, -0.02, 0.30), (0.12, -0.02, 0.30)], 0.08, 0.05)
    parts += cheeks((-0.21, 0.21), -0.14, 0.30, r=0.05)
    return parts


def dragonduck():
    """Dragon Duck: Ducky's shape in green, a lime belly, cream horns, purple dragon wings"""
    body = painted(GREEN, (lambda x, y, z: y < -0.42 and abs(z) < 0.3, LIME), (lambda x, y, z: y < -0.65, DGREEN))
    parts, hc, hr = duck_shape(body, (148, 89, 230), ORANGE, RUST, PINK)
    for sz in (1, -1):
        parts.append(rod((-0.18, 0.48, sz * 0.12), (-0.08, 0.70, sz * 0.16), 0.05, CREAM, r2=0.005))
        for k in range(3):
            parts.append(rod((0.30, -0.05, sz * 0.30), (0.40 + 0.14 * k, 0.55 - 0.1 * k, sz * 0.36), 0.08, DPURPLE, r2=0.01))
    return parts


def greengranny():
    """Green Granny: a cloud of silver curls, round green glasses, a green cardigan with a white collar"""
    parts = [blob((0, 0.06, 0), (0.32, 0.34, 0.28), painted(SKIN, (smile(0, -0.12, 0.2, 0.06), INK))),
             rod((0, -0.20, 0), (0, -0.40, 0), 0.13, SKIN),
             blob((0, -0.60, 0), (0.42, 0.22, 0.26), painted(GREEN, (lambda x, y, z: y > -0.46 and abs(x) < 0.18 and z > 0, WHITE)))]
    for x, y, z, r in ((-0.38, 0.10, -0.05, 0.18), (0.38, 0.10, -0.05, 0.18), (-0.30, 0.40, -0.05, 0.18), (0.30, 0.40, -0.05, 0.18),
                       (0, 0.48, -0.05, 0.20), (-0.40, -0.18, -0.05, 0.16), (0.40, -0.18, -0.05, 0.16), (0, 0.18, -0.22, 0.30)):
        parts.append(blob((x, y, z), (r, r, r), PALE))
    for s in (1, -1):
        parts += eye((s * 0.12, 0.10, 0.25), 0.05, (s * 0.1, 0, 1))
        parts.append(ring((s * 0.12, 0.10, 0.28), 0.085, 0.015, DGREEN, to=(0, 0, 1)))
    parts += cheeks((-0.22, 0.22), -0.04, 0.24, r=0.05)
    return parts


def frog_royal():
    """Green Queen and King Axolotl: a green body, a gold crown, a rainbow cape"""
    gold = (255, 178, 24)
    parts = [blob((0, 0.14, 0.05), (0.38, 0.28, 0.30), painted(GREEN, (smile(0, 0.04, 0.25, 0.1), INK))),
             rod((0, 0.38, 0), (0, 0.48, 0), 0.18, gold)]
    for k in range(5):
        a = 2 * math.pi * k / 5
        parts.append(rod((0.17 * math.cos(a), 0.46, 0.17 * math.sin(a)), (0.18 * math.cos(a), 0.60, 0.18 * math.sin(a)), 0.04, gold, r2=0.005))
    for s in (1, -1):
        parts += eye((s * 0.14, 0.18, 0.30), 0.06, (s * 0.15, 0, 1))
    return parts


def greenqueen():
    """Green Queen: a green frog queen, lime frills, a lime belly, a gold crown, a rainbow cape round her back"""
    parts = frog_royal()
    parts.append(blob((0, -0.42, 0.05), (0.34, 0.38, 0.28), painted(GREEN, (lambda x, y, z: z > 0.12 and abs(x) < 0.16, LEAF))))
    cape = lambda x, y, z: RAINBOW6[min(5, max(0, int((x + 0.5) / (1.0 / 6))))]
    parts.append(blob((0, -0.36, -0.12), (0.44, 0.44, 0.13), cape))                      # the cape, a curved slab behind
    for s in (1, -1):
        for tx, ty in ((0.70, 0.40), (0.62, 0.18)):
            parts.append(rod((s * 0.28, 0.16, 0), (s * tx, ty, 0), 0.07, LIME, r2=0.005))
        parts.append(blob((s * 0.20, -0.78, 0.15), (0.12, 0.05, 0.10), DGREEN))
    return parts


def kingaxolotl():
    """King Axolotl: a green axolotl king with red gills, a gold crown, a red robe with a white collar, a golden
    throne, a rainbow arch behind"""
    parts = frog_royal()
    parts += arch((0, -0.10, -0.32), 0.78, 0.24, depth=0.06)
    parts += [blob((0, -0.30, 0.02), (0.28, 0.24, 0.22), painted(RED, (lambda x, y, z: y > -0.13, WHITE))),
              box((0, -0.62, -0.04), (0.46, 0.18, 0.26), 0.04, painted((238, 165, 24), (lambda x, y, z: y > -0.48, GOLDEN)))]
    for s in (1, -1):
        for tx, ty in ((0.52, 0.44), (0.58, 0.26), (0.52, 0.08)):    # the gills: short, up and out
            parts.append(rod((s * 0.30, 0.20, -0.02), (s * tx, ty, -0.02), 0.035, BERRY))
            parts.append(blob((s * tx, ty, -0.02), (0.06, 0.06, 0.06), BERRY))
    return parts


def pixie():
    """Pixie: a little face under a pointed green hat, elf ears, lilac wings, a green dress"""
    parts = [blob((0, 0.02, 0), (0.28, 0.28, 0.26), painted(SKIN, (smile(0, -0.14, 0.2, 0.05), INK))),
             rod((0, 0.24, 0), (0, 0.32, 0), 0.32, DGREEN),
             rod((0, 0.32, 0), (0.20, 0.56, 0), 0.30, DGREEN, r2=0.06),
             rod((0.20, 0.56, 0), (0.56, 0.66, 0), 0.06, DGREEN, r2=0.01),
             rod((0, -0.78, 0), (0, -0.26, 0), 0.36, GREEN, r2=0.16)]
    for s in (1, -1):
        parts.append(rod((s * 0.24, 0.04, 0), (s * 0.46, 0.14, 0), 0.07, SKIN, r2=0.01))
        parts.append(blob((s * 0.44, -0.30, -0.18), (0.24, 0.32, 0.04), LAV, axis=(0, 0, 1), ang=s * 0.3))
        parts += eye_white((s * 0.10, 0.04, 0.22), 0.08, (s * 0.15, 0, 1), 0.05)
    parts += cheeks((-0.18, 0.18), -0.08, 0.22, r=0.04)
    return parts


def morningglory():
    """Morning Glory: three purple trumpet flowers with white star throats on a vine, the top one smiling"""
    def flower(c, r, face=False):
        x, y, z = c
        throat = painted(WHITE, (lambda xx, yy, zz: math.sin(math.atan2(yy - y, xx - x) * 5) > 0.7, LAV))
        out = [rod((x, y, z - 0.10), (x, y, z), r * 0.5, PURPLE, r2=r), blob((x, y, z + 0.01), (r * 0.85, r * 0.85, 0.03),
                                                                              painted(PURPLE, (lambda xx, yy, zz: math.hypot(xx - x, yy - y) < r * 0.4, LAV))),
               blob((x, y, z + 0.03), (r * 0.25, r * 0.25, 0.02), throat if not face else WHITE)]
        if face:
            out += eyes([(x - 0.07, y + 0.04, z + 0.06), (x + 0.07, y + 0.04, z + 0.06)], 0.035)
            out.append(blob((x, y - 0.06, z + 0.06), (0.04, 0.012, 0.015), INK))
        return out
    parts = flower((0.18, 0.42, 0.05), 0.24, face=True) + flower((-0.42, 0.10, 0.05), 0.18) + flower((0.34, -0.22, 0.05), 0.20)
    parts += [rod((0.14, -0.78, -0.05), (-0.10, -0.30, -0.05), 0.03, DGREEN), rod((-0.10, -0.30, -0.05), (0.10, 0.20, -0.05), 0.03, DGREEN),
              rod((-0.10, -0.30, -0.05), (-0.36, 0.0, -0.05), 0.025, DGREEN), rod((0.0, -0.45, -0.05), (0.26, -0.30, -0.05), 0.025, DGREEN)]
    for x, y in ((-0.48, 0.50), (-0.52, -0.30), (-0.08, -0.58)):
        parts.append(blob((x, y, -0.05), (0.15, 0.14, 0.03), painted(GREEN, (lambda xx, yy, zz, x=x: abs(xx - x) < 0.01, DGREEN))))
    sing_at((0.18, 0.37, 0.10), 0.05)                          # (its mouth, to sing with)
    return parts


def alleycat():
    """Alley Cat: a grey cat peeking out of a ribbed bin, eyes with whites, a pink nose, whiskers"""
    parts = [blob((0, 0.22, 0), (0.44, 0.34, 0.36), LGREY),
             rod((0, -0.80, 0), (0, -0.14, 0), 0.40, painted(PALE, (lambda x, y, z: math.sin(math.atan2(x, z) * 10) > 0.8, LGREY)), r2=0.44),
             rod((0, -0.16, 0), (0, -0.06, 0), 0.48, LGREY),
             blob((0, 0.10, 0.34), (0.05, 0.035, 0.03), ROSE)]
    for s in (1, -1):
        parts.append(rod((s * 0.26, 0.42, 0), (s * 0.38, 0.70, 0), 0.14, LGREY, r2=0.01))
        parts.append(rod((s * 0.27, 0.44, 0.06), (s * 0.36, 0.64, 0.05), 0.07, LIGHTPINK, r2=0.01))
        for k in (0, 1):
            parts.append(rod((s * 0.26, 0.06 - 0.05 * k, 0.28), (s * 0.66, 0.10 - 0.10 * k, 0.16), 0.022, INK))   # (thick enough to keep)
        parts += eye_white((s * 0.16, 0.24, 0.30), 0.09, (s * 0.15, 0, 1), 0.06)
    sing_at((0, 0.04, 0.33), 0.06)                          # (its mouth, to sing with)
    return parts


def lioncub():
    """Lion Cub: an amber face in a scalloped orange mane, a cream muzzle, a little body below"""
    parts = [blob((0, 0.20, -0.05), (0.40, 0.40, 0.25), (213, 89, 24)),
             blob((0, 0.20, 0.05), (0.30, 0.30, 0.28), (255, 178, 24)),
             blob((0, 0.06, 0.26), (0.16, 0.12, 0.12), painted(CREAM, (smile(0, 0.0, 0.3, 0.05), INK))),
             blob((0, 0.12, 0.37), (0.05, 0.035, 0.03), HAIR),
             blob((0, -0.48, 0), (0.30, 0.28, 0.26), (255, 178, 24))]
    for k in range(12):
        a = 2 * math.pi * k / 12
        parts.append(blob((0.46 * math.cos(a), 0.20 + 0.46 * math.sin(a), -0.08), (0.13, 0.13, 0.12), (213, 89, 24)))
    for s in (1, -1):
        parts += eye_white((s * 0.13, 0.26, 0.24), 0.08, (s * 0.15, 0, 1), 0.05)
        parts.append(blob((s * 0.14, -0.74, 0.1), (0.10, 0.06, 0.10), (238, 165, 24)))
    return parts


def squirrel():
    """Squirrel: an orange squirrel with a big curled tail, a cream belly, an acorn in its paws"""
    parts = [blob((-0.12, -0.36, 0), (0.30, 0.38, 0.28), painted(ORANGE, (lambda x, y, z: z > 0.1 and y < -0.30, CREAM))),
             blob((-0.12, 0.18, 0), (0.30, 0.26, 0.26), ORANGE),
             blob((0.34, -0.10, -0.15), (0.30, 0.56, 0.22), painted(ORANGE, (lambda x, y, z: x > 0.4, RUST)), axis=(0, 0, 1), ang=-0.2),
             blob((0.40, 0.40, -0.12), (0.22, 0.20, 0.18), ORANGE),
             blob((-0.12, -0.30, 0.30), (0.09, 0.09, 0.08), MIDBROWN), blob((-0.12, -0.20, 0.30), (0.10, 0.04, 0.08), HAIR),
             blob((-0.12, 0.08, 0.26), (0.04, 0.03, 0.03), HAIR)]
    for s in (1, -1):
        parts.append(rod((-0.12 + s * 0.16, 0.36, 0), (-0.12 + s * 0.22, 0.58, 0), 0.08, ORANGE, r2=0.01))
        parts += eye_white((-0.12 + s * 0.12, 0.20, 0.22), 0.08, (s * 0.15, 0, 1), 0.05)
    sing_at((-0.12, 0.03, 0.25), 0.06)                          # (its mouth, to sing with)
    return parts


def goldenrod():
    """Goldenrod: a fluffy yellow flower head with a face, on green stems with leaves"""
    parts = [blob((0, 0.30, 0), (0.30, 0.24, 0.22), painted(YELLOW, (smile(0, 0.20, 0.15, 0.07), INK)))]
    for k in range(9):
        a = 2 * math.pi * k / 9
        parts.append(blob((0.34 * math.cos(a), 0.30 + 0.22 * math.sin(a), -0.05), (0.13, 0.11, 0.12),
                          painted((255, 178, 24), (lambda x, y, z: math.sin(x * 40) * math.sin(y * 40) > 0.5, YELLOW))))
    for x in (-0.20, 0.0, 0.20):
        parts.append(rod((x * 0.3, -0.80, 0), (x, 0.08, 0), 0.025, DGREEN))
    for s in (1, -1):
        for y in (-0.22, -0.50):
            parts.append(blob((s * 0.16, y, 0), (0.14, 0.035, 0.03), GREEN, axis=(0, 0, 1), ang=-s * 0.6))
        parts += eye_white((s * 0.10, 0.34, 0.20), 0.07, (s * 0.15, 0, 1), 0.045)
    parts += cheeks((-0.20, 0.20), 0.26, 0.18, r=0.04)
    return parts


def pianopal():
    """Piano Pal: a brown upright piano, a cream panel with a face, black and white keys, little legs"""
    keys = painted(WHITE, (lambda x, y, z: y > -0.30 and math.sin((x + 0.03) * 26) > 0.55 and abs(x) < 0.42, BLACK),
                   (lambda x, y, z: math.sin(x * 26 * 2) > 0.97, LGREY))
    parts = [box((0, -0.06, 0), (0.56, 0.52, 0.26), 0.05, MIDBROWN),
             box((0, 0.18, 0.22), (0.44, 0.20, 0.06), 0.03, painted(CREAM, (smile(0, 0.10, 0.2, 0.07), INK))),
             box((0, -0.32, 0.26), (0.46, 0.14, 0.08), 0.01, keys),
             box((0, -0.48, 0.26), (0.52, 0.03, 0.10), 0.01, HAIR)]
    for x in (-0.40, 0.40):
        parts.append(box((x, -0.68, 0.05), (0.06, 0.12, 0.08), 0.01, HAIR))
    parts += whites([(-0.15, 0.22, 0.28), (0.15, 0.22, 0.28)], 0.08, 0.05)
    parts += cheeks((-0.32, 0.32), 0.14, 0.28, r=0.05)
    return parts


def flutebird():
    """Flute Bird: a round blue bird looking left, a pale belly, a dark tail, a silver flute in its beak"""
    body = painted(BLUE, (lambda x, y, z: z > 0.1 and ((x - 0.05) / 0.32) ** 2 + ((y + 0.30) / 0.28) ** 2 < 1, SKY))
    parts = [blob((0.05, -0.18, 0), (0.46, 0.44, 0.40), body), blob((-0.20, 0.30, 0), (0.28, 0.26, 0.26), BLUE),
             rod((-0.44, 0.30, 0), (-0.62, 0.26, 0), 0.06, ORANGE, r2=0.005),
             rod((-0.20, 0.14, 0.32), (-0.72, 0.0, 0.32), 0.025, PALE),
             blob((0.64, -0.20, 0), (0.24, 0.12, 0.04), DBLUE, axis=(0, 0, 1), ang=0.3)]
    for sz in (1, -1):
        parts += eye((-0.30, 0.38, sz * 0.18), 0.06, (-0.4, 0.05, sz))
        parts.append(blob((-0.30, 0.22, sz * 0.22), (0.05, 0.03, 0.02), PINK))
        parts.append(rod((0.0, -0.58, sz * 0.12), (0.0, -0.78, sz * 0.12), 0.02, ORANGE))
        parts.append(blob((0.20, -0.18, sz * 0.38), (0.24, 0.16, 0.05), DBLUE, axis=(0, 0, 1), ang=0.3))
    sing_at((-0.52, 0.28, 0), 0.09, n=(-1, 0, 0), front=0.0)   # (the beak's front half opens, as the ducks' bills do)
    return parts


def saxcat():
    """Sax Cat: a grey cat sitting up, a golden saxophone, eyes with whites, a pink nose"""
    gold = (255, 178, 24)
    parts = [blob((0, 0.22, 0), (0.32, 0.28, 0.28), LGREY), blob((0, -0.40, 0), (0.30, 0.38, 0.28), LGREY),
             blob((0, 0.12, 0.27), (0.04, 0.03, 0.03), ROSE),
             rod((0.10, 0.02, 0.28), (0.30, -0.30, 0.25), 0.03, gold), rod((0.30, -0.30, 0.25), (0.30, -0.66, 0.2), 0.06, gold),
             rod((0.30, -0.66, 0.2), (0.48, -0.70, 0.2), 0.07, gold), rod((0.48, -0.70, 0.2), (0.54, -0.50, 0.2), 0.08, (238, 165, 24), r2=0.12)]
    for s in (1, -1):
        parts.append(rod((s * 0.18, 0.40, 0), (s * 0.30, 0.66, 0), 0.12, LGREY, r2=0.01))
        parts.append(rod((s * 0.19, 0.42, 0.05), (s * 0.28, 0.60, 0.04), 0.06, LIGHTPINK, r2=0.01))
        parts += eye_white((s * 0.13, 0.24, 0.23), 0.08, (s * 0.15, 0, 1), 0.05)
    sing_at((-0.02, 0.05, 0.24), 0.05)                       # (its mouth, under the nose, beside the sax)
    return parts


def cow():
    """Cow: a white cow's face with black patches, cream horns, a big pink muzzle"""
    face = painted(WHITE, (lambda x, y, z: ((x + 0.30) / 0.2) ** 2 + ((y - 0.32) / 0.12) ** 2 < 1, BLACK),
                   (lambda x, y, z: z < -0.1 and math.sin(x * 7 + 1) * math.sin(y * 6) > 0.45, BLACK),   # (spots round the back)
                   (lambda x, y, z: ((x - 0.22) / 0.16) ** 2 + ((y - 0.06) / 0.15) ** 2 < 1 and z > 0, BLACK))
    parts = [blob((0, 0.08, 0), (0.48, 0.48, 0.40), face),
             blob((0, -0.30, 0.22), (0.38, 0.22, 0.24), painted(PINK, (smile(0, -0.44, 0.4, 0.12), INK))),
             blob((-0.12, -0.28, 0.45), (0.04, 0.06, 0.02), HOTPINK), blob((0.12, -0.28, 0.45), (0.04, 0.06, 0.02), HOTPINK)]
    for s in (1, -1):
        parts.append(rod((s * 0.30, 0.40, 0), (s * 0.40, 0.64, 0), 0.07, CREAM, r2=0.01))
        parts.append(blob((s * 0.58, 0.14, 0), (0.18, 0.08, 0.08), WHITE))
        parts.append(blob((s * 0.60, 0.14, 0.04), (0.11, 0.045, 0.05), PINK))
        parts += eye_white((s * 0.20, 0.08, 0.38), 0.09, (s * 0.15, 0, 1), 0.055)
    parts += [ring((0, -0.44, -0.02), 0.30, 0.04, RED),                                       # a bell on a collar
              rod((0, -0.50, 0.30), (0, -0.68, 0.30), 0.04, GOLD, r2=0.10), blob((0, -0.70, 0.30), (0.03, 0.03, 0.03), BROWN)]
    return parts


def pig():
    """Pig: a round pink pig's face, ears, a pale snout with two nostrils"""
    parts = [blob((0, -0.02, 0), (0.56, 0.50, 0.44), painted(PINK, (lambda x, y, z: y < -0.42, HOTPINK), (smile(0, -0.46, 0.3, 0.08), INK))),
             rod((0, -0.18, 0.36), (0, -0.18, 0.48), 0.20, LIGHTPINK),
             blob((-0.07, -0.18, 0.48), (0.035, 0.06, 0.02), HOTPINK), blob((0.07, -0.18, 0.48), (0.035, 0.06, 0.02), HOTPINK)]
    for s in (1, -1):
        parts.append(rod((s * 0.34, 0.34, 0), (s * 0.50, 0.62, 0.04), 0.16, PINK, r2=0.01))
        parts.append(rod((s * 0.35, 0.36, 0.07), (s * 0.48, 0.58, 0.09), 0.08, HOTPINK, r2=0.01))
        parts += eye_white((s * 0.22, 0.14, 0.37), 0.09, (s * 0.15, 0, 1), 0.055)
    return parts


def sheep():
    """Sheep: a ball of white wool all round, a slate face peeking out of the front, a pink nose, slate legs"""
    c, R = np.array([0, 0.04, -0.08]), 0.44
    parts = [blob(tuple(c), (0.44, 0.44, 0.40), WHITE)]
    n = 34
    for i in range(n):                                           # the wool, tufts spread over the ball
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - y * y)
        p = c + R * np.array([r * math.cos(i * 2.39996), y, r * math.sin(i * 2.39996)])
        if p[2] > 0.12 and abs(p[0]) < 0.30 and -0.42 < p[1] < 0.16:
            continue                                             # (the face's room)
        parts.append(blob(tuple(p), (0.17, 0.17, 0.17), painted(WHITE, (lambda x, y, z: y < -0.3, PALE))))
    parts += [blob((0, -0.10, 0.22), (0.26, 0.28, 0.22), SLATE), blob((0, -0.26, 0.42), (0.06, 0.04, 0.03), PINK)]
    for s in (1, -1):
        parts.append(blob((s * 0.30, -0.02, 0.14), (0.13, 0.06, 0.06), SLATE))
        parts.append(rod((s * 0.18, -0.46, 0), (s * 0.18, -0.78, 0), 0.06, SLATE))
        parts += eye_white((s * 0.11, -0.06, 0.38), 0.08, (s * 0.15, 0, 1), 0.05)
    sing_at((0, -0.31, 0.40), 0.06)                          # (its mouth, to sing with)
    return parts


def shark():
    """Shark: a blue shark looking left, a white belly, a tall fin, a tail, a toothy grin"""
    body = painted(BLUE, (lambda x, y, z: y < -0.30, WHITE), (lambda x, y, z: z > 0 and abs(x - 0.10 + 0.04 * round((x - 0.10) / 0.04)) < 0.004, DBLUE))
    parts = [blob((-0.05, -0.30, 0), (0.62, 0.32, 0.30), body),
             rod((0.04, -0.02, 0), (0.18, 0.40, 0), 0.16, BLUE, r2=0.01),
             rod((0.50, -0.30, 0), (0.70, -0.24, 0), 0.12, BLUE, r2=0.06),
             rod((0.70, -0.24, 0), (0.88, 0.10, 0), 0.06, BLUE, r2=0.01), rod((0.70, -0.24, 0), (0.86, -0.56, 0), 0.06, BLUE, r2=0.01)]
    for sz in (1, -1):
        parts += eye_white((-0.40, -0.16, sz * 0.18), 0.09, (-0.3, 0.05, sz), 0.055)
        parts.append(blob((-0.36, -0.30, sz * 0.22), (0.05, 0.035, 0.02), PINK))
        parts.append(blob((0.02, -0.44, sz * 0.26), (0.16, 0.05, 0.10), BLUE, axis=(0, 0, 1), ang=0.4))
    sing_at((-0.62, -0.34, 0), 0.10, n=(-1, 0, 0), front=0.0)                          # (its mouth, to sing with)
    return parts


# ------------------------------------------------------------ 86..101 ---
GOLDEN, ICE = (255, 178, 24), (213, 238, 255)


def sparkle(c, r, colour=YELLOW):
    """a little four-pointed twinkle (its arms thick enough for a slice to keep: thinner, they were left out as crumbs)"""
    x, y, z = c
    return [rod((x - r, y, z), (x + r, y, z), r * 0.42, colour), rod((x, y - r, z), (x, y + r, z), r * 0.42, colour),
            blob((x, y, z), (r * 0.3,) * 3, WHITE)]


def wheel(c, r, w=0.10):
    x, y, z = c
    sz = 1 if z >= 0 else -1
    return [rod((x, y, z - sz * w / 2), (x, y, z + sz * w / 2), r, BLACK), rod((x, y, z + sz * w / 2), (x, y, z + sz * (w / 2 + 0.02)), r * 0.5, PALE)]


def seahorse():
    """Seahorse: an orange seahorse looking left, a long snout, a yellow belly, a fin, a tail curling in"""
    body = painted(ORANGE, (lambda x, y, z: z > 0.1 and x < -0.05 and y < 0.1, YELLOW),
                   (lambda x, y, z: x > 0.05 and math.sin(y * 30) > 0.6, RUST))
    parts = [blob((0.0, -0.10, 0), (0.28, 0.40, 0.24), body), blob((-0.10, 0.36, 0), (0.24, 0.22, 0.20), ORANGE),
             rod((-0.24, 0.40, 0), (-0.66, 0.42, 0), 0.07, ORANGE, r2=0.06),
             blob((0.30, 0.0, 0), (0.18, 0.16, 0.03), YELLOW, axis=(0, 0, 1), ang=-0.4)]
    for k in range(3):
        parts.append(rod((0.02 + 0.06 * k, 0.48 - 0.12 * k, 0), (0.10 + 0.08 * k, 0.66 - 0.12 * k, 0), 0.05, RUST, r2=0.005))
    pts = [(0.06, -0.44, 0.09)]
    for k in range(10):                                          # the tail: one smooth curl
        a = -math.pi / 2 + k * 0.6
        rr = 0.22 * (1 - k / 14)
        pts.append((0.10 + rr * math.cos(a) * 0.9, -0.62 + rr * math.sin(a) + 0.18, 0.08 * (1 - k / 16)))
    for (x0, y0, r0), (x1, y1, r1) in zip(pts, pts[1:]):
        parts.append(rod((x0, y0, 0), (x1, y1, 0), r0, ORANGE, r2=r1))
        parts.append(blob((x1, y1, 0), (r1,) * 3, ORANGE))
    for sz in (1, -1):
        parts += eye_white((-0.12, 0.42, sz * 0.15), 0.08, (-0.3, 0.05, sz), 0.05)
        parts.append(blob((-0.16, 0.28, sz * 0.17), (0.04, 0.03, 0.02), PINK))
    sing_at((-0.66, 0.42, 0), 0.05, n=(-1, 0, 0), front=0.0)                          # (its mouth, to sing with)
    return parts


def starfish():
    """Starfish: a plump orange starfish with yellow dots and a happy face"""
    skin = painted(ORANGE, (lambda x, y, z: math.sin(x * 23) * math.sin(y * 23 + 1) > 0.85, YELLOW),
                   (smile(0, -0.16, 0.2, 0.09), INK))
    parts = [blob((0, -0.05, 0), (0.36, 0.34, 0.22), skin)]
    for k in range(5):
        a = math.pi / 2 + 2 * math.pi * k / 5
        tip = (0.74 * math.cos(a), -0.05 + 0.72 * math.sin(a), 0)
        parts.append(rod((0, -0.05, 0), tip, 0.22, skin, r2=0.11))
        parts.append(blob(tip, (0.11, 0.11, 0.10), skin))
    parts += whites([(-0.13, 0.04, 0.18), (0.13, 0.04, 0.18)], 0.09, 0.06)
    parts += cheeks((-0.24, 0.24), -0.10, 0.17, r=0.05)
    return parts


def snail():
    """Snail: a lime snail with eyes on stalks, an orange spiral shell"""
    def shell(x, y, z):
        r = math.hypot(x - 0.24, y - 0.05)
        return [ORANGE, (230, 178, 115)][int(r / 0.09) % 2] if r > 0.06 else RUST
    parts = [blob((0.24, 0.05, 0), (0.46, 0.46, 0.30), shell),
             blob((0.0, -0.58, 0), (0.80, 0.16, 0.30), painted(LIME, (lambda x, y, z: y < -0.66, OLIVE))),
             blob((-0.48, -0.30, 0), (0.24, 0.30, 0.24), painted(LIME, (smile(-0.52, -0.36, 0.15, 0.06), INK)))]
    for sz in (1, -1):
        parts.append(rod((-0.50, -0.06, sz * 0.10), (-0.56, 0.34, sz * 0.12), 0.03, OLIVE))
        parts += eye_white((-0.56, 0.42, sz * 0.12), 0.10, (-0.2, 0, sz * 0.6 + 0.4), 0.06)
        parts.append(blob((-0.40, -0.36, sz * 0.20), (0.05, 0.035, 0.02), PINK))
    return parts


def caterpillar():
    """Caterpillar: a green caterpillar, a big head with red-tipped antennae, lime and green segments"""
    parts = [blob((-0.40, 0.05, 0), (0.36, 0.34, 0.32), painted(GREEN, (smile(-0.40, -0.10, 0.25, 0.08), INK)))]
    for k, (x, y) in enumerate(((-0.02, -0.22), (0.26, -0.18), (0.52, -0.24), (0.74, -0.36))):
        parts.append(blob((x, y, 0), (0.22, 0.24, 0.22), painted(GREEN if k % 2 else LIME, (lambda xx, yy, zz: yy < y - 0.12, DGREEN))))
        parts.append(blob((x, -0.48 + (0.05 if k < 2 else -0.04 * (k - 1)), 0.08), (0.06, 0.05, 0.06), DGREEN))
    for s in (1, -1):
        parts.append(rod((-0.40 + s * 0.14, 0.34, 0), (-0.40 + s * 0.22, 0.64, 0), 0.02, DGREEN))
        parts.append(blob((-0.40 + s * 0.22, 0.66, 0), (0.07, 0.07, 0.07), RED))
        parts += eye_white((-0.40 + s * 0.13, 0.10, 0.27), 0.10, (s * 0.15, 0, 1), 0.06)
    parts += cheeks((-0.64, -0.16), -0.02, 0.26, r=0.05)
    return parts


def firefly():
    """Firefly: a slate bug, a big eye with its white, pale wings, a glowing yellow tail, twinkles"""
    parts = [blob((-0.40, 0.08, 0), (0.28, 0.26, 0.24), SLATE), blob((-0.02, -0.06, 0), (0.24, 0.22, 0.20), SLATE),
             glows(blob((0.34, -0.26, 0), (0.30, 0.24, 0.24), painted(YELLOW, (lambda x, y, z: y < -0.36, GOLDEN), (lambda x, y, z: y > -0.10, ICE))),
                   lambda x, y, z: (255, 252, 200) if y <= -0.10 else None),   # (its tail lights up while it sings)
             blob((0.18, 0.12, -0.05), (0.26, 0.14, 0.04), ICE, axis=(0, 0, 1), ang=-0.3)]
    for s in (1, -1):
        parts.append(rod((-0.48 + s * 0.08, 0.30, 0), (-0.46 + s * 0.20, 0.62, 0), 0.02, BLACK))
        parts += sparkle((-0.46 + s * 0.20, 0.66, 0), 0.06)
        parts += eye_white((-0.50, 0.12, s * 0.16), 0.10, (-0.5, 0.05, s), 0.07)
        for k in range(3):
            parts.append(rod((-0.10 + 0.12 * k, -0.20, s * 0.10), (-0.14 + 0.12 * k, -0.52, s * 0.16), 0.02, BLACK))
    parts += sparkle((0.60, -0.10, 0.1), 0.06) + sparkle((0.70, -0.50, 0.1), 0.05) + sparkle((0.20, -0.72, 0.1), 0.05)
    return parts


def dino_body():
    """Triceratops and Stegosaurus: a green four-legged dino looking left, a pale belly"""
    body = painted(GREEN, (lambda x, y, z: z > 0.12 and y < -0.16 and abs(x - 0.18) < 0.30, LEAF))
    parts = [blob((0.18, -0.20, 0), (0.50, 0.32, 0.34), body),
             rod((0.62, -0.30, 0), (0.88, -0.44, 0), 0.14, GREEN, r2=0.03),
             blob((-0.42, -0.18, 0), (0.26, 0.22, 0.22), painted(GREEN, (smile(-0.52, -0.28, 0.1, 0.06), INK)))]
    for x in (-0.05, 0.42):
        for sz in (1, -1):
            parts.append(rod((x, -0.40, sz * 0.18), (x, -0.76, sz * 0.18), 0.10, DGREEN))
    for sz in (1, -1):
        parts += eye_white((-0.48, -0.10, sz * 0.15), 0.09, (-0.4, 0.05, sz), 0.06)
        parts.append(blob((-0.38, -0.24, sz * 0.19), (0.05, 0.035, 0.02), PINK))
    return parts


def triceratops():
    """Triceratops: a frill of orange with yellow knobs, three cream horns"""
    parts = dino_body()
    parts.append(blob((-0.18, 0.18, -0.02), (0.32, 0.36, 0.10), painted(ORANGE, (lambda x, y, z: y > 0.32, RUST)), axis=(0, 0, 1), ang=0.3))
    for k in range(5):
        a = math.pi * (0.15 + 0.7 * k / 4)
        parts.append(blob((-0.18 + 0.36 * math.cos(a), 0.18 + 0.36 * math.sin(a), -0.02), (0.07, 0.07, 0.07), YELLOW))
    parts += [rod((-0.56, -0.06, 0), (-0.72, 0.08, 0), 0.045, CREAM, r2=0.014)]   # (horns: points thick enough to keep)
    for sz in (1, -1):
        parts.append(rod((-0.36, 0.06, sz * 0.10), (-0.48, 0.40, sz * 0.12), 0.05, CREAM, r2=0.016))
    return parts


def stegosaurus():
    """Stegosaurus: a row of big orange plates with yellow hearts down its back, a spiky cream tail"""
    parts = dino_body()
    for k in range(7):
        x = -0.20 + 0.12 * k
        r = 0.16 + 0.07 * math.sin(math.pi * k / 6)
        yc = 0.08 + 0.5 * r
        plate = painted(ORANGE, (lambda xx, yy, zz, cx=x, cy=yc, r=r: abs(xx - cx) + abs(yy - cy) < r * 0.35, YELLOW))
        parts.append(prism((x, yc, 0), r, 0.05, plate, ang=0.0))
    for sz in (1, -1):
        parts.append(rod((0.84, -0.42, 0), (0.92, -0.26, sz * 0.10), 0.03, CREAM, r2=0.005))
    return parts


def pizza():
    """Pizza: a thick slice pointing down, a tan crust, yellow cheese, pepperoni, a face"""
    cheese = painted(YELLOW, *[(lambda x, y, z, cx=cx, cy=cy: z > 0 and (x - cx) ** 2 + (y - cy) ** 2 < 0.010, RED)
                               for cx, cy in ((-0.38, 0.28), (0.30, 0.28), (0.0, -0.10))],
                     (lambda x, y, z: z > 0 and math.sin(x * 30) * math.sin(y * 27) > 0.93, GREEN))
    parts = [prism((0, 0.04, 0), 0.62, 0.20, cheese, ang=math.pi),
             rod((-0.66, 0.40, 0), (0.66, 0.40, 0), 0.13, (230, 178, 115)),
             blob((0.02, -0.60, 0.05), (0.06, 0.12, 0.06), YELLOW), blob((0.02, -0.72, 0.05), (0.07, 0.07, 0.07), YELLOW),
             blob((-0.30, 0.16, 0.10), (0.05, 0.09, 0.04), YELLOW)]   # (melty cheese)
    for cx, cy in ((-0.38, 0.28), (0.30, 0.28), (0.0, -0.10)):
        parts.append(blob((cx, cy, 0.10), (0.10, 0.10, 0.03), RED))
    parts += whites([(-0.12, 0.08, 0.11), (0.12, 0.08, 0.11)], 0.08, 0.05)
    sing_at((0, -0.06, 0.11), 0.08)                          # (its mouth, to sing with)
    return parts


def donut():
    """Donut: a ring of dough with pink icing and sprinkles, a face on the front"""
    icing = painted(ROSE, *[(lambda x, y, z, a=a, c=c: (x - 0.36 * math.cos(a)) ** 2 + (y + 0.08 - 0.36 * math.sin(a)) ** 2 < 0.0018 and z > 0.1, c)
                            for a, c in ((0.5, SKY), (1.6, YELLOW), (2.6, WHITE), (3.6, LIME), (5.0, SKY), (5.8, YELLOW))])
    parts = [ring((0, -0.10, -0.04), 0.40, 0.24, (189, 129, 65), to=(0, 0, 1)),
             ring((0, -0.08, 0.04), 0.40, 0.21, icing, to=(0, 0, 1))]
    # the face on the flat front of the ring below the hole, where the dough faces straight out (on the ring's inner
    # slope, nearer the hole, the eyes would be pulled into slants on the screen)
    parts += whites([(-0.17, -0.42, 0.25), (0.17, -0.42, 0.25)], 0.08, 0.05)
    parts += cheeks((-0.32, 0.32), -0.50, 0.23, r=0.05)
    parts.append(blob((0, -0.56, 0.25), (0.05, 0.015, 0.02), INK))
    sing_at((0, -0.54, 0.25), 0.07)                          # (its mouth, to sing with)
    return parts


def banana():
    """Banana: a smooth curved banana, a brown stem, a happy face"""
    pts = []
    for k in range(13):
        a = math.radians(70 - 115 * k / 12)
        pts.append((-0.62 + 0.70 * math.cos(a), -0.08 + 0.70 * math.sin(a), 0.20 * math.sin(math.pi * (k + 1) / 14) + 0.06))
    skin = painted(YELLOW, (lambda x, y, z: x > 0.05 + 0.2 * (y + 0.1), (238, 165, 24)))
    parts = []
    for (x0, y0, r0), (x1, y1, r1) in zip(pts, pts[1:]):        # one smooth curve, not beads
        parts.append(rod((x0, y0, 0), (x1, y1, 0), r0, skin, r2=r1))
        parts.append(blob((x1, y1, 0), (r1, r1, r1 * 0.95), skin))
    parts += [rod((-0.38, 0.56, 0), (-0.40, 0.72, 0), 0.04, HAIR), blob((-0.40, 0.73, 0), (0.05, 0.03, 0.05), DARK)]
    parts += eyes([(-0.08, 0.10, 0.18), (0.10, 0.08, 0.18)], 0.05)
    parts += cheeks((-0.16, 0.18), -0.04, 0.17, r=0.04)
    parts.append(blob((0.01, -0.04, 0.19), (0.04, 0.012, 0.015), INK))
    sing_at((0.01, -0.02, 0.19), 0.05)                          # (its mouth, to sing with)
    return parts


def train():
    """Train: a blue engine with yellow bands, a red cab with a driver, a chimney puffing, black wheels"""
    boiler = painted(BLUE, (lambda x, y, z: abs(x + 0.40) < 0.03 or abs(x + 0.10) < 0.03, YELLOW))
    parts = [rod((-0.62, -0.26, 0), (0.06, -0.26, 0), 0.22, boiler), blob((-0.66, -0.26, 0), (0.05, 0.08, 0.08), YELLOW),
             box((0.36, -0.12, 0), (0.30, 0.40, 0.26), 0.03, painted(RED, (lambda x, y, z: y > 0.22, CRIMSON))),
             box((0.38, 0.06, 0.24), (0.14, 0.13, 0.03), 0.01, ICE), blob((0.38, 0.04, 0.24), (0.07, 0.07, 0.04), SKIN),
             blob((0.38, 0.11, 0.25), (0.08, 0.03, 0.04), NAVY),
             rod((-0.40, -0.04, 0), (-0.40, 0.28, 0), 0.07, BLACK, r2=0.09), rod((-0.40, 0.28, 0), (-0.40, 0.34, 0), 0.10, SLATE),
             blob((-0.28, 0.52, 0), (0.16, 0.09, 0.08), WHITE), blob((-0.42, 0.46, 0), (0.10, 0.07, 0.07), WHITE)]
    for x in (-0.48, -0.10, 0.36):
        for sz in (1, -1):
            parts += wheel((x, -0.56, sz * 0.22), 0.16)
    return parts


def firetruck():
    """Fire Truck: a red truck, a white stripe, a ladder on top, a driver in a yellow helmet, a pink light"""
    body = painted(RED, (lambda x, y, z: abs(y + 0.16) < 0.035, WHITE), (lambda x, y, z: y < -0.30, CRIMSON))
    parts = [box((-0.18, -0.18, 0), (0.56, 0.22, 0.28), 0.04, body), box((0.56, -0.06, 0), (0.24, 0.34, 0.28), 0.05, RED),
             box((0.60, 0.06, 0.26), (0.13, 0.13, 0.03), 0.01, ICE), blob((0.60, 0.02, 0.26), (0.06, 0.06, 0.04), SKIN),
             blob((0.60, 0.10, 0.26), (0.08, 0.04, 0.05), YELLOW),
             rod((0.56, 0.28, 0), (0.56, 0.36, 0), 0.06, SLATE), blob((0.56, 0.40, 0), (0.06, 0.05, 0.05), ROSE)]
    # the ladder: a solid plank, its rails and rungs painted on. (Rails and rungs as rods made one piece full of holes,
    # which a slice's outline, drawn round its middle, can't follow: the screen lost the whole ladder)
    ladder = painted(SLATE, (lambda x, y, z: abs(z) > 0.10 or ((x + 0.68) % 0.13) < 0.045, PALE))
    parts += [box((-0.22, 0.11, 0), (0.50, 0.035, 0.15), 0.012, ladder),
              rod((-0.50, 0.04, 0), (-0.50, 0.09, 0), 0.03, SLATE), rod((0.10, 0.04, 0), (0.10, 0.09, 0), 0.03, SLATE)]
    for x in (-0.44, 0.48):
        for sz in (1, -1):
            parts += wheel((x, -0.48, sz * 0.24), 0.17)
    return parts


def schoolbus():
    """School Bus: a long yellow bus, five children in its windows, a red stop sign, black stripes"""
    body = painted(YELLOW, (lambda x, y, z: abs(y + 0.06) < 0.025 or abs(y + 0.26) < 0.02, BLACK), (lambda x, y, z: y > 0.32, (238, 165, 24)))
    parts = [box((0, -0.05, 0), (0.80, 0.40, 0.30), 0.06, body), blob((-0.84, 0.08, 0.1), (0.08, 0.08, 0.03), RED)]
    for k, col in enumerate((SKIN, PINK, (189, 129, 65), LIGHTPINK, SKIN)):
        x = -0.62 + 0.31 * k
        for sz in (1, -1):
            parts.append(box((x, 0.14, sz * 0.29), (0.12, 0.12, 0.02), 0.01, ICE))
            parts.append(blob((x, 0.12, sz * 0.29), (0.07, 0.07, 0.03), col))
    for x in (-0.52, 0.50):
        for sz in (1, -1):
            parts += wheel((x, -0.48, sz * 0.26), 0.18)
    return parts


def helicopter():
    """Helicopter: a red helicopter, a pale window round its nose with a pilot, a tail and fin, a rotor and skids"""
    body = painted(RED, (lambda x, y, z: ((x + 0.36) / 0.24) ** 2 + ((y - 0.02) / 0.17) ** 2 < 1, ICE),
                   (lambda x, y, z: y < -0.26, CRIMSON))
    parts = [blob((-0.20, -0.06, 0), (0.44, 0.30, 0.30), body), rod((0.18, -0.02, 0), (0.70, 0.06, 0), 0.12, RED, r2=0.05),
             blob((0.74, 0.20, 0), (0.05, 0.16, 0.03), RED), blob((-0.40, 0.02, 0.16), (0.07, 0.07, 0.07), SKIN),
             blob((-0.40, 0.09, 0.16), (0.08, 0.03, 0.07), NAVY),
             rod((-0.16, 0.24, 0), (-0.16, 0.38, 0), 0.05, LGREY), rod((-0.84, 0.40, 0), (0.52, 0.40, 0), 0.03, SLATE)]
    for sz in (1, -1):
        parts.append(rod((-0.40, -0.32, sz * 0.16), (-0.40, -0.48, sz * 0.18), 0.02, SLATE))
        parts.append(rod((0.02, -0.32, sz * 0.16), (0.02, -0.48, sz * 0.18), 0.02, SLATE))
        parts.append(rod((-0.62, -0.50, sz * 0.18), (0.18, -0.50, sz * 0.18), 0.03, SLATE))
    return parts


def hotdog():
    """Hot Dog: a sausage tucked into a bun that wraps up round it, mustard and ketchup zigzags, a face on the bun"""
    sausage = painted((205, 93, 65), (lambda x, y, z: abs(y - 0.12 - 0.05 * math.asin(math.sin(x * 20))) < 0.018, YELLOW),
                      (lambda x, y, z: abs(y - 0.18 - 0.04 * math.asin(math.sin(x * 16 + 1))) < 0.012, RED),
                      (lambda x, y, z: y < 0.0, (156, 56, 49)))
    bun = painted(SKIN, (lambda x, y, z: y < -0.42, (189, 129, 65)), (smile(0, -0.40, 0.22, 0.06), INK))
    parts = [blob((0, -0.22, 0), (0.68, 0.30, 0.36), bun),
             rod((-0.72, 0.04, 0), (0.72, 0.04, 0), 0.14, sausage),
             blob((-0.72, 0.04, 0), (0.14, 0.14, 0.14), sausage), blob((0.72, 0.04, 0), (0.14, 0.14, 0.14), sausage)]
    for sz in (1, -1):                                           # the bun's sides, up round the sausage
        parts.append(blob((0, -0.04, sz * 0.22), (0.64, 0.14, 0.10), SKIN))
    parts += whites([(-0.18, -0.28, 0.29), (0.18, -0.28, 0.29)], 0.10, 0.06)
    parts += cheeks((-0.36, 0.36), -0.34, 0.26, r=0.05)
    return parts


def goldducky():
    """Gold Ducky: Ducky's shape in gold, a crown with red and blue gems, twinkles all round"""
    parts, hc, hr = duck_shape(painted(GOLDEN, (lambda x, y, z: y < -0.60, (238, 165, 24))), (238, 165, 24), ORANGE, RUST, PINK)
    parts.append(rod((-0.24, 0.50, 0), (-0.24, 0.60, 0), 0.15, YELLOW, r2=0.17))
    for k in range(5):
        a = 2 * math.pi * k / 5
        parts.append(rod((-0.24 + 0.15 * math.cos(a), 0.58, 0.15 * math.sin(a)),
                         (-0.24 + 0.16 * math.cos(a), 0.70, 0.16 * math.sin(a)), 0.035, YELLOW, r2=0.005))
    parts += [blob((-0.40, 0.56, 0), (0.035, 0.035, 0.03), RED), blob((-0.34, 0.56, 0.12), (0.03, 0.03, 0.03), SKY),
              blob((-0.34, 0.56, -0.12), (0.03, 0.03, 0.03), SKY)]
    parts += sparkle((-0.80, 0.56, 0), 0.06) + sparkle((0.30, 0.60, 0), 0.06) + sparkle((0.82, 0.52, 0), 0.05) + \
        sparkle((-0.80, -0.10, 0), 0.05)
    return parts


# ------------------------------------------------- Rainbow Wave's own ---
def officedad():
    """Office Dad: glasses, a moustache, a blue shirt and red tie, a mug of coffee"""
    parts = [blob((0, 0.26, 0), (0.32, 0.34, 0.30), painted(SKIN, (smile(0, 0.04, 0.24, 0.07), INK))),
             blob((0, 0.46, -0.05), (0.33, 0.18, 0.29), HAIR),
             rod((0, 0.0, 0), (0, -0.14, 0), 0.12, SKIN),
             blob((0, -0.44, 0), (0.46, 0.34, 0.30), painted(LBLUE, (lambda x, y, z: x > 0.32, BLUE))),
             blob((-0.10, -0.15, 0.20), (0.09, 0.07, 0.05), WHITE, axis=(0, 0, 1), ang=0.5),
             blob((0.10, -0.15, 0.20), (0.09, 0.07, 0.05), WHITE, axis=(0, 0, 1), ang=-0.5),
             rod((0, -0.16, 0.25), (0, -0.50, 0.29), 0.045, RED, r2=0.07),                   # the tie
             blob((0, 0.12, 0.29), (0.13, 0.045, 0.04), HAIR),                               # the moustache
             rod((0.40, -0.36, 0.0), (0.44, -0.52, 0.18), 0.09, LBLUE),                        # his arm, and the mug
             rod((0.46, -0.66, 0.26), (0.46, -0.42, 0.26), 0.10, WHITE), blob((0.46, -0.42, 0.26), (0.08, 0.02, 0.08), BROWN),
             ring((0.58, -0.54, 0.26), 0.06, 0.02, WHITE, to=(0, 0, 1)), blob((0.38, -0.54, 0.30), (0.06, 0.06, 0.06), SKIN)]
    for s in (1, -1):
        parts.append(blob((s * 0.32, 0.26, 0), (0.05, 0.08, 0.05), SKIN))                   # ears
        parts.append(ring((s * 0.12, 0.30, 0.29), 0.09, 0.018, SLATE, to=(0, 0, 1)))       # glasses
        parts += eye((s * 0.12, 0.30, 0.25), 0.055, (s * 0.15, 0, 1))
    parts.append(rod((-0.03, 0.30, 0.30), (0.03, 0.30, 0.30), 0.015, SLATE))
    parts += cheeks((-0.22, 0.22), 0.16, 0.25, r=0.05)
    return parts


def bagpipe():
    """Bagpipe: a plaid bag with a face, three drones with gold tips, a cord and tassel, a chanter and a blowpipe"""
    face = lambda x, y, z: z > 0.25 and abs(x) < 0.30 and -0.48 < y < -0.06
    bag = painted(RED, (face, RED), (lambda x, y, z: abs(math.sin(y * 11)) < 0.12, YELLOW),
                  (lambda x, y, z: abs(math.sin(x * 9)) < 0.15 or abs(math.sin(y * 9 + 1)) < 0.15, DGREEN))
    parts = [blob((0, -0.28, 0), (0.55, 0.42, 0.40), bag)]
    for x0, x1, top in ((-0.28, -0.46, 0.44), (0.0, -0.04, 0.60), (0.28, 0.48, 0.40)):
        parts.append(rod((x0, 0.05, -0.08), (x1, top, -0.10), 0.045, BROWN))
        parts.append(blob((x1, top + 0.03, -0.10), (0.07, 0.05, 0.07), GOLD))
    parts += [rod((-0.38, 0.30, -0.09), (0.38, 0.28, -0.09), 0.015, RED), blob((0.20, 0.18, -0.09), (0.03, 0.08, 0.03), RED),
              rod((0.34, -0.58, 0.18), (0.50, -0.78, 0.24), 0.05, BROWN),               # the chanter
              rod((-0.48, -0.12, 0.10), (-0.74, 0.04, 0.16), 0.035, BROWN)]             # the blowpipe
    parts += whites([(-0.13, -0.18, 0.36), (0.13, -0.18, 0.36)], 0.08, 0.05)
    parts += grin(0, -0.36, 0.37, 0.09)
    parts += cheeks((-0.26, 0.26), -0.30, 0.34)
    return parts


def skateboard():
    """Skateboard: a purple deck kicked up, a lightning bolt and a face on it, silver trucks, teal wheels"""
    a = 0.35
    u, v = np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])
    def deck(x, y, z):
        p = np.array([x, y + 0.1, 0.0])
        s_, t_ = p @ u, p @ v
        if z > 0 and abs(t_) > 0.18:
            return LILAC
        if z > 0 and abs(s_ - 0.05) < 0.30 and abs(t_ - 0.8 * (s_ - 0.05) * (1 if s_ < 0.05 else -1) * 0.3) < 0.05:
            return YELLOW
        return PURPLE
    c = np.array([0, -0.10, 0.0])
    parts = [blob(tuple(c), (0.80, 0.24, 0.07), deck, axis=(0, 0, 1), ang=a)]
    for s in (1, -1):
        parts += eye_white(tuple(c + u * s * 0.40 + v * 0.04 + (0, 0, 0.03)), 0.10, (s * 0.1, 0.05, 1), 0.06)
        w = c + u * s * 0.50 - v * 0.22                      # a truck under the deck, two wheels on its axle
        parts.append(rod(tuple(w + v * 0.12), tuple(w), 0.035, SILVER))
        parts.append(rod(tuple(w + (0, 0, -0.16)), tuple(w + (0, 0, 0.16)), 0.02, SILVER))
        for t in (1, -1):
            parts.append(rod(tuple(w + (0, 0, t * 0.12)), tuple(w + (0, 0, t * 0.22)), 0.09, TEAL))   # the wheels
    parts += grin(0.0, -0.16, 0.06, 0.08)
    return parts


def sillygoose():
    """Silly Goose: a white goose honking, wings up, one big eye and one small, a tongue out"""
    parts = [blob((0.10, -0.38, 0), (0.42, 0.28, 0.30), painted(WHITE, (lambda x, y, z: y < -0.56, PALE))),
             blob((0.50, -0.20, 0), (0.16, 0.12, 0.10), WHITE, axis=(0, 0, 1), ang=0.7),        # the tail, up
             rod((-0.18, -0.28, 0), (-0.26, 0.28, 0), 0.10, WHITE),                                # the neck
             blob((-0.26, 0.38, 0), (0.17, 0.15, 0.15), WHITE),
             rod((-0.38, 0.38, 0), (-0.66, 0.38, 0), 0.06, ORANGE, r2=0.035),                     # the beak, open
             rod((-0.38, 0.32, 0), (-0.60, 0.29, 0), 0.04, ORANGE, r2=0.025),
             blob((-0.56, 0.32, 0), (0.06, 0.025, 0.035), ROSE)]                                 # its tongue
    sing_at((-0.62, 0.34, 0), 0.05, n=(-1, 0, 0), front=0.0)
    for s in (1, -1):
        parts.append(blob((0.12, -0.12, s * 0.30), (0.30, 0.10, 0.06), PALE, axis=(0, 0, 1), ang=0.7))   # wings up
        parts.append(rod((0.02 + 0.16 * (s > 0), -0.62, 0.10 * s), (0.02 + 0.16 * (s > 0), -0.74, 0.10 * s), 0.03, ORANGE))
        parts.append(blob((-0.04 + 0.16 * (s > 0), -0.76, 0.10 * s), (0.10, 0.025, 0.07), ORANGE))
    parts += eye_white((-0.30, 0.44, 0.12), 0.075, (-0.4, 0.1, 1), 0.045)             # (one big eye,
    parts += eye_white((-0.30, 0.44, -0.12), 0.05, (-0.4, 0.1, -1), 0.03)             #  one small)
    parts += cheeks((-0.34,), 0.32, 0.13, r=0.04)
    return parts


def coolsun():
    """Cool Sun: a yellow sun in black shades, a big grin, gold and orange rays all round that flare while it sings"""
    parts = [blob((0, -0.06, 0), (0.44, 0.44, 0.34), YELLOW),
             blob((0, 0.04, 0.30), (0.36, 0.09, 0.06), BLACK, rough=0.08),                      # the shades
             blob((-0.14, 0.0, 0.31), (0.13, 0.08, 0.05), BLACK, rough=0.08),
             blob((0.14, 0.0, 0.31), (0.13, 0.08, 0.05), BLACK, rough=0.08),
             rod((-0.20, 0.07, 0.36), (-0.12, 0.10, 0.36), 0.012, SKY), rod((0.08, 0.07, 0.36), (0.16, 0.10, 0.36), 0.012, SKY)]
    for k in range(12):
        a = 2 * math.pi * k / 12
        d = np.array([math.cos(a), math.sin(a), 0.0])
        base = np.array([0, -0.06, 0]) + d * 0.40
        parts.append(glows(rod(tuple(base), tuple(base + d * 0.30), 0.09, GOLD if k % 2 else ORANGE, r2=0.01),
                           lambda x, y, z: (255, 246, 160) if math.hypot(x, y + 0.06) > 0.62 else None))   # (their
                                                                                             # tips flare while it sings)
    parts += grin(0, -0.24, 0.31, 0.14, colour=RUST, r=0.022, n=9)
    parts += cheeks((-0.28, 0.28), -0.18, 0.28)
    return parts


HAND = {"PINK DUCKY": pinkducky, "GIRAFFE": giraffe, "GOO": goo, "GOOBERT": goobert, "SPOTTY PUP": spottypup,
        "FUZZY": fuzzy, "BIG BLUE": bigblue, "SCISSORS": scissors, "GHOST": ghost, "SPIDER": spider,
        "BUTTERFLY": butterfly, "FROG": frog, "ROBOT": robot, "RAINBOW": rainbow, "PRINCESS DUCKY": princessducky,
        "FOX": fox, "CHICK": chick, "PUMPKIN": pumpkin, "BUNNY": bunny, "PANDA": panda, "PENGUIN": penguin, "OWL": owl,
        "BEE": bee, "LADYBUG": ladybug, "DINO": dino, "WHALE": whale, "OCTOPUS": octopus, "FISH": fish,
        "TURTLE": turtle, "ICE CREAM": icecream, "CUPCAKE": cupcake, "ROCKET": rocket, "STRAWBERRY": strawberry,
        "STAR": star, "T-REX": trex, "BAT": bat, "HORSE": horse, "CACTUS": cactus, "VACUUM": vacuum, "ALIEN": alien,
        "BEAT BOT": beatbot, "TOY DRUM": toydrum, "BONGO": bongo, "MONKEY": monkey, "ELEPHANT": elephant,
        "RACE CAR": racecar, "JELLYFISH": jellyfish, "BEAR": bear, "SNOWMAN": snowman, "CRAB": crab, "WOLF": wolf,
        "CAMEL": camel, "SCIENTIST": scientist, "SUNFLOWER": sunflower, "RAINBOW MOM": rainbowmom,
        "DRAGON DUCK": dragonduck, "GREEN GRANNY": greengranny, "GREEN QUEEN": greenqueen, "KING AXOLOTL": kingaxolotl,
        "PIXIE": pixie, "MORNING GLORY": morningglory, "ALLEY CAT": alleycat, "LION CUB": lioncub, "SQUIRREL": squirrel,
        "GOLDENROD": goldenrod, "PIANO PAL": pianopal, "FLUTE BIRD": flutebird, "SAX CAT": saxcat, "COW": cow, "PIG": pig,
        "SHEEP": sheep, "SHARK": shark, "SEAHORSE": seahorse, "STARFISH": starfish, "SNAIL": snail,
        "CATERPILLAR": caterpillar, "FIREFLY": firefly, "TRICERATOPS": triceratops, "STEGOSAURUS": stegosaurus,
        "PIZZA": pizza, "DONUT": donut, "BANANA": banana, "TRAIN": train, "FIRE TRUCK": firetruck,
        "SCHOOL BUS": schoolbus, "HELICOPTER": helicopter, "HOT DOG": hotdog, "GOLD DUCKY": goldducky,
        "OFFICE DAD": officedad, "BAGPIPE": bagpipe, "SKATEBOARD": skateboard, "SILLY GOOSE": sillygoose,
        "COOL SUN": coolsun}
