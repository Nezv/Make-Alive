"""A countertop microwave (S107), lootable: `microwave_closed` and `microwave_open`. 0.50 x 0.30 x 0.40 m.

Origin at its own bottom: it sits on a worktop. An enamel case on four feet, a steel cavity with a turntable, a door
hinged on the left (its window an open frame, so the food shows), a control column on the right. The food is
`clutter`: there while shut, gone once looted."""
import math

import common as c
from common import kit

W, H, D = 0.50, 0.30, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FOOT = 0.012
FACE = FRONT - 0.046              # the case ends here; door and panel stand before it
CX0, CX1 = -0.222, 0.108          # the cavity
CY0, CY1 = 0.045, 0.265
DOOR_X0, DOOR_X1 = -0.247, 0.128
DOOR_Z0, DOOR_Z1 = FACE + 0.001, FACE + 0.026


def case(p):
    for x in (-0.205, 0.205):
        for z in (-0.155, 0.115):
            p.add("body", kit.cyl(0.018, 0.0, FOOT + 0.002, (x, z), "y", 12, slot="plastic", bev=0.001))
    e = dict(slot="enamel", bev=0.007, seg=2)
    p.add("body", c.box(-HW + 0.002, CX0, FOOT, H, BACK, FACE, **e))
    p.add("body", c.box(CX1, HW, FOOT, H, BACK, FACE, **e))
    p.add("body", c.box(CX0 - 0.008, CX1 + 0.008, CY1, H - 0.0005, BACK + 0.001, FACE - 0.0005, **e))
    p.add("body", c.box(CX0 - 0.008, CX1 + 0.008, FOOT + 0.0005, CY0, BACK + 0.001, FACE - 0.0005, **e))
    p.add("body", c.box(CX0, CX1, CY0, CY1, BACK + 0.001, BACK + 0.040, slot="metal", bev=0))
    # the turntable on its hub
    mid = ((CX0 + CX1) / 2, 0.0, 0.0)
    p.add("body", kit.lathe([(CY0, 0.030), (CY0 + 0.012, 0.028)], mid, "y", 16, slot="plastic", bev=0))
    p.add("body", kit.lathe([(CY0 + 0.012, 0.128), (CY0 + 0.022, 0.138)], mid, "y", 32, slot="metal", bev=0.001))
    # vents on the left side
    for i in range(6):
        z = -0.150 + 0.026 * i
        p.add("body", c.box(-HW, -HW + 0.004, 0.090, 0.200, z, z + 0.011, slot="plastic", bev=0.001, seg=1))
    # the control column
    p.add("body", c.box(0.131, 0.247, 0.018, 0.294, FACE, FACE + 0.022, slot="enamel", bev=0.005))
    p.add("body", c.box(0.145, 0.234, 0.232, 0.272, FACE + 0.020, FACE + 0.025, slot="plastic", bev=0.001))
    for y in (0.180, 0.105):
        p.add("body", kit.lathe([(FACE + 0.020, 0.030), (FACE + 0.025, 0.029), (FACE + 0.027, 0.024),
                                 (FACE + 0.037, 0.022)], (0.189, y, 0.0), "z", 20, slot="metal", bev=0.001))
        p.add("body", c.box(0.185, 0.193, y - 0.020, y + 0.020, FACE + 0.036, FACE + 0.040, slot="plastic", bev=0.001))
    p.add("body", c.box(0.150, 0.228, 0.032, 0.058, FACE + 0.020, FACE + 0.031, slot="metal", bev=0.004))


def door(p):
    y0, y1 = 0.018, 0.294
    wx0, wx1, wy0, wy1 = -0.208, 0.062, 0.060, 0.250
    z0, z1 = DOOR_Z0, DOOR_Z1
    for box in ((DOOR_X0, wx0, y0, y1), (wx1, DOOR_X1, y0, y1), (wx0, wx1, y0, wy0), (wx0, wx1, wy1, y1)):
        p.add("door", c.box(*box, z0, z1 - 0.002, slot="enamel", bev=0.001, seg=1))
    p.add("door", c.frame_loft(wx0 - 0.022, wx1 + 0.022, wy0 - 0.022, wy1 + 0.022,
                               [(0.0, z1 - 0.004), (0.004, z1 + 0.002), (0.020, z1 + 0.002), (0.024, z1 - 0.004)],
                               slot="plastic"))
    for y in (0.072, 0.228):
        p.add("door", c.box(0.092, 0.110, y - 0.009, y + 0.009, z1 - 0.004, z1 + 0.010, slot="metal", bev=0.002))
    p.add("door", kit.cyl(0.008, 0.058, 0.242, (0.101, z1 + 0.0115), "y", 12, slot="metal", bev=0.002))


def food(p):
    top = CY0 + 0.022
    # a covered dish and a mug
    at = (-0.085, 0.0, 0.010)
    p.add("clutter", kit.lathe([(top, 0.050), (top + 0.045, 0.078), (top + 0.052, 0.080)], at, "y", 24,
                               slot="paper", bev=0.002))
    p.add("clutter", kit.lathe([(top + 0.052, 0.076), (top + 0.072, 0.060), (top + 0.080, 0.022),
                                (top + 0.094, 0.018)], at, "y", 24, slot="fabric", bev=0.002))
    at = (0.040, 0.0, -0.020)
    p.add("clutter", kit.lathe([(top, 0.034), (top + 0.095, 0.037)], at, "y", 18, slot="enamel", bev=0.003))
    p.add("clutter", c.tube([(0.072, top + 0.075, -0.020), (0.095, top + 0.065, -0.020), (0.095, top + 0.040, -0.020),
                             (0.072, top + 0.028, -0.020)], 0.006, 6, closed=False, slot="enamel"))


def microwave(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"microwave_{state}", "microwave", state, f"microwave_{other}", lootable=True)
    case(p)
    door(p)
    p.hinge("door", (DOOR_X0, 0.0, DOOR_Z0), -math.radians(108) if state == "open" else 0.0)
    if state == "closed":
        food(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (-0.060, 0.155, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"microwave_closed": lambda: microwave("closed"), "microwave_open": lambda: microwave("open")}
