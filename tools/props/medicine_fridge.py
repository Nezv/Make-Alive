"""The medicine fridge (S107 batch 36), lootable: `medicine_fridge_closed` and `medicine_fridge_open`.
0.75 x 1.85 x 0.68 m.

The tall pharmacy fridge, flat backed against the pharmacy wall: a solid enamel cabinet on feet, one tall
door hinged on the left with a long vertical handle, a temperature display panel high on the door and a
vented kick. Inside, four shelves carry medicine boxes, bottles and trays. Closed, the shelves are full
(`clutter`); open, the door is back and the shelves are bare."""
import math

import common as c
from common import kit

W, H, D = 0.75, 1.85, 0.68
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FOOT = 0.035
FACE = FRONT - 0.095               # the case front; the door lies on it
IX = 0.315                         # half the inside width
IY0, IY1 = 0.150, 1.720
IZ0 = BACK + 0.055
DOOR_Z0, DOOR_Z1 = FACE + 0.010, FRONT - 0.028
SHELVES = (0.450, 0.810, 1.170, 1.500)


def case(p):
    for x in (-0.300, 0.300):
        for z in (-0.260, 0.180):
            p.add("body", kit.lathe([(0.0, 0.020), (0.012, 0.024), (0.020, 0.016), (FOOT + 0.004, 0.016)],
                                    (x, 0, z), "y", 12, slot="plastic", bev=0))
    e = dict(slot="enamel", bev=0.010, seg=2)
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, FOOT, H - 0.020, BACK, FACE, **e))
    p.add("body", c.box(-IX - 0.012, IX + 0.012, IY1, H - 0.006, BACK + 0.001, FACE - 0.001, **e))
    p.add("body", c.box(-IX - 0.012, IX + 0.012, FOOT + 0.001, IY0, BACK + 0.001, FACE - 0.001, **e))
    p.add("body", c.box(-IX, IX, IY0, IY1, BACK + 0.001, IZ0, slot="enamel", bev=0))
    # the top cap, and the vent grille low at the front under the door
    p.add("body", c.box(-HW, HW, H - 0.020, H, BACK, FRONT - 0.035, slot="enamel", bev=0.008, seg=2))
    p.add("body", c.box(-0.310, 0.310, 0.045, 0.135, FACE - 0.015, FACE + 0.006, slot="plastic", bev=0.003, seg=1))
    for i in range(4):
        y = 0.058 + i * 0.020
        p.add("body", c.box(-0.280, 0.280, y, y + 0.009, FACE + 0.006, FACE + 0.010, slot="metal", bev=0.001, seg=1))
    # solid shelves with a raised front lip, and runners under each
    for y in SHELVES:
        p.add("body", c.box(-IX + 0.003, IX - 0.003, y - 0.014, y, IZ0 + 0.005, FACE - 0.015, slot="enamel", bev=0.002, seg=1))
        p.add("body", c.box(-IX + 0.003, IX - 0.003, y, y + 0.022, FACE - 0.027, FACE - 0.015, slot="enamel", bev=0.001, seg=1))
        for s in (-1, 1):
            x0, x1 = sorted((s * (IX - 0.014), s * IX))
            p.add("body", c.box(x0, x1, y - 0.034, y - 0.014, IZ0 + 0.020, FACE - 0.060, slot="metal", bev=0.001, seg=1))
    # the interior light dome and hinge knuckles on the left edge, on the door's axis
    p.add("body", kit.lathe([(IY1 - 0.014, 0.034), (IY1 - 0.002, 0.020)], (0.0, 0, -0.080), "y", 14, slot="enamel", bev=0))
    for y in (0.350, 0.950, 1.550):
        p.add("body", kit.lathe([(-0.045, 0.015), (0.045, 0.015)], (-HW + 0.016, y, DOOR_Z0), "y", 10, slot="metal", bev=0))


def door(p):
    zb, zf = DOOR_Z0, DOOR_Z1
    # the tall solid slab, with a shallow raised panel field on its front
    p.add("door", c.box(-HW, HW, FOOT + 0.012, H - 0.026, zb, zf, slot="enamel", bev=0.012, seg=2))
    # the seal on its back, as a frame standing off the slab
    p.add("door", c.frame_loft(-0.342, 0.342, 0.070, 1.800,
                               [(0.0, zb + 0.002), (0.0, FACE + 0.002), (0.020, FACE + 0.002), (0.020, zb + 0.002)],
                               slot="plastic"))
    # hinge leaves on the back of the hanging edge
    for y in (0.350, 0.950, 1.550):
        p.add("door", c.box(-HW + 0.006, -HW + 0.050, y - 0.038, y + 0.038, zb - 0.002, zb + 0.004, slot="metal",
                            bev=0.0005, seg=1))
    # the long vertical handle on the right, on two bosses, its bar just inside the stated depth
    for y in (0.720, 1.280):
        p.add("door", kit.cyl(0.012, zf - 0.002, zf + 0.010, (HW - 0.045, y), "z", 10, slot="metal", bev=0.001))
    p.add("door", kit.cyl(0.014, 0.700, 1.300, (HW - 0.045, zf + 0.011), "y", 12, slot="metal", bev=0.001))
    p.add("door", kit.cyl(0.016, 0.950, 1.050, (HW - 0.045, zf + 0.011), "y", 12, slot="plastic", bev=0.001))
    # the temperature display high on the door: a dark panel with three pale segments (no digits)
    p.add("door", c.box(0.120, 0.300, 1.640, 1.730, zf, zf + 0.008, slot="plastic", bev=0.002, seg=1))
    for dx in (0.160, 0.210, 0.260):
        p.add("door", c.box(dx - 0.014, dx + 0.014, 1.672, 1.698, zf + 0.008, zf + 0.011, slot="enamel", bev=0))
    # a status lamp beside the display and a blank maker plate below it
    p.add("door", kit.lathe([(zf, 0.018), (zf + 0.006, 0.013)], (0.060, 1.685, 0), "z", 12, slot="fabric", bev=0))
    p.add("door", c.box(-0.060, 0.150, 1.565, 1.610, zf, zf + 0.004, slot="metal", bev=0.001, seg=1))
    # door bins on the back, shallow shelves with lips
    for y in (0.350, 0.900):
        p.add("door", c.box(-0.260, 0.260, y, y + 0.012, FACE - 0.070, zb - 0.002, slot="enamel", bev=0.002, seg=1))
        p.add("door", c.box(-0.260, 0.260, y + 0.070, y + 0.082, FACE - 0.082, FACE - 0.070, slot="enamel", bev=0.002, seg=1))
        for x in (-0.260, 0.248):
            p.add("door", c.box(x, x + 0.012, y, y + 0.082, FACE - 0.082, zb - 0.002, slot="enamel", bev=0.002, seg=1))


def contents(p):
    def bottle(x, y, z, h=0.190, r=0.040, slot="enamel"):
        p.add("clutter", kit.lathe([(y, r * 0.92), (y + 0.008, r), (y + h * 0.62, r), (y + h * 0.80, r * 0.44),
                                    (y + h * 0.93, r * 0.41), (y + h, r * 0.50)], (x, 0, z), "y", 14, slot=slot, bev=0))
    def box_(x, y, z, w, h, d, slot="paper"):
        p.add("clutter", c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.003, seg=1))
    # top shelf: rows of boxes
    for x, w, h, slot in ((-0.230, 0.150, 0.190, "paper"), (-0.060, 0.170, 0.205, "enamel"), (0.120, 0.160, 0.180, "paper"),
                          (0.260, 0.110, 0.150, "fabric")):
        box_(x, SHELVES[3], -0.100, w, h, 0.200, slot)
    # third shelf: bottles in a row
    for i, x in enumerate((-0.250, -0.165, -0.080, 0.005, 0.090, 0.175, 0.260)):
        bottle(x, SHELVES[2], -0.120, h=0.225 + 0.020 * (i % 3), r=0.040, slot="enamel" if i % 2 else "fabric")
    # second shelf: a tray of vials on the left, stacked boxes on the right
    p.add("clutter", c.box(-0.300, -0.050, SHELVES[1], SHELVES[1] + 0.018, -0.180, 0.020, slot="plastic", bev=0.002))
    for ix in range(7):
        for iz in range(4):
            x, z = -0.278 + ix * 0.034, -0.150 + iz * 0.045
            p.add("clutter", kit.cyl(0.011, SHELVES[1] + 0.018, SHELVES[1] + 0.068, (x, z), "y", 10, slot="enamel", bev=0.001))
            p.add("clutter", kit.cyl(0.012, SHELVES[1] + 0.068, SHELVES[1] + 0.078, (x, z), "y", 10, slot="plastic", bev=0))
    for i, (w, h, slot) in enumerate(((0.240, 0.190, "paper"), (0.220, 0.130, "enamel"))):
        box_(0.170, SHELVES[1] + (0.190 if i == 1 else 0.0), -0.080, w, h, 0.200, slot)
    # first shelf and floor: larger bottles and boxes
    for x, z, slot in ((-0.240, -0.050, "enamel"), (-0.130, -0.160, "fabric"), (-0.020, -0.040, "enamel")):
        bottle(x, SHELVES[0], z, h=0.260, r=0.048, slot=slot)
    box_(0.180, SHELVES[0], -0.090, 0.240, 0.270, 0.220, "plastic")
    box_(0.180, SHELVES[0] + 0.265, -0.090, 0.220, 0.065, 0.200, "enamel")
    for x, slot in ((-0.200, "paper"), (0.000, "enamel")):
        box_(x, IY0, -0.100, 0.240, 0.220, 0.230, slot)
    # in the door bins (the door is shut when they are there)
    for x in (-0.180, -0.060, 0.060):
        bottle(x, 0.362, FACE - 0.045, h=0.200, r=0.032, slot="enamel")


def medicine_fridge(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"medicine_fridge_{state}", "medicine_fridge", state, f"medicine_fridge_{other}", lootable=True)
    case(p)
    door(p)
    p.hinge("door", (-HW + 0.016, 0.0, DOOR_Z0), -math.radians(108) if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (HW - 0.045, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"medicine_fridge_closed": lambda: medicine_fridge("closed"),
            "medicine_fridge_open": lambda: medicine_fridge("open")}
