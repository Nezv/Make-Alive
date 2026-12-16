import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, collections, numpy as np
from mathutils import Matrix, Vector
import okit
bpy.ops.wm.open_mainfile(filepath=os.path.join(okit.OUT_ASSETS, "overcoat_F_master.blend"))
ob = bpy.data.objects["SKM_overcoat_F_LOD0"]
rig = bpy.data.objects["root"]
names = {g.index: g.name for g in ob.vertex_groups}
rest = np.array([v.co[:] for v in ob.data.vertices])
pid = np.zeros(len(ob.data.polygons), int); ob.data.attributes["part_id"].data.foreach_get("value", pid)
vp = np.full(len(rest), 99)
for p in ob.data.polygons:
    for v in p.vertices: vp[v] = min(vp[v], pid[p.index])
def rot_bone(name, axis, deg):
    pb = rig.pose.bones[name]; h = Vector(pb.head)
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()
rot_bone("upperarm_l", 'Y', -45); rot_bone("upperarm_r", 'Y', 45)
ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
pos = np.array([v.co[:] for v in ev.vertices])
d = np.linalg.norm(pos - rest, axis=1)
print("[coat] disp stats", d.max(), (d > 0.01).sum())
c = collections.Counter(vp[d > 0.02]); print("[coat] moved parts", c)
m = (vp != 1) & (vp != 2) & (d > 0.02)
for i in np.nonzero(m)[0][:15]:
    gs = sorted(((names[g.group], round(g.weight, 2)) for g in ob.data.vertices[i].groups), key=lambda t: -t[1])[:3]
    print("[coat] V", i, vp[i], rest[i].round(3), round(d[i], 3), gs)
