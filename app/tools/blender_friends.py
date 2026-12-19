#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the friends modelled in 3D in Blender, from their icons, for the screen to slice and spin (a try).

Each friend is built from smooth, finely divided parts in its icon's own shapes and colours: Ducky's body, head,
upswept tail, two-part bill and wings; Kitty's head, ears and muzzle; Stretch's box, spring and jester's hat; and so on.
The eyes are the icons' made bigger: glossy black, a bright glint and a small one. The parts are fused into one surface
(a voxel remesh, then smoothed, so the joins round off), and that surface is sliced into what the screen draws: for
each of the slices, each piece's centre and, at each angle round it, the edge's distance, colour (the nearest part's)
and the surface's direction, packed into three bytes (write: app/sculpt_art.h). Cycles renders a turntable of each to
look at first.

Needs Blender as a Python module (pip install bpy==5.3.0). From the top:

    python3 app/tools/blender_friends.py      (writes app/sculpt_art.h and app/build/blender_turntable.png)

Coordinates here are the screen's: x to the right, y up, z toward you when the friend starts its turn. Blender's are
x, y away from you, z up: a point (x, y, z) here is (x, -z, y) there.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sculpt_art as SA                    # noqa: E402  (the slices' sizes, pieces() and write())

APP = Path(__file__).resolve().parents[1]
ROWS, ANG, LOOPS = SA.ROWS, SA.ANG, SA.LOOPS
WARP = 0.5          # the angles round each slice, closer together toward the front (where the faces are): angle k is
                    # t + WARP cos t, t = k turns / ANG; twice as close at the front, two-thirds as close at the back


def angles():
    t = np.arange(ANG) * 2 * math.pi / ANG
    return t + WARP * np.cos(t)


def B(x, y, z):
    """the screen's coordinates to Blender's"""
    return (x, -z, y)


# ------------------------------------------------------------- the parts ---
class Part:
    """a coloured part: a Blender object and its colour (an RGB, or a function of the screen's x, y, z)"""

    def __init__(self, obj, colour):
        self.obj, self.colour, self.eye, self.glow = obj, colour, False, None

    def rgb(self, p):
        if callable(self.colour) and FIT[3]:   # (fitted: the colour is the model's own, where it was built)
            p = FIT[0] + (np.array(p, float) - FIT[0] - FIT[2]) / FIT[1]
        return self.colour(*p) if callable(self.colour) else self.colour


def material(rgb, rough=0.45):
    m = bpy.data.materials.new("c%02x%02x%02x" % rgb)
    m.use_nodes = True                     # (Blender 5 still wants it; 6 drops it)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = [(c / 255) ** 2.2 for c in rgb] + [1.0]
    bsdf.inputs["Roughness"].default_value = rough
    return m


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def place(o, to=None, axis=None, ang=0.0):
    """turn an object: its own up (the screen's y) toward `to`, or by ang radians round `axis` (screen coordinates)"""
    o.rotation_mode = "QUATERNION"
    if to is not None:
        o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(B(*unit(to))))
    elif axis is not None:
        o.rotation_quaternion = Quaternion(Vector(B(*unit(axis))), ang)


def finish(o, colour, show, rough):
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material(show or (colour if not callable(colour) else colour(0, 0, 0)), rough))
    return Part(o, colour)


def blob(c, r, colour, to=None, axis=None, ang=0.0, show=None, rough=0.45):
    """an ellipsoid at c with radii r (screen x, y, z), turned (see place)"""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, location=B(*c))
    o = bpy.context.object
    o.scale = (r[0], r[2], r[1])
    place(o, to, axis, ang)
    part = finish(o, colour, show, rough)
    part.c, part.rad = np.array(c, float), float(max(r))
    return part


def box(c, half, bevel, colour, show=None):
    bpy.ops.mesh.primitive_cube_add(location=B(*c))
    o = bpy.context.object
    o.scale = (half[0], half[2], half[1])
    bpy.ops.object.transform_apply(scale=True)
    m = o.modifiers.new("bevel", "BEVEL")
    m.width, m.segments = bevel, 6
    return finish(o, colour, show, 0.45)


def rod(a, b, r, colour, r2=None):
    """a round rod (or a cone, with r2 at b) from a to b"""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r, radius2=r if r2 is None else r2,
                                    depth=float(np.linalg.norm(d)), location=B(*((a + b) / 2)))
    o = bpy.context.object
    place(o, to=d)
    return finish(o, colour, None, 0.45)


def ring(c, big, small, colour, to=(0, 1, 0)):
    """a torus round c, its hole along `to`"""
    bpy.ops.mesh.primitive_torus_add(major_radius=big, minor_radius=small, major_segments=64, minor_segments=20,
                                     location=B(*c))
    o = bpy.context.object
    place(o, to=to)
    return finish(o, colour, None, 0.45)


BLACK, WHITE, INK = (16, 14, 22), (255, 255, 255), (49, 24, 57)
DARK, TONGUE = (24, 20, 32), (238, 64, 148)              # an open mouth: inside, and its tongue

# The face's moving parts. Eyes are parts made by eye() and the like (Part.eye); to blink, the screen paints each of
# their points the colour of the part nearest it that is not an eye: the lid. Mouths are spots recorded while a friend
# is built (sing_at; smile(), and blender_crew.py's mouth() and grin() record their own): to sing, the screen paints
# an open mouth there, a little or wide. Both are colours only, worked out here and written beside the slices.
MOUTHS = []                                              # this friend's: (centre, half-width, facing, how far back)
NO_BLINK = {"BOOMBOX"}                                   # (its eyes are its speakers)
NO_SING = {"PUMPKIN"}                                    # (its grin is carved)


def sing_at(c, w, n=(0, 0, 1), front=-0.15):
    """a mouth at c (on or just inside the face), w wide each side of it, facing n; points further back along n than
    front are never part of it"""
    MOUTHS.append((np.array(c, float), float(w), unit(n), float(front)))


def glows(part, lit):
    """a part that lights up while a note sounds: lit is its colour lit (an RGB, or a function of x, y, z giving one,
    or None where it stays as it is). The screen puts the lit colours on as a patch (face_fx's 3), like a mouth"""
    part.glow = lit if callable(lit) else (lambda x, y, z: lit)
    return part


def as_eye(parts, g=(0, 0, 1)):
    """parts that make an eye (the first its ball), looking along g. An eye set in a face is painted on it when the
    friend is sliced, not stuck out of it (slice_model)"""
    for p in parts:
        p.eye, p.axis, p.group = True, unit(g), parts
    return parts


def eye(c, r, gaze):
    """an eye like the icons', made bigger: a glossy black ball, a bright glint up and to one side, a small one below"""
    g, c = unit(gaze), np.array(c, float)
    side = unit(np.cross([0, 1, 0], g)) if abs(g[1]) < 0.9 else np.array([1.0, 0, 0])
    up = unit(np.cross(g, side))
    hi1, hi2 = unit(g + 0.55 * up - 0.45 * side), unit(g - 0.45 * up + 0.4 * side)
    return as_eye([blob(tuple(c), (r, r, r), BLACK, rough=0.08),
                   blob(tuple(c + hi1 * (r * 0.92)), (r * 0.24,) * 3, WHITE),
                   blob(tuple(c + hi2 * (r * 0.97)), (r * 0.1,) * 3, WHITE)], g)


def eye_white(c, r, gaze, pupil):
    """an eye with a white, as some icons draw them: a white ball, a black pupil looking along gaze, a glint"""
    g, c = unit(gaze), np.array(c, float)
    side = unit(np.cross([0, 1, 0], g)) if abs(g[1]) < 0.9 else np.array([1.0, 0, 0])
    up = unit(np.cross(g, side))
    pc = c + g * (r - pupil * 0.6)
    hi = unit(g + 0.55 * up - 0.45 * side)
    return as_eye([blob(tuple(c), (r, r, r), WHITE), blob(tuple(pc), (pupil,) * 3, BLACK, rough=0.08),
                   blob(tuple(pc + hi * (pupil * 0.95)), (pupil * 0.3,) * 3, WHITE)], g)


def eyes(cs, r, spread=0.25):
    """a pair facing you (+z), each looking a little outward"""
    out = []
    for c in cs:
        out += eye(c, r, (np.sign(c[0]) * spread, 0.05, 1.0))
    return out


def painted(base, *rules):
    """a colour that is `base` except where a rule (test(x, y, z), colour) holds, the first that does"""
    def f(x, y, z):
        for test, col in rules:
            if test(x, y, z):
                return col
        return base
    return f


def smile(cx, cy, z, width, colour=INK):
    """a test for a little smile painted at (cx, cy) on a face toward you: a gentle curve, its ends rising by
    0.45 of its half-width. It is the friend's mouth, to sing with"""
    sing_at((cx, cy, z), width)
    return lambda x, y, zz: zz > z and abs(x - cx) < width and abs(y - (cy + 0.45 * (x - cx) ** 2 / width)) < 0.022


# ----------------------------------------------------------- the friends ---
# the colours are the icons' own (crew_art.h)
YELLOW, AMBER, ORANGE, RUST, PINK = (255, 218, 41), (238, 165, 24), (255, 133, 32), (213, 89, 24), (255, 137, 197)
CREAM, ROSE, BROWN, TAN, MIDBROWN = (255, 246, 213), (238, 64, 148), (82, 48, 32), (230, 178, 115), (148, 93, 41)
TEAL, TEAL2, MINT = (32, 198, 189), (49, 178, 148), (106, 230, 197)
PURPLE, DPURPLE, LILAC = (148, 89, 230), (106, 56, 180), (205, 165, 255)
BLUE, DBLUE, SKY, GOLD, LIGHTPINK = (57, 129, 246), (24, 68, 172), (148, 206, 255), (255, 198, 41), (255, 202, 230)
GREEN, DGREEN, LIME, RED, SILVER, GREY = (65, 202, 90), (32, 129, 65), (180, 234, 65), (238, 52, 65), (213, 222, 238), (205, 214, 238)


def duck_shape(body, wing, bill, lower, cheek, with_eyes=True):
    """Ducky's shape, from its icon (facing left): the head sits right on the body"""
    hc, hr = np.array([-0.24, 0.24, 0.0]), 0.33
    parts = []
    if with_eyes:
        for s in (1, -1):
            d = unit([-0.55, 0.38, s * 0.74])
            parts += eye(tuple(hc + d * (hr - 0.03)), 0.075, d)      # (the icon's: small, black, a glint)
    parts += [blob((0.12, -0.36, 0), (0.62, 0.40, 0.46), body),
              blob((0.64, -0.14, 0), (0.18, 0.28, 0.17), body, axis=(0, 0, 1), ang=0.6),   # the tail, swept up
              blob(tuple(hc), (hr, hr, hr), body),                                       # the head
              blob((-0.58, 0.18, 0), (0.25, 0.07, 0.17), bill),                           # the bill
              blob((-0.54, 0.11, 0), (0.19, 0.05, 0.13), lower)]
    sing_at((-0.68, 0.15, 0), 0.13, n=(-1, 0, 0), front=0.0)   # (the bill opens at its tip)
    for s in (1, -1):
        parts.append(blob((0.24, -0.26, s * 0.42), (0.36, 0.20, 0.09), wing, axis=(0, 0, 1), ang=0.25))
        parts.append(blob((-0.36, 0.17, s * 0.27), (0.06, 0.06, 0.03), cheek))
    return parts, hc, hr


def ducky():
    parts, _, _ = duck_shape(painted(YELLOW, (lambda x, y, z: y < -0.60, AMBER)), AMBER, ORANGE, RUST, PINK)
    return parts


def coolducky():
    """Cool Ducky: Ducky's shape in green, a rainbow bucket hat, black sunglasses"""
    parts, hc, hr = duck_shape(painted(GREEN, (lambda x, y, z: y < -0.60, DGREEN)), DGREEN, ORANGE, RUST, PINK,
                               with_eyes=False)
    stripes = [RED, ORANGE, YELLOW, BLUE]
    parts.append(rod((-0.24, 0.43, 0), (-0.24, 0.46, 0), 0.36, PURPLE))                     # the brim
    parts.append(blob((-0.24, 0.51, 0), (0.25, 0.14, 0.25),
                      lambda x, y, z: stripes[min(3, max(0, int((0.64 - y) / 0.035)))]))
    for s in (1, -1):                                                                     # the sunglasses
        d = unit([-0.55, 0.38, s * 0.74])
        parts.append(blob(tuple(hc + d * (hr - 0.01)), (0.13, 0.09, 0.05), BLACK, to=(0, 1, 0), rough=0.08))
    parts.append(rod(tuple(hc + unit([-0.55, 0.38, 0.74]) * hr), tuple(hc + unit([-0.55, 0.38, -0.74]) * hr), 0.025, BLACK))
    return parts


def kitty():
    """Kitty: an orange tabby's head, cream muzzle, pink nose, whiskers"""
    fur = painted(ORANGE, (lambda x, y, z: y > 0.12 and math.sin(x * 22) > 0.72, RUST),
                  (lambda x, y, z: abs(x) > 0.44 and math.sin(y * 24) > 0.72, RUST),
                  (lambda x, y, z: z < -0.15 and math.sin(math.atan2(x, -z) * 9) > 0.6, RUST))   # (and round the back)
    parts = [blob((0, -0.08, 0), (0.62, 0.50, 0.48), fur)]
    for s in (1, -1):
        parts.append(rod((s * 0.36, 0.26, 0), (s * 0.52, 0.64, 0), 0.20, ORANGE, r2=0.01))      # the ears
        parts.append(rod((s * 0.37, 0.28, 0.1), (s * 0.50, 0.58, 0.08), 0.11, LIGHTPINK, r2=0.01))
        for k in (0, 1):                                                                     # the whiskers
            parts.append(rod((s * 0.30, -0.26 - 0.06 * k, 0.36), (s * 0.86, -0.20 - 0.12 * k, 0.22), 0.024, BROWN))   # (thick enough for a slice to keep)
    parts += [blob((0, -0.30, 0.30), (0.34, 0.22, 0.2),
                   painted(CREAM, (smile(0, -0.38, 0.4, 0.12), BROWN))),                     # the muzzle
              blob((0, -0.18, 0.48), (0.07, 0.05, 0.05), ROSE)]                              # the nose
    parts += eyes([(-0.24, 0.02, 0.36), (0.24, 0.02, 0.36)], 0.11)
    return parts


def pompom():
    """Pom-Pom: a spotted teal ball on orange feet"""
    fur = painted(TEAL, (smile(0, -0.14, 0.4, 0.09), INK),
                  (lambda x, y, z: math.sin(x * 13 + 1) * math.sin(y * 11) * math.sin(z * 12 + 2) > 0.45, MINT),
                  (lambda x, y, z: y < -0.4, TEAL2))
    parts = [blob((0, 0.0, 0), (0.60, 0.58, 0.55), fur)]
    for k in range(34):                                    # the fuzz all over it, as the icon's bumpy edge (not on the face)
        y = 1 - 2 * (k + 0.5) / 34
        a = k * 2.39996
        d = np.array([math.sqrt(1 - y * y) * math.cos(a), y, math.sqrt(1 - y * y) * math.sin(a)])
        if d[2] > 0.55 and abs(d[0]) < 0.6 and d[1] > -0.55:
            continue
        parts.append(blob(tuple(d * np.array([0.58, 0.56, 0.53])), (0.12, 0.12, 0.12), fur))
    for x, tip in ((-0.07, (-0.15, 0.76, 0)), (0.0, (0.02, 0.79, 0)), (0.07, (0.16, 0.75, 0))):   # the tuft
        parts.append(rod((x, 0.5, 0), tip, 0.05, TEAL, r2=0.01))
    for s in (1, -1):
        parts.append(blob((s * 0.25, -0.62, 0.12), (0.22, 0.12, 0.26), ORANGE))
        parts.append(blob((s * 0.36, -0.06, 0.43), (0.08, 0.05, 0.04), PINK))
    parts += eyes([(-0.2, 0.12, 0.48), (0.2, 0.12, 0.48)], 0.12)
    return parts


def wobble():
    """Wobble: a purple jelly with three bobbles"""
    jelly = painted(PURPLE, (lambda x, y, z: y < -0.62, DPURPLE), (lambda x, y, z: y > 0.0 and x < -0.25, LILAC))
    parts = [blob((0, -0.25, 0), (0.62, 0.42, 0.52), jelly), blob((0, -0.60, 0), (0.72, 0.17, 0.60), jelly)]
    for x, top, col in ((-0.22, (-0.36, 0.48, 0), YELLOW), (0.0, (0.0, 0.54, 0), ROSE), (0.22, (0.36, 0.48, 0), MINT)):
        parts.append(rod((x, 0.08, 0), top, 0.03, DPURPLE))
        parts.append(blob(top, (0.09, 0.09, 0.09), col))
    parts.append(blob((0, -0.38, 0.45), (0.14, 0.09, 0.06), painted(BLACK, (lambda x, y, z: y < -0.40, ROSE))))
    for s in (1, -1):
        parts.append(blob((s * 0.38, -0.25, 0.40), (0.08, 0.05, 0.04), PINK))
    parts += eyes([(-0.2, -0.10, 0.44), (0.2, -0.10, 0.44)], 0.12)
    sing_at((0, -0.36, 0.45), 0.13)                          # (its mouth, to sing with)
    return parts


def stretch():
    """Stretch: a jester out of a blue jack-in-the-box, on a spring"""
    boxc = painted(BLUE, (lambda x, y, z: z > 0.38 and abs(x) + abs(y + 0.52) * 1.2 < 0.14, YELLOW),
                   (lambda x, y, z: y > -0.32, DBLUE))
    parts = [box((0, -0.53, 0), (0.42, 0.23, 0.42), 0.04, boxc),
             rod((0.42, -0.50, 0), (0.54, -0.50, 0), 0.03, SILVER), rod((0.54, -0.50, 0), (0.54, -0.32, 0), 0.025, SILVER),
             blob((0.58, -0.30, 0), (0.06, 0.05, 0.05), RED)]          # the crank
    for k in range(4):
        parts.append(ring((0, -0.25 + 0.08 * k, 0), 0.14, 0.03, SILVER))
    parts += [ring((0, 0.07, 0), 0.22, 0.07, YELLOW),                                         # the ruff
              blob((0, 0.24, 0), (0.24, 0.22, 0.22), painted(MINT, (smile(0, 0.15, 0.15, 0.08), INK))),
              ring((0, 0.39, 0), 0.17, 0.04, PURPLE),                                        # the hat's band
              rod((-0.05, 0.42, 0), (-0.55, 0.54, 0), 0.13, RED, r2=0.02),
              rod((0.05, 0.42, 0), (0.55, 0.54, 0), 0.13, YELLOW, r2=0.02),
              blob((-0.57, 0.55, 0), (0.07, 0.07, 0.07), YELLOW), blob((0.57, 0.55, 0), (0.07, 0.07, 0.07), RED)]
    parts += eyes([(-0.09, 0.27, 0.18), (0.09, 0.27, 0.18)], 0.07, spread=0.3)
    return parts


def queen():
    """Queen Butterfly: blue and teal wings, a purple body, a crown and a wand"""
    def upper(s):
        return lambda x, y, z: (DBLUE if ((x - s * 0.42) / 0.38) ** 2 + (y / 0.30) ** 2 > 0.62 else
                                WHITE if math.sin(x * 30) * math.sin(y * 30) > 0.93 else SKY)

    def lower(s):
        return lambda x, y, z: MINT if ((x - s * 0.30) / 0.26) ** 2 + ((y + 0.42) / 0.26) ** 2 < 0.4 else TEAL
    parts = [blob((0, -0.25, 0), (0.09, 0.42, 0.09), DPURPLE), blob((0, 0.25, 0), (0.17, 0.16, 0.15), LILAC),
             rod((0, 0.37, 0), (0, 0.47, 0), 0.12, GOLD)]
    for x in (-0.08, 0.0, 0.08):
        parts.append(rod((x, 0.46, 0), (x, 0.60, 0), 0.04, GOLD, r2=0.005))
    for s in (1, -1):
        parts.append(blob((s * 0.42, 0.0, -0.05), (0.38, 0.30, 0.05), upper(s), axis=(0, 0, 1), ang=-s * 0.3))
        parts.append(blob((s * 0.30, -0.42, -0.05), (0.26, 0.26, 0.05), lower(s)))
    parts += [rod((0.45, -0.55, 0.12), (0.65, 0.25, 0.12), 0.02, SILVER), blob((0.67, 0.33, 0.12), (0.09, 0.09, 0.03), GOLD)]
    parts += eyes([(-0.07, 0.27, 0.12), (0.07, 0.27, 0.12)], 0.06, spread=0.35)
    sing_at((0, 0.18, 0.13), 0.05)                          # (its mouth, to sing with)
    return parts


def peacock():
    """Peacock: a blue body before a fanned tail of eyes"""
    def fan(x, y, z):
        a, rr = math.atan2(x, y + 0.45), math.hypot(x, y + 0.45)
        for ring_r, step in ((0.55, 0.32), (0.85, 0.24)):
            k = round(a / step)
            sx, sy = ring_r * math.sin(k * step), ring_r * math.cos(k * step) - 0.45
            d = math.hypot(x - sx, y - sy)
            if d < 0.045:
                return DBLUE
            if d < 0.08:
                return GOLD
        return TEAL if rr > 0.72 else DGREEN
    parts = [blob((0, 0.05, -0.25), (0.88, 0.62, 0.06), fan),
             blob((0, -0.3, 0.05), (0.2, 0.34, 0.2), BLUE),
             blob((0, 0.12, 0.1), (0.12, 0.16, 0.12), painted(BLUE, (lambda x, y, z: z > 0.17 and abs(y - 0.16) < 0.05, WHITE))),
             rod((0, 0.10, 0.2), (0, 0.07, 0.31), 0.03, TAN, r2=0.004)]
    for x in (-0.08, 0.0, 0.08):
        parts.append(rod((0, 0.25, 0.1), (x * 1.6, 0.56, 0.08), 0.022, BLUE))
        parts.append(blob((x * 1.6, 0.58, 0.08), (0.055, 0.055, 0.045), GOLD))
    for s in (1, -1):
        parts.append(rod((s * 0.08, -0.6, 0.05), (s * 0.08, -0.74, 0.05), 0.025, TAN))
        parts.append(blob((s * 0.08, -0.75, 0.1), (0.05, 0.02, 0.07), TAN))
    parts += eyes([(-0.06, 0.15, 0.19), (0.06, 0.15, 0.19)], 0.045, spread=0.4)
    sing_at((0, 0.085, 0.27), 0.035, front=0.0)                          # (its mouth, to sing with)
    return parts


def axolotl():
    """Axolotl: a wide pink head with magenta gills, a little body and a tail fin"""
    head = painted(PINK, (smile(0, -0.02, 0.3, 0.12), INK))
    parts = [blob((0, 0.08, 0.05), (0.45, 0.30, 0.36), head),
             blob((0, -0.38, -0.08), (0.30, 0.30, 0.30), painted(PINK, (lambda x, y, z: z > 0.12, LIGHTPINK))),
             blob((0, -0.45, -0.42), (0.08, 0.22, 0.25), LIGHTPINK)]
    for s in (1, -1):
        for tip in ((0.70, 0.45), (0.76, 0.18), (0.68, -0.08)):
            parts.append(rod((s * 0.36, 0.12, 0), (s * tip[0], tip[1], 0), 0.035, ROSE))
            parts.append(blob((s * tip[0], tip[1], 0), (0.07, 0.07, 0.07), ROSE))
        parts.append(blob((s * 0.30, -0.56, 0.05), (0.10, 0.12, 0.10), PINK))
        parts.append(blob((s * 0.30, 0.0, 0.33), (0.07, 0.05, 0.03), ROSE))
    parts += eyes([(-0.2, 0.14, 0.36), (0.2, 0.14, 0.36)], 0.09)
    return parts


def unicorn():
    """Unicorn: a white head and neck facing left, a golden horn, a rainbow mane in one flowing crest from between
    the ears down the back of the neck"""
    horn = painted(GOLD, (lambda x, y, z: math.sin((y - 0.45) * 60) > 0.4, YELLOW))
    parts = [blob((-0.05, 0.18, 0), (0.36, 0.30, 0.26), WHITE),
             blob((-0.40, 0.05, 0), (0.24, 0.20, 0.20), painted(LIGHTPINK, (lambda x, y, z: x < -0.6 and abs(y - 0.08) < 0.04, INK))),
             blob((0.15, -0.35, 0), (0.30, 0.45, 0.24), painted(WHITE, (lambda x, y, z: y < -0.6, GREY)), axis=(0, 0, 1), ang=0.3),
             rod((-0.08, 0.42, 0), (-0.2, 0.66, 0), 0.06, horn, r2=0.005)]
    for s in (1, -1):
        parts.append(rod((0.10, 0.40, s * 0.1), (0.15, 0.60, s * 0.12), 0.07, WHITE, r2=0.01))
        parts.append(blob((-0.32, 0.14, s * 0.21), (0.06, 0.05, 0.03), PINK))
    path = [(0.08, 0.50), (0.26, 0.42), (0.38, 0.24), (0.45, 0.04), (0.49, -0.16), (0.51, -0.38), (0.52, -0.60)]
    for (x, y), col in zip(path, [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, PURPLE]):
        parts.append(blob((x, y, 0), (0.15, 0.17, 0.17), col))       # (overlapping: one crest, not beads)
    parts += [p for s in (1, -1) for p in eye((-0.12, 0.24, s * 0.21), 0.07, (-0.5, 0.05, s * 0.85))]
    sing_at((-0.56, 0.02, 0), 0.12, n=(-1, 0, 0), front=0.0)                          # (its mouth, to sing with)
    return parts


def april():
    """April: a German shepherd's head, big ears, a pink tongue"""
    fur = painted(TAN, (lambda x, y, z: y > 0.12 and abs(x) < 0.32, BLACK), (lambda x, y, z: abs(x) > 0.36, MIDBROWN))
    parts = [blob((0, 0.0, 0), (0.50, 0.45, 0.42), fur),
             blob((0, -0.22, 0.32), (0.24, 0.17, 0.20), painted(TAN, (smile(0, -0.30, 0.42, 0.1), BLACK))),
             blob((0, -0.14, 0.51), (0.09, 0.07, 0.06), BLACK, rough=0.15),
             blob((0, -0.42, 0.38), (0.08, 0.10, 0.04), ROSE)]
    for s in (1, -1):
        parts.append(rod((s * 0.28, 0.30, 0), (s * 0.48, 0.66, -0.02), 0.17, BROWN, r2=0.01))
        parts.append(rod((s * 0.29, 0.32, 0.08), (s * 0.45, 0.6, 0.06), 0.09, TAN, r2=0.01))
    parts += eyes([(-0.2, 0.06, 0.36), (0.2, 0.06, 0.36)], 0.10)
    return parts


def flytrap():
    """Flytrap: a Venus flytrap's head looking right, as the icon's does, its two lobes hinged at the back and open
    wide, pink inside, a row of long bristles round each rim, big eyes on top near the hinge; a stem with two leaves,
    in an orange pot. (Before, the lobes lay nearly flat on each other with a pink blob between: a couple of lobes,
    not a trap)"""
    hinge = np.array((-0.30, 0.10, 0.0))
    parts = [rod((0, -0.76, 0), (0, -0.46, 0), 0.30, RUST, r2=0.38), ring((0, -0.46, 0), 0.38, 0.06, ORANGE),
             blob((0, -0.46, 0), (0.34, 0.03, 0.34), BROWN), rod((0.0, -0.46, 0), (-0.20, -0.06, 0), 0.06, DGREEN),
             blob((0.12, -0.30, 0.0), (0.15, 0.045, 0.09), GREEN, axis=(0, 0, 1), ang=0.5),
             blob((-0.24, -0.26, 0.0), (0.13, 0.04, 0.08), GREEN, axis=(0, 0, 1), ang=-0.55),
             blob(tuple(hinge + (0.17, 0.0, 0)), (0.10, 0.07, 0.16), DARK)]           # the throat, inside the hinge
    for up, deg in ((1, 26), (-1, 20)):                          # the top lobe, the bottom one
        a = math.radians(deg)
        u = np.array((math.cos(a), up * math.sin(a), 0.0))       # from the hinge out to the lobe's tip
        n = np.array((-u[1], u[0], 0.0))
        n = n if n[1] * up > 0 else -n                           # its outside: up for the top lobe, down for the bottom
        c = hinge + u * 0.40
        inside = (lambda c=c, n=n: lambda x, y, z: (np.array((x, y, z)) - c) @ n < -0.015)()
        parts.append(blob(tuple(c), (0.44, 0.12, 0.31), painted(GREEN, (inside, ROSE)), axis=(0, 0, 1),
                          ang=math.atan2(u[1], u[0])))
        for k in range(7):                                       # the bristles round its rim, leaning to meet the other's
            t = math.radians(-78 + 26 * k)
            rim = c + u * (0.44 * math.cos(t)) + np.array((0, 0, 0.31 * math.sin(t)))
            out = unit(math.cos(t) * u + math.sin(t) * np.array((0, 0, 1.0)) - 0.55 * n)
            parts.append(rod(tuple(rim - out * 0.02), tuple(rim + out * 0.15), 0.032, LIME, r2=0.004))
        if up == 1:                                              # the eyes, on top toward the hinge
            for sd in (1, -1):
                e = c - u * 0.14 + n * 0.12 + np.array((0, 0, sd * 0.13))
                parts += eye_white(tuple(e), 0.10, (0.45, 0.35, sd * 0.85), 0.055)
    return parts


def nightlight():
    """Night Light: a white spirit crowned with teal crystals, a teal egg on its belly"""
    parts = [blob((0, -0.42, 0), (0.36, 0.34, 0.30), painted(WHITE, (lambda x, y, z: y < -0.62, GREY))),
             glows(blob((0, -0.45, 0.2), (0.20, 0.24, 0.12), painted(MINT, (lambda x, y, z: math.sin(x * 30) * math.sin(y * 30) > 0.8, TEAL2))),
                   (210, 255, 245)),                                       # (its egg glows while it sings)
             blob((0, 0.08, 0), (0.42, 0.36, 0.36), painted(WHITE, (smile(0, -0.08, 0.3, 0.1), INK), (lambda x, y, z: y < -0.1, GREY)))]
    for ax, ay, az in ((-0.95, 0.30, 0), (0.95, 0.30, 0), (-0.6, 0.8, 0), (0.6, 0.8, 0), (0, 1, 0), (0, 0.7, -0.7), (-0.5, 0.5, -0.7), (0.5, 0.5, -0.7)):
        d = unit([ax, ay, az])
        base = np.array([0, 0.08, 0]) + d * 0.3
        parts.append(rod(tuple(base), tuple(base + d * 0.27), 0.08, MINT, r2=0.005))
    for s in (1, -1):
        parts.append(blob((s * 0.38, -0.40, 0.05), (0.10, 0.14, 0.10), WHITE))
    parts += eyes([(-0.15, 0.12, 0.32), (0.15, 0.12, 0.32)], 0.08)
    return parts


def boombox():
    """Boombox, from its icon (its face toward you): its speakers are its eyes"""
    def body_c(x, y, z):
        if z < -0.25 and math.sin(x * 40) > 0.6 and math.sin(y * 40) > 0.6:
            return (150, 30, 90)                  # the grille on its back
        return (255, 137, 197) if y > -0.02 else (222, 93, 164) if y < -0.66 else ROSE
    grey = (98, 97, 123)
    parts = [box((0, -0.30, 0), (0.78, 0.44, 0.30), 0.10, body_c, show=ROSE)]
    for s in (1, -1):
        parts.append(rod((s * 0.38, -0.33, 0.26), (s * 0.38, -0.33, 0.33), 0.27, grey))      # the speaker's rim
        parts += eye((s * 0.38, -0.33, 0.22), 0.21, (0, 0, 1))
        parts.append(rod((s * 0.52, 0.06, 0), (s * 0.52, 0.50, 0), 0.06, grey))              # the handle's posts
    parts.append(rod((-0.52, 0.50, 0), (0.52, 0.50, 0), 0.06, grey))
    for k, c in enumerate([YELLOW, MINT, ORANGE, SKY]):
        parts.append(box((-0.225 + 0.15 * k, 0.17, 0.05), (0.06, 0.06, 0.10), 0.015, c))
    for i in range(9):                            # the smile
        x = -0.13 + 0.26 * i / 8
        parts.append(blob((x, -0.55 + 2.2 * x * x, 0.285), (0.03, 0.03, 0.03), INK))
    sing_at((0, -0.48, 0.29), 0.13)                          # (its mouth, to sing with)
    return parts


# ------------------------------------------------- the rest: plush, from the icon ---
def crew_names():
    """the crew's names in PRESET's order (dsp/crew_list.h)"""
    import re
    return re.findall(r'F\("([^"]+)"', (APP / "dsp" / "crew_list.h").read_text())


ICONS = {}                               # pictures not in crew_art.h (a pack's: tools/make_pack.py), by name


def icon(name):
    """a friend's picture from crew_art.h: (palette indices 48 x 48, the palette as RGB; index 0 see-through)"""
    if name in ICONS:
        return ICONS[name]
    import re
    src = (APP / "crew_art.h").read_text()
    names = crew_names()
    k = names.index(name)
    pals = re.findall(r"\{(0x[0-9A-F,x]+)\},   /\* ", src)
    pal = [int(v, 16) for v in pals[k].split(",")]
    rgb = [((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31) for v in pal]
    blocks = src[src.index("CREW_PIX["):].split("{ /* ")[1:]
    nums = [int(t) for t in re.findall(r"\d+", blocks[k].split("*/", 1)[1].split("}", 1)[0])]
    idx = np.zeros((48, 48), int)
    for i, byte in enumerate(nums[:1152]):
        idx[i // 24, (i % 24) * 2] = byte >> 4
        idx[i // 24, (i % 24) * 2 + 1] = byte & 15
    return idx, rgb


def chamfer(mask):
    """each cell's distance to the nearest cell outside the mask (1 a step, 1.41 a diagonal)"""
    h, w = mask.shape
    d = np.where(mask, 1e9, 0.0)
    for _ in range(2):
        for y in range(h):
            for x in range(w):
                if d[y, x]:
                    for dy, dx, c in ((-1, 0, 1), (0, -1, 1), (-1, -1, 1.41), (-1, 1, 1.41)):
                        yy, xx = y + dy, x + dx
                        d[y, x] = min(d[y, x], (d[yy, xx] if 0 <= yy < h and 0 <= xx < w else 0.0) + c)
        for y in range(h - 1, -1, -1):
            for x in range(w - 1, -1, -1):
                if d[y, x]:
                    for dy, dx, c in ((1, 0, 1), (0, 1, 1), (1, 1, 1.41), (1, -1, 1.41)):
                        yy, xx = y + dy, x + dx
                        d[y, x] = min(d[y, x], (d[yy, xx] if 0 <= yy < h and 0 <= xx < w else 0.0) + c)
    return d


def regions(idx, mask):
    """the picture's pieces of one colour: a label for each cell, and each label's colour index and cells"""
    lab = -np.ones(idx.shape, int)
    out = []
    for y0, x0 in zip(*np.where(mask)):
        if lab[y0, x0] >= 0:
            continue
        stack, cells = [(y0, x0)], []
        lab[y0, x0] = len(out)
        while stack:
            y, x = stack.pop()
            cells.append((y, x))
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < 48 and 0 <= xx < 48 and mask[yy, xx] and lab[yy, xx] < 0 and idx[yy, xx] == idx[y0, x0]:
                    lab[yy, xx] = len(out)
                    stack.append((yy, xx))
        out.append((idx[y0, x0], cells))
    return lab, out


UP = 3                                    # the plush's grid: three cells to a pixel of the icon


def plush(name):
    """a friend built from its icon, like a plush toy: the outline puffed up, thickest in the middle, each small
    piece of colour (eyes, cheeks, spots) raised a little on it; the icon painted on the front, the body's own
    colours carried round the back. Its colour, by where a point is: the front's pixel, or the back's"""
    idx, rgb = icon(name)
    mask = idx > 0
    ys, xs = np.where(mask)
    top, bot, lft, rgt = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    s = min(1.40 / (bot - top), 1.80 / (rgt - lft))          # screen units to a pixel
    x0, ytop = -(lft + rgt) / 2 * s, -0.76 + (bot - top) * s + top * s
    lum = np.array([sum(c) for c in rgb])
    d = chamfer(mask)
    dmax = max(d.max(), 1.0)
    front = 0.9 * dmax * s * np.sqrt(d / dmax)               # the puff: a dome as deep as the shape is wide
    back = 0.75 * dmax * s * np.sqrt(d / dmax)
    lab, regs = regions(idx, mask)
    area = mask.sum()
    counts = np.bincount(idx[mask], minlength=16)
    major = [c for c in range(1, 16) if counts[c] >= 0.06 * area and lum[c] > 150]
    if not major:
        major = [int(np.argmax(counts[1:])) + 1]
    for r, (c, cells) in enumerate(regs):                     # small pieces raised: eyes, cheeks, noses, spots
        if c in major or len(cells) > 0.1 * area or len(cells) < 2:
            continue
        m = lab == r
        dr = chamfer(m)
        bump = 0.45 * max(dr.max(), 1.0) * s * np.sqrt(dr / max(dr.max(), 1.0))
        front = np.where(m, front + bump, front)
    backc = np.zeros((48, 48), int)                           # the back: the nearest of the body's own colours
    from collections import deque
    q = deque()
    seen = np.zeros((48, 48), bool)
    for y, x in zip(*np.where(mask & np.isin(idx, major))):
        backc[y, x] = idx[y, x]
        seen[y, x] = True
        q.append((y, x))
    while q:
        y, x = q.popleft()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < 48 and 0 <= xx < 48 and mask[yy, xx] and not seen[yy, xx]:
                seen[yy, xx] = True
                backc[yy, xx] = backc[y, x]
                q.append((yy, xx))
    backc[~seen & mask] = idx[~seen & mask]

    # the grid, finer than the icon: the outline smoothed a little, the heights smoothly in between
    n = 48 * UP
    def up(a):
        im = Image.fromarray(a.astype(np.float32), mode="F")
        return np.asarray(im.resize((n, n), Image.BILINEAR), dtype=float)
    soft = np.asarray(Image.fromarray(mask.astype(np.float32), mode="F").resize((n, n), Image.BILINEAR), float)
    inside = soft > 0.5
    zf, zb = up(front), up(back)
    t0 = 0.022                                                # (the thinnest parts keep some thickness)
    corner_in = np.zeros((n + 1, n + 1), bool)
    for dy in (0, 1):
        for dx in (0, 1):
            corner_in[dy:dy + n, dx:dx + n] |= inside
    def zat(z, cy, cx):
        ys_, xs_ = [y for y in (cy - 1, cy) if 0 <= y < n], [x for x in (cx - 1, cx) if 0 <= x < n]
        v = [z[y, x] for y in ys_ for x in xs_ if inside[y, x]]
        return t0 + (sum(v) / len(v) if v else 0.0)
    edge = np.zeros((n + 1, n + 1), bool)                     # a corner on the outline: no dome there
    for cy in range(n + 1):
        for cx in range(n + 1):
            if corner_in[cy, cx]:
                for y in (cy - 1, cy):
                    for x in (cx - 1, cx):
                        if not (0 <= y < n and 0 <= x < n and inside[y, x]):
                            edge[cy, cx] = True
    import bmesh
    bm = bmesh.new()
    vf, vb = {}, {}
    for cy in range(n + 1):
        for cx in range(n + 1):
            if not corner_in[cy, cx]:
                continue
            X, Y = x0 + cx / UP * s, ytop - cy / UP * s
            f = t0 if edge[cy, cx] else zat(zf, cy, cx)
            b = t0 if edge[cy, cx] else zat(zb, cy, cx)
            vf[cy, cx] = bm.verts.new(B(X, Y, f))
            vb[cy, cx] = bm.verts.new(B(X, Y, -b))
    for y in range(n):
        for x in range(n):
            if not inside[y, x]:
                continue
            c = [(y, x), (y, x + 1), (y + 1, x + 1), (y + 1, x)]
            bm.faces.new([vf[k] for k in c])
            bm.faces.new([vb[k] for k in reversed(c)])
            for (a, b), (ny, nx) in (((c[0], c[1]), (y - 1, x)), ((c[1], c[2]), (y, x + 1)),
                                     ((c[2], c[3]), (y + 1, x)), ((c[3], c[0]), (y, x - 1))):
                if not (0 <= ny < n and 0 <= nx < n and inside[ny, nx]):
                    bm.faces.new([vf[b], vf[a], vb[a], vb[b]])    # the side, where the outline is
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)

    def nearest_px(px, py):
        px, py = int(np.clip(px, 0, 47)), int(np.clip(py, 0, 47))
        if mask[py, px]:
            return py, px
        for r in range(1, 4):
            for yy in range(py - r, py + r + 1):
                for xx in range(px - r, px + r + 1):
                    if 0 <= yy < 48 and 0 <= xx < 48 and mask[yy, xx]:
                        return yy, xx
        return py, px

    def colour(x, y, z):
        py, px = nearest_px((x - x0) / s, (ytop - y) / s)
        return rgb[idx[py, px]] if z >= -0.004 else rgb[backc[py, px]]

    # for the turntable: each face coloured as the slices will be
    ca = me.color_attributes.new("col", "BYTE_COLOR", "CORNER")
    mw = o.matrix_world
    for poly in me.polygons:
        cc = mw @ poly.center
        col = colour(cc.x, cc.z, -cc.y)
        for li in poly.loop_indices:
            ca.data[li].color = [(v / 255) ** 2.2 for v in col] + [1.0]
    m = bpy.data.materials.new(name + "_m")
    m.use_nodes = True
    nt = m.node_tree
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "col"
    nt.links.new(attr.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.5
    me.materials.append(m)
    return [Part(o, colour)]


HAND = {"DUCKY": ducky, "KITTY": kitty, "POM-POM": pompom, "WOBBLE": wobble, "STRETCH": stretch,
        "QUEEN BUTTERFLY": queen, "PEACOCK": peacock, "AXOLOTL": axolotl, "COOL DUCKY": coolducky,
        "UNICORN": unicorn, "APRIL": april, "FLYTRAP": flytrap, "NIGHT LIGHT": nightlight, "BOOMBOX": boombox}


# The slices run from 0.66 at the top to -0.78 at the foot, and -1 to 1 across: what is outside is cut off (Fox's
# ear tips, Princess Ducky's crown, Caterpillar's antennae). A model taller or wider than that is made smaller, the same
# way in every direction, standing where its feet were (fit); FIT is how (about where, how much, then how far up,
# and whether at all), for the painted colours and the mouths.
FIT = [np.zeros(3), 1.0, np.zeros(3), False]
TOP, FOOT, SIDE = 0.655, -0.775, 0.99


def fit(parts):
    from mathutils import Matrix
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = np.full(3, 9.0), np.full(3, -9.0)
    for p in parts:
        me = p.obj.evaluated_get(dg).to_mesh()
        mw = p.obj.matrix_world
        pts = np.array([((mw @ v.co).x, (mw @ v.co).z, -(mw @ v.co).y) for v in me.vertices])
        lo, hi = np.minimum(lo, pts.min(0)), np.maximum(hi, pts.max(0))
    foot = max(lo[1], FOOT)
    s = min(1.0, (TOP - foot) / max(hi[1] - foot, 1e-6), SIDE / max(abs(lo[0]), hi[0], abs(lo[2]), hi[2]))
    if lo[1] < FOOT:                     # (below the foot: up onto it, then the same)
        s = min(s, (TOP - FOOT) / (hi[1] - lo[1]))
        foot = lo[1]
    if s == 1.0 and lo[1] >= FOOT:
        return parts
    lift = FOOT - foot if lo[1] < FOOT else 0.0
    FIT[:] = [np.array((0.0, foot, 0.0)), s, np.array((0.0, lift, 0.0)), True]
    m = Matrix.Translation(Vector(B(0, foot + lift, 0))) @ Matrix.Scale(s, 4) @ Matrix.Translation(Vector(B(0, -foot, 0)))
    for p in parts:
        p.obj.matrix_world = m @ p.obj.matrix_world
        if hasattr(p, "c"):
            p.c = FIT[0] + (p.c - FIT[0]) * s + FIT[2]
            p.rad *= s
    for k, (c, w, n, front) in enumerate(MOUTHS):
        MOUTHS[k] = (FIT[0] + (c - FIT[0]) * s + FIT[2], w * s, n, front * s)
    print(f"  fitted: {s:.3f} the size, lifted {lift:.3f}")
    return parts


def friends():
    """every friend in PRESET's order: modelled by hand (the first fourteen here, the rest in blender_crew.py), any
    not yet as plush from their icons"""
    import blender_crew
    hand = dict(HAND, **blender_crew.HAND)
    return [(k, nm, hand[nm] if nm in hand else (lambda nm=nm: plush(nm))) for k, nm in enumerate(crew_names())]


# --------------------------------------------------------- the turntable ---
def paint_preview(parts):
    """for the turntable: each painted part shown as the slices will colour it. A finely cut copy of the part (its
    modifiers applied, every edge longer than 0.02 halved until none is) is painted a face at a time and rendered in
    its place; the part itself, which the slicing uses, is left alone and kept out of the render"""
    import bmesh
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for p in parts:
        if not callable(p.colour) or p.obj.hide_render:
            continue
        bm = bmesh.new()
        bm.from_mesh(p.obj.evaluated_get(dg).to_mesh())
        bm.transform(p.obj.matrix_world)
        for _ in range(7):
            long = [e for e in bm.edges if e.calc_length() > 0.02]
            if not long:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
        me = bpy.data.meshes.new(p.obj.name + "_look")
        bm.to_mesh(me)
        bm.free()
        ca = me.color_attributes.new("col", "BYTE_COLOR", "CORNER")
        for poly in me.polygons:
            cc = poly.center
            col = p.rgb((cc.x, cc.z, -cc.y))
            for li in poly.loop_indices:
                ca.data[li].color = [(v / 255) ** 2.2 for v in col] + [1.0]
        for poly in me.polygons:
            poly.use_smooth = True
        m = bpy.data.materials.new(p.obj.name + "_look")
        m.use_nodes = True
        nt = m.node_tree
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "col"
        nt.links.new(attr.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
        nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.45
        me.materials.append(m)
        look = bpy.data.objects.new(p.obj.name + "_look", me)
        bpy.context.collection.objects.link(look)
        p.obj.hide_render = True


def turntable(name):
    """Cycles renders of the parts from six sides"""
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    scn.cycles.device = "CPU"
    scn.cycles.samples = 24
    scn.render.resolution_x = scn.render.resolution_y = 256
    scn.render.film_transparent = False
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.015, 0.04, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    scn.world = world
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 3))
    sun = bpy.context.object
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.2
    scn.camera = cam
    tiles = []
    for ang in (0, 45, 90, 135, 180, 270):
        a = math.radians(ang)                     # the friend turns by ang: the camera goes the other way round
        cam.location = (3 * math.sin(-a), -3 * math.cos(-a), -0.06)
        cam.rotation_euler = (math.radians(90), 0, -a)
        out = APP / "build" / f"_turn_{name}_{ang}.png"
        scn.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        tiles.append(Image.open(out).convert("RGB"))
        out.unlink()
    return tiles


# ------------------------------------------------------------- the slices ---
def fuse(parts):
    """one smooth surface: the parts joined, remeshed into a single skin, smoothed; as a BVH in screen coordinates"""
    bpy.ops.object.select_all(action="DESELECT")
    dup = []
    for p in parts:
        o = p.obj.copy()
        o.data = p.obj.data.copy()
        bpy.context.collection.objects.link(o)
        dup.append(o)
    for o in dup:
        o.select_set(True)
    bpy.context.view_layer.objects.active = dup[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)   # (the remesh's size is the joined
    bpy.ops.object.join()                                                      #  object's own: keep it at 1)
    skin = bpy.context.object
    m = skin.modifiers.new("remesh", "REMESH")
    m.mode, m.voxel_size = "VOXEL", 0.012
    sm = skin.modifiers.new("smooth", "SMOOTH")
    sm.factor, sm.iterations = 0.6, 8
    dg = bpy.context.evaluated_depsgraph_get()
    me = skin.evaluated_get(dg).to_mesh()
    mw = skin.matrix_world
    verts = []
    for v in me.vertices:
        w = mw @ v.co
        verts.append((w.x, w.z, -w.y))
    polys = [tuple(p.vertices) for p in me.polygons]
    print(f"  one skin: {len(verts)} points, {len(polys)} faces")
    skin.hide_render = True
    return BVHTree.FromPolygons(verts, polys)


def part_trees(parts):
    """each part as a BVH in screen coordinates (to find which part a point of the skin belongs to)"""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for p in parts:
        ev = p.obj.evaluated_get(dg)
        me = ev.to_mesh()
        mw = p.obj.matrix_world
        verts = [((mw @ v.co).x, (mw @ v.co).z, -(mw @ v.co).y) for v in me.vertices]
        out.append(BVHTree.FromPolygons(verts, [tuple(q.vertices) for q in me.polygons]))
    return out


def crossings(tree, o, d, far=4.0):
    """every distance along the ray o + t d where it crosses the skin"""
    out, t = [], 0.0
    while True:
        hit = tree.ray_cast(Vector(o) + Vector(d) * (t + 1e-4), Vector(d), far)
        if hit[0] is None:
            return out
        t += 1e-4 + hit[3]
        out.append(t)


CRUMB = 3                                 # a piece this many cells or fewer is left out (a cone's point): it would take a
                                          # place in the slice and draw nothing


def slice_model(parts):
    """the slices. An eye set in a face (behind its ball, within a little more than its radius, there is the face) is
    left out of the shape and paints the face under it instead, as the icon draws it: seen along its gaze, each of
    its parts colours what lies within its own radius of its centre, the smallest first (the glints, then the pupil,
    then the ball). Stuck out, every line across it would rise into a peak where it crosses the ball, and the eye
    would come out as stripes; an eye on a stalk stays a ball"""
    trees = part_trees(parts)
    body = [q for q, p in enumerate(parts) if not p.eye]
    decal = set()
    for p in parts:
        if p.eye and p is p.group[0]:
            back = Vector(tuple(-p.axis))
            if any(trees[q].ray_cast(Vector(tuple(p.c)), back, 1.3 * p.rad)[0] is not None for q in body):
                decal.update(id(x) for x in p.group)
    decals = sorted((p for p in parts if id(p) in decal), key=lambda p: p.rad)
    skin = fuse([p for p in parts if id(p) not in decal])
    ys = np.linspace(0.66, -0.78, ROWS)
    n = 121
    grid = np.linspace(-1.0, 1.0, n)
    r = np.zeros((ROWS, LOOPS, ANG))
    cols = np.zeros((ROWS, LOOPS, ANG, 3))
    nrm = np.zeros((ROWS, LOOPS, ANG, 3))
    cen = np.zeros((ROWS, LOOPS, 2))
    eye = np.zeros((ROWS, LOOPS, ANG), bool)
    lids = np.zeros((ROWS, LOOPS, ANG, 3))
    lit = {}                                        # (slice, piece, angle): its colour lit (glows)
    phis = angles()
    for i, y in enumerate(ys):
        inside = np.zeros((n, n), bool)            # [z, x]
        for j, z in enumerate(grid):
            ts = crossings(skin, (-1.6, y, z), (1, 0, 0))
            for a, b in zip(ts[0::2], ts[1::2]):
                inside[j, (grid >= -1.6 + a) & (grid <= -1.6 + b)] = True
        for l, cells in enumerate([c for c in SA.pieces(inside) if len(c) > CRUMB][:LOOPS]):
            jz, ix = np.array(cells).T
            cx, cz = grid[ix].mean(), grid[jz].mean()
            cen[i, l] = cx, cz
            for k, ph in enumerate(phis):
                d = Vector((math.cos(ph), 0.0, math.sin(ph)))
                hit = skin.ray_cast(Vector((cx, y, cz)), d, 2.0)
                if hit[0] is None:
                    continue
                pt, nn = hit[0], hit[1]
                if nn.dot(d) < 0:
                    nn = -nn
                r[i, l, k] = (pt - Vector((cx, y, cz))).length
                nrm[i, l, k] = nn.x, nn.y, nn.z
                best, owner = 9.0, None
                near = []
                for q, t in enumerate(trees):        # the part nearest this point of the skin gives its colour
                    if id(parts[q]) in decal:
                        continue
                    f = t.find_nearest(pt)
                    if f[0] is not None:
                        near.append((f[3], q))
                        if f[3] < best - 1e-4:
                            best, owner = f[3], q
                for dp in decals:                    # unless an eye painted on lies over it
                    v = np.array(pt) - dp.c
                    al = v @ dp.axis
                    if al > -2.5 * dp.rad and np.linalg.norm(v - al * dp.axis) < dp.rad:
                        owner = parts.index(dp)
                        break
                owner = 0 if owner is None else owner
                cols[i, l, k] = parts[owner].rgb((pt.x, pt.y, pt.z))
                if parts[owner].glow is not None:
                    q = np.array((pt.x, pt.y, pt.z), float)
                    if FIT[3]:
                        q = FIT[0] + (q - FIT[0] - FIT[2]) / FIT[1]
                    g = parts[owner].glow(*q)
                    if g is not None:
                        lit[i, l, k] = tuple(int(v) for v in g)
                if parts[owner].eye:                 # an eye: its lid, the nearest part that is not one
                    lid = min(((dd, q) for dd, q in near if not parts[q].eye), default=(0, owner))[1]
                    eye[i, l, k] = True
                    lids[i, l, k] = parts[lid].rgb((pt.x, pt.y, pt.z))
    return ys, cen, r, cols, nrm, eye, lids, lit


def palette(cols, more=()):
    """up to 16 colours for a friend: its parts' colours and the face's (more: the lids' and an open mouth's), all of
    them when there are 16 or fewer, else the commonest, the rest to the nearest; and each point's index"""
    flat = cols.reshape(-1, 3).astype(int)
    every = np.concatenate([flat] + [np.array(m, int).reshape(-1, 3) for m in more if len(m)])
    keys, counts = np.unique(every, axis=0, return_counts=True)
    pal = keys[np.argsort(-counts)][:16]
    idx = ((flat[:, None, :] - pal[None, :, :]) ** 2).sum(-1).argmin(-1)
    return pal, idx.reshape(cols.shape[:-1])


def nearest(pal, rgb):
    return int(((np.array(pal, int) - np.array(rgb, int)) ** 2).sum(-1).argmin())


def face_fx(name, mouths, ys, cen, r, nrm, eye, lids, lit):
    """the face's patches, as {(slice, piece, angle): RGB}: 0 the eyes shut, 1 the mouth a little open, 2 wide, 3 what
    glows, lit"""
    out = [{}, {}, {}, dict(lit)]
    phis = angles()
    if name not in NO_BLINK:
        for i, l, k in zip(*np.nonzero(eye)):
            out[0][(i, l, k)] = tuple(int(v) for v in lids[i, l, k])
    if name in NO_SING:
        return out
    for c, w, n, front in mouths:
        side = unit(np.cross([0, 1, 0], n))
        up = np.cross(n, side)
        w = w * 1.15                                 # (a singing mouth is a little wider than a smile)
        for st, hh in ((1, 0.45 * w), (2, 0.95 * w)):
            for i in range(ROWS):
                for l in range(LOOPS):
                    if r[i, l].max() <= 0:
                        continue
                    for k in range(ANG):
                        if r[i, l, k] <= 0:
                            continue
                        p = np.array([cen[i, l, 0] + r[i, l, k] * math.cos(phis[k]), ys[i],
                                      cen[i, l, 1] + r[i, l, k] * math.sin(phis[k])])
                        q = p - c
                        if q @ n < front or nrm[i, l, k] @ n < 0.2:
                            continue
                        u, v = q @ side, q @ up
                        vc = -0.4 * hh                   # (it opens downward from where the smile is)
                        if (u / w) ** 2 + ((v - vc) / (hh * 0.5 + 0.02)) ** 2 < 1:
                            out[st][(i, l, k)] = TONGUE if v < vc - 0.25 * hh and st == 2 else DARK
    return out



HALF = ANG // 2 + 1                       # a mirrored piece keeps half its edge and one more


def mirror_of(r):
    """a piece's mirror, if its edge is the same on both sides of it (left and right, or front and back): 1 left and
    right (kept: the angles from straight back round to straight ahead, -90 .. 90 degrees), 2 front and back (kept:
    0 .. 180), 0 neither"""
    k = np.arange(ANG)
    best, how = 1e9, 0
    for m, other in ((1, (ANG // 2 - k) % ANG),):         # (front and back no longer match: the angles are closer in front)
        e = np.abs(r.astype(int) - r[other].astype(int))
        if e.mean() < best and e.mean() <= 1.6 and e.max() <= 8:
            best, how = e.mean(), m
    return how


def kept(how):
    """the angles a piece keeps, in order"""
    if how == 1:
        return [(ANG * 3 // 4 + i) % ANG for i in range(HALF)]
    if how == 2:
        return list(range(HALF))
    return list(range(ANG))


def fx_bytes(patch, pal, idx, order):
    """a patch packed: runs of points next to each other round one piece, each run [slice, piece, first angle, count]
    then its colours, palette indices two to a byte (the first in the high four bits); only points it changes"""
    pts = sorted((i, order[i, l], k, nearest(pal, rgb)) for (i, l, k), rgb in patch.items()
                 if (i, l) in order and nearest(pal, rgb) != idx[i, l, k])
    out, j = bytearray(), 0
    while j < len(pts):
        i, pc, k, _ = pts[j]
        run = 1
        while j + run < len(pts) and pts[j + run][:2] == (i, pc) and pts[j + run][2] == k + run and run < 255:
            run += 1
        cs = [p[3] for p in pts[j:j + run]] + [0]
        out += bytes([i, pc, k, run]) + bytes(cs[m] << 4 | cs[m + 1] for m in range(0, run, 2))
        j += run
    return bytes(out)


BUDGET = 49000      # the most a friend may take unpacked (SCULPT_UNPACKED, in the pool): fm1-base's build wants 8 KB of
                    # the pool kept free


def trim(rr):
    """a friend over BUDGET leaves out its smallest pieces, the most crowded slices first (Jellyfish's tentacle tips,
    Crab's leg ends), until it fits; how many it left out"""
    def size():
        return sum(1 + int((rr[i].max(axis=1) > 0).sum()) * (2 + 3 * ANG) for i in range(ROWS))
    n = 0
    while size() > BUDGET:
        i = int(np.argmax((rr.max(axis=2) > 0).sum(axis=1)))
        live = [l for l in range(LOOPS) if rr[i, l].max() > 0]
        rr[i, min(live, key=lambda l: float((rr[i, l].astype(float) ** 2).sum()))] = 0
        n += 1
    return n


def write(made):
    """app/sculpt_art.h, packed: each friend a stream of bytes the FM-1 unpacks when the friend is picked (app.c,
    sculpt_unpack). Per slice: its count of pieces; per piece: its centre (x, z: int8, steps of SCULPT_UNIT), how it
    is mirrored (mirror_of), its edge's distances as four-bit steps from the one before (zig-zag: 0..14 the step
    -7..7; 15 then a whole byte, two four-bit halves), from the first a whole byte, packed two to a byte, the last
    half byte 0 if odd; then its colours round the whole edge as runs, a byte each (palette index, high four bits;
    the run less one, low four). The FM-1 works the surface's direction out again from the edge itself"""
    streams, pals, units, unpacked, fxs = [], [], [], [], []
    for f, name, ys, cen, r, cols, nrm, eye, lids, lit, mouths in made:
        st, pal, unit, fx4, size = pack_one(name, ys, cen, r, cols, nrm, eye, lids, lit, mouths)
        streams.append(st)
        pals.append(pal)
        units.append(unit)
        fxs.append(fx4)
        unpacked.append(size)
    write_header(made, streams, pals, units, unpacked, fxs)


def pack_one(name, ys, cen, r, cols, nrm, eye, lids, lit, mouths):
    """one friend's slices packed (write: what each byte is): (the stream, its palette, its unit, its four face patches,
    its size unpacked). tools/make_pack.py packs a pack's friends with it too"""
    if True:
        rmax = max(float(np.abs(cen).max() + r.max()), 1e-3)
        unit = rmax / 127
        fx = face_fx(name, mouths, ys, cen, r, nrm, eye, lids, lit)
        pal, idx = palette(cols, [list(p.values()) for p in fx])
        rr = np.round(r / rmax * 255).clip(0, 255).astype(int)
        if trim(rr):
            print(f"  {name}: pieces left out to fit {BUDGET} B")
        order = {}                                        # (slice, l): the piece's place in its slice, as written
        for i in range(ROWS):
            for j, l in enumerate(l for l in range(LOOPS) if rr[i, l].max() > 0):
                order[i, l] = j
        fx4 = [fx_bytes(p, pal, idx, order) for p in fx]
        out, size = bytearray(), 0
        for i in range(ROWS):
            pieces = [l for l in range(LOOPS) if rr[i, l].max() > 0]
            out.append(len(pieces))
            size += 1 + len(pieces) * (2 + 3 * ANG)
            for l in pieces:
                how = mirror_of(rr[i, l])
                out += bytes([int(round(cen[i, l, 0] / rmax * 127)) & 255, int(round(cen[i, l, 1] / rmax * 127)) & 255, how])
                vals = [rr[i, l, k] for k in kept(how)]
                nib = [vals[0] >> 4, vals[0] & 15]
                for a, b in zip(vals, vals[1:]):
                    dlt = b - a
                    if -7 <= dlt <= 7:
                        nib.append(dlt * 2 if dlt >= 0 else -dlt * 2 - 1)
                    else:
                        nib += [15, b >> 4, b & 15]
                if len(nib) % 2:
                    nib.append(0)
                out += bytes(nib[j] << 4 | nib[j + 1] for j in range(0, len(nib), 2))
                c = list(idx[i, l])
                k = 0
                while k < ANG:
                    run = 1
                    while k + run < ANG and c[k + run] == c[k] and run < 16:
                        run += 1
                    out.append(c[k] << 4 | (run - 1))
                    k += run
        return bytes(out), pal, unit, fx4, size


def write_header(made, streams, pals, units, unpacked, fxs):
    n = len(made)
    at = [0]
    for st in streams:
        at.append(at[-1] + len(st))
    h = ["/* Made by tools/blender_friends.py: do not edit. The friends modelled in Blender, sliced for the screen and",
         " * packed (blender_friends.py, write: what each byte is); the FM-1 unpacks one when it is picked. */",
         "#pragma once", "#include <stdint.h>", f"#define SCULPT_ROWS {ROWS}", f"#define SCULPT_ANG {ANG}",
         f"#define SCULPT_HALF {HALF}", f"#define SCULPT_N {n}",
         f"#define SCULPT_WARP {WARP}f   /* angle k round a slice: t + SCULPT_WARP cos t, t = k turns / SCULPT_ANG */",
         f"#define SCULPT_UNPACKED {max(unpacked)}   /* the most a friend takes, unpacked: SCULPT_ROWS of [pieces, then each"
         " piece: x, z, and SCULPT_ANG of [distance, direction, colour << 4 | tilt]] */",
         "static const uint8_t SCULPT_FOR[SCULPT_N] = {" + ", ".join(str(m[0]) for m in made) + "};",
         "static const float SCULPT_UNIT[SCULPT_N] = {" + ", ".join(f"{u:.6f}f" for u in units) + "};",
         "static const uint32_t SCULPT_AT[SCULPT_N + 1] = {" + ", ".join(map(str, at)) + "};   /* where each starts */",
         "static const uint16_t SCULPT_PAL[SCULPT_N][16] = {"]
    for m, pal in zip(made, pals):
        v = [(int(c[0]) >> 3) << 11 | (int(c[1]) >> 2) << 5 | (int(c[2]) >> 3) for c in pal] + [0] * (16 - len(pal))
        h.append("    {" + ",".join(f"0x{x:04X}" for x in v) + "},   /* " + m[1] + " */")
    h.append("};")
    allb = b"".join(streams)
    h.append(f"static const uint8_t SCULPT_DATA[{len(allb)}] = {{")
    for i in range(0, len(allb), 40):
        h.append("    " + ",".join(map(str, allb[i:i + 40])) + ",")
    h.append("};")
    fat, fall = [0], bytearray()
    for three in fxs:
        for b in three:
            fall += b
            fat.append(len(fall))
    h.append("/* the face (fx_bytes): per friend four patches, 0 the eyes shut, 1 the mouth a little open, 2 wide, 3 lit "
             "(what glows while a note sounds) */")
    h.append("static const uint32_t SCULPT_FX_AT[SCULPT_N * 4 + 1] = {" + ", ".join(map(str, fat)) + "};")
    h.append(f"static const uint8_t SCULPT_FX[{max(len(fall), 1)}] = {{")
    for i in range(0, len(fall), 40):
        h.append("    " + ",".join(map(str, fall[i:i + 40])) + ",")
    if not fall:
        h.append("    0,")
    h.append("};")
    (APP / "sculpt_art.h").write_text("\n".join(h) + "\n")
    print(f"wrote app/sculpt_art.h: {len(allb)} B packed for {n} friends ({len(allb) // max(n, 1)} B a friend); "
          f"unpacked, the largest {max(unpacked)} B; the faces {len(fall)} B")


def main():
    """all of them (app/sculpt_art.h, and the turntables), or only those named (the turntables alone, to look at)"""
    only = [a.upper() for a in sys.argv[1:]]
    made, sheets = [], []
    for f, name, build in friends():
        if only and name not in only:
            continue
        print(name, flush=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        MOUTHS.clear()
        FIT[:] = [np.zeros(3), 1.0, np.zeros(3), False]
        parts = fit(build())
        paint_preview(parts)
        sheets.append((name, turntable(name)))
        if not only:
            made.append((f, name) + slice_model(parts) + (list(MOUTHS),))
    from PIL import ImageDraw
    per = 12                              # friends a sheet
    for p in range(0, len(sheets), per):
        part = sheets[p:p + per]
        sheet = Image.new("RGB", (7 * 260 + 150, len(part) * 260), (0, 0, 0))
        d = ImageDraw.Draw(sheet)
        for j, (name, tiles) in enumerate(part):
            d.text((8, j * 260 + 120), name, fill=(255, 255, 255), font_size=18)
            idx, rgb = icon(name)                 # the icon beside it, to hold the model up against
            pic = Image.new("RGB", (48, 48), (40, 36, 52))
            for yy in range(48):
                for xx in range(48):
                    if idx[yy, xx]:
                        pic.putpixel((xx, yy), rgb[idx[yy, xx]])
            sheet.paste(pic.resize((240, 240), Image.NEAREST), (150 + 10, j * 260 + 10))
            for k, t in enumerate(tiles):
                sheet.paste(t, (150 + (k + 1) * 260 + 2, j * 260 + 2))
        (APP / "build").mkdir(exist_ok=True)
        sheet.save(APP / "build" / f"blender_turntable_{p // per + 1}.png")
    if not only:
        write(made)
    print("wrote the turntables: app/build/blender_turntable_*.png")


if __name__ == "__main__":
    import blender_friends                  # (one copy of this module: blender_crew.py's parts record into its MOUTHS)
    blender_friends.main()
