import bpy, sys
from mathutils import Vector
import numpy as np
skin = bpy.data.objects[[o.name for o in bpy.data.objects if o.name.endswith("_skin")][0]]
arm = bpy.data.objects["root"]
print("FILE", bpy.data.filepath)
M = skin.matrix_world
vs = np.array([(M @ v.co)[:] for v in skin.data.vertices])
print("BBOX min", vs.min(0).round(3), "max", vs.max(0).round(3))
print("pose_position", arm.data.pose_position, "arm matrix", [list(r) for r in arm.matrix_world])
for n in ["pelvis","spine_01","spine_02","spine_03","spine_04","spine_05","neck_01","neck_02","head","clavicle_l","upperarm_l","lowerarm_l","hand_l","thigh_l","calf_l","foot_l"]:
    b = arm.data.bones.get(n)
    if b: print("BONE", n, (arm.matrix_world @ b.head_local).to_tuple(3), (arm.matrix_world @ b.tail_local).to_tuple(3), "parent", b.parent.name if b.parent else None)
for z in np.arange(0, 1.9, 0.1):
    sel = vs[(vs[:,2] > z) & (vs[:,2] < z+0.05)]
    if len(sel): print("Z%.2f"%z, "x", sel[:,0].min().round(3), sel[:,0].max().round(3), "y", sel[:,1].min().round(3), sel[:,1].max().round(3))
print("UVs", [u.name for u in skin.data.uv_layers])
for o in bpy.data.objects: print("OBJ", o.name, o.type)
