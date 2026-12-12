import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np, kit
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=os.environ["OUT"]; sex=os.environ.get("SEX","F")
bpy.ops.wm.open_mainfile(filepath=f"{OUT}/polo_{sex}_sim.blend")
body=kit.Body(sex, reopen=False)
dg=bpy.context.evaluated_depsgraph_get()
sk=body.skin
bvh=BVHTree.FromObject(sk, dg)
ob=bpy.data.objects["polo"]
inside=[];far=[]
for v in ob.data.vertices:
    loc,n,i,d=bvh.find_nearest(v.co)
    s=(v.co-loc).dot(n)
    if s<0.001: inside.append((round(s,4),tuple(round(c,2) for c in v.co)))
print("verts",len(ob.data.vertices),"below skin surface",len(inside))
inside.sort()
for r in inside[:15]: print(r)
zs=np.array([p[1][2] for p in inside]); 
print("z hist", np.histogram(zs, bins=8) if len(zs) else None)
print("skin top z", max(v.co.z for v in sk.data.vertices))
