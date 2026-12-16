"""The thermal receipt printer (S107 batch 54), not lootable: `receipt_printer`. 0.164 x 0.26 x 0.19 m.

Its origin is at its own bottom: it stands on the checkout or service counter. A tall narrow thermal
printer: a stepped case with a tear-off cutter at the top front, a curled paper receipt coming out of the
top slot and flopping forward, a feed button and status lamp on the front shoulder, and vent slots in the
left cheek. The wide flat `ticket_printer` and the wedge `label_printer` are its neighbours in the
catalogue; this one is narrow and upright, and the paper leaves upward."""
import math

import common as c
from common import kit

W, H, D = 0.164, 0.26, 0.19
HW, BACK, FRONT = W / 2, -D / 2, D / 2
COLS = (-0.080, -0.027, 0.027, 0.080)    # tile columns every tier shares (the case itself is 0.160 wide)


def case(p):
    for x in (-0.062, 0.062):
        for z in (-0.072, 0.072):
            p.add("body", kit.cyl(0.014, 0.0, 0.010, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the lower case, tiled front and back on the shared columns
    for sz in (-1, 1):
        z0, z1 = (0.082, FRONT - 0.006) if sz > 0 else (BACK + 0.006, -0.082)
        for i in range(3):
            for y0, y1 in ((0.010, 0.064), (0.064, 0.120)):
                p.add("body", c.box(COLS[i], COLS[i + 1], y0, y1, z0, z1, slot="enamel", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.074, s * 0.080))
        p.add("body", c.box(x0, x1, 0.010, 0.120, -0.082, 0.082, slot="enamel", bev=0.002, seg=1))
    # the plinth seam round the foot of the case: four strips butted at the corners, proud of the panels
    p.add("body", c.box(-0.080, 0.080, 0.010, 0.022, FRONT - 0.010, FRONT - 0.002, slot="plastic", bev=0.001,
                        seg=1))
    p.add("body", c.box(-0.080, 0.080, 0.010, 0.022, BACK + 0.002, BACK + 0.010, slot="plastic", bev=0.001,
                        seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.074, s * 0.080))
        p.add("body", c.box(x0, x1, 0.010, 0.022, BACK + 0.010, FRONT - 0.010, slot="plastic", bev=0.001, seg=1))
    # the seam between lower case and shoulder, split on the tile columns
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.116, 0.122, FRONT - 0.008, FRONT - 0.003, slot="plastic",
                            bev=0, seg=1))
    # vent slots in the left cheek
    for i in range(3):
        z = -0.045 + i * 0.040
        p.add("body", c.box(-0.081, -0.077, 0.052, 0.066, z, z + 0.018, slot="plastic", bev=0, seg=1))


def shoulder(p):
    # the narrower upper case carrying the exit slot, its front face stepped back from the lower case
    zf = 0.062
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.120, 0.148, -0.082, zf, slot="enamel", bev=0.001, seg=1))
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.148, 0.176, -0.082, zf - 0.010, slot="enamel", bev=0.001,
                            seg=1))
    # the top lid over the back two thirds, on the same columns, with its hinge line at the back
    for i in range(3):
        for z0, z1 in ((-0.082, -0.010), (-0.010, 0.052)):
            p.add("body", c.box(COLS[i], COLS[i + 1], 0.176, 0.186, z0, z1, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-HW + 0.006, HW - 0.006, 0.178, 0.184, BACK + 0.004, BACK + 0.012, slot="fabric", bev=0,
                        seg=1))
    # the dark exit slot in the top front edge and the cutter bar in front of it
    p.add("body", c.box(-0.042, 0.042, 0.176, 0.188, 0.030, 0.058, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.042, 0.042, 0.186, 0.190, 0.052, 0.060, slot="metal", bev=0.0008, seg=1))
    # feed button and status lamp on the front face of the shoulder, right of the slot line
    p.add("body", kit.cyl(0.009, zf - 0.006, zf + 0.002, (0.058, 0.158), "z", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.0045, zf - 0.006, zf + 0.002, (0.058, 0.132), "z", 10, slot="enamel", bev=0))
    # drawer kick connector low on the back face
    p.add("body", c.box(-0.030, 0.030, 0.045, 0.075, BACK + 0.002, BACK + 0.006, slot="plastic", bev=0.001, seg=1))


def receipt(p):
    # the paper strip leaving the slot: short segments stepped along a tight arc (each centre on the arc,
    # each segment turned to the arc's tangent there), rising out of the slot and curling forward and down
    step = 0.012
    phases = (0.0, 0.0, 0.55, 1.10, 1.65, 2.20, 2.75, math.pi, math.pi, math.pi)
    y, z = 0.186, 0.040
    centres = []
    for phi in phases:
        cy, cz = y + math.cos(phi) * step / 2, z + math.sin(phi) * step / 2
        centres.append((cy, cz, phi))
        y, z = y + math.cos(phi) * step, z + math.sin(phi) * step
    for cy, cz, phi in centres:
        seg = c.box(-0.036, 0.036, cy - 0.0075, cy + 0.0075, cz - 0.0011, cz + 0.0011, slot="paper", bev=0,
                    seg=1)
        p.add("body", seg.rot("X", phi, (0.0, cy, cz)))
    # faint print lines on the last two segments, on the paper's outer face, carried round with each segment
    for i, (cy, cz, phi) in enumerate(centres[-2:]):
        line = c.box(-0.026, 0.016 - 0.006 * i, cy - 0.0013, cy + 0.0013, cz - 0.0022, cz - 0.0011,
                     slot="fabric", bev=0, seg=1)
        p.add("body", line.rot("X", phi, (0.0, cy, cz)))


def receipt_printer():
    p = c.Prop("receipt_printer", "receipt_printer")
    case(p)
    shoulder(p)
    receipt(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.14, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"receipt_printer": receipt_printer}
