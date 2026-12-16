"""The lidded plastic tote (S107), not lootable: `plastic_tote`. 0.60 x 0.32 x 0.40 m.

A tapered storage box with a foot band, ribs up the front and cheeks following the taper, hand grips in both
ends, and a lid with a skirt, a raised top panel and a latch clipped down at each end of the front."""

import math

import common as c
from common import kit

W, H, D = 0.60, 0.32, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ring(hw, hd, r, y):
    pts = kit.fillet(kit.rrect(2 * hw, 2 * hd, r))
    return [(q.x, y, q.y) for q in pts]


def body(p):
    p.add("body", c.loft([ring(0.262, 0.168, 0.040, 0.020), ring(0.282, 0.182, 0.045, 0.150),
                          ring(0.288, 0.188, 0.048, 0.235)], "plastic", bev=0.002))
    p.add("body", c.loft([ring(0.258, 0.164, 0.038, 0.0), ring(0.266, 0.170, 0.040, 0.026)], "plastic", bev=0.001))
    # ribs up the front, leaning with the taper, and hand grips in the ends
    tilt = math.atan2(0.188 - 0.170, 0.235 - 0.030)
    for i in range(5):
        x = -0.200 + i * 0.100
        rib = c.box(x - 0.014, x + 0.014, 0.045, 0.225, 0.172, 0.186, slot="plastic", bev=0.002, seg=1)
        p.add("body", rib.rot("X", tilt, (x, 0.135, 0.179)))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.278, s * 0.292))
        p.add("body", c.box(x0, x1, 0.150, 0.185, -0.075, 0.075, slot="fabric", bev=0.003, seg=1))
        x0, x1 = sorted((s * 0.290, s * 0.298))
        p.add("body", c.box(x0, x1, 0.160, 0.175, -0.055, 0.055, slot="plastic", bev=0.002, seg=1))


def lid(p):
    # all three tiers in matching box tiles on nested grids (each tier's tiles are cells of the tier
    # below): rounded single slabs there triangulate into long fan triangles that paint across the
    # tiers above them as a black diagonal
    xs = (-0.2725, -0.230, 0.0, 0.230, 0.2725)
    zs = (-0.1725, -0.135, 0.0, 0.135, 0.1725)
    for i, (x0, x1) in enumerate(((-0.299, -0.2725), (-0.2725, -0.230), (-0.230, 0.0), (0.0, 0.230),
                                  (0.230, 0.2725), (0.2725, 0.299))):
        for z0, z1 in ((-0.199, -0.1725), (-0.1725, -0.135), (-0.135, 0.0), (0.0, 0.135), (0.135, 0.1725),
                       (0.1725, 0.199)):
            p.add("body", c.box(x0, x1, 0.232, 0.272, z0, z1, slot="fabric", bev=0.003, seg=1))
    for i in range(4):
        for j in range(4):
            p.add("body", c.box(xs[i], xs[i + 1], 0.272, 0.302, zs[j], zs[j + 1], slot="fabric", bev=0.003,
                                seg=1))
            if i in (1, 2) and j in (1, 2):
                p.add("body", c.box(xs[i], xs[i + 1], 0.302, 0.314, zs[j], zs[j + 1], slot="plastic", bev=0.003,
                                    seg=1))
    # the latches at the front ends, clipped from the lid down the body
    for s in (-1, 1):
        p.add("body", c.box(s * 0.185 - 0.034, s * 0.185 + 0.034, 0.195, 0.262, 0.186, 0.198, slot="enamel",
                            bev=0.003, seg=1))
        p.add("body", c.box(s * 0.185 - 0.034, s * 0.185 + 0.034, 0.262, 0.278, 0.190, 0.199, slot="plastic",
                            bev=0.002, seg=1))
    # a label holder blank on the front centre, leaning with the taper
    holder = c.frame_loft(-0.075, 0.075, 0.105, 0.165,
                          [(0.0, 0.178), (0.0, 0.186), (0.008, 0.186), (0.008, 0.178)], slot="metal")
    p.add("body", holder.rot("X", math.atan2(0.018, 0.205), (0.0, 0.135, 0.182)))
    lab = c.box(-0.066, 0.066, 0.114, 0.156, 0.178, 0.182, slot="paper", bev=0.0008, seg=1)
    p.add("body", lab.rot("X", math.atan2(0.018, 0.205), (0.0, 0.135, 0.180)))


def plastic_tote():
    p = c.Prop("plastic_tote", "plastic_tote")
    body(p)
    lid(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.16, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"plastic_tote": plastic_tote}
