"""Neck check: the coat's master with the plain body (head and neck) shown. blender -b -P dbg_neck.py -- F|M [tag]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
import okit
a = okit.args(); sex = a[0]; tag = a[1] if len(a) > 1 else "n"
bpy.ops.wm.open_mainfile(filepath=os.path.join(okit.OUT_ASSETS, f"overcoat_{sex}_master.blend"))
with bpy.data.libraries.load(okit.PLAIN[sex]) as (src, dst):
    dst.meshes = [m for m in src.meshes]
mesh = max(dst.meshes, key=lambda m: len(m.vertices))
ob = bpy.data.objects.new("plainbody", mesh)
bpy.context.scene.collection.objects.link(ob)
ob.data.materials.clear(); ob.data.materials.append(okit.make_mat("skin2", (0.55, 0.42, 0.36), 0.6))
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.startswith("SKM_") and not o.name.endswith("LOD0"): o.hide_render = True
    if o.name.endswith("_skin"): o.hide_render = True
zn = 1.43 if sex == "F" else 1.51
okit.setup_render((800, 800))
for nm, az, el, d in (("front", 0, 12, 0.9), ("high", 20, 40, 0.8), ("side", 90, 8, 0.9), ("back", 180, 15, 0.9)):
    okit.shoot(os.path.join(okit.WORK, f"{tag}_{sex}_{nm}.png"), (0, 0, zn - 0.05), az, el, d, 60, size=(800, 800))
