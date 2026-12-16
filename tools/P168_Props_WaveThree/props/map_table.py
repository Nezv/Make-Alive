"""The map table (S107 batch 43), not lootable: `map_table`. 1.80 x 0.945 x 1.10 m (pins included).

Free standing in the middle of the military operations room, staff working round it: a wide top tiled with a
paper map (grid, river, road, shaded ground and pins, marks only), a raised lip round the back and ends to
stop the sheet sliding, four square tube legs with stretchers, a drawer in the front apron, and a low shelf
underneath carrying rolled maps standing and lying. The laid-out map and the low lipped top set it apart from
the flat briefing table."""
import math

import common as c
from common import kit

W, H, D = 1.80, 0.945, 1.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.880                      # the underside of the top slab
FACE = 0.914                     # the map's face
MX = 0.800                       # the map's half width
MZ0, MZ1 = -0.460, 0.460         # the map, front to back


def frame(p):
    # four square tube legs on disc feet, side and back stretchers
    for sx in (-1, 1):
        for sz in (-1, 1):
            x = sx * 0.790
            z = sz * 0.460
            p.add("body", c.box(x - 0.026, x + 0.026, 0.030, TOP, z - 0.026, z + 0.026, slot="metal", bev=0.003, seg=1))
            p.add("body", kit.cyl(0.045, 0.0, 0.032, (x, z), "y", 14, slot="plastic", bev=0.001))
        x0, x1 = sorted((sx * 0.790 - 0.018, sx * 0.790 + 0.018))
        p.add("body", c.box(x0, x1, 0.180, 0.235, -0.460, 0.460, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.790, 0.790, 0.180, 0.235, -0.478, -0.442, slot="metal", bev=0.002, seg=1))
    # the apron under the top, a drawer front with a pull in the middle of the front apron
    p.add("body", c.box(-0.820, 0.820, TOP - 0.110, TOP, -0.490, -0.455, slot="wood", bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.420, sx * 0.820))
        p.add("body", c.box(x0, x1, TOP - 0.110, TOP, 0.455, 0.490, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-0.420, 0.420, TOP - 0.108, TOP - 0.012, 0.488, 0.505, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-0.110, 0.110, TOP - 0.068, TOP - 0.048, 0.505, 0.524, slot="metal", bev=0.003, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.755, sx * 0.820))
        p.add("body", c.box(x0, x1, TOP - 0.110, TOP, -0.490, 0.490, slot="wood", bev=0.002, seg=1))
    # the low slatted shelf between the legs
    for i in range(5):
        z = -0.380 + i * 0.190
        p.add("body", c.box(-0.760, 0.760, 0.290, 0.306, z - 0.080, z + 0.080, slot="wood", bev=0.002, seg=1))


def top(p):
    # the slab in three boards and the map in tiles over it, so no wide face spans a drawn feature
    for i in range(3):
        x = -HW + i * (W / 3)
        p.add("body", c.box(x, x + W / 3, TOP, FACE - 0.006, BACK, FRONT, slot="wood", bev=0.002, seg=1))
    xs = [-MX + i * (2 * MX / 4) for i in range(5)]
    zs = [MZ0 + i * (MZ1 - MZ0) / 3 for i in range(4)]
    for i in range(4):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], FACE - 0.006, FACE, zs[j], zs[j + 1], slot="paper", bev=0, seg=1))
    # a low lip at the front edge (+z), a raised lip round the back and the two ends
    p.add("body", c.box(-HW, HW, FACE - 0.008, H, MZ1 - 0.055, FRONT, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, FACE - 0.008, FACE + 0.028, BACK, BACK + 0.035, slot="wood", bev=0.003, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (HW - 0.035), sx * HW))
        p.add("body", c.box(x0, x1, FACE - 0.008, FACE + 0.028, BACK, FRONT, slot="wood", bev=0.003, seg=1))
    # weights holding the map's corners down
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.026, FACE, FACE + 0.018, (sx * (MX - 0.050), sz * (0.440 - 0.050)), "y", 14,
                                  slot="plastic", bev=0.001))


def map_features(p):
    y = FACE + 0.004
    # grid lines falling on tile edges
    for i in range(1, 4):
        x = -MX + i * (2 * MX / 4)
        p.add("body", c.box(x - 0.002, x + 0.002, FACE, y, MZ0, MZ1, slot="fabric", bev=0, seg=1))
    for j in range(1, 3):
        z = MZ0 + j * (MZ1 - MZ0) / 3
        p.add("body", c.box(-MX, MX, FACE, y, z - 0.002, z + 0.002, slot="fabric", bev=0, seg=1))
    # shaded ground patches, flat shapes lying on the map
    plan = kit.plan
    patches = (
        [(-0.720, -0.380), (-0.560, -0.250), (-0.380, -0.300), (-0.420, -0.430), (-0.620, -0.450)],
        [(0.340, 0.260), (0.520, 0.400), (0.720, 0.320), (0.660, 0.170), (0.450, 0.150)],
        [(-0.740, 0.180), (-0.580, 0.300), (-0.420, 0.220), (-0.520, 0.080), (-0.680, 0.070)],
    )
    for pts in patches:
        p.add("body", plan(pts, FACE, FACE + 0.003, slot="fabric", bev=0.0005, seg=1))
    # contour rings round the two hill patches
    for cx, cz in ((-0.550, -0.340), (0.520, 0.270)):
        for r in (0.080, 0.140):
            pts = [(cx + r * (1.0 + 0.14 * math.sin(3 * a)) * math.cos(a), y + 0.004,
                    cz + r * 0.72 * (1.0 + 0.10 * math.cos(2 * a)) * math.sin(a))
                   for a in (2 * math.pi * i / 14 for i in range(14))]
            p.add("body", c.tube(pts, 0.0035, 6, closed=True, slot="plastic"))
    # the river running front to back down the middle, and the road crossing it
    river = [(-0.120, MZ1), (-0.020, 0.280), (-0.140, 0.090), (-0.030, -0.110), (-0.110, -0.290), (-0.020, MZ0)]
    p.add("body", c.tube([(x, y + 0.003, z) for x, z in river], 0.009, 8, closed=False, slot="plastic"))
    fork = [(0.280, 0.090), (0.130, 0.030), (0.020, 0.020), (-0.030, -0.110)]
    p.add("body", c.tube([(x, y + 0.003, z) for x, z in fork], 0.006, 8, closed=False, slot="plastic"))
    road = [(-MX, -0.060), (-0.520, -0.090), (-0.280, -0.040), (-0.030, -0.110), (0.280, -0.180), (0.560, -0.150), (MX, -0.190)]
    p.add("body", c.tube([(x, y + 0.002, z) for x, z in road], 0.006, 8, closed=False, slot="enamel"))
    # a dashed boundary across the near corner
    for a, b in (((0.220, 0.460), (0.420, 0.300)), ((0.420, 0.300), (0.620, 0.160))):
        for t0, t1 in ((0.08, 0.42), (0.58, 0.92)):
            pa = (a[0] + (b[0] - a[0]) * t0, y + 0.002, a[1] + (b[1] - a[1]) * t0)
            pb = (a[0] + (b[0] - a[0]) * t1, y + 0.002, a[1] + (b[1] - a[1]) * t1)
            p.add("body", c.tube([pa, pb], 0.004, 6, closed=False, slot="fabric"))
    # pins where the road meets the river and on the hills
    for x, z in ((-0.030, -0.110), (-0.550, -0.340), (0.520, 0.270)):
        p.add("body", kit.cyl(0.009, FACE + 0.002, FACE + 0.016, (x, z), "y", 12, slot="plastic", bev=0.001))
        p.add("body", kit.lathe([(FACE + 0.014, 0.012), (FACE + 0.022, 0.008), (FACE + 0.026, 0.0)], (x, 0, z), "y", 12,
                                 slot="enamel", bev=0))
    # a title block in the far corner, lines only
    p.add("body", c.box(-0.760, -0.460, FACE, FACE + 0.004, MZ0 + 0.020, MZ0 + 0.110, slot="enamel", bev=0.001, seg=1))
    for i in range(3):
        z = MZ0 + 0.038 + i * 0.024
        p.add("body", c.box(-0.730, -0.520 - i * 0.050, FACE + 0.004, FACE + 0.006, z, z + 0.009, slot="fabric", bev=0))


def rolls(p):
    y = 0.306                      # the low shelf's top
    # rolled maps lying along the shelf
    for i, (z, r, slot) in enumerate(((-0.190, 0.034, "paper"), (-0.110, 0.028, "enamel"), (0.150, 0.038, "paper"))):
        p.add("body", kit.cyl(r, -0.620, 0.620, (y + r, z), "x", 16, slot=slot, bev=0.001))
        for sx in (-1, 1):
            p.add("body", c.disc((sx * 0.621, y + r, z), "+x" if sx > 0 else "-x", r * 0.55, 12, slot="fabric"))
    # two tubes standing in the far corner on the shelf, map rolls upright
    for x, h, r in ((0.660, 0.520, 0.040), (0.740, 0.430, 0.032)):
        p.add("body", kit.cyl(r, y, y + h, (x, 0.330), "y", 16, slot="enamel" if r > 0.035 else "paper", bev=0.001))
        p.add("body", kit.cyl(r * 0.82, y + h, y + h + 0.018, (x, 0.330), "y", 14, slot="plastic", bev=0.001))


def map_table():
    p = c.Prop("map_table", "map_table")
    frame(p)
    top(p)
    map_features(p)
    rolls(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, FACE, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"map_table": map_table}
