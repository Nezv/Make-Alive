"""Builds the male clothes (S067):
    blender -b --factory-startup --python-exit-code 1 --python tools/P258_Clothes_WaveOne/S067/build.py [-- --only name,name]
-> models/wardrobe/S067/<piece>.glb (one object each) and wardrobe.blend (every piece on the body, with the head,
for render.py)."""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import body as bodies          # noqa: E402
import bottoms                 # noqa: E402
import uppers                  # noqa: E402
import variants                # noqa: E402

OUT = os.path.join(bodies.ROOT, "models", "wardrobe", "S067")


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def option(name, default=None):
    a = args()
    return a[a.index(name) + 1] if name in a else default


def make(stretch=(1.0, 1.0), only=None):
    """Every piece on a fresh body: (body, {object name: (object, info)}). All bottoms are always built: the uppers
    are made to go over them."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B = bodies.Body(stretch)
    built = {}
    points, normals = [], []
    for V in variants.BOTTOMS:
        piece, info = bottoms.build(B, V)
        obj = piece.object()
        built[obj.name] = (obj, info)
        points += [v.co[:] for v in obj.data.vertices]
        normals += [v.normal[:] for v in obj.data.vertices]
    env = uppers.Env(points)
    # what an upper must stay outside of: the bottoms' cloth
    cloth, outward = [], []
    for obj, info in built.values():
        for s in info["shells"]:
            cloth += [v[:] for v in s.v]
            outward += [n[:] for n in s.normals()]
    for V in variants.UPPERS:
        if only and f"male_upper_{V['name']}" not in only and V["name"] not in only:
            continue
        piece, info = uppers.build(B, dict(V, env_points=(np.array(cloth), np.array(outward))), env)
        obj = piece.object()
        built[obj.name] = (obj, info)
    for name, (obj, info) in built.items():
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        print(f"S067 {name}: {tris} triangles, {info['unfit']} body points still through")
    return B, built


def head(B):
    """The baseline face, for pictures only (its file is only read)."""
    with bpy.data.libraries.load(bodies.FACE) as (src, dst):
        dst.objects = ["face_male_standard", "face_male_eye.L", "face_male_eye.R"]
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)

    for o in dst.objects:
        if o.parent not in dst.objects:
            o.location += B.head_at()
    skin = bpy.data.materials.new("skin_head")
    skin.use_nodes = True
    skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.34, 0.33, 0.32, 1)
    for o in dst.objects:
        if o.name.startswith("face_male_standard"):
            for slot in range(len(o.data.materials)):
                o.data.materials[slot] = skin
    return dst.objects


def main():
    only = option("--only")
    B, built = make(only=only.split(",") if only else None)
    os.makedirs(OUT, exist_ok=True)
    for name, (obj, _) in built.items():
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), use_selection=True,
                                  export_format="GLB")
    skin = bpy.data.materials.new("skin")
    skin.use_nodes = True
    skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.34, 0.33, 0.32, 1)
    B.obj.data.materials.clear()
    B.obj.data.materials.append(skin)
    head(B)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "wardrobe.blend"))


if __name__ == "__main__":
    main()
