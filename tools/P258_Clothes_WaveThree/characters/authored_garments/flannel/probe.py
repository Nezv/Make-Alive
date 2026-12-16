import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pkit
from pkit import Body
sex = os.environ.get("SEX", "F")
b = Body(sex)
for k in ("pelvis","spine_01","spine_02","spine_03","spine_04","spine_05","neck_01","neck_02","head","clavicle_l","upperarm_l","lowerarm_l","hand_l","thigh_l","calf_l","middle_01_l"):
    if k in b.j: print(k, np.round(b.j[k],3), np.round(b.jt.get(k, [0,0,0]),3))
co = b.co
print("skin z range", co[:,2].min(), co[:,2].max(), "n", b.n, "fit", b.nf)
# crotch: lowest z where a vertex near x=0 ... find the z at which the torso (non-arm) splits: min z of verts with |x|<0.01 and y near centre
for z in np.arange(1.0, 0.6, -0.02):
    m = (abs(co[:,2]-z) < 0.006) & b.torso
    xs = co[m,0]
    print(round(z,2), "n", m.sum(), "x-gaps", np.round(np.sort(xs)[np.argmax(np.diff(np.sort(xs)))] if m.sum()>3 else 0,3), "maxgap", round(float(np.diff(np.sort(xs)).max()),3) if m.sum()>3 else 0, "xrange", np.round([xs.min(), xs.max()],3) if m.sum() else None)
# elbow/wrist geometry: arm vertex extents along arm
up=b.j["upperarm_l"]; lo=b.j["lowerarm_l"]; ha=b.j["hand_l"]
print("upper len", np.linalg.norm(lo-up), "fore len", np.linalg.norm(ha-lo))
