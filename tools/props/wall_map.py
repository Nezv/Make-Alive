"""The wall map (S107 batch 45), not lootable: `wall_map`. 1.70 x 1.15 x 0.05 m.

It hangs on the wall of the military briefing room: the origin is at its own
bottom, flat backed, and the room lifts it. A single unframed paper sheet
pinned at its corners, drawn only in grey: a pale grid, shaded terrain with
contour rings round two hills, a river running corner to corner, a road
crossing it, a dashed boundary, a circled objective marker, and blank title
and legend blocks in the corners (marks only, no words). No frame and no
battens, unlike the framed `map_board` of the radio room."""
import math

import common as c
from common import kit

W, H, D = 1.70, 1.15, 0.05
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.000                      # the sheet's front face
IX = 0.800
IY0, IY1 = 0.070, 1.080


def sheet(p):
    # the paper in tiles, one tile exactly under each grid line, so no wide face spans a feature
    xs = [-IX + i * (2 * IX / 5) for i in range(6)]
    ys = [IY0 + j * (IY1 - IY0) / 3 for j in range(4)]
    for i in range(5):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], BACK, FACE, slot="paper", bev=0, seg=1))
    # the sheet's margins beyond the map face, top and bottom and at the ends
    p.add("body", c.box(-HW, HW, 0.0, IY0, BACK, FACE, slot="paper", bev=0, seg=1))
    p.add("body", c.box(-HW, HW, IY1, H, BACK, FACE, slot="paper", bev=0, seg=1))
    for s in (-1, 1):
        xa, xb = sorted((s * IX, s * HW))
        p.add("body", c.box(xa, xb, IY0, IY1, BACK, FACE, slot="paper", bev=0, seg=1))
    # drawing pins through the corners and mid-edges, dark heads on the face
    for x, y in ((-0.790, 0.060), (0.790, 0.060), (-0.790, 1.090), (0.790, 1.090),
                 (0.0, 1.090), (0.0, 0.060)):
        p.add("body", kit.cyl(0.012, FACE, FACE + 0.008, (x, y), "z", 12, slot="plastic", bev=0.001))
        p.add("body", kit.lathe([(FACE + 0.006, 0.012), (FACE + 0.013, 0.007), (FACE + 0.016, 0.0)],
                                (x, y, 0), "z", 12, slot="metal", bev=0))


def patch(p, pts, slot):
    p.add("body", kit.section(pts, FACE, FACE + 0.003, slot=slot, bev=0.0005, seg=1))


def contours(p, cx, cy, radii, slot="fabric"):
    for r in radii:
        pts = [(cx + r * (1.0 + 0.13 * math.sin(3 * a + r * 7.0)) * math.cos(a),
                cy + r * 0.70 * (1.0 + 0.10 * math.cos(2 * a + r * 5.0)) * math.sin(a),
                FACE + 0.005) for a in (2 * math.pi * i / 14 for i in range(14))]
        p.add("body", c.tube(pts, 0.0032, 6, closed=True, slot=slot))


def features(p):
    xs = [-IX + i * (2 * IX / 5) for i in range(6)]
    ys = [IY0 + j * (IY1 - IY0) / 3 for j in range(4)]
    for x in xs[1:-1]:
        p.add("body", c.box(x - 0.002, x + 0.002, IY0, IY1, FACE, FACE + 0.002, slot="fabric", bev=0, seg=1))
    for y in ys[1:-1]:
        p.add("body", c.box(-IX, IX, y - 0.002, y + 0.002, FACE, FACE + 0.002, slot="fabric", bev=0, seg=1))
    # shaded ground: two hill masses with contours, one plain top-right
    patch(p, [(-0.720, 0.780), (-0.580, 0.960), (-0.380, 1.000), (-0.270, 0.870), (-0.360, 0.710),
              (-0.560, 0.690)], "fabric")
    patch(p, [(0.300, 0.820), (0.480, 0.980), (0.660, 0.910), (0.610, 0.730), (0.420, 0.700)], "fabric")
    patch(p, [(-0.700, 0.130), (-0.520, 0.230), (-0.360, 0.180), (-0.420, 0.100)], "enamel")
    contours(p, -0.490, 0.845, (0.085, 0.145))
    contours(p, 0.470, 0.845, (0.070, 0.125))
    # the river, source at the top edge to the bottom-left corner
    river = [(-0.080, IY1), (0.040, 0.920), (-0.090, 0.730), (0.020, 0.540), (-0.140, 0.360),
             (-0.280, 0.200), (-0.380, IY0)]
    p.add("body", c.tube([(x, y, FACE + 0.005) for x, y in river], 0.0085, 8, closed=False, slot="plastic"))
    # the road crossing left to right, with a bridge bar over the river
    road = [(-IX, 0.430), (-0.520, 0.410), (-0.260, 0.455), (0.020, 0.540), (0.300, 0.515),
            (0.560, 0.560), (IX, 0.600)]
    p.add("body", c.tube([(x, y, FACE + 0.005) for x, y in road], 0.0055, 8, closed=False, slot="enamel"))
    p.add("body", c.box(-0.040, 0.075, 0.525, 0.555, FACE + 0.003, FACE + 0.009, slot="plastic",
                        bev=0.001, seg=1))
    # the dashed boundary running up the right side
    dash_pts = [(0.220, 0.110), (0.360, 0.270), (0.480, 0.430), (0.610, 0.590), (0.720, 0.740)]
    for a, b in zip(dash_pts, dash_pts[1:]):
        for t0, t1 in ((0.08, 0.42), (0.58, 0.92)):
            pa = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0, FACE + 0.004)
            pb = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1, FACE + 0.004)
            p.add("body", c.tube([pa, pb], 0.0038, 6, closed=False, slot="fabric"))
    # the circled objective where the road meets the river
    cx, cy = 0.020, 0.540
    ring_pts = [(cx + 0.055 * math.cos(2 * math.pi * i / 16), cy + 0.055 * math.sin(2 * math.pi * i / 16),
                 FACE + 0.006) for i in range(16)]
    p.add("body", c.tube(ring_pts, 0.004, 6, closed=True, slot="plastic"))
    p.add("body", c.box(cx - 0.003, cx + 0.003, cy - 0.030, cy + 0.030, FACE + 0.004, FACE + 0.008,
                        slot="plastic", bev=0, seg=1))
    p.add("body", c.box(cx - 0.030, cx + 0.030, cy - 0.003, cy + 0.003, FACE + 0.004, FACE + 0.008,
                        slot="plastic", bev=0, seg=1))


def furniture(p):
    # a blank title block top-left and a legend block bottom-right, marks only.
    # Both sit 3 mm proud of the patches they overlap, so no two faces are coplanar.
    p.add("body", c.box(-0.770, -0.440, 0.960, 1.060, FACE + 0.006, FACE + 0.009, slot="enamel", bev=0.001, seg=1))
    for y, xb in ((1.028, -0.550), (1.000, -0.620), (0.982, -0.670)):
        p.add("body", c.box(-0.740, xb, y, y + 0.011, FACE + 0.009, FACE + 0.011, slot="fabric", bev=0))
    p.add("body", c.box(0.500, 0.770, 0.085, 0.285, FACE + 0.006, FACE + 0.009, slot="enamel", bev=0.001, seg=1))
    for i, y in enumerate((0.242, 0.198, 0.154)):
        p.add("body", c.box(0.522, 0.588, y, y + 0.009, FACE + 0.009, FACE + 0.012,
                            slot="plastic" if i == 0 else "enamel" if i == 1 else "fabric", bev=0.0005, seg=1))
        p.add("body", c.box(0.610, 0.700 - i * 0.028, y, y + 0.009, FACE + 0.009, FACE + 0.011, slot="fabric",
                            bev=0))
    # the bottom-right corner folded up: a pale triangle with its crease line across it
    # (points run clockwise, like every other patch here, so the face shades to the front)
    patch(p, [(IX, IY0), (IX, 0.200), (0.620, IY0)], "enamel")
    p.add("body", c.tube([(0.620, IY0, FACE + 0.004), (IX, 0.200, FACE + 0.004)], 0.0028, 6,
                         closed=False, slot="fabric"))


def wall_map():
    p = c.Prop("wall_map", "wall_map")
    sheet(p)
    features(p)
    furniture(p)
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.40)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_map": wall_map}
