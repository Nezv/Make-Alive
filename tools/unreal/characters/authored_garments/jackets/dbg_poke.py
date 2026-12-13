import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from jkit import ROOT, WORK, ANAME
sex = os.environ.get("SEX","F")
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{ANAME}_{sex}_prep.blend"))
me = bpy.data.objects[f"{ANAME}_{sex}_LOD0"].data
V = np.array([v.co[:] for v in me.vertices])
pa = me.attributes["part"].data
jb = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(q.vertices) for q in me.polygons])
nm="flannel"
p = os.path.join(ROOT,"assets","garments","wave3",nm,f"{nm}_{sex}_master.blend")
with bpy.data.libraries.load(p) as (src,dst):
    dst.objects=[o for o in src.objects if o.endswith("LOD0")]
o=dst.objects[0]
out=[]
for v in o.data.vertices:
    loc,nrm,fi,dist=jb.find_nearest(v.co,0.014)
    if loc is not None:
        s=float(np.dot(np.array((v.co-loc)[:]),np.array(nrm[:])))
        if s>0: out.append((round(v.co.x,3),round(v.co.y,3),round(v.co.z,3),int(pa[fi].value),round(dist*1000,1)))
print("POKE",ANAME,sex,len(out)); 
for r in out: print("P",r)
