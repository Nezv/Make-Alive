"""The medication fridge (S107 batch 36), lootable: `medication_fridge_closed` and `medication_fridge_open`.
0.62 x 0.90 x 0.58 m.

The small under-counter glass-door fridge at the nurse station, flat backed against the wall: an enamel
case on feet with a top vent, wire shelves inside holding vial trays and bottles, and a single framed
glass door (dark grey panel in the grey slots) hinged on the right with a lock at its top. Closed, the
shelves are full (`clutter`); open, the door is back and the shelves are bare."""
import math

import common as c
from common import kit

W, H, D = 0.62, 0.90, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FOOT = 0.030
FACE = FRONT - 0.090               # the case front; the door lies on it
IX = 0.255                         # half the inside width
IY0, IY1 = 0.090, 0.790
IZ0 = BACK + 0.055
DOOR_Z0, DOOR_Z1 = FACE + 0.008, FRONT - 0.022
SHELVES = (0.315, 0.545)


def case(p):
    for x in (-0.240, 0.240):
        for z in (-0.220, 0.145):
            p.add("body", kit.cyl(0.022, 0.0, FOOT + 0.003, (x, z), "y", 12, slot="plastic", bev=0.002))
    e = dict(slot="enamel", bev=0.008, seg=2)
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, FOOT, H - 0.035, BACK, FACE, **e))
    p.add("body", c.box(-IX - 0.010, IX + 0.010, IY1, H - 0.022, BACK + 0.001, FACE - 0.001, **e))
    p.add("body", c.box(-IX - 0.010, IX + 0.010, FOOT + 0.001, IY0, BACK + 0.001, FACE - 0.001, **e))
    p.add("body", c.box(-IX, IX, IY0, IY1, BACK + 0.001, IZ0, slot="enamel", bev=0))
    # the top: a worktop lid board with vent slots towards the back
    p.add("body", c.box(-HW, HW, H - 0.035, H, BACK, FRONT - 0.030, slot="metal", bev=0.005, seg=2))
    for x in (-0.180, 0.0, 0.180):
        p.add("body", c.box(x - 0.055, x + 0.055, H - 0.041, H - 0.034, -0.210, -0.060, slot="plastic", bev=0.001, seg=1))
    # the kick vent low at the front, under the door
    p.add("body", c.box(-0.240, 0.240, 0.038, 0.082, FACE - 0.020, FACE + 0.004, slot="plastic", bev=0.002, seg=1))
    for x in (-0.180, -0.060, 0.060, 0.180):
        p.add("body", c.box(x - 0.035, x + 0.035, 0.050, 0.058, FACE + 0.004, FACE + 0.008, slot="metal", bev=0.001, seg=1))
    # wire shelves: a rim bar front and back with cross bars
    for y in SHELVES:
        for z in (IZ0 + 0.012, FACE - 0.028):
            p.add("body", kit.cyl(0.007, -IX, IX, (y, z), "x", 8, slot="metal", bev=0))
        for i in range(9):
            x = -0.225 + 0.056 * i
            p.add("body", kit.cyl(0.0045, IZ0, FACE - 0.028, (x, y + 0.004), "z", 6, slot="metal", bev=0))
    # the interior light, a small dome on the top lining
    p.add("body", kit.lathe([(IY1 - 0.012, 0.030), (IY1 - 0.002, 0.018)], (0.0, 0, -0.060), "y", 14,
                            slot="enamel", bev=0))
    # hinge knuckles on the right edge, on the door's axis, their radius just inside the stated width
    for y in (0.200, 0.480, 0.730):
        p.add("body", kit.lathe([(-0.040, 0.014), (0.040, 0.014)], (HW - 0.015, y, DOOR_Z0), "y", 10, slot="metal", bev=0))


def door(p):
    # the door slab behind the glass: frame stiles and rails, the dark glass panel between them
    zb, zf = DOOR_Z0, DOOR_Z1
    p.add("door", c.box(-HW + 0.035, HW - 0.035, 0.115, 0.765, zb + 0.010, zb + 0.018, slot="plastic", bev=0.001, seg=1))
    for x in (-HW, HW - 0.055):
        p.add("door", c.box(x, x + 0.055, FOOT + 0.010, H - 0.045, zb, zf, slot="enamel", bev=0.006, seg=2))
    for y in (FOOT + 0.010, H - 0.100):
        p.add("door", c.box(-HW, HW, y, y + 0.055, zb, zf, slot="enamel", bev=0.006, seg=2))
    # the rubber seal on the door's back: a frame of four bars round the window, the glass left open between them
    for a, b, ya, yb in ((-0.245, 0.245, 0.718, 0.750), (-0.245, 0.245, 0.130, 0.162),
                         (-0.245, -0.213, 0.130, 0.750), (0.213, 0.245, 0.130, 0.750)):
        p.add("door", c.box(a, b, ya, yb, zb - 0.010, zb + 0.002, slot="plastic", bev=0.001, seg=1))
    # hinge leaves on the back of the hanging stile
    for y in (0.200, 0.480, 0.730):
        p.add("door", c.box(HW - 0.045, HW - 0.006, y - 0.034, y + 0.034, zb - 0.002, zb + 0.004, slot="metal",
                            bev=0.0005, seg=1))
    # the vertical pull handle on the left, and the lock at the top of the door
    for y in (0.330, 0.580):
        p.add("door", kit.cyl(0.010, zf - 0.002, zf + 0.008, (-HW + 0.035, y), "z", 10, slot="metal", bev=0.001))
    p.add("door", kit.cyl(0.011, 0.325, 0.585, (-HW + 0.035, zf + 0.009), "y", 12, slot="metal", bev=0.001))
    p.add("door", kit.lathe([(zf - 0.001, 0.024), (zf + 0.004, 0.018)], (-HW + 0.080, 0.800, 0), "z", 14,
                            slot="plastic", bev=0))
    p.add("door", c.disc((-HW + 0.080, 0.800, zf + 0.0045), "+z", 0.007, 10, slot="enamel"))
    # a small blank plate in the top rail (no text)
    p.add("door", c.box(-0.050, 0.050, 0.812, 0.838, zf, zf + 0.004, slot="paper", bev=0.001, seg=1))


def contents(p):
    # vial trays on both wire shelves, bottles on the floor, boxes in the top corner and the door's racks are empty
    def bottle(x, y, z, h=0.150, r=0.030, slot="enamel"):
        p.add("clutter", kit.lathe([(y, r * 0.92), (y + 0.006, r), (y + h * 0.62, r), (y + h * 0.80, r * 0.45),
                                    (y + h * 0.93, r * 0.42), (y + h, r * 0.50)], (x, 0, z), "y", 14, slot=slot, bev=0))
    # top shelf: two vial trays
    for cx in (-0.135, 0.135):
        p.add("clutter", c.box(cx - 0.115, cx + 0.115, SHELVES[1] + 0.009, SHELVES[1] + 0.023, -0.140, 0.060, slot="plastic",
                               bev=0.002, seg=1))
        for ix in range(6):
            for iz in range(3):
                x, z = cx - 0.090 + ix * 0.036, -0.105 + iz * 0.055
                p.add("clutter", kit.cyl(0.011, SHELVES[1] + 0.023, SHELVES[1] + 0.062, (x, z), "y", 10, slot="enamel",
                                         bev=0.001))
                p.add("clutter", kit.cyl(0.012, SHELVES[1] + 0.062, SHELVES[1] + 0.071, (x, z), "y", 10, slot="plastic", bev=0))
    # middle shelf: upright bottles and a box of packs
    for x, z, slot in ((-0.190, 0.030, "enamel"), (-0.120, -0.070, "fabric"), (-0.050, 0.040, "enamel"),
                       (0.020, -0.060, "paper")):
        bottle(x, SHELVES[0] + 0.009, z, slot=slot)
    p.add("clutter", c.box(0.110, 0.235, SHELVES[0] + 0.009, SHELVES[0] + 0.130, -0.050, 0.075, slot="paper", bev=0.003))
    p.add("clutter", c.box(0.105, 0.240, SHELVES[0] + 0.125, SHELVES[0] + 0.140, -0.055, 0.080, slot="fabric", bev=0.002, seg=1))
    # floor: big bottles and a cold pack box
    for x, z, slot in ((-0.170, 0.020, "enamel"), (-0.080, -0.090, "fabric"), (0.010, 0.030, "enamel")):
        bottle(x, IY0, z, h=0.180, r=0.038, slot=slot)
    p.add("clutter", c.box(0.110, 0.240, IY0, IY0 + 0.145, -0.060, 0.070, slot="plastic", bev=0.004))
    p.add("clutter", c.box(0.105, 0.245, IY0 + 0.140, IY0 + 0.160, -0.065, 0.075, slot="enamel", bev=0.003, seg=1))


def medication_fridge(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"medication_fridge_{state}", "medication_fridge", state, f"medication_fridge_{other}", lootable=True)
    case(p)
    door(p)
    p.hinge("door", (HW - 0.015, 0.0, DOOR_Z0), math.radians(112) if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (-HW + 0.040, 0.460, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"medication_fridge_closed": lambda: medication_fridge("closed"),
            "medication_fridge_open": lambda: medication_fridge("open")}
