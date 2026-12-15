"""The bench mat (S107 batch 40), not lootable: `bench_mat`. 1.20 x 0.046 x 0.40 m (the rolled end is the tall part).

In the military locker room, laid out on the floor (or on the bench seat) in front of the lockers: a ribbed rubber
mat, thin and long, with a raised border round its edge, drainage ribs running across it, a rolled end at one side
and corner eyelets. Thin enough to read as a mat at a glance, with the ribbing catching the light across its top."""
import common as c
from common import kit

W, H, D = 1.20, 0.046, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.024


def bench_mat():
    p = c.Prop("bench_mat", "bench_mat")
    # the slab, with a slightly bevelled edge all round
    slab = c.soft_box((W, TOP, D), 0.010, flat=(10, 1, 4), round_=2, slot="plastic")
    p.add("body", slab.move(0.0, TOP / 2, 0.0))
    # a raised border inset from the edge, built of four strips sitting on the slab
    b = 0.030
    p.add("body", c.box(-HW + b, HW - b, TOP, TOP + 0.005, BACK + b, BACK + b + 0.020, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW + b, HW - b, TOP, TOP + 0.005, FRONT - b - 0.020, FRONT - b, slot="plastic", bev=0.002,
                        seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - b - 0.020), s * (HW - b)))
        p.add("body", c.box(x0, x1, TOP, TOP + 0.005, BACK + b, FRONT - b, slot="plastic", bev=0.002, seg=1))
    # drainage ribs across the mat, sitting in the border
    for i in range(11):
        x = -0.500 + i * 0.100
        p.add("body", c.box(x - 0.018, x + 0.018, TOP, TOP + 0.006, BACK + 0.065, FRONT - 0.065, slot="fabric",
                            bev=0.001, seg=1))
    # a rolled end: a half-round bar along z at the left end, as if it were unrolled from there
    p.add("body", kit.cyl(0.020, BACK + 0.055, FRONT - 0.055, (-HW + 0.045, TOP + 0.002), "z", 14, slot="fabric",
                          bev=0.001))
    # corner eyelets: small metal rings flush with the top corners
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.016, TOP - 0.004, TOP + 0.002, (sx * (HW - 0.075), sz * (D / 2 - 0.075)), "y", 12,
                                  slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.008, TOP - 0.005, TOP + 0.002, (sx * (HW - 0.075), sz * (D / 2 - 0.075)), "y", 10,
                                  slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bench_mat": bench_mat}
