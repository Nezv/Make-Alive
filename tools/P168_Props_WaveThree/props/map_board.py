"""The map board (S107 batch 42), not lootable: `map_board`. 1.80 x 1.25 x 0.11 m.

It hangs on the radio-room wall: the origin is at its own bottom, flat backed, and the room lifts it. A
framed board carrying a paper map in tiles under every feature: a pale grid, shaded terrain patches with
contour rings round them, a river running down the middle, a road crossing it, a dashed boundary, marker
pins and a legend block in the corner (marks only, no words). Wooden battens on the back for the rear view."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.25, 0.11
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FRAME_F = 0.045                    # the frame's front face, inside the footprint's front
FACE = 0.020                       # the front of the map tiles
IX = 0.825                         # the map's half width, inside the frame
IY0, IY1 = 0.095, 1.155            # the map's bottom and top inside the frame


def frame(p):
    # the back panel in vertical boards and the two hanging battens proud of it
    for i in range(6):
        x = -IX + i * (2 * IX / 6)
        p.add("body", c.box(x, x + 2 * IX / 6, 0.0, H, -0.030, -0.015, slot="wood", bev=0.001, seg=1))
    for y in (0.300, 0.920):
        p.add("body", c.box(-0.700, 0.700, y - 0.045, y + 0.045, BACK, -0.030, slot="wood", bev=0.002, seg=1))
    # the map tiles: a grid whose lines fall on tile edges, so no wide tile spans a feature
    xs = [-IX + i * (2 * IX / 6) for i in range(7)]
    ys = [IY0 + i * (IY1 - IY0) / 4 for i in range(5)]
    for i in range(6):
        for j in range(4):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], -0.015, FACE, slot="paper", bev=0, seg=1))
    # the frame: rails top and bottom, stiles at the ends, full depth
    p.add("body", c.box(-HW, HW, 0.0, 0.075, BACK + 0.020, FRAME_F, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.075, H, BACK + 0.020, FRAME_F, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK + 0.020, FRAME_F, slot="metal", bev=0.003, seg=1))
    # a thin inner lip round the map's edge
    for a, b, ya, yb in ((-IX - 0.012, IX + 0.012, IY1, IY1 + 0.012), (-IX - 0.012, IX + 0.012, IY0 - 0.012, IY0),
                         (-IX - 0.012, -IX, IY0, IY1), (IX, IX + 0.012, IY0, IY1)):
        p.add("body", c.box(a, b, ya, yb, FACE - 0.006, FRAME_F - 0.006, slot="plastic", bev=0.0005, seg=1))


def patch(p, pts, slot):
    # one shaded terrain patch: a flat shape on the map face
    p.add("body", kit.section(pts, FACE, FACE + 0.004, slot=slot, bev=0.0005, seg=1))


def contours(p, cx, cy, radii, slot="fabric"):
    # contour rings round a patch centre, cords lying on the map face
    for r in radii:
        pts = [(cx + r * (1.0 + 0.14 * math.sin(3 * a + r * 7.0)) * math.cos(a),
                cy + r * 0.72 * (1.0 + 0.10 * math.cos(2 * a + r * 5.0)) * math.sin(a),
                FACE + 0.006) for a in (2 * math.pi * i / 14 for i in range(14))]
        p.add("body", c.tube(pts, 0.0035, 6, closed=True, slot=slot))


def map_features(p):
    # the grid lines over the tiles
    xs = [-IX + i * (2 * IX / 6) for i in range(7)]
    ys = [IY0 + i * (IY1 - IY0) / 4 for i in range(5)]
    for x in xs[1:-1]:
        p.add("body", c.box(x - 0.002, x + 0.002, IY0, IY1, FACE, FACE + 0.0025, slot="fabric", bev=0, seg=1))
    for y in ys[1:-1]:
        p.add("body", c.box(-IX, IX, y - 0.002, y + 0.002, FACE, FACE + 0.0025, slot="fabric", bev=0, seg=1))
    # shaded terrain: three patches, contours round the two hill ones
    patch(p, [(-0.780, 0.860), (-0.620, 1.020), (-0.430, 1.080), (-0.300, 0.960), (-0.380, 0.800),
              (-0.580, 0.770)], "fabric")
    patch(p, [(0.360, 0.950), (0.540, 1.060), (0.700, 0.990), (0.660, 0.820), (0.470, 0.790)], "fabric")
    patch(p, [(-0.760, 0.150), (-0.580, 0.300), (-0.400, 0.260), (-0.450, 0.120), (-0.640, 0.100)], "enamel")
    contours(p, -0.540, 0.925, (0.090, 0.150))
    contours(p, 0.520, 0.925, (0.075, 0.130))
    # the river down the middle, source to bottom edge
    river = [(-0.150, IY1), (-0.060, 0.960), (-0.170, 0.770), (-0.040, 0.580), (-0.120, 0.400),
             (0.030, 0.240), (-0.020, IY0)]
    p.add("body", c.tube([(x, y, FACE + 0.007) for x, y in river], 0.009, 8, closed=False, slot="plastic"))
    # a fork joining it from the right
    fork = [(0.300, 0.700), (0.180, 0.660), (0.080, 0.630), (-0.040, 0.580)]
    p.add("body", c.tube([(x, y, FACE + 0.007) for x, y in fork], 0.006, 8, closed=False, slot="plastic"))
    # the road crossing from the left edge to the right, pale, with a bridge bar over the river
    road = [(-IX, 0.520), (-0.550, 0.500), (-0.300, 0.545), (-0.040, 0.580), (0.300, 0.620),
            (0.560, 0.590), (IX, 0.640)]
    p.add("body", c.tube([(x, y, FACE + 0.006) for x, y in road], 0.006, 8, closed=False, slot="enamel"))
    p.add("body", c.box(-0.095, 0.015, 0.565, 0.595, FACE + 0.004, FACE + 0.011, slot="plastic", bev=0.001, seg=1))
    # the dashed boundary running diagonal across the lower right
    dash_pts = [(0.180, 0.130), (0.340, 0.300), (0.500, 0.460), (0.650, 0.620), (0.780, 0.760)]
    for a, b in zip(dash_pts, dash_pts[1:]):
        for t0, t1 in ((0.08, 0.42), (0.58, 0.92)):
            pa = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0, FACE + 0.006)
            pb = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1, FACE + 0.006)
            p.add("body", c.tube([pa, pb], 0.004, 6, closed=False, slot="fabric"))
    # marker pins where the road meets the river and at the two hills
    for x, y in ((-0.040, 0.580), (-0.540, 0.925), (0.520, 0.925), (0.560, 0.590)):
        p.add("body", kit.cyl(0.009, FACE + 0.004, FACE + 0.018, (x, y), "z", 12, slot="plastic", bev=0.001))
        p.add("body", kit.lathe([(FACE + 0.016, 0.012), (FACE + 0.024, 0.008), (FACE + 0.028, 0.0)], (x, y, 0),
                                "z", 12, slot="enamel", bev=0))


def furniture(p):
    # the cartouche top-left: a blank title block with its lines, and the legend block bottom-right
    p.add("body", c.box(-0.790, -0.430, 1.020, 1.130, FACE + 0.004, FACE + 0.010, slot="enamel", bev=0.001, seg=1))
    for y, xb in ((1.095, -0.520), (1.065, -0.590), (1.045, -0.640)):
        p.add("body", c.box(-0.760, xb, y, y + 0.012, FACE + 0.010, FACE + 0.012, slot="fabric", bev=0))
    p.add("body", c.box(0.520, 0.790, 0.115, 0.330, FACE, FACE + 0.004, slot="enamel", bev=0.001, seg=1))
    for i, y in enumerate((0.285, 0.240, 0.195)):
        p.add("body", c.box(0.545, 0.615, y, y + 0.010, FACE + 0.004, FACE + 0.007,
                            slot="plastic" if i == 0 else "enamel" if i == 1 else "fabric", bev=0.0005, seg=1))
        p.add("body", c.box(0.635, 0.720 - i * 0.030, y, y + 0.010, FACE + 0.004, FACE + 0.006, slot="fabric",
                            bev=0))


def map_board():
    p = c.Prop("map_board", "map_board")
    frame(p)
    map_features(p)
    furniture(p)
    p.anchors["front"] = (0.0, 0.62, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"map_board": map_board}
