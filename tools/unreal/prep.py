"""Blender: each street building's .glb as one drawn mesh and one collision mesh, ready for Unreal.

    blender -b --factory-startup --python tools/unreal/prep.py -- <models/street | models/city> <out>

The .glb files left at the top of <out> by an earlier run are removed first (its folders are other scripts' and stay).
A city's folder holds one .glb per archetype: the lots that share one are placed in Unreal.

Also writes <out>/bounds.json: each building's size in its own space, in the street's axes (Y up), which the
Unreal side uses to prove the import kept axes and scale.
"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

src, out = (Path(a) for a in sys.argv[sys.argv.index("--") + 1:])
out.mkdir(parents=True, exist_ok=True)
sources = sorted(src.glob("*.glb"))
if not sources or src.resolve() == out.resolve():
    raise SystemExit(f"PREP Error: no buildings to prepare in {src}")
for old in out.glob("*.glb"):  # the other layout's buildings; not recursive
    old.unlink()
bounds = {}

def one_mesh(glb, solid, name):
    """The glb's drawn meshes (solid=False) or its collision meshes (solid=True), joined into one."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    meshes = []
    for ob in list(bpy.context.scene.objects):
        if ob.type == "MESH" and ("-colonly" in ob.name) == solid:
            meshes.append(ob)
    world = {ob: ob.matrix_world.copy() for ob in meshes}
    for ob in meshes:
        ob.data = ob.data.copy()  # shared meshes (frames, steps) would block applying transforms
        ob.parent = None
        ob.data.transform(world[ob])
        if world[ob].determinant() < 0:
            ob.data.flip_normals()
        ob.matrix_world.identity()
    for ob in list(bpy.context.scene.objects):
        if ob not in world:
            bpy.data.objects.remove(ob)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    if solid:
        # Both sides of every face: Unreal lets a body into a face seen from behind, and some of the generator's
        # solids (the stair ramps among them) are wound inwards.
        back = joined.copy()
        back.data = joined.data.copy()
        back.data.flip_normals()
        bpy.context.scene.collection.objects.link(back)
        back.select_set(True)
        bpy.ops.object.join()
    joined.name = joined.data.name = name
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB", use_selection=True)
    return joined


for glb in sources:
    joined = one_mesh(glb, False, glb.stem)
    co = [v.co for v in joined.data.vertices]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    # Blender (x, y, z) is glTF (x, z, -y).
    bounds[glb.stem] = {"min": [lo.x, lo.z, -hi.y], "max": [hi.x, hi.z, -lo.y]}
    joined.data.calc_loop_triangles()
    triangles = len(joined.data.loop_triangles)
    one_mesh(glb, True, f"{glb.stem}_col")
    print(f"PREP {glb.stem}: {triangles} triangles")

(out / "bounds.json").write_text(json.dumps(bounds, indent=1))

sys.path.insert(0, str(Path(__file__).resolve().parent))
import routes  # noqa: E402

routes.write(src, out)
print(f"PREP done: {len(bounds)} buildings")
