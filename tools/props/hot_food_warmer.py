"""The hot food display warmer (S107 batch 60), not lootable: `hot_food_warmer`. 0.60 x 0.66 x 0.46 m.

A countertop heated cabinet: a steel base with a drip pan and a thermostat dial, a back wall and glazing frame with
two shelves, a lit canopy on top; on the shelves foil-wrapped pies, sausage rolls and wrapped sandwiches, with slim
sliding door frames at the front and a pull handle on each."""
import common as c
from common import kit

W, H, D = 0.60, 0.66, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZF = 0.215          # the cabinet's front; handles and the dial stand proud of it


def hot_food_warmer():
    p = c.Prop("hot_food_warmer", "hot_food_warmer")
    p.add("body", c.box(-HW, HW, 0.0, 0.12, BACK, ZF, slot="metal", bev=0.005, seg=2))
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.0, 0.012, BACK + 0.01, ZF - 0.01, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.005, HW - 0.005, 0.12, 0.126, BACK + 0.005, ZF - 0.005, slot="metal", bev=0.0008, seg=1))
    # canopy
    p.add("body", c.box(-HW, HW, 0.585, 0.66, BACK, ZF, slot="metal", bev=0.006, seg=2))
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.575, 0.585, BACK + 0.03, ZF - 0.03, slot="enamel", bev=0.002, seg=1))
    # back wall, side posts, glazing frame
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.126, 0.585, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        for z in (BACK + 0.012, ZF - 0.024):
            x0, x1 = sorted((s * (HW - 0.012), s * (HW - 0.0)))
            p.add("body", c.box(x0, x1, 0.126, 0.585, z, z + 0.020 if z < 0 else ZF - 0.004, slot="metal", bev=0.002, seg=1))
        x0, x1 = sorted((s * (HW - 0.012), s * HW))
        p.add("body", c.box(x0, x1, 0.126, 0.585, BACK + 0.032, ZF - 0.024, slot="fabric", bev=0.001, seg=1))
    # two shelves of warm plate with the food
    for k, y in enumerate((0.140, 0.340)):
        p.add("body", c.box(-HW + 0.012, HW - 0.012, y, y + 0.012, BACK + 0.012, ZF - 0.026, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(-HW + 0.018, HW - 0.018, y + 0.012, y + 0.016, BACK + 0.018, ZF - 0.032, slot="plastic", bev=0, seg=1))
        for i in range(4):
            x = -0.225 + 0.15 * i
            if (i + k) % 2:
                # a sausage roll lying along x, two of them
                for dz in (-0.07, 0.04):
                    p.add("body", kit.cyl(0.022, x - 0.050, x + 0.050, (y + 0.038, dz), "x", 12, slot="paper", bev=0))
                    p.add("body", kit.cyl(0.0225, x - 0.020, x - 0.012, (y + 0.038, dz), "x", 12, slot="wood", bev=0))
            else:
                # a pie: a short drum in foil
                for dz in (-0.08, 0.03):
                    p.add("body", kit.lathe([(y + 0.016, 0.036), (y + 0.022, 0.044), (y + 0.052, 0.040), (y + 0.056, 0.030),
                                             (y + 0.056, 0.0)], (x, 0.0, dz), "y", 14, slot="wood" if k else "paper", bev=0))
    # the warm wrapped sandwiches on the upper shelf are the paper ones; a thermostat dial on the base
    p.add("body", kit.lathe([(0.0, 0.026), (0.008, 0.026), (0.011, 0.020)], (0.20, 0.06, ZF + 0.001), "z", 16, slot="plastic", bev=0))
    p.add("body", c.box(0.197, 0.203, 0.060, 0.080, ZF + 0.012, ZF + 0.0135, slot="metal", bev=0, seg=1))
    # sliding door frames at the front, two leaves, a handle each
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.126, 0.138, ZF - 0.026, ZF - 0.014, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.560, 0.585, ZF - 0.026, ZF - 0.014, slot="metal", bev=0.001, seg=1))
    for x0, x1, z in ((-HW + 0.012, 0.006, ZF - 0.026), (-0.006, HW - 0.012, ZF - 0.014)):
        p.add("body", c.frame_loft(x0, x1, 0.138, 0.560, [(0.0, z), (0.0, z + 0.012), (0.010, z + 0.012), (0.010, z)],
                                   slot="metal", bev=0.0006))
    for x in (-0.012 + 0.0, 0.012):
        p.add("body", c.box(x - 0.005, x + 0.005, 0.30, 0.42, ZF - 0.002, ZF + 0.012, slot="metal", bev=0.002, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.33, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hot_food_warmer": hot_food_warmer}
