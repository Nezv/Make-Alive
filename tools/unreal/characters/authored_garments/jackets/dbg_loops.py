import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from jkit import WORK, ANAME, boundary_loops
sex=os.environ["SEX"]
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{ANAME}_body_{sex}.blend"))
ob=bpy.data.objects["body"]
bm=bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
for l in boundary_loops(bm):
    P=np.array([bm.verts[i].co[:] for i in l]); print(len(l), P.mean(0).round(3), P.min(0).round(3), P.max(0).round(3))
