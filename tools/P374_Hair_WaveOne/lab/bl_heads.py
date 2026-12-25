"""Blender: head_<sex>.fbx and body_<sex>.fbx into head_<sex>.blend, the file thread B roots its hair on.
Objects MA_Head_<sex> and MA_Body_<sex>, no armature, metres, checked to face -Y. blender -b -P bl_heads.py -- <folder> <sex>"""
import sys

import bpy
import numpy as np

folder, sex = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
for part, name in (("head", "MA_Head_"), ("body", "MA_Body_")):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f"{folder}/{part}_{sex}.fbx", automatic_bone_orientation=False)
    new = [o for o in bpy.data.objects if o not in old]
    meshes = [o for o in new if o.type == "MESH"]
    for o in meshes:
        world = o.matrix_world.copy()
        o.parent = None
        o.modifiers.clear()
        o.data.transform(world)
        o.matrix_world.identity()
        o.name = o.data.name = name + sex
        o.vertex_groups.clear()
        pts = np.empty(len(o.data.vertices) * 3, "f4")
        o.data.vertices.foreach_get("co", pts)
        pts = pts.reshape(-1, 3)
        print("MESH", o.name, len(pts), "verts", len(o.data.polygons), "faces; lo", pts.min(0).round(4), "hi", pts.max(0).round(4),
              "uv", [u.name for u in o.data.uv_layers], "materials", [m.name for m in o.data.materials if m])
        if part == "head":
            band = pts[(pts[:, 2] > pts[:, 2].max() - 0.16)]
            low = band[band[:, 2] < pts[:, 2].max() - 0.12]
            print("NOSE", low[low[:, 1].argmin()].round(4), "BACK", low[low[:, 1].argmax()].round(4))
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.context.scene.unit_settings.system = "METRIC"
bpy.ops.wm.save_as_mainfile(filepath=f"{folder}/head_{sex}.blend", compress=True)
