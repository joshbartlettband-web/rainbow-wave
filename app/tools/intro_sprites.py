#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the friends as 3D cut-outs for the video's opening (tools/demo_video.py), rendered in Blender from
their own models (blender_friends.py, blender_crew.py): their colors where the light falls, and thin rainbow lines
round them every little way up, as the FM-1 draws them in slices. Each from ANGLES sides as it turns, on a
see-through background. (Open mouths were tried and hardly showed from the sides: the video sings with notes.)

Needs Blender as a Python module, as blender_friends.py does. From the top:

    python3 app/tools/intro_sprites.py [NAMES...]      (writes app/build/demo/sprites/NAME_ANGLE_0.png)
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
CAST = ["DUCKY", "KITTY", "FROG", "UNICORN", "T-REX", "OCTOPUS", "FLYTRAP", "BOOMBOX", "BUTTERFLY", "WHALE"]


def lined(m):
    """a material, its own color kept, with rainbow lines round it: thin bands every 1/28 up, their hue by height"""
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


def render(name, build, angles):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    BF.MOUTHS.clear()
    BF.FIT[:] = [np.zeros(3), 1.0, np.zeros(3), False]
    parts = BF.fit(build())
    BF.paint_preview(parts)
    for o in bpy.data.objects:
        if o.type == "MESH":
            for m in o.data.materials:
                if m and m.use_nodes:
                    lined(m)
    bpy.ops.object.empty_add(location=(0, 0, 0))
    turn = bpy.context.object
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.parent = turn
    scene()
    OUT.mkdir(parents=True, exist_ok=True)
    for k in angles:
        turn.rotation_euler = (0, 0, 2 * math.pi * k / ANGLES)
        bpy.context.scene.render.filepath = str(OUT / f"{name}_{k:02d}_0.png")
        bpy.ops.render.render(write_still=True)
    print(name, "done", flush=True)


def main():
    only = [a.upper() for a in sys.argv[1:]] or CAST
    angles = range(ANGLES)
    if only and only[0].startswith("ANG="):  # (a look at a few sides: ANG=0,6 NAME...)
        angles = [int(v) for v in only[0][4:].split(",")]
        only = only[1:] or CAST
    for f, name, build in BF.friends():
        if name in only:
            render(name, build, angles)


if __name__ == "__main__":
    import intro_sprites
    intro_sprites.main()
