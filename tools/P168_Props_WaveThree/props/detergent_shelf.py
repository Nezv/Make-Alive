"""The detergent shelf (S107 batch 41), not lootable: `detergent_shelf`. 1.20 x 0.75 x 0.30 m.

It hangs on the laundry wall: the origin is at its own bottom, flat backed, and the room lifts it. Two steel
shelves on bracket uprights from a top mounting board, with a turned-up front lip each: detergent jugs with
label bands and caps on the lower shelf, powder cartons, small bottles and folded cloths on the upper."""
import common as c
from common import kit

W, H, D = 1.20, 0.75, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LOW, HIGH = 0.220, 0.540              # the shelves' tops


def frame(p):
    p.add("body", c.box(-0.550, 0.550, 0.620, 0.720, BACK, BACK + 0.018, slot="wood", bev=0.003, seg=1))
    for x in (-0.500, 0.0, 0.500):
        p.add("body", c.box(x - 0.020, x + 0.020, 0.0, 0.720, BACK, BACK + 0.016, slot="metal", bev=0.002,
                            seg=1))
        for y in (LOW, HIGH):
            p.add("body", c.box(x - 0.018, x + 0.018, y - 0.032, y, BACK, 0.115, slot="metal", bev=0.002, seg=1))
    for y in (LOW, HIGH):
        p.add("body", c.box(-0.580, 0.580, y - 0.035, y, BACK, 0.130, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(-0.580, 0.580, y, y + 0.026, 0.112, 0.130, slot="metal", bev=0.002, seg=1))


def jug(p, x, z, h, r, slot):
    prof = [(0.0, 0.0), (0.0, r * 0.88), (0.012, r), (h * 0.62, r), (h * 0.82, r * 0.55), (h * 0.92, r * 0.42),
            (h, r * 0.40)]
    p.add("body", kit.lathe(prof, (x, LOW, z), "y", 20, slot=slot, bev=0))
    p.add("body", kit.cyl(r * 0.95, LOW + h * 0.24, LOW + h * 0.52, (x, z), "y", 20, slot="paper", bev=0))
    p.add("body", kit.cyl(r * 0.46, LOW + h - 0.004, LOW + h + 0.028, (x, z), "y", 14, slot="plastic", bev=0.001))
    # the jug's handle moulded into its back shoulder
    pts = [(x, LOW + h * 0.72, z - r * 0.55), (x, LOW + h * 0.88, z - r * 0.95), (x, LOW + h * 0.97, z - r * 0.55)]
    p.add("body", c.tube(pts, 0.011, 8, closed=False, slot=slot))


def bottle(p, x, z, h, slot):
    y = HIGH
    prof = [(0.0, 0.0), (0.0, 0.032), (0.010, 0.036), (h * 0.55, 0.036), (h * 0.78, 0.016), (h, 0.015)]
    p.add("body", kit.lathe(prof, (x, y, z), "y", 16, slot=slot, bev=0))
    p.add("body", kit.cyl(0.017, y + h - 0.004, y + h + 0.020, (x, z), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.037, y + h * 0.18, y + h * 0.42, (x, z), "y", 16, slot="paper", bev=0))


def goods(p):
    jug(p, -0.390, -0.020, 0.195, 0.078, "plastic")
    jug(p, -0.060, -0.010, 0.210, 0.082, "fabric")
    jug(p, 0.270, -0.025, 0.185, 0.074, "plastic")
    bottle(p, -0.470, -0.020, 0.120, "fabric")
    bottle(p, -0.340, 0.000, 0.100, "enamel")
    # powder cartons with a folded flap, and a stack of folded cloths at the end
    for x, w, slot in ((-0.150, 0.210, "paper"), (0.090, 0.190, "fabric")):
        p.add("body", c.box(x - w / 2, x + w / 2, HIGH, HIGH + 0.140, -0.075, 0.045, slot=slot, bev=0.004, seg=1))
        p.add("body", c.box(x - w / 2, x + w / 2, HIGH + 0.140, HIGH + 0.152, -0.075, 0.045, slot="wood",
                            bev=0.002, seg=1))
        p.add("body", c.box(x - 0.050, x + 0.050, HIGH + 0.045, HIGH + 0.105, 0.045, 0.051, slot="enamel",
                            bev=0.001, seg=1))
    for i in range(3):
        p.add("body", c.box(0.340, 0.540, HIGH + i * 0.045, HIGH + i * 0.045 + 0.042, -0.070, 0.075,
                            slot="fabric" if i % 2 else "enamel", bev=0.008, seg=1))


def detergent_shelf():
    p = c.Prop("detergent_shelf", "detergent_shelf")
    frame(p)
    goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.42, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"detergent_shelf": detergent_shelf}
