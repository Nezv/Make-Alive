"""The supermarket service counter (S107 batch 54), not lootable: `service_counter`. 1.90 x 1.07 x 0.65 m.

The customer-service desk: a long panelled counter on a dark kick, its top slab overhanging on the
customer's side, a recessed transaction window in the front with a shelf through it and a parcel waiting
inside, a blank sign plate over the window, and a foot rail along the front. The staff side at the back is
open under a modesty panel with a shelf, so the counter reads from behind as a work counter, not a till
belt like `checkout_counter`."""
import common as c
from common import kit

W, H, D = 1.90, 1.07, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.985                       # underside of the top slab
SLAB = 1.040                      # the slab's top face (the pad and tray on it make up the full height)
FACE = FRONT - 0.055              # the front panels' outer face (the slab overhangs past it)
WIN_X0, WIN_X1 = 0.180, 0.840     # the transaction window in the front
WIN_Y0, WIN_Y1 = 0.610, 0.925


def kick_and_sides(p):
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.0, 0.090, BACK + 0.035, FACE - 0.010, slot="plastic",
                        bev=0.003))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.024), s * (HW - 0.004)))
        for y0, y1 in ((0.090, 0.400), (0.400, 0.700), (0.700, TOP)):
            p.add("body", c.box(x0, x1, y0, y1, BACK, FACE, slot="wood", bev=0.002, seg=1))


def front(p):
    # tile columns with edges at the window's sides and at the sign plate's edges
    cols = (-HW + 0.024, -0.520, WIN_X0, 0.580, WIN_X1, HW - 0.024)
    rows = ((0.090, 0.400), (0.400, WIN_Y0), (WIN_Y0, 0.760), (0.760, WIN_Y1), (WIN_Y1, TOP))
    for i in range(len(cols) - 1):
        for y0, y1 in rows:
            cx0, cx1 = cols[i], cols[i + 1]
            # skip the window opening itself (the right-of-centre column between its rows)
            if cx0 >= WIN_X0 - 0.001 and cx1 <= WIN_X1 + 0.001 and y0 >= WIN_Y0 - 0.001 and y1 <= WIN_Y1 + 0.001:
                continue
            p.add("body", c.box(cx0, cx1, y0, y1, FACE - 0.020, FACE, slot="fabric", bev=0.002, seg=1))
    # a moulding round the solid front panel left of the window, standing a little proud of the face
    for xa, xb, ya, yb in ((-0.880, -0.180, 0.150, 0.850),):
        p.add("body", c.frame_loft(xa, xb, ya, yb,
                                   [(0.0, FACE - 0.002), (0.004, FACE + 0.005), (0.016, FACE + 0.005),
                                    (0.016, FACE - 0.002)], slot="fabric"))
    # the sign plate over the window, on tile cols of its own, with two dark bars (no words)
    for a, b in ((WIN_X0, 0.400), (0.400, 0.760), (0.760, WIN_X1)):
        p.add("body", c.box(a, b, 0.938, 0.972, FACE, FACE + 0.005, slot="enamel", bev=0.0008, seg=1))
    for y0, w in ((0.962, 0.220), (0.950, 0.160)):
        edges = [WIN_X0 + 0.06, WIN_X0 + 0.06 + w]
        # centre the bar in the plate, split where it crosses a plate tile edge
        a0 = (WIN_X0 + WIN_X1) / 2 - w / 2
        edges = [a0] + [e for e in (0.400, 0.760) if a0 < e < a0 + w] + [a0 + w]
        for a, b in zip(edges, edges[1:]):
            p.add("body", c.box(a, b, y0 - 0.003, y0 + 0.003, FACE + 0.005, FACE + 0.008, slot="plastic", bev=0,
                                seg=1))
    # the window frame: metal edging round the opening, proud of the face
    for a, b, ya, yb in ((WIN_X0 - 0.014, WIN_X0, WIN_Y0 - 0.014, WIN_Y1 + 0.014),
                         (WIN_X1, WIN_X1 + 0.014, WIN_Y0 - 0.014, WIN_Y1 + 0.014),
                         (WIN_X0, WIN_X1, WIN_Y1, WIN_Y1 + 0.014)):
        p.add("body", c.box(a, b, ya, yb, FACE - 0.018, FACE + 0.004, slot="metal", bev=0.001, seg=1))
    # vent slots low on the front, split on the tile columns
    for i in range(len(cols) - 1):
        a, b = cols[i] + 0.060, cols[i + 1] - 0.060
        if b - a > 0.050:
            p.add("body", c.box(a, b, 0.118, 0.132, FACE - 0.001, FACE + 0.002, slot="plastic", bev=0, seg=1))
    # the foot rail along the customer's side, on two brackets
    for x in (-0.700, 0.700):
        p.add("body", kit.cyl(0.011, FACE - 0.004, FRONT - 0.016, (x, 0.215), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.014, -0.820, 0.820, (0.215, FRONT - 0.016), "x", 14, slot="metal", bev=0.001))


def window_recess(p):
    # cheeks, soffit and back of the recess, and the shelf plank through it
    for a, b in ((WIN_X0, WIN_X0 + 0.018), (WIN_X1 - 0.018, WIN_X1)):
        p.add("body", c.box(a, b, WIN_Y0, WIN_Y1, -0.060, FACE, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(WIN_X0, WIN_X1, WIN_Y1 - 0.018, WIN_Y1, -0.060, FACE, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(WIN_X0, WIN_X1, WIN_Y0, WIN_Y1, -0.078, -0.060, slot="plastic", bev=0, seg=1))
    for a, b in ((WIN_X0, 0.580), (0.580, WIN_X1)):
        p.add("body", c.box(a, b, WIN_Y0 - 0.016, WIN_Y0, -0.080, FRONT - 0.030, slot="wood", bev=0.002, seg=1))
    # a parcel waiting on the shelf inside, strapped, and a small box beside it
    p.add("body", c.box(0.300, 0.560, WIN_Y0, WIN_Y0 + 0.150, -0.040, 0.180, slot="paper", bev=0.004, seg=1))
    p.add("body", c.box(0.420, 0.440, WIN_Y0 - 0.002, WIN_Y0 + 0.152, -0.045, 0.185, slot="fabric", bev=0.001,
                        seg=1))
    p.add("body", c.box(0.298, 0.562, WIN_Y0 + 0.068, WIN_Y0 + 0.082, -0.045, 0.185, slot="fabric", bev=0.001,
                        seg=1))
    p.add("body", c.box(0.620, 0.780, WIN_Y0, WIN_Y0 + 0.090, 0.020, 0.160, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(0.620, 0.780, WIN_Y0 + 0.090, WIN_Y0 + 0.100, 0.020, 0.160, slot="plastic", bev=0.001,
                        seg=1))


def back_and_top(p):
    # staff side: a modesty panel set well back, pilasters at the ends, a shelf under the top at the back
    p.add("body", c.box(-HW + 0.060, HW - 0.060, 0.090, 0.540, BACK + 0.020, BACK + 0.038, slot="fabric",
                        bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.090), s * (HW - 0.040)))
        p.add("body", c.box(x0, x1, 0.090, TOP, BACK + 0.006, BACK + 0.030, slot="wood", bev=0.002, seg=1))
    for a, b in ((-HW + 0.060, -0.200), (-0.200, 0.200), (0.200, HW - 0.060)):
        p.add("body", c.box(a, b, 0.790, 0.806, BACK + 0.006, -0.020, slot="wood", bev=0.001, seg=1))
    # the top slab, overhanging front and ends, in a 3 x 2 tile grid
    for a, b in ((-HW, -0.320), (-0.320, 0.320), (0.320, HW)):
        for z0, z1 in ((BACK, 0.0), (0.0, FRONT)):
            p.add("body", c.box(a, b, TOP, SLAB, z0, z1, slot="wood", bev=0.002, seg=1))
    # a writing pad and a tray resting on the slab at the left end
    p.add("body", c.box(-0.760, -0.480, SLAB, SLAB + 0.006, 0.040, 0.260, slot="paper", bev=0.001, seg=1))
    for i in range(3):
        z = 0.090 + i * 0.055
        p.add("body", c.box(-0.720, -0.560 - 0.020 * i, SLAB + 0.006, SLAB + 0.008, z, z + 0.006, slot="fabric",
                            bev=0, seg=1))
    p.add("body", c.box(0.560, 0.820, SLAB, SLAB + 0.018, -0.160, 0.060, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(0.580, 0.800, SLAB + 0.018, SLAB + 0.026, -0.140, 0.040, slot="fabric", bev=0.001, seg=1))


def service_counter():
    p = c.Prop("service_counter", "service_counter")
    kick_and_sides(p)
    front(p)
    window_recess(p)
    back_and_top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.58, 0.75, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"service_counter": service_counter}
