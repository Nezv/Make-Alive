"""The kitchen wall cupboard (S107), lootable: `kitchen_wall_closed` and `kitchen_wall_open`. 1.20 x 0.70 x 0.35 m.

It hangs on a wall: the origin is at its own bottom, the room lifts it. A light rail, a carcass with a boarded back, a
middle upright and one shelf, two frame-and-panel doors hinged on the outer edges, and a cornice."""
import math

import common as c
from common import kit

W, H, D = 1.20, 0.70, 0.35
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SIDE_O, SIDE_I = 0.590, 0.570
Y0, Y1 = 0.030, 0.660                 # the carcass between the light rail and the cornice
FLOOR, CEIL = Y0 + 0.020, Y1 - 0.020
SHELF_Y, SHELF_T = 0.340, 0.018
FACE = 0.135                          # the carcass front; the doors lie on it
DOOR0, DOOR1 = 0.137, 0.155
DOOR_Y0, DOOR_Y1 = 0.034, 0.656
HINGE_X = SIDE_O
OPEN = math.radians(103)


def carcass(p):
    p.add("body", c.plan_loft(HW, BACK, FRONT - 0.012, [(0.014, 0.0), (0.006, 0.004), (0.006, 0.020), (0.010, Y0)],
                              bev=0.0008))
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE))
    p.add("body", c.box(-SIDE_I, SIDE_I, Y0, FLOOR, BACK + 0.008, FACE))
    p.add("body", c.box(-SIDE_I, SIDE_I, CEIL, Y1, BACK + 0.008, FACE))
    p.add("body", c.box(-0.010, 0.010, FLOOR, CEIL, BACK + 0.008, FACE))
    n = 10
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.010, s * SIDE_I))
        p.add("body", c.box(x0, x1, SHELF_Y, SHELF_Y + SHELF_T, BACK + 0.008, 0.115, bev=0.003, seg=1))
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.022, Y1), (0.018, Y1 + 0.006), (0.010, Y1 + 0.012),
                                                (0.002, Y1 + 0.024), (0.0, Y1 + 0.030), (0.0, H - 0.003), (0.003, H)],
                              bev=0.0008))
    for s in (-1, 1):
        for y in (0.130, 0.560):
            p.add("body", kit.lathe([(-0.030, 0.0), (-0.027, 0.0048), (0.027, 0.0048), (0.030, 0.0)],
                                    (s * (HINGE_X + 0.0045), y, DOOR1 - 0.006), "y", 10, slot="metal", bev=0))


def door(p, name, s):
    x0, x1 = sorted((s * 0.0015, s * HINGE_X))
    p.add(name, c.frame_loft(x0, x1, DOOR_Y0, DOOR_Y1,
                             [(0.0, DOOR0), (0.0, DOOR1), (0.052, DOOR1), (0.064, DOOR1 - 0.009), (0.064, DOOR0)],
                             bev=0.0015))
    p.add(name, c.frame_loft(x0 + 0.060, x1 - 0.060, DOOR_Y0 + 0.060, DOOR_Y1 - 0.060,
                             [(0.0, DOOR0 + 0.001), (0.0, DOOR0 + 0.007), (0.016, DOOR0 + 0.007),
                              (0.034, DOOR0 + 0.015)], cap=True, bev=0.0008))
    # a bar handle by the meeting edge, low, where a hand reaches it from below
    hx = s * 0.032
    for y in (0.100, 0.190):
        p.add(name, kit.cyl(0.0055, DOOR1 - 0.001, DOOR1 + 0.014, (hx, y), "z", 10, slot="metal", bev=0))
    p.add(name, kit.cyl(0.0060, 0.088, 0.202, (hx, DOOR1 + 0.0135), "y", 10, slot="metal", bev=0.0015))


def plates(p, x, y, z, r, n):
    for i in range(n):
        p.add("clutter", kit.lathe([(0.0, r * 0.62), (0.014, r), (0.019, r - 0.003), (0.008, r * 0.58)],
                                   (x, y + i * 0.011, z), "y", 18, slot="enamel", bev=0))


def can(p, x, y, z, r, h):
    p.add("clutter", kit.lathe([(0.0, r - 0.003), (0.004, r), (h - 0.004, r), (h, r - 0.003)], (x, y, z), "y", 14,
                               slot="metal", bev=0))
    p.add("clutter", kit.cyl(r + 0.0012, y + h * 0.18, y + h * 0.82, (x, z), "y", 14, slot="paper", bev=0))


def jar(p, x, y, z, r, h):
    p.add("clutter", kit.lathe([(0.0, r - 0.006), (0.008, r), (h * 0.76, r), (h * 0.86, r * 0.72), (h * 0.88, r * 0.72)],
                               (x, y, z), "y", 14, slot="enamel", bev=0))
    p.add("clutter", kit.cyl(r * 0.80, y + h * 0.87, y + h, (x, z), "y", 14, slot="metal", bev=0.0015))


def mug(p, x, y, z, turn):
    p.add("clutter", kit.lathe([(0.0, 0.034), (0.088, 0.038), (0.088, 0.031), (0.010, 0.029)], (x, y, z), "y", 14,
                               slot="enamel", bev=0))
    pts = [(x + 0.034, y + 0.070, z), (x + 0.056, y + 0.066, z), (x + 0.062, y + 0.046, z), (x + 0.054, y + 0.026, z),
           (x + 0.034, y + 0.022, z)]
    h = c.tube(pts, 0.0055, 6, closed=False, slot="enamel")
    h.rot("Y", turn, (x, y, z))
    p.add("clutter", h)


def carton(p, x, y, z, w, h, d, turn):
    b = c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot="paper", bev=0.003, seg=1)
    b.rot("Y", turn, (x, y, z))
    p.add("boxes", b)


def contents(p):
    lo, hi = FLOOR, SHELF_Y + SHELF_T
    plates(p, -0.420, lo, -0.020, 0.110, 7)
    plates(p, -0.190, lo, -0.040, 0.085, 5)
    for i, x in enumerate((0.080, 0.165, 0.250)):
        can(p, x, lo, 0.045 - 0.012 * (i % 2), 0.037, 0.110)
    can(p, 0.122, lo + 0.110, 0.040, 0.037, 0.110)
    can(p, 0.120, lo, -0.080, 0.050, 0.140)
    jar(p, 0.370, lo, -0.050, 0.055, 0.190)
    jar(p, 0.490, lo, -0.030, 0.052, 0.160)
    carton(p, -0.470, hi, -0.030, 0.085, 0.250, 0.180, 0.08)
    carton(p, -0.370, hi, -0.045, 0.075, 0.220, 0.170, -0.05)
    carton(p, -0.255, hi, -0.020, 0.110, 0.150, 0.100, 0.30)
    mug(p, -0.130, hi, 0.030, -0.9)
    mug(p, -0.085, hi, -0.085, 0.5)
    jar(p, 0.095, hi, -0.040, 0.050, 0.220)
    jar(p, 0.205, hi, -0.060, 0.050, 0.220)
    jar(p, 0.290, hi, 0.030, 0.038, 0.120)
    carton(p, 0.420, hi, -0.040, 0.140, 0.190, 0.070, -0.18)
    can(p, 0.520, hi, 0.050, 0.034, 0.095)


def kitchen_wall(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"kitchen_wall_{state}", "kitchen_wall", state, f"kitchen_wall_{other}", lootable=True)
    carcass(p)
    if state == "closed":
        contents(p)
    for name, s in (("door_l", -1), ("door_r", 1)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, DOOR1), s * OPEN if state == "open" else 0.0)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.145, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"kitchen_wall_closed": lambda: kitchen_wall("closed"), "kitchen_wall_open": lambda: kitchen_wall("open")}
