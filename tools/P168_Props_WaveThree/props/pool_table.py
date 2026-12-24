"""The pool table (P373), not lootable: `pool_table`. 2.54 x 0.87 x 1.42 m.

In the middle of the floor, long side along x: a cloth bed between wooden rails with cushions, six pockets with
leather cups, metal corner castings, a deep apron on four heavy turned legs, balls scattered in play, a cue laid
across a corner and the rack triangle."""
import math

import common as c
from common import kit

W, H, D = 2.54, 0.875, 1.42
HW, HD = W / 2, D / 2
BED = 0.780
TOP = 0.822
PX, PZ = 1.135, 0.575       # the cushions' noses are at these, the rails beyond


def legs(p):
    for x in (-1.000, 1.000):
        for z in (-0.480, 0.480):
            p.add("body", kit.lathe([(0.0, 0.070), (0.025, 0.075), (0.040, 0.055), (0.100, 0.072), (0.140, 0.052),
                                     (0.430, 0.088), (0.500, 0.070), (0.540, 0.095)], (x, 0, z), "y", 18, slot="wood", bev=0))
            p.add("body", c.box(x - 0.105, x + 0.105, 0.540, 0.650, z - 0.105, z + 0.105, slot="wood", bev=0.012))
    for s in (-1, 1):
        a, b = sorted((s * 0.605, s * 0.650))
        p.add("body", c.box(-1.190, 1.190, 0.600, BED, a, b, slot="wood", bev=0.008))
        p.add("body", c.frame_loft(-0.850, 0.850, 0.640, 0.740, [(0.0, 0.650), (0.012, 0.660), (0.026, 0.650)], slot="wood")
              if s > 0 else c.box(-0.850, 0.850, 0.650, 0.730, -0.660, -0.650, slot="wood"))
        a, b = sorted((s * 1.165, s * 1.210))
        p.add("body", c.box(a, b, 0.600, BED, -0.650, 0.650, slot="wood", bev=0.008))


def bed(p):
    cloth = c.box(-1.175, 1.175, BED - 0.035, BED, -0.615, 0.615, slot="fabric", bev=0)
    holes = [(sx * 1.150, sz * 0.590) for sx in (-1, 1) for sz in (-1, 1)] + [(0.0, -0.610), (0.0, 0.610)]
    for x, z in holes:
        cloth.cut(kit.cyl(0.062, 0.60, 0.90, (x, z), "y", 20, slot="fabric", bev=0))
    p.add("body", cloth)
    for x, z in holes:
        p.add("body", kit.lathe([(0.650, 0.035), (0.690, 0.060), (BED - 0.002, 0.064), (BED - 0.002, 0.056),
                                 (0.695, 0.052), (0.665, 0.0)], (x, 0, z), "y", 20, slot="plastic", bev=0))


def rails(p):
    y0, y1 = BED - 0.020, TOP
    # long sides, broken at the middle pocket
    for s in (-1, 1):
        for a, b in ((-1.085, -0.070), (0.070, 1.085)):
            z0, z1 = sorted((s * 0.615, s * HD))
            p.add("body", c.box(a, b, y0, y1, z0, z1, slot="wood", bev=0.010))
            n, o = s * PZ, s * 0.615
            p.add("body", kit.plan([(a + 0.030, n), (b - 0.030, n), (b, o), (a, o)], BED + 0.014, TOP - 0.003,
                                   slot="fabric", bev=0.006, seg=2))
            for k in (0.25, 0.5, 0.75):
                x = a + (b - a) * k
                p.add("body", kit.cyl(0.008, y1, y1 + 0.002, (x, s * 0.663), "y", 4, slot="enamel", bev=0))
        x0, x1 = sorted((s * 1.175, s * HW))
        p.add("body", c.box(x0, x1, y0, y1, -0.525, 0.525, slot="wood", bev=0.010))
        n, o = s * PX, s * 1.175
        p.add("body", kit.plan([(n, -0.495), (o, -0.525), (o, 0.525), (n, 0.495)], BED + 0.014, TOP - 0.003,
                               slot="fabric", bev=0.006, seg=2))
        for z in (-0.28, 0.0, 0.28):
            p.add("body", kit.cyl(0.008, y1, y1 + 0.002, (s * 1.222, z), "y", 4, slot="enamel", bev=0))
    # the pocket castings
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * 1.085, sx * HW))
            z0, z1 = sorted((sz * 0.525, sz * HD))
            corner = c.box(x0, x1, y0 - 0.010, y1 + 0.004, z0, z1, slot="metal", bev=0.028, seg=3)
            corner.cut(kit.cyl(0.066, 0.60, 0.95, (sx * 1.150, sz * 0.590), "y", 20, slot="metal", bev=0))
            p.add("body", corner)
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.590, s * HD))
        mid = c.box(-0.075, 0.075, y0 - 0.010, y1 + 0.004, z0, z1, slot="metal", bev=0.012, seg=2)
        mid.cut(kit.cyl(0.062, 0.60, 0.95, (0.0, s * 0.610), "y", 20, slot="metal", bev=0))
        p.add("body", mid)


def ball(x, z, slot, stripe=None):
    r, y = 0.0285, BED + 0.0285
    prof = [(y + r * math.sin(a), r * math.cos(a)) for a in [-math.pi / 2 + math.pi * i / 8 for i in range(9)]]
    out = [kit.lathe(prof, (x, 0, z), "y", 12, slot=slot, bev=0)]
    if stripe:
        out.append(kit.lathe([(y - 0.011, r * 0.935), (y - 0.010, r + 0.0008), (y + 0.010, r + 0.0008),
                              (y + 0.011, r * 0.935)], (x, 0, z), "y", 12, slot=stripe, bev=0))
    return out


def play(p):
    spots = [(-0.62, 0.03, "enamel", None), (0.45, -0.12, "plastic", None), (0.62, 0.10, "wood", None),
             (0.71, -0.02, "metal", None), (0.52, 0.22, "enamel", "plastic"), (0.83, 0.18, "paper", "wood"),
             (0.95, -0.25, "wood", None), (0.30, 0.34, "enamel", "metal"), (-0.15, -0.36, "metal", None),
             (0.05, 0.14, "paper", "plastic"), (-0.85, 0.36, "wood", None), (0.99, 0.41, "plastic", None)]
    for x, z, slot, stripe in spots:
        p.add("body", *ball(x, z, slot, stripe))
    # the cue, resting on the rails across a corner
    a, b = c.Vector((-1.250, TOP + 0.016, 0.170)), c.Vector((-0.330, TOP + 0.012, 0.660))
    for t0, t1, r, slot in ((0.0, 0.30, 0.015, "plastic"), (0.30, 0.34, 0.0135, "metal"), (0.34, 0.97, 0.010, "wood"),
                            (0.97, 0.99, 0.0075, "paper"), (0.99, 1.0, 0.0075, "fabric")):
        p.add("body", c.tube([a.lerp(b, t0), a.lerp(b, t1)], r, 8, closed=False, slot=slot))
    tri = [(-0.93, BED + 0.016, -0.30), (-0.64, BED + 0.016, -0.30), (-0.785, BED + 0.016, -0.05)]
    p.add("body", c.tube(tri, 0.013, 6, closed=True, slot="wood"))
    p.add("body", c.box(1.160, 1.190, TOP, TOP + 0.022, -0.230, -0.200, slot="paper", bev=0.003, seg=1))


def pool_table():
    p = c.Prop("pool_table", "pool_table")
    legs(p)
    bed(p)
    rails(p)
    play(p)
    p.anchors["front"] = (0.0, 0.0, HD + 0.6)
    p.anchors["interact"] = (0.0, BED, HD)
    p.col = [(-HW, HW, 0.0, H, -HD, HD)]
    return p


BUILDERS = {"pool_table": pool_table}
