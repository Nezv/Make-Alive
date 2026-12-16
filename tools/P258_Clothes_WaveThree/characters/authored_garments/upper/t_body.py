import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, bpy, numpy as np
sex = os.environ.get("SEX","F")
b = kit.Body(sex)
print("N", b.n, "torso", b.torso.sum(), "armL", b.arm_l.sum(), "armR", b.arm_r.sum())
for z in np.arange(0.80, b.top, 0.03):
    print("Z%.2f"%z, "sil", [round(v,3) for v in b.torso_sil(z)])
for k in ["upperarm_l","lowerarm_l","hand_l","clavicle_l","neck_01","neck_02","spine_05","pelvis","thigh_l"]:
    print(k, b.j[k].round(3), b.j_tail[k].round(3))
kit.studio()
b.skin.data.materials.clear()
kit.assign(b.skin, kit.material("skin",(0.55,0.4,0.33)))
c = (0,0,1.1)
kit.shoot(os.path.join(os.environ["OUT"],"body_front.png"), (0,-3.5,1.15), (0,0,1.1), lens=60)
