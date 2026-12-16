"""The bench seating (S107 batch 40), not lootable: `bench_seating`. 1.80 x 0.90 x 0.50 m.

Fixed seating against a wall in the military mess and issue rooms, flat backed: three seat slats on cast end
frames bolted to the floor, two backrest slats on posts rising from the seat's back edge, and a low foot rail.
The backrest and the bolted frame ends are what set it apart from the free bench and the waiting bench."""
import common as c
from common import kit

W, H, D = 1.80, 0.90, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT = 0.450                      # the seat's top face
BACK_Z = BACK + 0.045             # the backrest posts, against the wall


def bench_seating():
    p = c.Prop("bench_seating", "bench_seating")
    # cast end frames: a foot plate, an upright at the back carrying the backrest, a seat arm at the front
    for s in (-1, 1):
        x = s * 0.800
        p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.030, BACK + 0.020, FRONT - 0.010, slot="metal", bev=0.004,
                            seg=1))
        p.add("body", c.box(x - 0.024, x + 0.024, 0.030, 0.415, BACK_Z, BACK_Z + 0.048, slot="metal", bev=0.003,
                            seg=1))
        p.add("body", c.box(x - 0.024, x + 0.024, 0.030, 0.415, FRONT - 0.085, FRONT - 0.037, slot="metal", bev=0.003,
                            seg=1))
        brace = c.box(x - 0.020, x + 0.020, 0.170, 0.290, BACK_Z + 0.020, FRONT - 0.100, slot="metal", bev=0.002,
                      seg=1)
        p.add("body", brace.rot("X", 0.62, (x, 0.230, (BACK_Z + FRONT) / 2)))
        # floor bolts on the foot plate
        for z in (BACK + 0.055, FRONT - 0.045):
            p.add("body", kit.cyl(0.011, 0.030, 0.042, (x, z), "y", 8, slot="plastic", bev=0.001))
        # the backrest post continues up from the back upright, bolted plates where the slats land
        p.add("body", c.box(x - 0.022, x + 0.022, 0.415, 0.878, BACK_Z, BACK_Z + 0.042, slot="metal", bev=0.002,
                            seg=1))
    # middle support leg pair, plain
    for zz in (BACK_Z, FRONT - 0.085):
        p.add("body", c.box(-0.022, 0.022, 0.030, 0.415, zz, zz + 0.045, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-0.040, 0.040, 0.0, 0.030, zz - 0.015, zz + 0.060, slot="plastic", bev=0.002, seg=1))
    # seat bearers under the slats, and the three seat slats with gaps between them
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.760, s * 0.845))
        p.add("body", c.box(x0, x1, 0.415, SEAT - 0.015, BACK + 0.010, FRONT - 0.005, slot="metal", bev=0.002,
                            seg=1))
    p.add("body", c.box(-0.845, 0.845, 0.375, 0.415, BACK + 0.025, FRONT - 0.020, slot="metal", bev=0.002, seg=1))
    for i in range(3):
        z0 = BACK + 0.020 + i * 0.158
        p.add("body", c.box(-HW, HW, SEAT - 0.035, SEAT, z0, z0 + 0.144, slot="wood", bev=0.003, seg=1))
    # backrest: two slats on the posts, a top rail, bolts through each slat at the posts
    for y0, y1, zb, zf in ((0.620, 0.720, BACK_Z + 0.030, BACK_Z + 0.052),
                           (0.775, 0.875, BACK_Z + 0.030, BACK_Z + 0.052)):
        p.add("body", c.box(-HW, HW, y0, y1, zb, zf, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 0.875, 0.900, BACK_Z + 0.020, BACK_Z + 0.052, slot="wood", bev=0.002, seg=1))
    for sx in (-0.800, 0.0, 0.800):
        for y in (0.670, 0.825):
            p.add("body", kit.cyl(0.010, BACK_Z + 0.052, BACK_Z + 0.060, (sx, y), "z", 8, slot="metal", bev=0.001))
    # the foot rail between the end frames, low at the front
    p.add("body", kit.cyl(0.016, -0.800, 0.800, (0.140, FRONT - 0.075), "x", 12, slot="metal", bev=0.001))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, SEAT, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bench_seating": bench_seating}
