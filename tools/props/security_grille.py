"""The security grille (S107 batch 44), not lootable: `security_grille`. 1.30 x 1.50 x 0.098 m.

It hangs over a service opening in the military issue counter: the origin is
at its own bottom, flat backed against the wall, and the room lifts it. A
heavy angle-iron frame bolted at the corners, round vertical bars welded
between two horizontal tie bars, corner gussets on the back and four short
stand-off feet. The barred panel reads at a glance beside the glazed
`service_window` it guards."""
import math

import common as c
from common import kit

W, H, D = 1.30, 1.50, 0.098
HW, BACK, FRONT = W / 2, -D / 2, D / 2
IX, IY0, IY1 = 0.575, 0.075, 1.425     # the barred opening inside the frame
BAR_Z = 0.0
FF = 0.044                          # the frame's front face; bolt heads reach past it to FRONT


def grille(p):
    # the frame: two stiles and two rails of angle iron, full depth
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FF, slot="metal", bev=0.003, seg=1))
    for ya, yb in ((0.0, IY0), (IY1, H)):
        p.add("body", c.box(-HW, HW, ya, yb, BACK, FF, slot="metal", bev=0.003, seg=1))
    # a second inner lip round the opening, standing proud at the front
    for s in (-1, 1):
        x0, x1 = sorted((s * (IX - 0.018), s * IX))
        p.add("body", c.box(x0, x1, IY0, IY1, BAR_Z - 0.010, FF, slot="metal", bev=0.001, seg=1))
    for ya, yb in ((IY0, IY0 + 0.018), (IY1 - 0.018, IY1)):
        p.add("body", c.box(-IX, IX, ya, yb, BAR_Z - 0.010, FF, slot="metal", bev=0.001, seg=1))
    # round vertical bars across the opening, ends welded into the frame
    n = 11
    for i in range(n):
        x = -IX + 2 * IX * i / (n - 1) if n > 1 else 0.0
        p.add("body", kit.cyl(0.011, IY0 - 0.020, IY1 + 0.020, (x, BAR_Z), "y", 10,
                              slot="metal", bev=0.0005))
    # two horizontal tie bars across the bars' front, and a heavier lock bar at mid height
    for y in (0.500, 1.000):
        p.add("body", c.box(-IX, IX, y - 0.016, y + 0.016, BAR_Z + 0.006, BAR_Z + 0.024,
                            slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, 0.730, 0.770, BAR_Z + 0.006, BAR_Z + 0.022, slot="plastic",
                        bev=0.001, seg=1))
    # bolt heads down both stiles' front faces
    for s in (-1, 1):
        for y in (0.120, 0.500, 0.750, 1.000, 1.380):
            p.add("body", kit.cyl(0.013, FF - 0.004, FRONT, (s * (IX + 0.038), y), "z", 6,
                                  slot="plastic", bev=0))
    # corner gusset plates on the back, and the stand-off feet that hold it off the wall
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (IX - 0.010), (0.140 if sy < 0 else H - 0.140)
            p.add("body", c.box(min(cx - 0.060, cx + 0.060), max(cx - 0.060, cx + 0.060),
                                cy - 0.080, cy + 0.080, BACK, BACK + 0.010, slot="metal",
                                bev=0.001, seg=1))
            p.add("body", kit.cyl(0.018, BACK, BACK + 0.028, (sx * (IX + 0.035), cy), "z", 12,
                                  slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.009, BACK, BACK + 0.005, (sx * (IX + 0.035), cy), "z", 10,
                                  slot="plastic", bev=0))
    # diagonal braces across the back corners, flat bars in the frame's plane
    for sx, sy in ((-1, -1), (1, 1)):
        x0, y0 = sx * 0.480, (0.090 if sy < 0 else H - 0.090)
        bar = c.box(x0 - 0.100, x0 + 0.100, y0 - 0.016, y0 + 0.016, BACK + 0.004, BACK + 0.012,
                    slot="metal", bev=0.001, seg=1)
        p.add("body", bar.rot("Z", sx * sy * math.radians(38), (x0, y0, BACK + 0.008)))
        p.add("body", kit.cyl(0.010, BACK + 0.010, BACK + 0.016, (x0, y0), "z", 10,
                              slot="plastic", bev=0))


def security_grille():
    p = c.Prop("security_grille", "security_grille")
    grille(p)
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.40)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"security_grille": security_grille}
