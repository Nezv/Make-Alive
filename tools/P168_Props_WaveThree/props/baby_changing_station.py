"""The wall-mounted baby changing station (S107 batch 59), not lootable: `baby_changing_station`. 0.90 x 0.62 x 0.56 m.

Shown folded down, on the wall of a shop's toilet: the origin is at its own bottom, flat backed, the room lifts it. A
white wall plate with hinge brackets, the horizontal bed of moulded plastic with raised side rails and a headrest and
a pad, a safety strap across it, and two fabric support straps up to the plate; a liner dispenser on the plate."""
import common as c
from common import kit

W, H, D = 0.90, 0.62, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BED_Y = 0.30


def baby_changing_station():
    p = c.Prop("baby_changing_station", "baby_changing_station")
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.024, slot="enamel", bev=0.008, seg=2))
    # two hinge brackets, a dispenser box and a roll of liners
    for x in (-0.33, 0.33):
        p.add("body", c.box(x - 0.045, x + 0.045, BED_Y - 0.020, BED_Y + 0.030, BACK + 0.024, BACK + 0.055, slot="metal",
                            bev=0.003, seg=1))
    p.add("body", c.box(-0.12, 0.12, 0.470, 0.585, BACK + 0.024, BACK + 0.075, slot="plastic", bev=0.006, seg=2))
    p.add("body", c.box(-0.085, 0.085, 0.482, 0.490, BACK + 0.075, BACK + 0.080, slot="paper", bev=0, seg=1))
    # the bed: a shallow tray, its pad and the raised rails
    z0, z1 = BACK + 0.030, FRONT - 0.004
    p.add("body", c.box(-0.44, 0.44, BED_Y, BED_Y + 0.030, z0, z1, slot="enamel", bev=0.012, seg=3))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.380, s * 0.44))
        p.add("body", c.box(x0, x1, BED_Y + 0.030, BED_Y + 0.095, z0, z1, slot="enamel", bev=0.010, seg=3))
    p.add("body", c.box(-0.38, 0.38, BED_Y + 0.030, BED_Y + 0.085, z0, z0 + 0.070, slot="enamel", bev=0.010, seg=3))
    p.add("body", c.box(-0.36, 0.36, BED_Y + 0.030, BED_Y + 0.042, z0 + 0.075, z1 - 0.030, slot="fabric", bev=0.004, seg=2))
    # safety strap across, with its buckle
    p.add("body", c.box(-0.375, 0.375, BED_Y + 0.042, BED_Y + 0.047, 0.02, 0.060, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(-0.030, 0.030, BED_Y + 0.047, BED_Y + 0.055, 0.015, 0.065, slot="plastic", bev=0.003, seg=1))
    # support straps, plate to bed's front corners
    for s in (-1, 1):
        x = s * 0.400
        p.add("body", kit.prism([(BACK + 0.024, 0.575), (BACK + 0.034, 0.575), (z1 - 0.015, BED_Y + 0.030),
                                 (z1 - 0.040, BED_Y + 0.030)], x - 0.012, x + 0.012, slot="fabric", bev=0.0008, seg=1))
        p.add("body", c.box(x - 0.016, x + 0.016, 0.565, 0.600, BACK + 0.024, BACK + 0.040, slot="metal", bev=0.002, seg=1))
    p.anchors["front"] = (0.0, BED_Y, FRONT + 0.5)
    p.anchors["interact"] = (0.0, BED_Y + 0.05, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"baby_changing_station": baby_changing_station}
