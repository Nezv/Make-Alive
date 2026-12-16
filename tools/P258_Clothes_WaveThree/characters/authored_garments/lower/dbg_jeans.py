"""Debug renders of the jeans on the body with the boots: blender -b --python dbg_jeans.py -- <F|M> [lod]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, kit
A = kit.args(); SEX = A[0]; LOD = int(A[1]) if len(A) > 1 else 0
bpy.ops.wm.open_mainfile(filepath=os.path.join(kit.OUT_ASSETS, "jeans", f"jeans_{SEX}_master.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
sk = next(o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith("SKM_"))
with bpy.data.libraries.load(os.path.join(kit.OUT_ASSETS, "boots", f"boots_{SEX}_master.blend")) as (s, d):
    d.meshes = [n for n in s.meshes if n == f"SKM_boots_{SEX}_LOD0"]
bo = bpy.data.objects.new("boots", d.meshes[0]); bpy.context.scene.collection.objects.link(bo)
for p in bo.data.polygons: p.use_smooth = True
jeans = bpy.data.objects[f"SKM_jeans_{SEX}_LOD{LOD}"]
kit.setup_render((700, 900))
show = [sk, jeans, bo]
out = os.path.join(kit.OUT_LIB, "work"); os.makedirs(out, exist_ok=True)
for name, az, el, tgt, dist in (("f", 0, 4, (0, 0, 0.72), 3.6), ("s", 90, 4, (0, 0, 0.72), 3.6), ("b", 180, 4, (0, 0, 0.72), 3.6),
                                ("w", 20, 8, (0, -0.02, 1.02), 1.2), ("h", 35, 10, (0, 0, 0.22), 1.1)):
    kit.shoot(os.path.join(out, f"dbg_jeans_{SEX}_{name}.png"), tgt, az, el, dist, lens=70, show=show)
