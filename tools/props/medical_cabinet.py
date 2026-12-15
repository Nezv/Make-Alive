"""The medical cabinet (S107 batch 36), lootable: `medical_cabinet_closed` and `medical_cabinet_open`.
1.00 x 0.90 x 0.28 m.

A wall-hung supply cabinet for the exam, triage, first-aid and military rooms, flat backed so the origin is
at its own bottom and the room lifts it. An enamel carcass with two shelves, and two framed glass doors
(the dark grey panels are the glass, in the grey slots) hinged at the outer edges. Closed, bottles, boxes
and packs stand on the shelves (`clutter`); open, the doors are back and the shelves are bare."""
import math

import common as c
from common import kit

W, H, D = 1.00, 0.90, 0.28
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.085                       # the carcass front; the doors lie on it
DOOR_F = 0.122                     # the doors' front face
HINGE_X, HINGE_Z = 0.468, 0.105
OPEN = math.radians(108)
SHELVES = (0.315, 0.595)           # their tops
IX = 0.445                         # half the inside width


def carcass(p):
    # sides, top, bottom and back, all enamel, standing on the origin (the room lifts the whole cabinet)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * IX, sx * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FACE, slot="enamel", bev=0.004, seg=2))
        # the face frame strip down the front of each side
        fx0, fx1 = sorted((sx * (IX - 0.020), sx * HW))
        p.add("body", c.box(fx0, fx1, 0.0, H, FACE, FACE + 0.012, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, H - 0.030, H, BACK + 0.001, FACE, slot="enamel", bev=0.003))
    p.add("body", c.box(-IX, IX, 0.0, 0.030, BACK + 0.001, FACE, slot="enamel", bev=0.003))
    p.add("body", c.box(-IX, IX, 0.030, H - 0.030, BACK, BACK + 0.014, slot="enamel", bev=0.001, seg=1))
    # a pelmet across the top front and a rail across the bottom front, framing the opening
    p.add("body", c.box(-IX, IX, H - 0.075, H - 0.030, FACE, FACE + 0.012, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-IX, IX, 0.030, 0.075, FACE, FACE + 0.012, slot="enamel", bev=0.002, seg=1))
    # the shelves, enamel plates with a metal front lip
    for y in SHELVES:
        p.add("body", c.box(-IX + 0.004, IX - 0.004, y - 0.016, y, BACK + 0.016, FACE - 0.006, slot="enamel",
                            bev=0.001, seg=1))
        p.add("body", c.box(-IX + 0.004, IX - 0.004, y - 0.016, y + 0.008, FACE - 0.014, FACE - 0.006, slot="metal",
                            bev=0.001, seg=1))
    # hinge knuckles on the doors' axes at both outer edges
    for sx in (-1, 1):
        for y in (0.200, 0.450, 0.700):
            p.add("body", kit.lathe([(-0.038, 0.013), (0.038, 0.013)], (sx * HINGE_X, y, HINGE_Z), "y", 10,
                                    slot="metal", bev=0))
    # the centre meeting strip the doors close against
    p.add("body", c.box(-0.016, 0.016, 0.075, H - 0.075, FACE, FACE + 0.010, slot="plastic", bev=0.001, seg=1))
    # fixing screws in the top corners of the face frame
    for sx in (-1, 1):
        for y in (0.055, H - 0.055):
            p.add("body", kit.lathe([(FACE + 0.010, 0.008), (FACE + 0.014, 0.005)], (sx * 0.470, y, 0), "z", 10,
                                    slot="metal", bev=0))


def door(p, name, s):
    x0, x1 = sorted((s * 0.018, s * (HW - 0.006)))
    y0, y1 = 0.078, H - 0.078
    zb, zf = FACE + 0.004, DOOR_F
    # the glass: a dark panel filling the door, its edges tucked behind the frame bars
    p.add(name, c.box(x0 + 0.020, x1 - 0.020, y0 + 0.020, y1 - 0.020, zb + 0.006, zb + 0.012, slot="plastic",
                      bev=0.001, seg=1))
    # the frame: stiles and rails standing proud of the glass on the front face
    stile = 0.048
    for a in (x0, x1 - stile):
        p.add(name, c.box(a, a + stile, y0, y1, zb, zf, slot="enamel", bev=0.003, seg=1))
    for a, b in ((y0, y0 + 0.052), (y1 - 0.052, y1)):
        p.add(name, c.box(x0, x1, a, b, zb, zf, slot="enamel", bev=0.003, seg=1))
    # a mid rail across each door, the glass in two lights
    p.add(name, c.box(x0, x1, 0.438, 0.486, zb, zf, slot="enamel", bev=0.003, seg=1))
    # hinge leaves on the back of the hanging stile
    for y in (0.200, 0.450, 0.700):
        a, b = sorted((s * (HW - 0.050), s * (HW - 0.014)))
        p.add(name, c.box(a, b, y - 0.032, y + 0.032, zb - 0.003, zb + 0.002, slot="metal", bev=0.0005, seg=1))
    # the vertical pull handle by the meeting edge, on two bosses, its bar just inside the stated depth
    hx = s * 0.055
    for y in (0.360, 0.560):
        p.add(name, kit.cyl(0.009, zf - 0.002, zf + 0.006, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add(name, kit.cyl(0.011, 0.355, 0.565, (hx, zf + 0.007), "y", 12, slot="metal", bev=0.001))
    # the blank label plate on the mid rail
    p.add(name, c.box(s * 0.240 - 0.070, s * 0.240 + 0.070, 0.448, 0.476, zf, zf + 0.003, slot="paper", bev=0.001, seg=1))


def contents(p):
    # bottles and jars in a row on the top shelf, boxes and packs below, a tray of vials on the floor shelf
    def bottle(x, y, z, h, r, slot):
        p.add("clutter", kit.cyl(r, y, y + h * 0.78, (x, z), "y", 12, slot=slot, bev=0.001))
        p.add("clutter", kit.cyl(r * 0.52, y + h * 0.78, y + h, (x, z), "y", 12, slot="enamel", bev=0.001))
        p.add("clutter", kit.cyl(r + 0.0012, y + h * 0.22, y + h * 0.52, (x, z), "y", 12, slot="paper", bev=0))
    for i, x in enumerate((-0.360, -0.265, -0.170, -0.075, 0.020, 0.115, 0.210, 0.305, 0.390)):
        bottle(x, SHELVES[1], -0.075, 0.145 + 0.018 * (i % 3), 0.033, "enamel" if i % 2 else "fabric")
    for i, (x, w, h) in enumerate(((-0.360, 0.170, 0.185), (-0.150, 0.190, 0.150), (0.070, 0.170, 0.200), (0.300, 0.160, 0.165))):
        p.add("clutter", c.box(x, x + w, SHELVES[0], SHELVES[0] + h, -0.110, 0.035, slot="paper" if i % 2 else "enamel",
                               bev=0.003, seg=1))
    for i in range(3):
        y = 0.032 + i * 0.052
        p.add("clutter", c.box(-0.380, 0.380, y, y + 0.044, -0.105, 0.030, slot="fabric" if i % 2 else "paper",
                               bev=0.003, seg=1))
    # the vial tray on the right of the floor, low vials in two rows
    p.add("clutter", c.box(0.180, 0.410, 0.030, 0.046, -0.010, 0.070, slot="plastic", bev=0.002))
    for ix in range(6):
        for iz in range(2):
            x, z = 0.200 + ix * 0.036, 0.012 + iz * 0.038
            p.add("clutter", kit.cyl(0.011, 0.046, 0.092, (x, z), "y", 10, slot="enamel", bev=0.001))
            p.add("clutter", kit.cyl(0.012, 0.092, 0.101, (x, z), "y", 10, slot="plastic", bev=0))


def medical_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"medical_cabinet_{state}", "medical_cabinet", state, f"medical_cabinet_{other}", lootable=True)
    carcass(p)
    for name, s, swing in (("door_l", -1, -OPEN), ("door_r", 1, OPEN)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.46, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"medical_cabinet_closed": lambda: medical_cabinet("closed"),
            "medical_cabinet_open": lambda: medical_cabinet("open")}
