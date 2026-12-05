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


def B(x, y, z):
    """the screen's coordinates to Blender's"""
    return (x, -z, y)


# ------------------------------------------------------------- the parts ---
class Part:
    """a coloured part: a Blender object and its colour (an RGB, or a function of the screen's x, y, z)"""

    def __init__(self, obj, colour):
        self.obj, self.colour = obj, colour

    def rgb(self, p):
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
    return finish(o, colour, show, rough)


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


def eye(c, r, gaze):
    """an eye like the icons', made bigger: a glossy black ball, a bright glint up and to one side, a small one below"""
    g, c = unit(gaze), np.array(c, float)
    side = unit(np.cross([0, 1, 0], g)) if abs(g[1]) < 0.9 else np.array([1.0, 0, 0])
    up = unit(np.cross(g, side))
    hi1, hi2 = unit(g + 0.55 * up - 0.45 * side), unit(g - 0.45 * up + 0.4 * side)
    return [blob(tuple(c), (r, r, r), BLACK, rough=0.08),
            blob(tuple(c + hi1 * (r * 0.92)), (r * 0.24,) * 3, WHITE),
            blob(tuple(c + hi2 * (r * 0.97)), (r * 0.1,) * 3, WHITE)]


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
    """a test for a little smile painted at (cx, cy) on a face toward you"""
    return lambda x, y, zz: zz > z and abs(x - cx) < width and abs(y - (cy + 3.0 * (x - cx) ** 2 / width)) < 0.022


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
            parts += eye(tuple(hc + d * (hr - 0.035)), 0.10, d)
    parts += [blob((0.12, -0.36, 0), (0.62, 0.40, 0.46), body),
              blob((0.64, -0.14, 0), (0.18, 0.28, 0.17), body, axis=(0, 0, 1), ang=0.6),   # the tail, swept up
              blob(tuple(hc), (hr, hr, hr), body),                                       # the head
              blob((-0.58, 0.18, 0), (0.25, 0.07, 0.17), bill),                           # the bill
              blob((-0.54, 0.11, 0), (0.19, 0.05, 0.13), lower)]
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
                  (lambda x, y, z: abs(x) > 0.44 and math.sin(y * 24) > 0.72, RUST))
    parts = [blob((0, -0.08, 0), (0.62, 0.50, 0.48), fur)]
    for s in (1, -1):
        parts.append(rod((s * 0.36, 0.26, 0), (s * 0.52, 0.64, 0), 0.20, ORANGE, r2=0.01))      # the ears
        parts.append(rod((s * 0.37, 0.28, 0.1), (s * 0.50, 0.58, 0.08), 0.11, LIGHTPINK, r2=0.01))
        for k in (0, 1):                                                                     # the whiskers
            parts.append(rod((s * 0.30, -0.26 - 0.06 * k, 0.36), (s * 0.86, -0.20 - 0.12 * k, 0.22), 0.014, BROWN))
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
    for s in (1, -1):
        parts.append(blob((s * 0.25, -0.62, 0.12), (0.22, 0.12, 0.26), ORANGE))
        parts.append(blob((s * 0.36, -0.06, 0.43), (0.08, 0.05, 0.04), PINK))
    parts += eyes([(-0.2, 0.12, 0.48), (0.2, 0.12, 0.48)], 0.12)
    return parts


def wobble():
    """Wobble: a purple jelly with three bobbles"""
    jelly = painted(PURPLE, (lambda x, y, z: y < -0.62, DPURPLE), (lambda x, y, z: y > 0.0 and x < -0.25, LILAC))
    parts = [blob((0, -0.25, 0), (0.62, 0.42, 0.52), jelly), blob((0, -0.62, 0), (0.80, 0.14, 0.66), jelly)]
    for x, top, col in ((-0.22, (-0.36, 0.48, 0), YELLOW), (0.0, (0.0, 0.54, 0), ROSE), (0.22, (0.36, 0.48, 0), MINT)):
        parts.append(rod((x, 0.08, 0), top, 0.03, DPURPLE))
        parts.append(blob(top, (0.09, 0.09, 0.09), col))
    parts.append(blob((0, -0.38, 0.45), (0.14, 0.09, 0.06), painted(BLACK, (lambda x, y, z: y < -0.40, ROSE))))
    for s in (1, -1):
        parts.append(blob((s * 0.38, -0.25, 0.40), (0.08, 0.05, 0.04), PINK))
    parts += eyes([(-0.2, -0.10, 0.44), (0.2, -0.10, 0.44)], 0.12)
    return parts


def stretch():
    """Stretch: a jester out of a blue jack-in-the-box, on a spring"""
    boxc = painted(BLUE, (lambda x, y, z: z > 0.38 and abs(x) + abs(y + 0.52) * 1.2 < 0.14, YELLOW),
                   (lambda x, y, z: y > -0.32, DBLUE))
    parts = [box((0, -0.53, 0), (0.42, 0.23, 0.42), 0.04, boxc)]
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
        parts.append(rod((0, 0.27, 0.1), (x, 0.44, 0.1), 0.012, BLUE))
        parts.append(blob((x, 0.45, 0.1), (0.035, 0.035, 0.035), GOLD))
    for s in (1, -1):
        parts.append(rod((s * 0.08, -0.6, 0.05), (s * 0.08, -0.74, 0.05), 0.025, TAN))
        parts.append(blob((s * 0.08, -0.75, 0.1), (0.05, 0.02, 0.07), TAN))
    parts += eyes([(-0.06, 0.15, 0.19), (0.06, 0.15, 0.19)], 0.045, spread=0.4)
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
    """Unicorn: a white head and neck facing left, a golden horn, a rainbow mane"""
    horn = painted(GOLD, (lambda x, y, z: math.sin((y - 0.45) * 60) > 0.4, YELLOW))
    parts = [blob((-0.05, 0.18, 0), (0.36, 0.30, 0.26), WHITE),
             blob((-0.42, 0.05, 0), (0.24, 0.20, 0.20), painted(LIGHTPINK, (lambda x, y, z: x < -0.6 and abs(y - 0.08) < 0.04, INK))),
             blob((0.15, -0.35, 0), (0.30, 0.45, 0.24), painted(WHITE, (lambda x, y, z: y < -0.6, GREY)), axis=(0, 0, 1), ang=0.3),
             rod((-0.08, 0.42, 0), (-0.2, 0.66, 0), 0.06, horn, r2=0.005)]
    for s in (1, -1):
        parts.append(rod((0.10, 0.40, s * 0.1), (0.15, 0.60, s * 0.12), 0.07, WHITE, r2=0.01))
        parts.append(blob((-0.32, 0.14, s * 0.21), (0.06, 0.05, 0.03), PINK))
    mane = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, PURPLE]
    for k, col in enumerate(mane):
        t = k / (len(mane) - 1)
        parts.append(blob((0.26 + 0.22 * t, 0.42 - 1.0 * t, 0), (0.14, 0.12, 0.12), col))
    parts += [p for s in (1, -1) for p in eye((-0.12, 0.24, s * 0.21), 0.07, (-0.5, 0.05, s * 0.85))]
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
    """Flytrap: green jaws open wide, teeth, in an orange pot"""
    parts = [rod((0, -0.76, 0), (0, -0.46, 0), 0.30, RUST, r2=0.38), ring((0, -0.46, 0), 0.38, 0.06, ORANGE),
             blob((0, -0.46, 0), (0.34, 0.03, 0.34), BROWN), rod((0, -0.46, 0), (0, -0.08, 0), 0.05, DGREEN),
             blob((-0.15, -0.32, 0.12), (0.14, 0.05, 0.08), GREEN, axis=(0, 0, 1), ang=-0.4),
             blob((-0.05, 0.26, 0), (0.42, 0.16, 0.32), painted(GREEN, (lambda x, y, z: y < 0.2, LIME)), axis=(0, 0, 1), ang=-0.35),
             blob((-0.05, -0.02, 0), (0.42, 0.14, 0.32), painted(GREEN, (lambda x, y, z: y > 0.04, LIME)), axis=(0, 0, 1), ang=0.25),
             blob((0.0, 0.11, 0), (0.30, 0.08, 0.24), ROSE)]
    for k in range(5):                                           # teeth, top and bottom
        x = -0.38 + 0.15 * k
        parts.append(rod((x, 0.16 - 0.25 * x, 0.18), (x, 0.08 - 0.25 * x, 0.18), 0.025, WHITE, r2=0.003))
        parts.append(rod((x, 0.05 + 0.2 * x, 0.18), (x, 0.12 + 0.2 * x, 0.18), 0.025, WHITE, r2=0.003))
    parts += [p for s in (1, -1) for p in eye((-0.15, 0.40, s * 0.13), 0.08, (-0.4, 0.4, s * 0.8))]
    return parts


def nightlight():
    """Night Light: a white spirit crowned with teal crystals, a teal egg on its belly"""
    parts = [blob((0, -0.42, 0), (0.36, 0.34, 0.30), painted(WHITE, (lambda x, y, z: y < -0.62, GREY))),
             blob((0, -0.45, 0.2), (0.20, 0.24, 0.12), painted(MINT, (lambda x, y, z: math.sin(x * 30) * math.sin(y * 30) > 0.8, TEAL2))),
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
    return parts


FRIENDS = [(0, "DUCKY", ducky), (1, "KITTY", kitty), (2, "POM-POM", pompom), (3, "WOBBLE", wobble),
           (4, "STRETCH", stretch), (5, "QUEEN BUTTERFLY", queen), (6, "PEACOCK", peacock), (7, "AXOLOTL", axolotl),
           (8, "COOL DUCKY", coolducky), (9, "UNICORN", unicorn), (10, "APRIL", april), (11, "FLYTRAP", flytrap),
           (12, "NIGHT LIGHT", nightlight), (13, "BOOMBOX", boombox)]


# --------------------------------------------------------- the turntable ---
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


def slice_model(parts):
    skin = fuse(parts)
    trees = part_trees(parts)
    ys = np.linspace(0.66, -0.78, ROWS)
    n = 121
    grid = np.linspace(-1.0, 1.0, n)
    r = np.zeros((ROWS, LOOPS, ANG))
    cols = np.zeros((ROWS, LOOPS, ANG, 3))
    nrm = np.zeros((ROWS, LOOPS, ANG, 3))
    cen = np.zeros((ROWS, LOOPS, 2))
    phis = np.arange(ANG) * 2 * math.pi / ANG
    for i, y in enumerate(ys):
        inside = np.zeros((n, n), bool)            # [z, x]
        for j, z in enumerate(grid):
            ts = crossings(skin, (-1.6, y, z), (1, 0, 0))
            for a, b in zip(ts[0::2], ts[1::2]):
                inside[j, (grid >= -1.6 + a) & (grid <= -1.6 + b)] = True
        for l, cells in enumerate(SA.pieces(inside)[:LOOPS]):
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
                best, owner = 9.0, 0
                for q, t in enumerate(trees):        # the part nearest this point of the skin gives its colour
                    f = t.find_nearest(pt)
                    if f[0] is not None and f[3] < best - 1e-4:
                        best, owner = f[3], q
                cols[i, l, k] = parts[owner].rgb((pt.x, pt.y, pt.z))
    return ys, cen, r, cols, nrm


def palette(cols):
    """up to 16 colours for a friend: its parts' colours (all of them, when there are 16 or fewer; else the commonest,
    the rest to the nearest), and each point's index"""
    flat = cols.reshape(-1, 3).astype(int)
    keys, counts = np.unique(flat, axis=0, return_counts=True)
    pal = keys[np.argsort(-counts)][:16]
    idx = ((flat[:, None, :] - pal[None, :, :]) ** 2).sum(-1).argmin(-1)
    return pal, idx.reshape(cols.shape[:-1])


def write(made):
    """app/sculpt_art.h, packed: for each friend a palette, and per slice its pieces, each its centre and round it at
    each angle three bytes: the edge's distance, the surface's direction round the upright axis, and the colour (a
    palette index, high four bits) with how far the surface tilts up or down (low four bits)"""
    data, rows_at, pals, units = [], [], [], []
    for f, name, ys, cen, r, cols, nrm in made:
        rmax = max(float(np.abs(cen).max() + r.max()), 1e-3)
        units.append(rmax / 127)
        pal, idx = palette(cols)
        pals.append(pal)
        na = np.round(np.arctan2(nrm[..., 2], nrm[..., 0]) / (2 * math.pi) * 256).astype(int) % 256
        ny = np.round((nrm[..., 1] + 1) / 2 * 15).clip(0, 15).astype(int)
        rr = np.round(r / rmax * 255).clip(0, 255).astype(int)
        at = []
        for i in range(ROWS):
            at.append(len(data))
            pieces = [l for l in range(LOOPS) if rr[i, l].max() > 0]
            data.append(len(pieces))
            for l in pieces:
                data += [int(round(cen[i, l, 0] / rmax * 127)) & 255, int(round(cen[i, l, 1] / rmax * 127)) & 255]
                for k in range(ANG):
                    data += [rr[i, l, k], na[i, l, k], idx[i, l, k] << 4 | ny[i, l, k]]
        rows_at.append(at)
    n = len(made)
    h = ["/* Made by tools/blender_friends.py: do not edit. The friends modelled in Blender, sliced for the screen (a try).",
         " * SCULPT_ROW[friend][slice] is where the slice starts in SCULPT_DATA: its count of pieces, then for each piece its",
         " * centre (x, z: int8, in steps of SCULPT_UNIT) and, at each of SCULPT_ANG angles round it, three bytes: the edge's",
         " * distance (steps of SCULPT_UNIT * 127 / 255), the surface's direction round the upright axis (256 to a turn, from",
         " * +x toward +z), and the colour (SCULPT_PAL, high four bits) with the surface's tilt (low four: 0 down .. 15 up). */",
         "#pragma once", "#include <stdint.h>", f"#define SCULPT_ROWS {ROWS}", f"#define SCULPT_ANG {ANG}", f"#define SCULPT_N {n}",
         "static const uint8_t SCULPT_FOR[SCULPT_N] = {" + ", ".join(str(m[0]) for m in made) + "};",
         "static const float SCULPT_UNIT[SCULPT_N] = {" + ", ".join(f"{u:.6f}f" for u in units) + "};",
         "static const uint16_t SCULPT_PAL[SCULPT_N][16] = {"]
    for m, pal in zip(made, pals):
        v = [(int(c[0]) >> 3) << 11 | (int(c[1]) >> 2) << 5 | (int(c[2]) >> 3) for c in pal] + [0] * (16 - len(pal))
        h.append("    {" + ",".join(f"0x{x:04X}" for x in v) + "},   /* " + m[1] + " */")
    h.append("};")
    h.append("static const uint32_t SCULPT_ROW[SCULPT_N][SCULPT_ROWS] = {")
    for at in rows_at:
        h.append("    {" + ",".join(map(str, at)) + "},")
    h.append("};")
    h.append(f"static const uint8_t SCULPT_DATA[{len(data)}] = {{")
    for i in range(0, len(data), 40):
        h.append("    " + ",".join(map(str, data[i:i + 40])) + ",")
    h.append("};")
    (APP / "sculpt_art.h").write_text("\n".join(h) + "\n")
    print(f"wrote app/sculpt_art.h: {len(data)} B of slices for {n} friends")


def main():
    made, sheets = [], []
    for f, name, build in FRIENDS:
        print(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        parts = build()
        sheets.append((name, turntable(name)))
        made.append((f, name) + slice_model(parts))
    sheet = Image.new("RGB", (6 * 260 + 150, len(sheets) * 260), (0, 0, 0))
    from PIL import ImageDraw
    d = ImageDraw.Draw(sheet)
    for j, (name, tiles) in enumerate(sheets):
        d.text((8, j * 260 + 120), name, fill=(255, 255, 255), font_size=18)
        for k, t in enumerate(tiles):
            sheet.paste(t, (150 + k * 260 + 2, j * 260 + 2))
    (APP / "build").mkdir(exist_ok=True)
    sheet.save(APP / "build" / "blender_turntable.png")
    write(made)
    print("wrote app/build/blender_turntable.png")


if __name__ == "__main__":
    main()
