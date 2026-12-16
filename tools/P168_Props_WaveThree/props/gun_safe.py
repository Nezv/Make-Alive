"""The gun safe (S107 batch 42), lootable: `gun_safe_closed` and `gun_safe_open`. 1.05 x 1.60 x 0.66 m.

Against a wall in the military weapons vault, flat backed: a heavy rectangular steel body on a recessed kick,
a thick door on three external barrel hinges at the right carrying an electronic keypad, a backup dial and a
lever handle, with pocket organisers on its inner face. Inside, rifles stand butt-down in a barrel rest on the
left and shelves with cases and cans fill the right. Shut, the rifles are in the rack (`clutter`); open, the
door is back and the safe bare. Wider than the office safe, with the keypad and lever instead of a spoke wheel."""
import math

import common as c
from common import kit

W, H, D = 1.05, 1.60, 0.66
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.240                       # the carcass front; the door lies on it
DOOR_F = 0.288                     # the door's front face
HINGE_X, HINGE_Z = 0.500, 0.262
OPEN = math.radians(105)
Y0, Y1 = 0.070, 1.530
DIV_X = 0.080                      # the divider between rifle rack (left) and shelves (right)
BANDS = ((0.070, 0.500), (0.500, 0.850), (0.850, 1.150), (1.150, 1.530))


def carcass(p):
    p.add("body", c.box(-0.470, 0.470, 0.0, Y0, BACK + 0.025, 0.170, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.470, s * HW))
        for ya, yb in BANDS:
            p.add("body", c.box(x0, x1, ya, yb, BACK, FACE, slot="metal", bev=0.003, seg=1))
        fx0, fx1 = sorted((s * 0.440, s * HW))
        p.add("body", c.box(fx0, fx1, Y0, Y1, FACE, FACE + 0.024, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.470, 0.470, Y0, Y0 + 0.022, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.470, 0.470, Y1 - 0.022, Y1, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    # the heavy top plate, proud of the sides, and a boarded back
    p.add("body", c.box(-HW, HW, Y1, H, BACK, FACE + 0.020, slot="metal", bev=0.004, seg=1))
    for i in range(5):
        x = -0.470 + i * 0.188
        for ya, yb in BANDS:
            p.add("body", c.box(x, x + 0.188, ya, yb, BACK, BACK + 0.016, slot="metal", bev=0.001, seg=1))
    # the divider and the right-hand shelves, with a small locking drawer under the top shelf
    p.add("body", c.box(DIV_X - 0.012, DIV_X + 0.012, Y0 + 0.022, Y1 - 0.022, BACK + 0.016, FACE - 0.006,
                        slot="metal", bev=0.002, seg=1))
    for y in (0.500, 0.850, 1.150):
        p.add("body", c.box(DIV_X + 0.014, 0.464, y - 0.018, y, BACK + 0.022, FACE - 0.006, slot="metal", bev=0.002,
                            seg=1))
    p.add("body", c.box(DIV_X + 0.030, 0.450, 1.280, 1.440, FACE - 0.110, FACE - 0.006, slot="plastic", bev=0.003,
                        seg=1))
    p.add("body", c.box(0.200, 0.330, 1.340, 1.380, FACE - 0.006, FACE + 0.004, slot="metal", bev=0.002, seg=1))
    # the rifle rack: a barrel rest rail near the top with dividers, and the butt shelf along the floor
    p.add("body", c.box(-0.460, DIV_X - 0.016, Y0 + 0.022, Y0 + 0.070, BACK + 0.016, FACE - 0.060, slot="plastic",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.460, DIV_X - 0.016, 1.360, 1.400, 0.020, 0.075, slot="metal", bev=0.002, seg=1))
    for x in (-0.330, -0.190, -0.050):
        p.add("body", c.box(x - 0.010, x + 0.010, 1.300, 1.400, 0.020, 0.075, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.460, DIV_X - 0.016, 1.100, 1.130, BACK + 0.016, 0.090, slot="metal", bev=0.002, seg=1))
    # external hinge barrels on the door's own axis, down the right front edge
    for y in (0.320, 0.850, 1.380):
        p.add("body", kit.cyl(0.024, y - 0.085, y + 0.085, (HINGE_X, HINGE_Z), "y", 14, slot="metal", bev=0.002))
        p.add("body", c.box(0.440, 0.500, y - 0.050, y + 0.050, FACE, FACE + 0.024, slot="metal", bev=0.001, seg=1))


def door(p):
    d = "door"
    x0, x1 = -0.490, 0.490
    y0, y1 = 0.080, 1.520
    # the slab in tiles, its rows split at the keypad and handle heights
    ys = (y0, 0.700, 0.800, 1.060, 1.160, 1.340, y1)
    xs = (-0.490, -0.200, 0.080, 0.490)
    for i in range(3):
        for j in range(len(ys) - 1):
            p.add(d, c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], FACE, DOOR_F, slot="metal", bev=0.001, seg=1))
    # a pressed border near the door's edge, and the blank maker's plate at the top
    for a, b, ya, yb in ((-0.430, -0.412, 0.140, 1.460), (0.412, 0.430, 0.140, 1.460),
                         (-0.430, 0.430, 0.140, 0.158), (-0.430, 0.430, 1.442, 1.460)):
        p.add(d, c.box(a, b, ya, yb, DOOR_F - 0.001, DOOR_F + 0.004, slot="plastic", bev=0.001, seg=1))
    p.add(d, c.box(-0.160, 0.160, 1.470, 1.518, DOOR_F - 0.001, DOOR_F + 0.004, slot="enamel", bev=0.001, seg=1))
    # the electronic keypad, upper right of centre: a dark panel with a 3x4 button grid and a slot
    kx0, kx1, ky0, ky1 = 0.180, 0.370, 1.190, 1.420
    p.add(d, c.box(kx0, kx1, ky0, ky1, DOOR_F - 0.002, DOOR_F + 0.016, slot="plastic", bev=0.003))
    for r in range(4):
        for cc in range(3):
            bx = kx0 + 0.048 + cc * 0.048
            by = ky1 - 0.045 - r * 0.050
            p.add(d, kit.cyl(0.011, DOOR_F + 0.014, DOOR_F + 0.022, (bx, by), "z", 10,
                             slot="enamel" if r == 3 and cc == 0 else "fabric", bev=0.001))
    p.add(d, c.box(kx0 + 0.030, kx1 - 0.030, ky0 + 0.018, ky0 + 0.034, DOOR_F + 0.014, DOOR_F + 0.020,
                   slot="fabric", bev=0.001, seg=1))
    # the backup dial under the keypad, with tick marks
    p.add(d, kit.cyl(0.052, DOOR_F - 0.002, DOOR_F + 0.030, (0.275, 1.050), "z", 20, slot="metal", bev=0.002))
    p.add(d, kit.cyl(0.014, DOOR_F + 0.028, DOOR_F + 0.038, (0.275, 1.050), "z", 12, slot="plastic", bev=0.001))
    # the lever handle: a hub low on the door and a horizontal bar grip pointing left from it
    p.add(d, kit.cyl(0.040, DOOR_F - 0.002, DOOR_F + 0.028, (0.300, 0.900), "z", 16, slot="plastic", bev=0.002))
    p.add(d, kit.cyl(0.015, 0.030, 0.310, (0.900, DOOR_F + 0.024), "x", 12, slot="metal", bev=0.001))
    p.add(d, kit.lathe([(0.0, 0.0), (0.006, 0.016), (0.020, 0.018), (0.026, 0.0)], (0.030, 0.900, DOOR_F + 0.024),
                      "x", 12, slot="plastic", bev=0))
    # hinge leaves on the back of the hanging edge, and the locking bolts on the opening edge
    for y in (0.320, 0.850, 1.380):
        p.add(d, c.box(0.440, 0.492, y - 0.050, y + 0.050, FACE - 0.004, FACE + 0.004, slot="metal", bev=0.001,
                       seg=1))
    for y in (0.320, 0.800, 1.280):
        p.add(d, kit.cyl(0.013, 0.170, FACE, (-0.460, y), "z", 10, slot="metal", bev=0.001))
    # the inner liner in bands, and three organiser pockets low on it
    for ya, yb in BANDS:
        p.add(d, c.box(x0 + 0.035, x1 - 0.035, ya, yb, FACE - 0.013, FACE - 0.001, slot="enamel", bev=0.001, seg=1))
    for i, cx in enumerate((-0.280, 0.0, 0.280)):
        p.add(d, c.box(cx - 0.110, cx + 0.110, 0.180, 0.420, FACE - 0.045, FACE - 0.015, slot="fabric", bev=0.003,
                       seg=1))
        p.add(d, c.box(cx - 0.110, cx + 0.110, 0.180, 0.205, FACE - 0.048, FACE - 0.042, slot="plastic", bev=0.001,
                       seg=1))
        if i < 2:
            p.add(d, c.box(cx + 0.070, cx + 0.095, 0.420, 0.520, FACE - 0.045, FACE - 0.020, slot="paper", bev=0.001,
                           seg=1))


def contents(p):
    # three rifles butt-down in the rack, barrels in the rest, stocks to the front
    for cx in (-0.400, -0.260, -0.120):
        stock = [(-0.020, 0.092), (0.070, 0.092), (0.055, 0.420), (0.008, 0.720), (-0.020, 0.720)]
        p.add("clutter", kit.prism(stock, cx - 0.020, cx + 0.020, slot="wood", bev=0.002, seg=1))
        p.add("clutter", kit.cyl(0.008, 0.640, 1.360, (cx, 0.005), "y", 10, slot="metal", bev=0.001))
        p.add("clutter", c.box(cx - 0.022, cx + 0.022, 0.720, 0.800, -0.005, 0.025, slot="metal", bev=0.002, seg=1))
        p.add("clutter", kit.cyl(0.014, -0.050, 0.010, (cx, 0.950), "z", 10, slot="plastic", bev=0.001))
    # cases and cans on the right shelves, a pistol case on the floor of the rack
    p.add("clutter", c.box(0.120, 0.430, 0.092, 0.210, -0.180, 0.080, slot="plastic", bev=0.004, seg=1))
    p.add("clutter", c.box(0.120, 0.430, 0.210, 0.228, -0.180, 0.080, slot="metal", bev=0.002, seg=1))
    for i, x in enumerate((0.140, 0.310)):
        p.add("clutter", c.box(x, x + 0.150, 0.500, 0.630 + 0.025 * i, -0.150, 0.050, slot="fabric" if i else "metal",
                               bev=0.003, seg=1))
        p.add("clutter", c.box(x, x + 0.150, 0.850, 0.965, -0.140, 0.040, slot="wood", bev=0.003, seg=1))
    p.add("clutter", c.box(0.130, 0.440, 1.150, 1.230, -0.160, 0.060, slot="enamel", bev=0.003, seg=1))
    p.add("clutter", c.box(-0.430, -0.150, 0.092, 0.190, -0.150, 0.020, slot="fabric", bev=0.004, seg=1))


def gun_safe(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"gun_safe_{state}", "gun_safe", state, f"gun_safe_{other}", lootable=True)
    carcass(p)
    door(p)
    p.hinge("door", (HINGE_X, 0.0, HINGE_Z), OPEN if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.040, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"gun_safe_closed": lambda: gun_safe("closed"),
            "gun_safe_open": lambda: gun_safe("open")}
