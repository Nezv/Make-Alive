"""The free-standing cash machine (S107 batch 59), not lootable: `atm`. 0.56 x 1.45 x 0.56 m.

Against a wall in a shop: a steel safe body with a flat back and a plinth, a ledge, then the fascia overhanging it
with a dark screen in a bezel, a row of side keys either side, a numeric keypad with a card slot beside it, a hooded
top; low on the safe a cash slot with a steel flap, and a receipt slot. Blank: no logos."""
import common as c
from common import kit

W, H, D = 0.56, 1.45, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZS = 0.20          # the safe's front
ZF = 0.275         # the fascia's front


def atm():
    p = c.Prop("atm", "atm")
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.0, 0.07, BACK + 0.02, ZS - 0.02, slot="plastic", bev=0.003, seg=1))
    # the whole body in one side profile: safe, ledge, fascia, hood
    prof = [(BACK, 0.07), (ZS, 0.07), (ZS, 0.90), (ZF, 0.90), (ZF, 1.30), (0.20, 1.44), (BACK, 1.44)]
    p.add("body", kit.prism(prof, -HW, HW, slot="metal", bev=0.003, seg=2))
    # the dark screen in its bezel, side keys, keypad, card slot
    p.add("body", c.frame_loft(-0.185, 0.185, 1.045, 1.285, [(0.0, ZF), (0.0, ZF + 0.012), (0.012, ZF + 0.012),
                                                             (0.016, ZF + 0.004), (0.016, ZF)], slot="plastic", bev=0.0006))
    p.add("body", c.box(-0.169, 0.169, 1.061, 1.269, ZF, ZF + 0.004, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(-0.150, 0.150, 1.075, 1.255, ZF + 0.004, ZF + 0.006, slot="plastic", bev=0.0008, seg=1))
    for s in (-1, 1):
        for i in range(4):
            y = 1.075 + 0.055 * i
            x = s * 0.222
            p.add("body", c.box(x - 0.020, x + 0.020, y, y + 0.032, ZF, ZF + 0.008, slot="metal", bev=0.0015, seg=1))
    p.add("body", c.box(-0.205, 0.010, 0.930, 1.020, ZF, ZF + 0.005, slot="plastic", bev=0.002, seg=1))
    for i in range(3):
        for j in range(4):
            x = -0.172 + 0.052 * i
            y = 0.938 + 0.020 * j
            p.add("body", c.box(x, x + 0.044, y, y + 0.016, ZF + 0.005, ZF + 0.011, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.050, 0.205, 0.940, 1.015, ZF, ZF + 0.004, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.080, 0.185, 0.975, 0.982, ZF + 0.004, ZF + 0.0055, slot="metal", bev=0, seg=1))
    p.add("body", c.box(0.095, 0.115, 0.996, 1.004, ZF + 0.004, ZF + 0.0055, slot="enamel", bev=0, seg=1))
    # the cash flap and the receipt slot on the safe
    p.add("body", c.frame_loft(-0.130, 0.130, 0.585, 0.665, [(0.0, ZS), (0.0, ZS + 0.010), (0.010, ZS + 0.010),
                                                             (0.014, ZS + 0.004), (0.014, ZS)], slot="plastic", bev=0.0006))
    p.add("body", c.box(-0.116, 0.116, 0.599, 0.651, ZS, ZS + 0.004, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.095, 0.095, 0.612, 0.638, ZS + 0.004, ZS + 0.0052, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(0.120, 0.230, 0.800, 0.850, ZS, ZS + 0.006, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.140, 0.210, 0.820, 0.826, ZS + 0.006, ZS + 0.0075, slot="metal", bev=0, seg=1))
    # a recessed service door seam on the safe, and a lock
    p.add("body", c.box(-0.230, 0.230, 0.205, 0.207, ZS, ZS + 0.0012, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(-0.230, 0.230, 0.502, 0.504, ZS, ZS + 0.0012, slot="plastic", bev=0, seg=1))
    p.add("body", kit.cyl(0.016, ZS, ZS + 0.008, (-0.17, 0.36), "z", 14, slot="plastic", bev=0.0008))
    p.add("body", kit.cyl(0.008, ZS + 0.008, ZS + 0.0085, (-0.17, 0.36), "z", 8, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"atm": atm}
