"""Builds the female wardrobe (S065), inside Blender, never with a window:
    & (& tools\\blender.ps1) -b --factory-startup --python tools\\P258_Clothes_WaveOne\\S065\\build.py [-- --only jacket,leggings]
-> models/wardrobe/S065/wardrobe.blend (every garment as its own object) and upper_<name>.glb, bottom_<name>.glb.
Measures the body, lofts rings from it: a changed body is followed by running this again. check.py is the test."""
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

from body import ROOT, Body, clear_scene  # noqa: E402
from bottoms import BOTTOMS  # noqa: E402
from uppers import UPPERS  # noqa: E402

OUT = os.path.join(ROOT, "models", "wardrobe", "S065")
# flat greys by slot (linear)
GREYS = {"jacket": 0.022, "jacket_panel": 0.078, "jacket_trim": 0.011, "tee": 0.200, "tee_trim": 0.16,
         "button": 0.012, "metal": 0.28, "legging": 0.008, "legging_trim": 0.015, "denim": 0.072,
         "denim_trim": 0.050, "denim_panel": 0.088, "denim_light": 0.165, "cargo": 0.125, "cargo_trim": 0.080,
         "skirt": 0.048, "skirt_trim": 0.028, "fitted": 0.30, "fitted_trim": 0.12, "tank": 0.052,
         "tank_trim": 0.11, "hoodie": 0.135, "hoodie_trim": 0.085, "cord": 0.40, "shirt": 0.255,
         "shirt_trim": 0.205}


def material(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        g = GREYS[name]
        rgb = (g, g * 0.985, g * 0.96)
        m.use_nodes = True
        shader = m.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*rgb, 1)
        shader.inputs["Roughness"].default_value = 0.35 if name == "metal" else 0.62
        m.diffuse_color = (*rgb, 1)
    return m


def to_object(mesh, name):
    me = bpy.data.meshes.new(name)
    used = sorted({i for f in mesh.f for i in f})
    new = {i: k for k, i in enumerate(used)}
    me.from_pydata([tuple(mesh.v[i]) for i in used], [], [[new[i] for i in f] for f in mesh.f])
    slots = sorted(set(mesh.mat))
    for s in slots:
        me.materials.append(material(s))
    me.polygons.foreach_set("material_index", [slots.index(s) for s in mesh.mat])
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.set_sharp_from_angle(angle=math.radians(38))
    sharp = {(min(new[a], new[b]), max(new[a], new[b])) for a, b in mesh.sharp if a in new and b in new}
    for e in me.edges:
        if tuple(sorted(e.vertices)) in sharp:
            e.use_edge_sharp = True
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build(body, only=None):
    """Every garment: {kind_name: (Mesh, cover)}. All bottoms are built first: the uppers go over them."""
    made, unders = {}, []
    for name, make in BOTTOMS.items():
        mesh, cover = make(body)
        mesh.orient(body.whole)  # patches are laid on after the fit
        unders.append(mesh)
        if only is None or name in only:
            made["bottom_" + name] = (mesh, cover)
    for name, make in UPPERS.items():
        if only is None or name in only:
            made["upper_" + name] = make(body, unders)
            made["upper_" + name][0].orient(body.whole)
    return made, unders


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    clear_scene()
    body = Body()
    made, _ = build(body, only)
    os.makedirs(OUT, exist_ok=True)
    counts = {}
    for name, (mesh, _) in made.items():
        obj = to_object(mesh, name)
        counts[name] = mesh.triangles()
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), use_selection=True,
                                  export_format="GLB")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "wardrobe.blend" if only is None else "draft.blend"))
    print("WARDROBE", json.dumps(counts))


if __name__ == "__main__":
    main()
