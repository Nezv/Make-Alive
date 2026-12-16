"""The pantry cabinet (S107 batch 43), lootable: `pantry_cabinet_closed` and `pantry_cabinet_open`. 1.20 x 2.00 x 0.55 m.

Against a wall in the military, residential and school kitchens: a wide larder cupboard on a plinth, four
panel doors (a pair above, a pair below the mid rail) with long vertical bar handles at the meeting edges,
a shallow cornice and vent slots high on the doors. Inside are shelves of jars, tins, cartons and sacks
(`clutter`); open, the doors are back and the shelves bare. Wider than the tall cabinet, enamel faced inside."""
import math

import common as c
from common import kit

W, H, D = 1.20, 2.00, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.195                       # the carcass front; the doors lie on it
DOOR_F = 0.230
HINGE_X, HINGE_Z = 0.568, 0.212
OPEN = math.radians(105)
Y0, Y1 = 0.100, 1.930
IX = 0.540
SHELVES = (0.520, 0.960, 1.400, 1.760)   # the lower shelves' tops (the floor is the bottom shelf)


def carcass(p):
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.012, 0.0), (0.012, 0.070), (0.018, 0.085),
                                                                    (0.020, Y0)], bev=0.0012))
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        for ya, yb in ((Y0, 0.970), (0.970, Y1)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, FACE, slot="wood", bev=0.001, seg=1))
        fx0, fx1 = sorted((s * (IX - 0.050), s * HW))
        p.add("body", c.box(fx0, fx1, Y0, Y1, FACE, FACE + 0.018, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, Y0, Y0 + 0.024, BACK + 0.010, FACE, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, Y1 - 0.024, Y1, BACK + 0.010, FACE, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, 0.950, 0.992, BACK + 0.010, FACE, slot="wood", bev=0.001, seg=1))   # mid rail depth
    # boarded back in vertical boards
    for i in range(6):
        x = -IX + i * (2 * IX / 6)
        p.add("body", c.box(x, x + 2 * IX / 6, Y0, Y1, BACK, BACK + 0.014, slot="wood", bev=0.001, seg=1))
    # shelves with a front lipping line
    for y in SHELVES:
        p.add("body", c.box(-IX + 0.004, IX - 0.004, y - 0.022, y, BACK + 0.016, FACE - 0.008, slot="enamel",
                            bev=0.001, seg=1))
        p.add("body", c.box(-IX + 0.004, IX - 0.004, y - 0.022, y - 0.018, FACE - 0.010, FACE - 0.006, slot="plastic",
                            bev=0, seg=1))
    # the cornice, stepped, proud of the doors at the top
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.018, Y1), (0.018, 1.948), (0.010, 1.960), (0.004, 1.980),
                                                (0.0, H)], bev=0.001))
    # hinge knuckles on the door axes, four doors' worth (two heights)
    for s in (-1, 1):
        for y in (0.310, 0.780, 1.240, 1.700):
            p.add("body", kit.lathe([(-0.045, 0.013), (0.045, 0.013)], (s * HINGE_X, y, HINGE_Z), "y", 10,
                                     slot="metal", bev=0))


def door(p, name, s, y0, y1):
    x0, x1 = sorted((s * 0.004, s * 0.556))
    zb, zf = FACE + 0.006, DOOR_F
    # the slab in two stacked panels separated at the mid height of this door
    mid = (y0 + y1) / 2
    for ya, yb in ((y0, mid - 0.030), (mid + 0.030, y1)):
        p.add(name, c.box(x0, x1, ya, yb, zb, zf, slot="wood", bev=0.0015, seg=1))
        # a raised field panel on the front, tiled by the slab's own joints
        p.add(name, c.box(x0 + 0.075, x1 - 0.075, ya + 0.075, yb - 0.075, zf - 0.001, zf + 0.006, slot="wood",
                          bev=0.001, seg=1))
    p.add(name, c.box(x0, x1, mid - 0.030, mid + 0.030, zb, zf - 0.002, slot="wood", bev=0.001, seg=1))
    # vent slots high on the upper doors only
    if y0 > 1.0:
        for i in range(3):
            yy = y1 - 0.150 - i * 0.045
            p.add(name, c.box(x0 + 0.140, x1 - 0.140, yy, yy + 0.018, zf - 0.001, zf + 0.004, slot="plastic",
                              bev=0.0008, seg=1))
    # hinge leaves on the back of the hanging stile
    for y in (y0 + 0.22, y1 - 0.22):
        a, b = sorted((s * 0.500, s * 0.552))
        p.add(name, c.box(a, b, y - 0.040, y + 0.040, zb - 0.002, zb + 0.002, slot="metal", bev=0.0005, seg=1))
    # a long vertical bar handle by the meeting edge
    hx = s * 0.048
    hy0, hy1 = mid - 0.160, mid + 0.160
    for y in (hy0, hy1):
        p.add(name, kit.cyl(0.010, zf - 0.002, zf + 0.020, (hx, y), "z", 12, slot="metal", bev=0.001))
    p.add(name, kit.cyl(0.012, hy0, hy1, (hx, zf + 0.021), "y", 12, slot="metal", bev=0.001))


def contents(p):
    def jar(x, y, z, r, h, slot="enamel"):
        p.add("clutter", kit.cyl(r, y, y + h * 0.80, (x, z), "y", 14, slot=slot, bev=0.001))
        p.add("clutter", kit.cyl(r * 1.03, y + h * 0.80, y + h, (x, z), "y", 14, slot="metal", bev=0.001))
        p.add("clutter", kit.cyl(r + 0.0012, y + h * 0.20, y + h * 0.55, (x, z), "y", 14, slot="paper", bev=0))

    # top shelf: storage jars in a row
    for i, x in enumerate((-0.420, -0.280, -0.140, 0.0, 0.140, 0.280, 0.420)):
        jar(x, 1.760, -0.060, 0.055, 0.150 + 0.020 * (i % 3), "enamel" if i % 2 else "fabric")
    # next: bottles and tins
    for i, x in enumerate((-0.430, -0.330, -0.230, -0.130, -0.030, 0.070, 0.170, 0.270, 0.370, 0.460)):
        jar(x, 1.400, -0.050, 0.038, 0.170 + 0.025 * (i % 3), "fabric" if i % 2 else "enamel")
    # next: cartons stacked and a row of tins
    for i, (x, h) in enumerate(((-0.400, 0.200), (-0.180, 0.240), (0.040, 0.200))):
        p.add("clutter", c.box(x, x + 0.180, 0.960, 0.960 + h, -0.140, 0.040, slot="paper" if i % 2 else "fabric",
                               bev=0.003, seg=1))
        p.add("clutter", c.box(x + 0.040, x + 0.140, 0.960 + h * 0.30, 0.960 + h * 0.68, 0.038, 0.042,
                               slot="fabric" if i % 2 else "paper", bev=0.001, seg=1))
    for i, x in enumerate((0.280, 0.370, 0.460)):
        jar(x, 0.960, -0.060, 0.040, 0.160, "metal")
    # the second shelf: sacks (soft boxes) and tins
    for i, cx in enumerate((-0.300, 0.050, 0.340)):
        sack = c.soft_box((0.300, 0.330, 0.260), 0.060, flat=(3, 2, 2), round_=2, slot="fabric" if i % 2 else "paper")
        p.add("clutter", sack.move(cx, 0.685 + 0.520 * 0, -0.060).rot("Y", 0.08 * (i - 1), (cx, 0.685, -0.060)))
    # the floor: a crate of bottles and big tins
    p.add("clutter", c.box(-0.460, -0.050, Y0 + 0.024, Y0 + 0.190, -0.140, 0.080, slot="wood", bev=0.002, seg=1))
    for ix in range(4):
        for iz in range(2):
            x, z = -0.410 + ix * 0.095, -0.090 + iz * 0.110
            p.add("clutter", kit.cyl(0.035, Y0 + 0.190, Y0 + 0.330, (x, z), "y", 12, slot="fabric", bev=0.001))
            p.add("clutter", kit.cyl(0.018, Y0 + 0.330, Y0 + 0.390, (x, z), "y", 10, slot="enamel", bev=0.001))
    for x in (0.120, 0.300, 0.450):
        jar(x, Y0 + 0.024, -0.040, 0.065, 0.230, "metal")


def pantry_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"pantry_cabinet_{state}", "pantry_cabinet", state, f"pantry_cabinet_{other}", lootable=True)
    carcass(p)
    for name, s, y0, y1 in (("door_lt", -1, 1.020, 1.905), ("door_rt", 1, 1.020, 1.905),
                            ("door_lb", -1, 0.130, 0.945), ("door_rb", 1, 0.130, 0.945)):
        door(p, name, s, y0, y1)
        swing = OPEN if s > 0 else -OPEN
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pantry_cabinet_closed": lambda: pantry_cabinet("closed"),
            "pantry_cabinet_open": lambda: pantry_cabinet("open")}
