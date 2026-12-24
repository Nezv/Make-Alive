"""The petrol station's motor oil shelving (P373 batch 65), lootable: `motor_oil_shelf_closed` and
`motor_oil_shelf_open`. 1.20 x 1.75 x 0.45 m.

A steel shop bay against a wall: slotted uprights, a pegboard back, a header sign with an oil drop, a kick plate and
four shelves with price strips, stocked with gallon jugs, litre bottles and filter tins (all gone when searched)."""
import common as c
from common import kit

W, H, D = 1.20, 1.75, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.180, 0.560, 0.940, 1.300)


def bay(p):
    for sx in (-1, 1):
        x = sx * (HW - 0.015)
        p.add("body", c.box(x - 0.015, x + 0.015, 0.0, H, BACK, BACK + 0.045, slot="metal", bev=0.003, seg=1))
        for i in range(30):
            p.add("body", c.box(x - 0.004, x + 0.004, 0.14 + 0.05 * i, 0.165 + 0.05 * i, BACK + 0.044, BACK + 0.046,
                                slot="plastic", bev=0))
        p.add("body", c.box(x - 0.015, x + 0.015, 0.0, 0.030, BACK + 0.045, FRONT - 0.005, slot="metal", bev=0.003,
                            seg=1))
    p.add("body", c.box(-HW + 0.030, HW - 0.030, 0.140, 1.600, BACK + 0.004, BACK + 0.014, slot="enamel", bev=0))
    for i in range(18):
        for j in range(13):
            p.add("body", c.disc((-0.51 + 0.060 * i, 0.230 + 0.110 * j, BACK + 0.0145), "+z", 0.0045, 6,
                                 slot="plastic"))
    p.add("body", c.box(-HW + 0.030, HW - 0.030, 0.025, 0.140, FRONT - 0.040, FRONT - 0.022, slot="plastic", bev=0.003,
                        seg=1))
    for y in LEVELS:
        p.add("body", c.box(-HW + 0.028, HW - 0.028, y - 0.022, y, BACK + 0.014, FRONT - 0.012, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", c.box(-HW + 0.028, HW - 0.028, y - 0.040, y + 0.008, FRONT - 0.012, FRONT - 0.002, slot="plastic",
                            bev=0.0015, seg=1))
        for i in range(4):
            x = -0.42 + 0.28 * i
            p.add("body", c.box(x - 0.045, x + 0.045, y - 0.033, y - 0.002, FRONT - 0.002, FRONT, slot="paper", bev=0))
            p.add("body", c.box(x - 0.012, x + 0.030, y - 0.026, y - 0.011, FRONT - 0.001, FRONT, slot="plastic",
                                bev=0))
        for sx in (-1, 1):
            x = sx * (HW - 0.036)
            p.add("body", kit.prism([(BACK + 0.014, y - 0.022), (BACK + 0.200, y - 0.022), (BACK + 0.014, y - 0.110)],
                                    x - 0.004, x + 0.004, slot="metal", bev=0.001))
    # header sign: a board with a drop and two bars
    p.add("body", c.box(-HW + 0.030, HW - 0.030, 1.600, H, BACK, BACK + 0.060, slot="plastic", bev=0.006))
    z = BACK + 0.060
    drop = [(-0.420, 1.738), (-0.388, 1.678), (-0.388, 1.650), (-0.400, 1.630), (-0.420, 1.622), (-0.440, 1.630),
            (-0.452, 1.650), (-0.452, 1.678)]
    p.add("body", kit.section(drop, z, z + 0.004, slot="paper", bev=0))
    p.add("body", c.box(-0.340, 0.420, 1.680, 1.720, z, z + 0.004, slot="paper", bev=0))
    p.add("body", c.box(-0.340, 0.180, 1.635, 1.660, z, z + 0.004, slot="fabric", bev=0))


def jug(x, y, z, slot, label):
    """A 4 litre jug: body, shoulder, off-centre neck with cap, moulded handle and label."""
    got = [kit.section([(x - 0.070, y, 0.012), (x + 0.070, y, 0.012), (x + 0.070, y + 0.200, 0.025),
                        (x + 0.010, y + 0.248, 0.012), (x - 0.070, y + 0.240, 0.020)], z - 0.050, z + 0.050,
                       slot=slot, bev=0.008, seg=1),
           kit.cyl(0.022, y + 0.232, y + 0.262, (x - 0.040, z), "y", 10, slot=slot, bev=0),
           kit.cyl(0.026, y + 0.262, y + 0.285, (x - 0.040, z), "y", 10, slot="fabric", bev=0.002),
           c.tube([(x + 0.000, y + 0.240, z), (x + 0.025, y + 0.272, z), (x + 0.058, y + 0.245, z),
                   (x + 0.062, y + 0.200, z)], 0.010, 6, closed=False, slot=slot),
           c.box(x - 0.055, x + 0.055, y + 0.045, y + 0.165, z + 0.050, z + 0.052, slot=label, bev=0),
           c.box(x - 0.040, x + 0.035, y + 0.125, y + 0.148, z + 0.052, z + 0.053, slot="plastic" if label != "plastic"
                 else "paper", bev=0),
           c.box(x - 0.040, x + 0.005, y + 0.065, y + 0.100, z + 0.052, z + 0.053, slot="wood", bev=0)]
    return got


def bottle(x, y, z, slot, label):
    """A litre bottle with its long side neck."""
    return [kit.section([(x - 0.043, y, 0.010), (x + 0.043, y, 0.010), (x + 0.043, y + 0.180, 0.018),
                         (x + 0.000, y + 0.222, 0.008), (x - 0.043, y + 0.222, 0.008)], z - 0.030, z + 0.030,
                        slot=slot, bev=0.006, seg=1),
            kit.cyl(0.015, y + 0.215, y + 0.248, (x - 0.022, z), "y", 8, slot=slot, bev=0),
            kit.cyl(0.018, y + 0.248, y + 0.265, (x - 0.022, z), "y", 8, slot="fabric", bev=0),
            c.box(x - 0.034, x + 0.034, y + 0.045, y + 0.160, z + 0.030, z + 0.0315, slot=label, bev=0),
            c.box(x - 0.026, x + 0.022, y + 0.115, y + 0.140, z + 0.0315, z + 0.0325,
                  slot="plastic" if label != "plastic" else "paper", bev=0)]


def tin(x, y, z, slot):
    return [kit.lathe([(0.0, 0.040), (0.006, 0.046), (0.090, 0.046), (0.104, 0.036), (0.106, 0.014)], (x, y, z), "y",
                      12, slot=slot, bev=0),
            kit.cyl(0.0468, y + 0.028, y + 0.070, (x, z), "y", 12, slot="paper", bev=0)]


def stock(p):
    for x, s, lb in ((-0.465, "plastic", "paper"), (-0.300, "plastic", "paper"), (-0.135, "plastic", "paper"),
                     (0.080, "wood", "enamel"), (0.245, "wood", "enamel"), (0.410, "wood", "enamel")):
        p.add("clutter", *jug(x, LEVELS[0], 0.085, s, lb))
    for x, s, lb in ((-0.455, "metal", "paper"), (-0.290, "metal", "paper"), (0.025, "enamel", "fabric"),
                     (0.190, "enamel", "fabric"), (0.425, "plastic", "wood")):
        p.add("clutter", *jug(x, LEVELS[1], 0.085, s, lb))
    for y, kinds in ((LEVELS[2], ("plastic", "wood", "metal")), (LEVELS[3], ("enamel", "plastic", "wood"))):
        for i in range(10):
            if y == LEVELS[3] and i in (6, 7):
                continue
            x = -0.490 + 0.108 * i
            s = kinds[min(i // 4, 2)]
            p.add("clutter", *bottle(x, y, 0.110 - (0.012 if i % 3 == 1 else 0.0), s,
                                     "paper" if s != "enamel" else "fabric"))
    for x in (0.165, 0.270):
        p.add("clutter", *tin(x, LEVELS[3], 0.100, "metal"))


def motor_oil_shelf(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"motor_oil_shelf_{state}", "motor_oil_shelf", state, f"motor_oil_shelf_{other}", lootable=True)
    bay(p)
    if state == "closed":
        stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"motor_oil_shelf_closed": lambda: motor_oil_shelf("closed"),
            "motor_oil_shelf_open": lambda: motor_oil_shelf("open")}
