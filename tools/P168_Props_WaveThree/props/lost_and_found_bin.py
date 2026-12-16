"""The supermarket lost-and-found bin (S107 batch 53), not lootable: `lost_and_found_bin`. 0.68 x 0.88 x 0.56 m.

By the customer service desk: a sturdy open-top plastic bin on four castors, its walls sloping out to a rim
band with end hand grips and a blank label plate on the front, a dark floor inside, and the found property
heaped in it - a closed umbrella leaning out of the top with its hooked handle up, a bottle standing in the
heap, two soft bundles (a bag and a hat's worth of cloth) and a scarf draped across the heap. The umbrella
and the open heap, not a lidded tote or the canvas `laundry_bin`, say what it is."""
import math

import common as c
from common import kit

W, H, D = 0.68, 0.88, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
WALL_Y0, WALL_Y1 = 0.140, 0.780


def castor(p, x, z):
    p.add("body", c.box(x - 0.030, x + 0.030, 0.075, 0.140, z - 0.030, z + 0.030, slot="metal", bev=0.002,
                        seg=1))
    p.add("body", kit.cyl(0.045, x - 0.016, x + 0.016, (0.045, z), "x", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.011, x - 0.020, x + 0.020, (0.045, z), "x", 10, slot="metal", bev=0))


def walls(p):
    # four sloping wall slabs: prism profiles (z, y) pushed across x for front and back, (x, y) along z for ends
    front = [(0.165, WALL_Y0), (0.225, WALL_Y1), (0.245, WALL_Y1), (0.185, WALL_Y0)]
    back = [(-0.245, WALL_Y1), (-0.165, WALL_Y0), (-0.185, WALL_Y0), (-0.245, WALL_Y1)]
    p.add("body", kit.prism(front, -0.300, 0.300, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.prism(back, -0.300, 0.300, slot="plastic", bev=0.002, seg=1))
    for s in (-1, 1):
        side = [(s * 0.300, WALL_Y0), (s * 0.330, WALL_Y1), (s * 0.312, WALL_Y1), (s * 0.282, WALL_Y0)]
        # section points are (x, y); handedness follows from s, the kit recalculates the normals
        z0, z1 = sorted((-0.185, 0.185))
        p.add("body", kit.section(side, z0, z1, slot="plastic", bev=0.002, seg=1))
    # corner posts bridging the walls where they meet
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * 0.285, sx * 0.325))
            z0, z1 = sorted((sz * 0.185, sz * 0.235))
            p.add("body", c.box(x0, x1, WALL_Y0, WALL_Y1, z0, z1, slot="plastic", bev=0.003, seg=1))
    # floor inside, and a foot band under the walls tying the castor plates together
    p.add("body", c.box(-0.285, 0.285, 0.135, 0.160, -0.170, 0.170, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.310, 0.310, 0.105, 0.145, -0.195, 0.195, slot="plastic", bev=0.002, seg=1))
    # the rim band round the top, wider than the walls, in four bars
    p.add("body", c.box(-HW, HW, 0.745, 0.800, FRONT - 0.055, FRONT - 0.010, slot="fabric", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 0.745, 0.800, BACK + 0.010, BACK + 0.055, slot="fabric", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.045), s * HW))
        p.add("body", c.box(x0, x1, 0.745, 0.800, BACK + 0.010, FRONT - 0.010, slot="fabric", bev=0.003,
                            seg=1))
    # hand grips recessed in the ends: dark slots with a bar across, just under the rim
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.322, s * 0.334))
        p.add("body", c.box(x0, x1, 0.665, 0.725, -0.085, 0.085, slot="plastic", bev=0.001, seg=1))
        x0, x1 = sorted((s * 0.330, s * 0.340))
        p.add("body", c.box(x0, x1, 0.685, 0.705, -0.070, 0.070, slot="fabric", bev=0.001, seg=1))
    # the blank label plate on the front wall, leaning with its slope
    lab = c.box(-0.105, 0.105, 0.430, 0.540, 0.215, 0.222, slot="paper", bev=0.001, seg=1)
    p.add("body", lab.rot("X", 0.09, (0.0, 0.485, 0.2185)))
    for yy in (0.465, 0.495, 0.520):
        bar = c.box(-0.070, 0.070, yy, yy + 0.010, 0.222, 0.225, slot="plastic", bev=0, seg=1)
        p.add("body", bar.rot("X", 0.09, (0.0, 0.485, 0.2185)))


def found(p):
    # soft bundles heaped in the bin, tops below the rim
    for x, z, w, h, d, turn, slot in ((-0.130, -0.030, 0.340, 0.200, 0.260, 0.25, "fabric"),
                                     (0.140, 0.050, 0.290, 0.170, 0.230, -0.35, "wood")):
        lump = c.soft_box((w, h, d), 0.040, flat=(6, 3, 5), round_=2, slot=slot)
        p.add("body", lump.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.680, z))
    # a bottle standing in the heap, neck above the rim
    p.add("body", kit.lathe([(0.620, 0.0), (0.620, 0.038), (0.635, 0.045), (0.790, 0.045), (0.830, 0.020),
                             (0.860, 0.016)], (-0.185, 0.0, 0.060), "y", 16, slot="enamel", bev=0))
    p.add("body", kit.cyl(0.038, 0.680, 0.740, (-0.185, 0.060), "y", 16, slot="paper", bev=0))
    # the closed umbrella leaning out of the heap: folded canopy, shaft and hooked handle
    p.add("body", c.tube([(0.040, 0.600, 0.010), (0.120, 0.720, 0.025), (0.185, 0.820, 0.035)], 0.030, 10,
                         closed=False, slot="fabric"))
    p.add("body", c.tube([(0.185, 0.810, 0.035), (0.230, 0.850, 0.045), (0.265, 0.860, 0.050),
                          (0.270, 0.830, 0.050)], 0.011, 10, closed=False, slot="plastic"))
    # a scarf draped across the heap towards the front rim
    p.add("body", c.tube([(-0.180, 0.700, -0.060), (-0.060, 0.800, 0.060), (0.060, 0.795, 0.150),
                          (0.140, 0.720, 0.210)], 0.022, 10, closed=False, slot="wood"))


def lost_and_found_bin():
    p = c.Prop("lost_and_found_bin", "lost_and_found_bin")
    for sx in (-1, 1):
        for sz in (-1, 1):
            castor(p, sx * 0.255, sz * 0.160)
    walls(p)
    found(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.72, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"lost_and_found_bin": lost_and_found_bin}
