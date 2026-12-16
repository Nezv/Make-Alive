import bpy, numpy as np
from mathutils import Vector
rig=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
sk=[o for o in bpy.data.objects if o.type=='MESH'][0]
print("MESH",sk.name)
for n in ['pelvis','thigh_l','calf_l','foot_l','ball_l','toe_l','thigh_r','foot_r','ball_r','calf_twist_01_l','calf_twist_02_l','thigh_twist_01_l']:
    b=rig.data.bones.get(n)
    if b: print("BONE",n,tuple(round(x,3) for x in b.head_local),tuple(round(x,3) for x in b.tail_local), b.parent.name if b.parent else None)
legb=[b.name for b in rig.data.bones if b.name.endswith('_l') and any(k in b.name for k in ('calf','foot','ball','thigh','toe','knee','ankle'))]
print("LEGBONES",legb)
v=np.array([sk.matrix_world@v.co for v in sk.data.vertices])
for z in (0.02,0.05,0.08,0.12,0.18,0.25):
    m=(v[:,2]<z)&(v[:,0]>0)
    print("below",z,"x",v[m,0].min().round(3),v[m,0].max().round(3),"y",v[m,1].min().round(3),v[m,1].max().round(3),"zmax",v[m,2].max().round(3))
m=(v[:,0]>0)&(v[:,2]<0.1)
print("foot ymin(toe)",v[m,1].min(),"heel",v[m,1].max(), "zmin", v[:,2].min())
print("VG", [g.name for g in sk.vertex_groups][:40])
print("MATS",[m.name for m in sk.data.materials], "uv",[u.name for u in sk.data.uv_layers])
print("shape keys", sk.data.shape_keys)
