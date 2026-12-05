#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the friends modelled in 3D in Blender, from their icons, for the screen to slice and spin (a try).

Each friend is built from smooth, finely divided parts in its icon's own shapes and colours (Ducky: body, head, upswept
tail, a two-part bill, wings, pink cheeks; Boombox: a bevelled box, its handle, four keys, rimmed speakers that are its
eyes, a smile). The eyes are the icons' made bigger: glossy black, a bright glint and a small one. A second set of
colours paints them as anime eyes for LOOK 8 (an iris, sparkles, lashes), just for fun. The parts are fused into one surface (a voxel remesh, then
smoothed, so the joins round off), and that surface is sliced into what the screen draws: for each of SCULPT_ROWS
heights, each piece's centre and, at each angle round it, the edge's distance, colour (the nearest part's) and the
surface's direction (sculpt_art.write: app/sculpt_art.h). Cycles renders a turntable of each to look at first.

Needs Blender as a Python module (pip install bpy==5.3.0). From the top:

    python3 app/tools/blender_friends.py      (writes app/sculpt_art.h, app/build/blender_turntable.png and
                                               app/build/sculpt_preview.png)

Coordinates here are the screen's: x to the right, y up, z toward you when the friend starts its turn. Blender's are
x, y away from you, z up: a point (x, y, z) here is (x, -z, y) there.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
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
    """a coloured part: a Blender object, its colour (an RGB, or a function of the screen's x, y, z), and its colour
    for LOOK 8's anime eyes (the same unless given)"""

    def __init__(self, obj, colour, anime=None):
        self.obj, self.colour, self.anime = obj, colour, anime or colour

    def rgb(self, p, anime=False):
        c = self.anime if anime else self.colour
        return c(*p) if callable(c) else c


def material(rgb, rough=0.45):
    m = bpy.data.materials.new("c%02x%02x%02x" % rgb)
    m.use_nodes = True                     # (Blender 5 still wants it; 6 drops it)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = [(c / 255) ** 2.2 for c in rgb] + [1.0]
    bsdf.inputs["Roughness"].default_value = rough
    return m


def shown(colour, c):
    return colour if not callable(colour) else colour(*c)


def blob(c, r, colour, rot=0.0, show=None, anime=None, rough=0.45):
    """an ellipsoid at c with radii r (screen axes), turned rot radians round the screen's z (toward you)"""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, location=B(*c))
    o = bpy.context.object
    o.scale = (r[0], r[2], r[1])
    o.rotation_euler = (0.0, rot, 0.0)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material(show or shown(colour, c), rough))
    return Part(o, colour, anime)


def box(c, half, bevel, colour, show=None, anime=None):
    bpy.ops.mesh.primitive_cube_add(location=B(*c))
    o = bpy.context.object
    o.scale = (half[0], half[2], half[1])
    bpy.ops.object.transform_apply(scale=True)
    m = o.modifiers.new("bevel", "BEVEL")
    m.width, m.segments = bevel, 6
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material(show or shown(colour, c)))
    return Part(o, colour, anime)


def rod(a, b, r, colour):
    """a round rod from a to b"""
    a, b = Vector(B(*a)), Vector(B(*b))
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material(colour))
    return Part(o, colour)


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


BLACK, WHITE, IRIS_TOP, IRIS_LOW = (16, 14, 22), (255, 255, 255), (40, 30, 120), (90, 200, 255)


def eye(c, r, gaze):
    """an eye like the icons': a big glossy black ball, a bright glint up and to the left, a small one below. For LOOK
    8 it is painted as an anime eye: a dark rim, an iris fading from violet at the top to sky blue below, a big pupil,
    two sparkles"""
    g, c = unit(gaze), np.array(c, float)
    side = unit(np.cross([0, 1, 0], g)) if abs(g[1]) < 0.9 else np.array([1.0, 0, 0])
    up = unit(np.cross(g, side))
    hi1, hi2 = unit(g + 0.55 * up - 0.45 * side), unit(g - 0.45 * up + 0.4 * side)

    def anime(x, y, z):
        e = unit(np.array([x, y, z]) - c)
        if e @ hi1 > 0.965 or e @ hi2 > 0.99:
            return WHITE
        t = e @ g
        if t > 0.93:
            return BLACK                       # the pupil
        if t > 0.55:                           # the iris, darker at the top
            u = np.clip(0.5 - 0.6 * (e @ up), 0, 1)
            return tuple(int(a + (b - a) * u) for a, b in zip(IRIS_TOP, IRIS_LOW))
        return (20, 16, 50)
    ball = blob(tuple(c), (r, r, r), BLACK, show=BLACK, anime=anime, rough=0.08)
    glint = blob(tuple(c + hi1 * (r * 0.92)), (r * 0.24,) * 3, WHITE, anime=WHITE)
    glint2 = blob(tuple(c + hi2 * (r * 0.97)), (r * 0.1,) * 3, WHITE, anime=WHITE)
    return [ball, glint, glint2], (c, r, g, up)


def lashed(colour, eyes):
    """a colour with LOOK 8's lashes: a dark sweep just above each eye, flicking out at the far side"""
    def f(x, y, z):
        p = np.array([x, y, z])
        for c, r, g, up in eyes:
            v = p - c
            d = np.linalg.norm(v)
            if r * 1.0 < d < r * 1.32 and (v @ up) > r * 0.35 and (v @ g) > -r * 0.2:
                return BLACK
        return colour(x, y, z) if callable(colour) else colour
    return f


# ----------------------------------------------------------- the friends ---
YELLOW, AMBER, ORANGE, RUST, PINK = (255, 218, 41), (238, 165, 24), (255, 133, 32), (213, 89, 24), (255, 137, 197)


def ducky():
    """Ducky, from its icon (facing left): the head sits right on the body, no neck"""
    def body_c(x, y, z):
        return AMBER if y < -0.60 else YELLOW
    hc, hr = np.array([-0.24, 0.24, 0.0]), 0.33
    parts, eyes = [], []
    for s in (1, -1):
        d = unit([-0.55, 0.38, s * 0.74])
        ps, e = eye(tuple(hc + d * (hr - 0.035)), 0.10, d)
        parts += ps
        eyes.append(e)
    parts += [blob((0.12, -0.36, 0), (0.62, 0.40, 0.46), body_c, show=YELLOW),
              blob((0.64, -0.14, 0), (0.18, 0.28, 0.17), YELLOW, rot=-0.6),     # the tail, swept up and back
              blob(tuple(hc), (hr, hr, hr), YELLOW, anime=lashed(YELLOW, eyes)),  # the head
              blob((-0.58, 0.18, 0), (0.25, 0.07, 0.17), ORANGE),                 # the bill
              blob((-0.54, 0.11, 0), (0.19, 0.05, 0.13), RUST)]
    for s in (1, -1):
        parts.append(blob((0.24, -0.26, s * 0.42), (0.36, 0.20, 0.09), AMBER, rot=-0.25))   # the wings
        parts.append(blob((-0.36, 0.17, s * 0.27), (0.06, 0.06, 0.03), PINK))                # the cheeks
    return parts


def boombox():
    """Boombox, from its icon (its face toward you): its speakers are its eyes"""
    def body_c(x, y, z):
        if z < -0.25 and math.sin(x * 40) > 0.6 and math.sin(y * 40) > 0.6:
            return (150, 30, 90)                  # the grille on its back
        return (255, 137, 197) if y > -0.02 else (222, 93, 164) if y < -0.66 else (238, 64, 148)
    grey = (98, 97, 123)
    parts, eyes = [], []
    for s in (1, -1):
        parts.append(rod((s * 0.38, -0.33, 0.26), (s * 0.38, -0.33, 0.33), 0.27, grey))      # the speaker's rim
        ps, e = eye((s * 0.38, -0.33, 0.22), 0.21, (0, 0, 1))
        parts += ps
        eyes.append(e)
        parts.append(rod((s * 0.52, 0.06, 0), (s * 0.52, 0.50, 0), 0.06, grey))              # the handle's posts
    parts.insert(0, box((0, -0.30, 0), (0.78, 0.44, 0.30), 0.10, body_c, show=(238, 64, 148),
                        anime=lashed(body_c, [(c, r * 1.3, g, up) for c, r, g, up in eyes])))
    parts.append(rod((-0.52, 0.50, 0), (0.52, 0.50, 0), 0.06, grey))
    for k, c in enumerate([(255, 218, 41), (106, 230, 197), (255, 133, 32), (148, 206, 255)]):
        parts.append(box((-0.225 + 0.15 * k, 0.17, 0.05), (0.06, 0.06, 0.10), 0.015, c))
    for i in range(9):                            # the smile
        x = -0.13 + 0.26 * i / 8
        parts.append(blob((x, -0.55 + 2.2 * x * x, 0.285), (0.03, 0.03, 0.03), (49, 24, 57)))   # (flush)
    return parts


FRIENDS = [(0, "DUCKY", ducky), (13, "BOOMBOX", boombox)]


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
    cols2 = np.zeros((ROWS, LOOPS, ANG, 3))      # LOOK 8's: the anime eyes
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
                cols2[i, l, k] = parts[owner].rgb((pt.x, pt.y, pt.z), anime=True)
    return ys, cen, r, cols, nrm, cols2


def main():
    made, sheets = [], []
    for f, name, build in FRIENDS:
        print(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        parts = build()
        sheets.append(turntable(name))
        made.append((f, name) + slice_model(parts))
    w = 6 * 260
    sheet = Image.new("RGB", (w, len(sheets) * 260), (0, 0, 0))
    for j, tiles in enumerate(sheets):
        for k, t in enumerate(tiles):
            sheet.paste(t, (k * 260 + 2, j * 260 + 2))
    (APP / "build").mkdir(exist_ok=True)
    sheet.save(APP / "build" / "blender_turntable.png")
    SA.write(made)
    print("wrote app/build/blender_turntable.png")


if __name__ == "__main__":
    main()
