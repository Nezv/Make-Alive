"""A garment's master and game mesh side by side on its body (inside Blender).

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/pair.py -- <sex> <build> <dir> <name> <out png prefix>

`<dir>/<build>/<name>_master.blend` holds `<name>_master` (solid) and `<name>_game`; the game mesh is shown with its baked
normal map (UV_atlas). Writes <prefix>_master.png and <prefix>_game.png (front/three-quarter side by side is the driver's job).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import bpy
import numpy as np
import body as B
import sim
import view


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    sex, build, d, name, prefix = a[:5]
    bd = B.Body.load(os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), 1, sex)
    bo = sim.mk_object("bodyshow", bd.v, bd.t)
    view.color(bo, (0.62, 0.50, 0.44))
    bl = os.path.join(d, build, f"{name}_master.blend")
    with bpy.data.libraries.load(bl) as (src, dst):
        dst.objects = [n for n in src.objects if n.endswith("_master") or n.endswith("_game")]
    objs = {}
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        objs[o.name.rsplit("_", 1)[1]] = o
    for k, o in objs.items():
        view.color(o, (0.55, 0.62, 0.72))
    g = objs["game"]
    # normal map on the game mesh
    nt = g.data.materials[0].node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(os.path.join(d, build, f"{name}_normal.png"))
    tex.image.colorspace_settings.name = 'Non-Color'
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = "UV_atlas"
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.uv_map = "UV_atlas"
    nt.links.new(uvn.outputs[0], tex.inputs[0])
    nt.links.new(tex.outputs[0], nm.inputs['Color'])
    nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
    for p in g.data.polygons:
        p.use_smooth = True
    for k in ("master", "game"):
        view.shoot([bo, objs[k]], f"{prefix}_{k}", views=("front", "three"), size=560)


main()
