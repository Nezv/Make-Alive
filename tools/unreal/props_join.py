"""Blender: each furniture model (assets/props) as one mesh, for Unreal.
    blender -b --factory-startup --python tools/unreal/props_join.py -- <assets/props> <out folder>"""
import sys
from pathlib import Path

import bpy

source, out = (Path(a) for a in sys.argv[sys.argv.index("--") + 1:][:2])
out.mkdir(parents=True, exist_ok=True)
for model in sorted(source.glob("*.glb")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(model))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    one = bpy.context.view_layer.objects.active
    one.name = one.data.name = model.stem
    bpy.ops.export_scene.gltf(filepath=str(out / model.name), export_format="GLB", use_selection=True)
    print(f"JOIN {model.stem}: {len(meshes)} parts")
