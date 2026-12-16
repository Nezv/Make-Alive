"""The nurse counter (S107 batch 36), not lootable: `nurse_counter`. 2.40 x 1.14 x 0.70 m.

Free standing at the nurse station, public side to the front (+z): a long counter on a recessed kick with
panelled fronts facing the ward, a raised transaction ledge along the public side at standing height, and
behind it a lower staff worktop with chart drawers on the staff face and a chart rack holding folders.
The tiered top is the silhouette that separates it from a desk or a checkout."""
import math

import common as c
from common import kit

W, H, D = 2.40, 1.14, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEDGE = 1.085                      # the public ledge's top face
WORKTOP = 0.905                    # the staff worktop's top face


def kick_and_body(p):
    # recessed kick all round, then the carcass standing on it, flat backed at its foot
    p.add("body", c.box(-1.140, 1.140, 0.0, 0.085, BACK + 0.045, FRONT - 0.110, slot="plastic", bev=0.004))
    p.add("body", c.box(-HW + 0.020, HW - 0.020, 0.085, 0.120, BACK + 0.020, FRONT - 0.075, slot="wood", bev=0.003, seg=1))
    # the main carcass block between kick and worktop; its staff face is inset from BACK, leaving room
    # inside the stated depth for the staff drawer fronts and their pulls to stand proud of it
    p.add("body", c.box(-HW + 0.030, HW - 0.030, 0.085, WORKTOP - 0.025, BACK + 0.080, FRONT - 0.085, slot="wood",
                        bev=0.006, seg=2))
    # end panels returning from the carcass ends to the ledge depth, so the ends read solid from the side
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (HW - 0.045), sx * HW))
        p.add("body", c.box(x0, x1, 0.085, LEDGE - 0.030, BACK, FRONT, slot="wood", bev=0.005, seg=2))
    # a shadow gap strip under the ledge on the public face, and a skirting line low on the staff face
    p.add("body", c.box(-HW, HW, WORKTOP + 0.005, WORKTOP + 0.040, FRONT - 0.085, FRONT - 0.075, slot="plastic",
                        bev=0.001, seg=1))


def public_front(p):
    # three panelled rectangles on the ward face, each a moulding of four bars standing proud of the carcass
    zf = FRONT - 0.085
    for cx in (-0.780, 0.0, 0.780):
        x0, x1, y0, y1 = cx - 0.310, cx + 0.310, 0.210, 0.800
        t = 0.030
        for a, b, ya, yb in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x0, x0 + t, y0, y1), (x1 - t, x1, y0, y1)):
            p.add("body", c.box(a, b, ya, yb, zf, zf + 0.014, slot="wood", bev=0.002, seg=1))
        # its inner field, a shade lighter, set between the moulding bars
        p.add("body", c.box(x0 + t + 0.004, x1 - t - 0.004, y0 + t + 0.004, y1 - t - 0.004, zf + 0.001, zf + 0.006,
                            slot="fabric", bev=0.001, seg=1))


def staff_front(p):
    # chart drawers on the staff face (-z): drawer fronts with pulls and label holders, a cupboard door at the right.
    # zb is the carcass's staff face; fronts stand 45 mm proud of it and pulls a further 20 mm, all inside BACK.
    zb = BACK + 0.080
    for i, cx in enumerate((-0.780, 0.0)):
        # two drawers stacked at each of the left and centre bays
        for y0, y1 in ((0.180, 0.470), (0.500, 0.790)):
            p.add("body", c.box(cx - 0.340, cx + 0.340, y0, y1, zb - 0.045, zb, slot="wood", bev=0.004, seg=1))
            hy = y1 - 0.055
            for x in (cx - 0.120, cx + 0.120):
                p.add("body", kit.cyl(0.009, zb - 0.065, zb - 0.045, (x, hy), "z", 10, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.011, cx - 0.135, cx + 0.135, (hy, zb - 0.067), "x", 12, slot="metal", bev=0.001))
            p.add("body", c.box(cx - 0.070, cx + 0.070, y1 - 0.135, y1 - 0.105, zb - 0.051, zb - 0.045, slot="metal",
                                bev=0.001, seg=1))
    # the cupboard door at the right bay, full height, with a knob standing proud of its front
    cx = 0.780
    p.add("body", c.box(cx - 0.340, cx + 0.340, 0.180, 0.790, zb - 0.045, zb, slot="wood", bev=0.004, seg=1))
    p.add("body", kit.lathe([(zb - 0.045, 0.020), (zb - 0.068, 0.013)], (cx - 0.270, 0.500, 0), "z", 14, slot="metal", bev=0))
    p.add("body", kit.lathe([(zb - 0.068, 0.013), (zb - 0.075, 0.0)], (cx - 0.270, 0.500, 0), "z", 14, slot="plastic", bev=0))


def tops(p):
    # the staff worktop: a broad enamel slab from the back to the riser, with a raised back lip
    p.add("body", c.box(-HW, HW, WORKTOP - 0.025, WORKTOP, BACK, -0.060, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-HW, HW, WORKTOP, WORKTOP + 0.055, BACK, BACK + 0.020, slot="enamel", bev=0.003, seg=1))
    # the riser between worktop and ledge: a panel with a chart rail on its staff face
    p.add("body", c.box(-HW, HW, WORKTOP - 0.025, LEDGE - 0.035, -0.085, -0.060, slot="wood", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.010, -HW + 0.080, HW - 0.080, (WORKTOP + 0.075, -0.105), "x", 10, slot="metal", bev=0.001))
    for x in (-HW + 0.080, HW - 0.080):
        p.add("body", kit.cyl(0.008, -0.105, -0.065, (x, WORKTOP + 0.075), "z", 8, slot="metal", bev=0.001))
    # the public ledge: a deeper enamel slab overhanging the ward face, on a support rail under its front edge
    p.add("body", c.box(-HW, HW, LEDGE - 0.035, LEDGE, -0.060, FRONT, slot="enamel", bev=0.007, seg=2))
    p.add("body", kit.cyl(0.013, -HW, HW, (LEDGE - 0.020, FRONT - 0.015), "x", 12, slot="metal", bev=0.001))
    # a low upstand at the ledge's back edge where it meets the riser
    p.add("body", c.box(-HW, HW, LEDGE, LEDGE + 0.035, -0.085, -0.060, slot="enamel", bev=0.002, seg=1))


def chart_rack(p):
    # a chart rack on the worktop at the left: side cheeks, a sloped base and folders standing in it
    x0, x1, z0, z1 = -1.080, -0.620, -0.300, -0.120
    y = WORKTOP
    p.add("body", c.box(x0, x1, y, y + 0.020, z0, z1, slot="metal", bev=0.002, seg=1))
    for x in (x0, x1 - 0.018):
        p.add("body", c.box(x, x + 0.018, y, y + 0.230, z0, z1, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(x0, x1, y + 0.195, y + 0.230, z0, z0 + 0.018, slot="metal", bev=0.002, seg=1))
    # folders: thin slabs leaning in the rack, alternating grey slots, their tops clear of the counter's height
    for i, slot in enumerate(("paper", "fabric", "enamel", "paper", "fabric")):
        fx = x0 + 0.055 + i * 0.080
        folder = c.box(fx, fx + 0.055, y + 0.020, y + 0.205, z0 + 0.030, z1 - 0.015, slot=slot, bev=0.002, seg=1)
        p.add("body", folder.rot("Z", -0.06 if i % 2 else 0.04, (fx + 0.027, y + 0.020, (z0 + z1) / 2)))
    # a chart clipboard lying on the worktop right of centre, and a small tray of forms by the ledge
    board = c.box(0.180, 0.400, WORKTOP + 0.002, WORKTOP + 0.010, -0.280, -0.060, slot="wood", bev=0.002, seg=1)
    p.add("body", board.rot("Y", 0.10, (0.290, WORKTOP, -0.170)))
    sheet = c.box(0.205, 0.375, WORKTOP + 0.010, WORKTOP + 0.014, -0.260, -0.085, slot="paper", bev=0.001, seg=1)
    p.add("body", sheet.rot("Y", 0.10, (0.290, WORKTOP, -0.170)))
    p.add("body", c.box(0.700, 0.980, WORKTOP, WORKTOP + 0.012, -0.250, -0.120, slot="plastic", bev=0.002, seg=1))
    for i in range(3):
        p.add("body", c.box(0.720, 0.960, WORKTOP + 0.012 + i * 0.004, WORKTOP + 0.015 + i * 0.004, -0.238, -0.132,
                            slot="paper", bev=0.001, seg=1))


def nurse_counter():
    p = c.Prop("nurse_counter", "nurse_counter")
    kick_and_body(p)
    public_front(p)
    staff_front(p)
    tops(p)
    chart_rack(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, WORKTOP, BACK)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"nurse_counter": nurse_counter}
