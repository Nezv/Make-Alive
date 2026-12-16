"""The steel-frame bunk bed (S107 batch 41), not lootable: `bunk_bed`. 0.92 x 1.68 x 2.06 m.

A military single bunk, head at the back: four square steel posts with plastic caps and feet, spindled head and
foot ends, slatted bases with two mattresses, blankets and pillows, a guard rail along the top bunk's long side
with a gap at the foot, and a ladder up the foot end."""
import common as c
from common import kit

W, H, D = 0.92, 1.68, 2.06
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZH, PZF = 0.410, -0.975, 0.975
POST = 0.055


def post(p, x, z):
    p.add("body", c.box(x - POST / 2, x + POST / 2, 0.035, 1.620, z - POST / 2, z + POST / 2, slot="metal",
                        bev=0.004, seg=1))
    p.add("body", c.box(x - 0.035, x + 0.035, 0.0, 0.038, z - 0.035, z + 0.035, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(x - 0.031, x + 0.031, 1.620, H, z - 0.031, z + 0.031, slot="plastic", bev=0.003, seg=1))


def end_frame(p, z, top):
    """Rails across x between the posts of one end, with three spindles between the two mattress rails."""
    for y0, y1 in ((0.280, 0.360), (1.080, 1.160), (top - 0.100, top)):
        p.add("body", c.box(-0.385, 0.385, y0, y1, z - 0.024, z + 0.024, slot="metal", bev=0.003, seg=1))
    for x in (-0.240, 0.0, 0.240):
        p.add("body", c.box(x - 0.015, x + 0.015, 0.360, top - 0.100, z - 0.015, z + 0.015, slot="metal",
                            bev=0.002, seg=1))


def bunk(p, base_y, blanket_top):
    # slats the mattress lies on
    for i in range(8):
        z = -0.820 + i * 0.235
        p.add("body", c.box(-0.382, 0.382, base_y - 0.025, base_y, z - 0.045, z + 0.045, slot="wood",
                            bev=0.002, seg=1))
    m = c.soft_box((0.760, 0.150, 1.880), 0.030, flat=(6, 1, 10), round_=2, slot="fabric")
    p.add("body", m.move(0.0, base_y + 0.075, 0.0))
    top = base_y + 0.150
    p.add("body", c.box(-0.380, 0.380, top - 0.005, top + 0.040, -0.150, 0.905, slot="fabric", bev=0.008))
    p.add("body", c.box(-0.380, 0.380, top + 0.040, top + 0.048, -0.150, -0.020, slot="enamel", bev=0.003, seg=1))
    pil = c.soft_box((0.520, 0.110, 0.340), 0.040, flat=(6, 1, 4), round_=2, slot="enamel")
    p.add("body", pil.move(0.0, top + 0.055, -0.720))
    return top


def bunk_bed():
    p = c.Prop("bunk_bed", "bunk_bed")
    for sx in (-1, 1):
        for z in (PZH, PZF):
            post(p, sx * PX, z)
    end_frame(p, PZH, 1.620)
    end_frame(p, PZF, 1.480)
    # the long side rails carrying the two bases, and the top bunk's guard rail on the room side (+x)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (PX - POST / 2), sx * (PX + POST / 2)))
        for y0, y1 in ((0.260, 0.340), (1.060, 1.140)):
            p.add("body", c.box(x0, x1, y0, y1, PZH + POST / 2, PZF - POST / 2, slot="metal", bev=0.003, seg=1))
    gx0, gx1 = PX - POST / 2, PX + POST / 2
    p.add("body", c.box(gx0, gx1, 1.420, 1.500, PZH + POST / 2, 0.350, slot="metal", bev=0.003, seg=1))
    for z in (0.350, -0.400):
        p.add("body", c.box(gx0, gx1, 1.140, 1.420, z - 0.020, z + 0.020, slot="metal", bev=0.002, seg=1))
    bunk(p, 0.360, 0.510)
    bunk(p, 1.160, 1.310)
    # the ladder up the foot end, in front of the foot frame on the room side of it
    for x in (0.160, 0.400):
        p.add("body", c.box(x - 0.020, x + 0.020, 0.060, 1.300, 0.990, 1.025, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.020, x + 0.020, 1.380, 1.480, 0.975, 1.025, slot="metal", bev=0.002, seg=1))
    for y in (0.300, 0.550, 0.800, 1.050):
        p.add("body", kit.cyl(0.016, 0.180, 0.380, (y, 1.0075), "x", 12, slot="metal", bev=0.001))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (HW, 1.20, 0.30)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bunk_bed": bunk_bed}
