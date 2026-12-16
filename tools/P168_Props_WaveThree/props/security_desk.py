"""The security duty desk (S107 batch 38), not lootable: `security_desk`. 1.60 x 1.095 x 0.80 m.

Free standing in the hospital security room, operator side to the front (+z): a
steel desk with a drawer pedestal at the right, an open knee recess at the left,
a raised monitor riser shelf along its back with cable slots, and a duty logbook
and pen on the worktop. The riser and the single pedestal separate it from the
wooden pedestal `desk` and from the imaging `control_console`."""
import math

import common as c
from common import kit

W, H, D = 1.60, 1.095, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.750                     # the worktop's top face
RISER = 1.010                   # the riser shelf's top face


def pedestal(p):
    # the right-hand drawer pedestal: carcass, three drawer fronts, plinth
    x0, x1 = 0.420, 0.770
    p.add("body", c.box(x0 + 0.020, x1 - 0.020, 0.0, 0.080, BACK + 0.050, FRONT - 0.090, slot="plastic",
                        bev=0.004))
    p.add("body", c.box(x0, x1, 0.080, TOP - 0.030, BACK + 0.030, FRONT - 0.055, slot="metal", bev=0.005, seg=2))
    for y0, y1 in ((0.110, 0.330), (0.355, 0.575), (0.600, TOP - 0.075)):
        p.add("body", c.box(x0 + 0.015, x1 - 0.015, y0, y1, FRONT - 0.055, FRONT - 0.028, slot="enamel",
                            bev=0.003, seg=1))
        hy = (y0 + y1) / 2
        for x in (x0 + 0.110, x1 - 0.110):
            p.add("body", kit.cyl(0.008, FRONT - 0.050, FRONT - 0.028, (x, hy), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, x0 + 0.095, x1 - 0.095, (hy, FRONT - 0.052), "x", 12, slot="metal", bev=0.001))
        # a label holder centred on each drawer front
        p.add("body", c.box(0.545, 0.645, y1 - 0.055, y1 - 0.028, FRONT - 0.030, FRONT - 0.024, slot="metal",
                            bev=0.001, seg=1))
    # the pedestal's back panel, flat with the desk's back boards
    p.add("body", c.box(x0, x1, 0.080, TOP - 0.030, BACK, BACK + 0.025, slot="metal", bev=0.003, seg=1))


def knee_recess(p):
    # the open knee recess left and centre: back modesty panel, footrest, side cheek
    p.add("body", c.box(-0.770, 0.420, 0.300, TOP - 0.030, BACK, BACK + 0.022, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-0.770, -0.720, 0.080, TOP - 0.030, BACK + 0.030, FRONT - 0.055, slot="metal",
                        bev=0.005, seg=2))
    # a footrest bar low across the recess, on two arms from the modesty panel
    p.add("body", kit.cyl(0.013, -0.650, 0.300, (0.150, FRONT - 0.150), "x", 12, slot="metal", bev=0.001))
    for x in (-0.650, 0.300):
        p.add("body", kit.cyl(0.009, BACK + 0.022, FRONT - 0.150, (x, 0.150), "z", 10, slot="metal", bev=0.001))
    # a cable trunking strip along the recess's top back edge
    p.add("body", c.box(-0.770, 0.420, TOP - 0.085, TOP - 0.030, BACK + 0.022, BACK + 0.085, slot="plastic",
                        bev=0.002, seg=1))


def top_and_riser(p):
    # the worktop slab overhanging the pedestal front and both ends, tiled on top
    xs = (-HW, -0.400, 0.0, 0.400, HW)
    zs = (BACK, 0.0, FRONT)
    for i in range(4):
        for j in range(2):
            p.add("body", c.box(xs[i], xs[i + 1], TOP - 0.030, TOP, zs[j], zs[j + 1], slot="enamel", bev=0, seg=1))
    p.add("body", c.box(-HW, HW, TOP - 0.055, TOP - 0.030, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    # cable grommets: dark discs flush in the worktop near its back edge
    for x in (-0.550, -0.150, 0.250, 0.620):
        p.add("body", kit.cyl(0.032, TOP - 0.002, TOP + 0.001, (x, BACK + 0.130), "y", 18, slot="plastic", bev=0))
    # the riser shelf along the back, on end brackets and a centre divider
    p.add("body", c.box(-0.780, 0.780, RISER - 0.025, RISER, BACK, -0.150, slot="metal", bev=0.005, seg=2))
    p.add("body", c.box(-0.780, 0.780, RISER, RISER + 0.018, BACK, BACK + 0.030, slot="plastic", bev=0.002, seg=1))
    for x in (-0.740, 0.0, 0.740):
        p.add("body", c.box(x - 0.018, x + 0.018, TOP, RISER - 0.025, BACK + 0.010, -0.165, slot="metal",
                            bev=0.002, seg=1))
    # cable slots cut into the riser's front edge as dark insets, and clips under it
    for x in (-0.430, 0.430):
        p.add("body", c.box(x - 0.060, x + 0.060, RISER - 0.025, RISER - 0.008, -0.156, -0.148, slot="fabric",
                            bev=0.001, seg=1))
    for x in (-0.600, -0.200, 0.200, 0.600):
        p.add("body", c.box(x - 0.012, x + 0.012, RISER - 0.055, RISER - 0.025, -0.185, -0.165, slot="plastic",
                            bev=0.001, seg=1))
    # a strip light under the riser, a pale tube in a metal channel
    p.add("body", c.box(-0.500, 0.500, RISER - 0.045, RISER - 0.028, -0.175, -0.155, slot="metal",
                        bev=0.001, seg=1))
    p.add("body", kit.cyl(0.009, -0.470, 0.470, (RISER - 0.052, -0.165), "x", 12, slot="enamel", bev=0.001))


def logbook(p):
    # the duty logbook left open on the worktop, a pen across it
    cx, cz = -0.420, 0.140
    p.add("body", c.box(cx - 0.160, cx + 0.160, TOP, TOP + 0.012, cz - 0.110, cz + 0.110, slot="fabric",
                        bev=0.003, seg=1).rot("Y", 0.12, (cx, TOP, cz)))
    p.add("body", c.box(cx - 0.150, cx - 0.008, TOP + 0.012, TOP + 0.0145, cz - 0.100, cz + 0.100, slot="paper",
                        bev=0.0005, seg=1).rot("Y", 0.12, (cx, TOP, cz)))
    p.add("body", c.box(cx + 0.008, cx + 0.150, TOP + 0.012, TOP + 0.0145, cz - 0.100, cz + 0.100, slot="paper",
                        bev=0.0005, seg=1).rot("Y", 0.12, (cx, TOP, cz)))
    for i in range(4):
        line = c.box(cx - 0.130, cx - 0.030 - 0.010 * (i % 2), TOP + 0.0145, TOP + 0.0158, cz - 0.060 + i * 0.032,
                     cz - 0.050 + i * 0.032, slot="plastic", bev=0, seg=1)
        p.add("body", line.rot("Y", 0.12, (cx, TOP, cz)))
    pen = kit.cyl(0.006, cx - 0.120, cx + 0.120, (TOP + 0.020, cz + 0.010), "x", 10, slot="plastic", bev=0.001)
    p.add("body", pen.rot("Y", 0.5, (cx, TOP + 0.020, cz + 0.010)))
    # a blank enamel name plate standing on the riser at its right end
    p.add("body", c.box(0.560, 0.740, RISER, RISER + 0.085, -0.230, -0.215, slot="enamel", bev=0.003, seg=1))
    for x in (0.590, 0.710):
        p.add("body", c.box(x - 0.010, x + 0.010, RISER, RISER + 0.020, -0.255, -0.210, slot="metal",
                            bev=0.001, seg=1))
    p.add("body", c.box(0.585, 0.715, RISER + 0.030, RISER + 0.062, -0.215, -0.211, slot="plastic",
                        bev=0.001, seg=1))


def security_desk():
    p = c.Prop("security_desk", "security_desk")
    pedestal(p)
    knee_recess(p)
    top_and_riser(p)
    logbook(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"security_desk": security_desk}
