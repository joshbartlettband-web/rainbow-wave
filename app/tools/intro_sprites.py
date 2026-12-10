#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the friends as 3D cut-outs for the video's opening (tools/demo_video.py), rendered in Blender from
their own models (blender_friends.py, blender_crew.py): their colors where the light falls, and thin rainbow lines
round them every little way up, as the FM-1 draws them in slices. Each from ANGLES sides as it turns, on a
see-through background; and from the sides it sings and blinks from (FACE_ANGLES), its face as the FM-1 moves it
(blender_friends.py face_fx): its mouth a little open (1) and wide (2), an oval opening down from its smile, the tongue
showing when wide; and its eyes shut (3: the eyes left out, the face under them showing, as the FM-1 paints the lids).

Needs Blender as a Python module, as blender_friends.py does. From the top:

    python3 app/tools/intro_sprites.py [NAMES...]      (writes app/build/demo/sprites/NAME_ANGLE_FACE.png)
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402

import blender_friends as BF                # noqa: E402

APP = Path(__file__).resolve().parents[1]
OUT = APP / "build" / "demo" / "sprites"
ANGLES = 24                                 # sides, a turn
SIZE = 420                                  # pixels
FACE_ANGLES = [22, 23, 0, 1, 2, 11, 12, 13]   # the sides a friend sings and blinks from in the video
CAST = ["DUCKY", "KITTY", "FROG", "UNICORN", "T-REX", "OCTOPUS", "FLYTRAP", "BOOMBOX", "BUTTERFLY", "WHALE"]


def lined(m, turn=None, mouth=None):
    """a material, its own color kept, with rainbow lines round it: thin bands every 1/28 up, their hue by height;
    and, with a mouth (where the friend sings: centre, half-width, facing, how far back, as sing_at records it), an
    open mouth painted over it there when the mouth's Value nodes say so (face())"""
    if m.get("lined"):
        return
    m["lined"] = 1
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    def node(kind, **kw):
        n = nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n
    geo, sep = node("ShaderNodeNewGeometry"), node("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    mul = node("ShaderNodeMath", operation="MULTIPLY")
    mul.inputs[1].default_value = 28.0
    nt.links.new(sep.outputs["Z"], mul.inputs[0])
    fr = node("ShaderNodeMath", operation="FRACT")
    nt.links.new(mul.outputs[0], fr.inputs[0])
    band = node("ShaderNodeMath", operation="LESS_THAN")
    band.inputs[1].default_value = 0.2
    nt.links.new(fr.outputs[0], band.inputs[0])
    hue = node("ShaderNodeMath", operation="MULTIPLY_ADD")
    hue.inputs[1].default_value, hue.inputs[2].default_value = 0.45, 0.35
    nt.links.new(sep.outputs["Z"], hue.inputs[0])
    col = node("ShaderNodeCombineColor", mode="HSV")
    nt.links.new(hue.outputs[0], col.inputs[0])
    col.inputs[1].default_value, col.inputs[2].default_value = 0.9, 1.0
    nt.links.new(col.outputs[0], bsdf.inputs["Emission Color"])
    st = node("ShaderNodeMath", operation="MULTIPLY")
    st.inputs[1].default_value = 0.9
    nt.links.new(band.outputs[0], st.inputs[0])
    nt.links.new(st.outputs[0], bsdf.inputs["Emission Strength"])
    base = bsdf.inputs["Base Color"]             # (the line itself in its rainbow color, not the friend's: so it reads
    mix = node("ShaderNodeMix", data_type="RGBA")  # as a colored line, not a white one)
    if base.links:
        nt.links.new(base.links[0].from_socket, mix.inputs[6])
    else:
        mix.inputs[6].default_value = base.default_value
    nt.links.new(col.outputs[0], mix.inputs[7])
    nt.links.new(band.outputs[0], mix.inputs[0])
    nt.links.new(mix.outputs[2], base)
    if mouth is None:
        return
    c, w, n, front = mouth                          # (screen coordinates: x, y up, z toward you)
    w *= 1.15                                       # (a singing mouth is a little wider than a smile: face_fx)
    if abs(n[0]) > 0.7:                             # (a mouth at the tip of a bill or a snout, facing the side: it
        front = min(front, -0.22)                   # reaches back along it, so the open beak shows from the side)
    side = BF.unit(np.cross([0, 1, 0], n))
    up = np.cross(n, side)
    tc = node("ShaderNodeTexCoord", object=turn)    # (the model's own space: the mouth turns with it)
    sp = node("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    neg = node("ShaderNodeMath", operation="MULTIPLY")
    neg.inputs[1].default_value = -1.0
    nt.links.new(sp.outputs["Y"], neg.inputs[0])
    pv = node("ShaderNodeCombineXYZ")               # Blender's (x, y, z) is the screen's (x, -z, y)
    nt.links.new(sp.outputs["X"], pv.inputs[0])
    nt.links.new(sp.outputs["Z"], pv.inputs[1])
    nt.links.new(neg.outputs[0], pv.inputs[2])
    q = node("ShaderNodeVectorMath", operation="SUBTRACT")
    nt.links.new(pv.outputs[0], q.inputs[0])
    q.inputs[1].default_value = tuple(c)

    def dot(vec):
        dn = node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        nt.links.new(q.outputs[0], dn.inputs[0])
        dn.inputs[1].default_value = tuple(float(x) for x in vec)
        return dn.outputs["Value"]

    def math_(op, a, b):
        mn = node("ShaderNodeMath", operation=op)
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                mn.inputs[i].default_value = float(x)
            else:
                nt.links.new(x, mn.inputs[i])
        return mn.outputs[0]

    def value(nm):
        v = node("ShaderNodeValue", name=nm, label=nm)
        v.outputs[0].default_value = 0.0
        return v.outputs[0]
    on, vc, ry, tq = value("m_on"), value("m_vc"), value("m_ry"), value("m_tq")
    u, v, qn = dot(side), dot(up), dot(n)
    du = math_("POWER", math_("DIVIDE", u, w), 2.0)
    dv = math_("POWER", math_("DIVIDE", math_("SUBTRACT", v, vc), ry), 2.0)
    inside = math_("MULTIPLY", math_("MULTIPLY", math_("LESS_THAN", math_("ADD", du, dv), 1.0),
                                    math_("GREATER_THAN", qn, float(front))), on)
    tongue = math_("MULTIPLY", inside, math_("LESS_THAN", v, tq))
    m1 = node("ShaderNodeMix", data_type="RGBA")
    nt.links.new(mix.outputs[2], m1.inputs[6])
    m1.inputs[7].default_value = [(x / 255) ** 2.2 for x in BF.DARK] + [1.0]
    nt.links.new(inside, m1.inputs[0])
    m2 = node("ShaderNodeMix", data_type="RGBA")
    nt.links.new(m1.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = [(x / 255) ** 2.2 for x in BF.TONGUE] + [1.0]
    nt.links.new(tongue, m2.inputs[0])
    nt.links.new(m2.outputs[2], base)
    nt.links.new(math_("MULTIPLY", st.outputs[0], math_("SUBTRACT", 1.0, inside)), bsdf.inputs["Emission Strength"])


def face(state, mouth, eyes):
    """the face: 0 as it is, 1 the mouth a little open, 2 wide (face_fx's sizes), 3 the eyes shut"""
    hh = 0 if not mouth else (0.45 if state == 1 else 0.95) * mouth[1] * 1.15
    vals = {"m_on": 1.0 if state in (1, 2) else 0.0, "m_vc": -0.4 * hh, "m_ry": hh * 0.5 + 0.02,
            "m_tq": (-0.4 * hh - 0.25 * hh) if state == 2 else -9.0}
    for m in bpy.data.materials:
        if m.use_nodes:
            for nd in m.node_tree.nodes:
                if nd.name in vals:
                    nd.outputs[0].default_value = vals[nd.name]
    for o in eyes:
        o.hide_render = state == 3


def scene():
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    scn.cycles.device = "CPU"
    scn.cycles.samples = 12
    scn.cycles.use_denoising = True
    scn.cycles.max_bounces = 3
    scn.render.resolution_x = scn.render.resolution_y = SIZE
    scn.render.film_transparent = True
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.04, 0.09, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    scn.world = w
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 3))
    sun = bpy.context.object
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
    bpy.ops.object.camera_add(location=(0, -4, -0.06), rotation=(math.radians(90), 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.3
    scn.camera = cam


def render(name, build, angles, states=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    BF.MOUTHS.clear()
    BF.FIT[:] = [np.zeros(3), 1.0, np.zeros(3), False]
    parts = BF.fit(build())
    BF.paint_preview(parts)
    mouth = BF.MOUTHS[0] if BF.MOUTHS and name not in BF.NO_SING else None
    bpy.ops.object.empty_add(location=(0, 0, 0))
    turn = bpy.context.object
    for o in bpy.data.objects:
        if o.type == "MESH":
            for m in o.data.materials:
                if m and m.use_nodes:
                    lined(m, turn, mouth)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.parent = turn
    eyes = [p.obj for p in parts if p.eye] + [o for o in bpy.data.objects
                                             if any(o.name == p.obj.name + "_look" for p in parts if p.eye)]
    scene()
    OUT.mkdir(parents=True, exist_ok=True)
    for k in angles:
        turn.rotation_euler = (0, 0, 2 * math.pi * k / ANGLES)
        for state in ((0,) if states is None else states):
            if state in (1, 2) and not mouth or state == 3 and (not eyes or name in BF.NO_BLINK) or \
                    state and k not in FACE_ANGLES:
                continue
            face(state, mouth, eyes)
            bpy.context.scene.render.filepath = str(OUT / f"{name}_{k:02d}_{state}.png")
            bpy.ops.render.render(write_still=True)
    print(name, "done", flush=True)


def main():
    only = [a.upper() for a in sys.argv[1:]] or CAST
    angles, states = range(ANGLES), (0, 1, 2, 3)
    if only and only[0].startswith("FACES"):  # (only the faces: the sides are there already)
        angles, states, only = FACE_ANGLES, (1, 2, 3), only[1:] or CAST
    if only and only[0].startswith("ANG="):  # (a look at a few sides: ANG=0,6 NAME...)
        angles = [int(v) for v in only[0][4:].split(",")]
        only = only[1:] or CAST
    for f, name, build in BF.friends():
        if name in only:
            render(name, build, angles, states)


if __name__ == "__main__":
    import intro_sprites
    intro_sprites.main()
