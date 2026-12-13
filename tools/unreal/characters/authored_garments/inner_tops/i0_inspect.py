import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "polo"))
import numpy as np
from pkit import Body
for sex in "FM":
    b = Body(sex)
    j = b.j
    for k in ("pelvis","spine_02","spine_04","spine_05","neck_01","neck_02","clavicle_l","upperarm_l","lowerarm_l","hand_l","thigh_l"):
        print(sex, k, np.round(j[k],3))
    print(sex, "tail lowerarm", np.round(b.jt["lowerarm_l"],3), "hand tail", np.round(b.jt["hand_l"],3))
    print(sex, "n", b.n, "bounds", b.co.min(0).round(3), b.co.max(0).round(3))
