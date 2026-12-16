"""The kitchen base unit (S107), lootable: `kitchen_base_closed` and `kitchen_base_open`. 1.20 x 0.90 x 0.60 m.

A dark worktop with a rounded nose, two drawers over two frame-and-panel doors in a face frame, a shelf, a boarded
back and a set-back toe kick. Full: plates, pots and jars as `clutter`."""
import math

import common as c
import drawerkit as k
from common import kit

W, H, D = 1.20, 0.90, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SIDE_O, SIDE_I = 0.595, 0.575
FACE0, FACE1 = 0.248, 0.268
Y0, Y1 = 0.100, 0.860             # the carcass between the toe kick and the worktop
OX = 0.550
DOOR_Y0, DOOR_Y1 = 0.135, 0.660   # the door opening
DR_Y0, DR_Y1 = 0.690, 0.830       # the drawer openings
SHELF_Y = 0.385
GAP = 0.0025


def carcass(p):
    p.add("body", c.box(-SIDE_I, SIDE_I, 0.0, Y0, 0.175, 0.195, slot="plastic", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, 0.0, Y0, BACK, 0.195))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        k.flank(p, s * SIDE_O, s, BACK + 0.055, FACE0 - 0.040, Y0 + 0.060, Y1 - 0.060)
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
    p.add("body", c.box(-SIDE_I, SIDE_I, DOOR_Y0 - 0.022, DOOR_Y0, BACK + 0.008, FACE0, bev=0.001, seg=1))
    n = 9
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    for ya, yb in ((Y0, DOOR_Y0), (DOOR_Y1, DR_Y0), (DR_Y1, Y1)):
        p.add("body", c.box(-OX, OX, ya, yb, FACE0, FACE1))
    p.add("body", c.box(-0.014, 0.014, DR_Y0, DR_Y1, FACE0, FACE1))
    p.add("body", c.box(-0.009, 0.009, DR_Y0 - 0.012, DR_Y1, BACK + 0.008, FACE0, bev=0.001, seg=1))
    k.dust_board(p, -SIDE_I, SIDE_I, DR_Y0, BACK + 0.008, FACE0)
    p.add("body", c.box(-SIDE_I, SIDE_I, SHELF_Y - 0.020, SHELF_Y, BACK + 0.008, 0.180))
    for s in (-1, 1):
        x0, x1 = sorted((s * (SIDE_I - 0.014), s * SIDE_I))
        p.add("body", c.box(x0, x1, SHELF_Y - 0.036, SHELF_Y - 0.020, BACK + 0.020, 0.165, bev=0.001, seg=1))
    # the worktop and the upstand at the wall
    p.add("body", kit.prism([(BACK, Y1), (FRONT, Y1, 0.012), (FRONT, H, 0.016), (BACK, H)], -HW, HW,
                            slot="plastic", bev=0.0015, seg=1))
    p.add("body", c.box(-HW, HW, Y1 - 0.006, Y1, 0.255, FRONT - 0.012, slot="wood", bev=0.001, seg=1))
    # hinges
    for s in (-1, 1):
        for y in (0.215, 0.580):
            p.add("body", kit.lathe([(-0.036, 0.0), (-0.032, 0.0055), (0.032, 0.0055), (0.036, 0.0)],
                                    (s * (OX - 0.001), y, FACE1 + 0.004), "y", 8, slot="metal", bev=0))


def drawer(p, name, x0, x1, pull):
    """An empty box behind a moulded front, with a drop handle."""
    a0, a1, b0, b1 = x0 + GAP, x1 - GAP, DR_Y0 + GAP, DR_Y1 - GAP
    zf = FACE1 + 0.004
    zb = zf - 0.022
    back = zb - 0.420
    p.add(name, c.box(a0, a1, b0, b1, zb, zf, bev=0.0025))
    p.add(name, c.frame_loft(a0 + 0.014, a1 - 0.014, b0 + 0.014, b1 - 0.014,
                             [(0.0, zf - 0.001), (0.003, zf + 0.004), (0.009, zf + 0.004), (0.013, zf - 0.001)]))
    s0, s1, top, t = a0 + 0.012, a1 - 0.012, b1 - 0.028, 0.012
    for xa in (s0, s1 - t):
        p.add(name, c.box(xa, xa + t, b0 + 0.004, top, back, zb + 0.002, bev=0.002, seg=1))
    p.add(name, c.box(s0 + t - 0.001, s1 - t + 0.001, b0 + 0.010, top - 0.008, back, back + t, bev=0.0015, seg=1))
    p.add(name, c.box(s0 + t - 0.002, s1 - t + 0.002, b0 + 0.008, b0 + 0.018, back + 0.008, zb + 0.002, bev=0))
    cx = (x0 + x1) / 2
    p.add(name, *k.handle(cx, (DR_Y0 + DR_Y1) / 2 + 0.010, zf))
    p.slide(name, (cx, DR_Y0, FACE1), pull)


def door(p, name, s):
    a0, a1 = sorted((s * (OX - GAP), s * GAP / 2))
    b0, b1 = DOOR_Y0 + GAP, DOOR_Y1 - GAP
    zb, zf = FACE1 - 0.018, FACE1 + 0.004
    rail = 0.062
    slab = c.box(a0, a1, b0, b1, zb, zf, bev=0.0025)
    slab.cut(c.box(a0 + rail, a1 - rail, b0 + rail, b1 - rail, zf - 0.009, 0.45))
    p.add(name, slab)
    p.add(name, c.frame_loft(a0 + rail - 0.001, a1 - rail + 0.001, b0 + rail - 0.001, b1 - rail + 0.001,
                             [(0.0, zf - 0.001), (0.006, zf + 0.002), (0.012, zf - 0.010)]))
    p.add(name, c.frame_loft(a0 + rail + 0.022, a1 - rail - 0.022, b0 + rail + 0.022, b1 - rail - 0.022,
                             [(0.0, zf - 0.011), (0.022, zf - 0.001)], cap=True))
    p.add(name, kit.lathe([(zf - 0.001, 0.011), (zf + 0.006, 0.007), (zf + 0.012, 0.014), (zf + 0.020, 0.016),
                           (zf + 0.025, 0.009), (zf + 0.026, 0.0)], (s * 0.032, b1 - 0.085, 0), "z", 14,
                          slot="metal", bev=0))


def plates(x, y, z, n, r):
    out = []
    for i in range(n):
        out.append(kit.lathe([(0.0, 0.0), (0.0, r * 0.62), (0.014, r), (0.019, r - 0.002), (0.008, r * 0.60),
                              (0.008, 0.0)], (x, y + 0.012 * i, z), "y", 18, slot="enamel", bev=0))
    return out


def pot(x, y, z, r, h):
    out = [kit.lathe([(0.0, 0.0), (0.0, r - 0.006), (0.008, r), (h, r), (h + 0.006, r + 0.004), (h + 0.014, r - 0.006),
                      (h + 0.026, r * 0.5), (h + 0.028, 0.0)], (x, y, z), "y", 18, slot="metal", bev=0),
           kit.lathe([(h + 0.026, 0.009), (h + 0.040, 0.016), (h + 0.046, 0.0)], (x, y, z), "y", 10,
                     slot="plastic", bev=0)]
    for s in (-1, 1):
        a, b = sorted((s * (r - 0.002), s * (r + 0.028)))
        out.append(c.box(x + a, x + b, y + h - 0.028, y + h - 0.012, z - 0.025, z + 0.025, slot="plastic", bev=0.005))
    return out


def jar(x, y, z, h, r):
    return [kit.lathe([(0.0, 0.0), (0.0, r * 0.9), (0.008, r), (h * 0.80, r), (h * 0.88, r * 0.80)], (x, y, z), "y", 12,
                      slot="paper", bev=0),
            kit.lathe([(h * 0.87, r * 0.9), (h, r * 0.9), (h, 0.0)], (x, y, z), "y", 12, slot="metal", bev=0)]


def stock(p):
    low = DOOR_Y0
    p.add("clutter", *pot(-0.390, low, -0.040, 0.125, 0.140), *pot(-0.130, low, 0.010, 0.095, 0.100))
    p.add("clutter", c.box(0.050, 0.230, low, low + 0.210, -0.160, 0.020, slot="paper", bev=0.006))
    p.add("clutter", c.box(0.255, 0.360, low, low + 0.170, -0.120, 0.060, slot="paper", bev=0.006))
    p.add("clutter", *jar(0.460, low, 0.030, 0.180, 0.060))
    p.add("clutter", *plates(-0.380, SHELF_Y, 0.000, 6, 0.125))
    p.add("clutter", *plates(-0.140, SHELF_Y, -0.060, 4, 0.095))
    for x, z, h, r in ((0.080, 0.030, 0.17, 0.052), (0.200, -0.050, 0.20, 0.052), (0.320, 0.050, 0.13, 0.045)):
        p.add("clutter", *jar(x, SHELF_Y, z, h, r))
    p.add("clutter", c.box(0.400, 0.530, SHELF_Y, SHELF_Y + 0.085, -0.100, 0.080, slot="metal", bev=0.014))


def kitchen_base(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"kitchen_base_{state}", "kitchen_base", state, f"kitchen_base_{other}", lootable=True)
    carcass(p)
    opened = state == "open"
    drawer(p, "drawer_1", -OX, -0.014, 0.290 if opened else 0.0)
    drawer(p, "drawer_2", 0.014, OX, 0.140 if opened else 0.0)
    for name, s, swing in (("door_l", -1, -105), ("door_r", 1, 92)):
        door(p, name, s)
        p.hinge(name, (s * (OX - 0.001), 0.0, FACE1 + 0.004), math.radians(swing) if opened else 0.0)
    if not opened:
        stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"kitchen_base_closed": lambda: kitchen_base("closed"),
            "kitchen_base_open": lambda: kitchen_base("open")}
