import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
import ikit
from ikit import WORK, G, Body
sex = os.environ.get("SEX", "F")
body = Body(sex)
bv = body.bvh()
bpy.ops.wm.append(filepath=os.path.join(WORK, f"shell_{G}_{sex}.blend", "Object", "shell"), directory=os.path.join(WORK, f"shell_{G}_{sex}.blend", "Object"), filename="shell")
sh = bpy.data.objects["shell"]
meta = json.loads(sh["meta"])
fa = np.array(meta["fa"]); lo = np.array(meta["lowerarm"]); ct = meta["cuff_t"]
V = np.array([v.co[:] for v in sh.data.vertices])
t = (V - lo) @ fa
perp = np.linalg.norm((V - lo) - np.outer(t, fa), axis=1)
m = (V[:, 0] > 0.2) & (t > ct - 0.08) & (t < ct + 0.06) & (perp < 0.08)
print("shell verts near cuff", int(m.sum()), "cuff_t", ct, "fa_len", float(np.linalg.norm(np.array(body.j['hand_l']) - lo)))
for i in np.nonzero(m)[0][:40]:
    loc, nrm, idx, dist = bv.find_nearest(Vector(V[i]))
    sg = np.dot(V[i] - np.array(loc[:]), np.array(nrm[:]))
    print(round(t[i] - ct, 3), "perp", round(perp[i], 3), "clear_mm", round(dist * 1000 * (1 if sg > 0 else -1), 1))
