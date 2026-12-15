"""The glassware cabinet (S107 batch 47), lootable: `glassware_cabinet_closed` and `glassware_cabinet_open`.
1.20 x 1.00 x 0.34 m.

A wall-hung school-laboratory cabinet, flat backed so the origin is at its own bottom and the room lifts it:
an enamel carcass with two shelves and two framed glass doors (the dark panels are the glass, in the grey
slots) hinged at the outer edges. Closed, conical flasks, beakers, bottles and a test-tube rack stand on the
shelves (`clutter`); open, the doors are back and the shelves are bare. The wide conical flasks set it apart
from the bottle shelves of the `medical_cabinet`."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.00, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.105                       # the carcass front; the doors lie on it
DOOR_F = 0.165                     # the doors' front face
HINGE_X, HINGE_Z = 0.568, 0.132
OPEN = math.radians(105)
SHELVES = (0.360, 0.680)           # their tops; the floor shelf tops at 0.035
IX = 0.545                         # half the inside width


def carcass(p):
    for sx in (-1, 1):
        x0, x1 = sorted((sx * IX, sx * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FACE, slot="enamel", bev=0.004, seg=2))
        fx0, fx1 = sorted((sx * (IX - 0.024), sx * HW))
        p.add("body", c.box(fx0, fx1, 0.0, H, FACE, FACE + 0.012, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, H - 0.035, H, BACK + 0.001, FACE, slot="enamel", bev=0.003))
    p.add("body", c.box(-IX, IX, 0.0, 0.035, BACK + 0.001, FACE, slot="enamel", bev=0.003))
    p.add("body", c.box(-IX, IX, 0.035, H - 0.035, BACK, BACK + 0.016, slot="enamel", bev=0.001, seg=1))
    # pelmet and bottom rail framing the opening
    p.add("body", c.box(-IX, IX, H - 0.085, H - 0.035, FACE, FACE + 0.012, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-IX, IX, 0.035, 0.085, FACE, FACE + 0.012, slot="enamel", bev=0.002, seg=1))
    # the shelves: pale plates with a metal front lip, on pin pairs
    for y in SHELVES:
        p.add("body", c.box(-IX + 0.004, IX - 0.004, y - 0.018, y, BACK + 0.018, FACE - 0.008, slot="enamel",
                            bev=0.001, seg=1))
        p.add("body", c.box(-IX + 0.004, IX - 0.004, y - 0.018, y + 0.010, FACE - 0.016, FACE - 0.008,
                            slot="metal", bev=0.001, seg=1))
        for s in (-1, 1):
            x0, x1 = sorted((s * (IX - 0.014), s * IX))
            p.add("body", kit.cyl(0.004, x0, x1, (y - 0.004, 0.020), "x", 8, slot="metal", bev=0))
    # hinge knuckles on the doors' axes, and the centre meeting strip
    for sx in (-1, 1):
        for y in (0.220, 0.500, 0.780):
            p.add("body", kit.lathe([(-0.038, 0.013), (0.038, 0.013)], (sx * HINGE_X, y, HINGE_Z), "y", 10,
                                    slot="metal", bev=0))
    p.add("body", c.box(-0.018, 0.018, 0.085, H - 0.085, FACE, FACE + 0.010, slot="plastic", bev=0.001, seg=1))
    for sx in (-1, 1):
        for y in (0.060, H - 0.060):
            p.add("body", kit.lathe([(FACE + 0.010, 0.008), (FACE + 0.014, 0.005)], (sx * 0.570, y, 0), "z",
                                    10, slot="metal", bev=0))


def door(p, name, s):
    x0, x1 = sorted((s * 0.020, s * (HW - 0.007)))
    y0, y1 = 0.088, H - 0.088
    zb, zf = FACE + 0.004, DOOR_F
    # the glass: four dark tiles filling the door, their edges tucked behind the frame bars
    gx0, gx1 = x0 + 0.026, x1 - 0.026
    gy0, gy1 = y0 + 0.026, y1 - 0.026
    gxs = (gx0, (gx0 + gx1) / 2, gx1)
    gys = (gy0, (gy0 + gy1) / 2, gy1)
    for i in range(2):
        for j in range(2):
            p.add(name, c.box(gxs[i], gxs[i + 1], gys[j], gys[j + 1], zb + 0.007, zb + 0.013, slot="plastic",
                              bev=0, seg=1))
    # the frame: stiles and rails standing proud of the glass on the front face, with a mid rail
    stile = 0.052
    for a in (x0, x1 - stile):
        p.add(name, c.box(a, a + stile, y0, y1, zb, zf, slot="enamel", bev=0.003, seg=1))
    for a, b in ((y0, y0 + 0.056), (y1 - 0.056, y1)):
        p.add(name, c.box(x0, x1, a, b, zb, zf, slot="enamel", bev=0.003, seg=1))
    p.add(name, c.box(x0, x1, 0.482, 0.518, zb, zf, slot="enamel", bev=0.003, seg=1))
    # hinge leaves on the back of the hanging stile
    for y in (0.220, 0.500, 0.780):
        a, b = sorted((s * (HW - 0.058), s * (HW - 0.020)))
        p.add(name, c.box(a, b, y - 0.032, y + 0.032, zb - 0.003, zb + 0.002, slot="metal", bev=0.0005, seg=1))
    # the vertical pull handle by the meeting edge, on two bosses, its bar just inside the stated depth
    hx = s * 0.062
    for y in (0.390, 0.610):
        p.add(name, kit.cyl(0.009, zf - 0.002, zf + 0.004, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add(name, kit.cyl(0.011, 0.385, 0.615, (hx, zf - 0.009), "y", 12, slot="metal", bev=0.001))


def flask(x, y, z, h=0.190, r=0.058, slot="enamel"):
    return kit.lathe([(y, 0.0), (y, r * 0.92), (y + 0.004, r), (y + h * 0.52, r * 0.94),
                      (y + h * 0.66, r * 0.30), (y + h * 0.97, r * 0.28), (y + h, r * 0.34)],
                     (x, 0, z), "y", 16, slot=slot, bev=0)


def beaker(x, y, z, h=0.115, r=0.041, slot="enamel"):
    return [kit.lathe([(y, 0.0), (y, r * 0.80), (y + 0.005, r), (y + h * 0.88, r * 1.02),
                       (y + h, r * 0.97)], (x, 0, z), "y", 16, slot=slot, bev=0),
            kit.lathe([(y + h * 0.86, r * 0.93), (y + h * 0.94, r * 0.93)], (x, 0, z), "y", 16,
                      slot="plastic", bev=0)]


def bottle(x, y, z, h=0.165, r=0.040, slot="fabric"):
    return [kit.cyl(r, y, y + h * 0.72, (x, z), "y", 14, slot=slot, bev=0.001),
            kit.lathe([(y + h * 0.72, r), (y + h * 0.86, r * 0.42), (y + h * 0.96, r * 0.40)],
                      (x, 0, z), "y", 14, slot=slot, bev=0),
            kit.cyl(r * 0.46, y + h * 0.94, y + h, (x, z), "y", 12, slot="plastic", bev=0.001)]


def contents(p):
    # bottom shelf (top 0.035): four conical flasks alternating with beakers
    for i, x in enumerate((-0.430, -0.220, -0.010, 0.200, 0.410)):
        if i % 2 == 0:
            p.add("clutter", flask(x, 0.035, -0.020, 0.195 + 0.012 * (i % 3), 0.060,
                                   "enamel" if i == 2 else "paper"))
        else:
            p.add("clutter", *beaker(x, 0.035, -0.015, 0.125, 0.044, "paper"))
    # middle shelf: a row of reagent bottles with two flasks at the ends
    y = SHELVES[0]
    p.add("clutter", flask(-0.450, y, -0.020, 0.180, 0.056, "paper"))
    for i, x in enumerate((-0.310, -0.195, -0.080, 0.035, 0.150, 0.265)):
        p.add("clutter", *bottle(x, y, -0.020, 0.150 + 0.016 * (i % 3), 0.038,
                                 "fabric" if i % 2 else "enamel"))
    p.add("clutter", flask(0.420, y, -0.020, 0.185, 0.058, "enamel"))
    # top shelf: beakers and a test-tube rack with tubes
    y = SHELVES[1]
    for i, x in enumerate((-0.420, -0.300, -0.185)):
        p.add("clutter", *beaker(x, y, -0.020, 0.110 + 0.014 * i, 0.040, "enamel" if i % 2 else "paper"))
    p.add("clutter", c.box(-0.040, 0.190, y, y + 0.035, -0.055, 0.020, slot="wood", bev=0.002, seg=1))
    p.add("clutter", c.box(-0.040, 0.190, y + 0.055, y + 0.082, -0.055, 0.020, slot="wood", bev=0.002, seg=1))
    for i in range(6):
        x = -0.012 + i * 0.038
        p.add("clutter", kit.cyl(0.011, y + 0.018, y + 0.145, (x, -0.018), "y", 10, slot="enamel", bev=0.001))
        p.add("clutter", kit.cyl(0.0125, y + 0.018, y + 0.050, (x, -0.018), "y", 10, slot="fabric", bev=0))
    for i, x in enumerate((0.300, 0.415)):
        p.add("clutter", flask(x, y, -0.020, 0.160, 0.052, "paper" if i else "enamel"))


def glassware_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"glassware_cabinet_{state}", "glassware_cabinet", state,
               f"glassware_cabinet_{other}", lootable=True)
    carcass(p)
    for name, s, swing in (("door_l", -1, -OPEN), ("door_r", 1, OPEN)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.52, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"glassware_cabinet_closed": lambda: glassware_cabinet("closed"),
            "glassware_cabinet_open": lambda: glassware_cabinet("open")}
