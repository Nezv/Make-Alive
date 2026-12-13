import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import ikit
from ikit import WORK
for sex in "FM":
    bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"shell_tee_{sex}.blend"))
    ob = bpy.data.objects["shell"]; meta = json.loads(ob["meta"]); nz = meta["neck_c"][2]
    V = np.array([v.co[:] for v in ob.data.vertices])
    print(sex, "nz", nz, "zmax", V[:,2].max(), "neck_c", meta["neck_c"])
    for a,b in ((-0.05,-0.03),(-0.03,-0.01),(-0.01,0.01),(0.01,0.03),(0.03,0.05),(0.05,0.08)):
        m = (V[:,2]>nz+a)&(V[:,2]<nz+b)&(abs(V[:,0])<0.12)
        if m.sum(): print(sex, a, b, m.sum(), "x", V[m,0].min().round(3), V[m,0].max().round(3), "y", V[m,1].min().round(3), V[m,1].max().round(3))
