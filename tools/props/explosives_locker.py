"""The explosives locker (S107 batch 42), lootable: `explosives_locker_closed` and `explosives_locker_open`.
1.20 x 1.70 x 0.58 m.

Against a wall in the military ammo store, flat backed: a riveted steel carcass with three shelves and a centre
mullion, two heavy doors hinged at their outer edges on strap hinges, a reinforcing rib across both doors, louvre
vents at the top, a blank plate on each door and a padlock on its hasp at the meeting edges. Shut, wooden crates
and sealed tins are inside (`clutter`); open, the doors are back and the locker bare. The pair of strap-hinged
doors with the padlocked hasp keeps it apart from the single-door ammo cabinet and the gun safe."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.70, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.200                       # the carcass front; the doors lie on it
DOOR_F = 0.246                     # the doors' front face
HINGE_X, HINGE_Z = 0.575, 0.223
OPEN = math.radians(108)
Y0, Y1 = 0.090, 1.620              # the carcass between kick and top cap
SHELVES = (0.550, 1.000, 1.450)    # the tops of the shelves
BANDS = ((0.090, 0.550), (0.550, 1.000), (1.000, 1.450), (1.450, 1.620))
DOOR_Y = (0.120, 0.400, 0.700, 0.820, 0.880, 1.020, 1.240, 1.360, 1.600)


def carcass(p):
    p.add("body", c.box(-0.540, 0.540, 0.0, Y0, BACK + 0.030, 0.130, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.550, s * HW))
        for ya, yb in BANDS:
            p.add("body", c.box(x0, x1, ya, yb, BACK, FACE, slot="metal", bev=0.002, seg=1))
        fx0, fx1 = sorted((s * 0.520, s * HW))
        p.add("body", c.box(fx0, fx1, Y0, Y1, FACE, FACE + 0.022, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.550, 0.550, Y0, Y0 + 0.020, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.550, 0.550, Y1 - 0.020, Y1, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    # the top cap, standing a touch proud of the sides all round
    p.add("body", c.box(-HW, HW, Y1, H, BACK, DOOR_F, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.025, H, BACK, FACE + 0.010, slot="plastic", bev=0.002, seg=1))
    # a boarded back and the centre mullion the doors close against
    for i in range(6):
        x = -0.550 + i * (1.10 / 6)
        for ya, yb in BANDS:
            p.add("body", c.box(x, x + 1.10 / 6, ya, yb, BACK, BACK + 0.014, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.020, 0.020, Y0, Y1, FACE - 0.010, FACE + 0.020, slot="metal", bev=0.002, seg=1))
    # shelves, lipped at the front
    for y in SHELVES:
        p.add("body", c.box(-0.545, 0.545, y - 0.020, y, BACK + 0.020, FACE - 0.005, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-0.545, 0.545, y, y + 0.026, FACE - 0.030, FACE - 0.005, slot="metal", bev=0.001, seg=1))
    # rivets down the face frame
    for s in (-1, 1):
        for y in (0.280, 0.720, 1.160, 1.520):
            p.add("body", kit.cyl(0.007, FACE + 0.018, FACE + 0.028, (s * 0.560, y), "z", 8, slot="metal", bev=0.001))
    # hinge knuckles on the doors' own axes, at the outer edges
    for s in (-1, 1):
        for y in (0.300, 0.850, 1.400):
            p.add("body", kit.lathe([(-0.055, 0.017), (0.055, 0.017)], (s * HINGE_X, y, HINGE_Z), "y", 12,
                                    slot="plastic", bev=0))


def door(p, name, s):
    x0, x1 = sorted((s * 0.006, s * 0.565))
    cx = s * 0.285
    # the slab in tiles: rows split at every detail band (vents, rib, hasp, straps), columns at the vent slots
    xs = sorted((x0, cx - 0.150, cx + 0.150, x1))
    for i in range(3):
        for j in range(len(DOOR_Y) - 1):
            p.add(name, c.box(xs[i], xs[i + 1], DOOR_Y[j], DOOR_Y[j + 1], FACE, DOOR_F, slot="metal", bev=0.001,
                              seg=1))
    # the inner liner, in the same bands
    for ya, yb in BANDS:
        p.add(name, c.box(x0 + 0.030, x1 - 0.030, ya, yb, FACE - 0.013, FACE - 0.001, slot="enamel", bev=0.001,
                          seg=1))
    # louvre vents at the top of each door
    for y in (1.400, 1.455, 1.510):
        p.add(name, c.box(cx - 0.150, cx + 0.150, y, y + 0.026, DOOR_F - 0.001, DOOR_F + 0.005, slot="plastic",
                          bev=0.001, seg=1))
    # a reinforcing rib across both doors at waist height, and a stiffener by the meeting edge
    p.add(name, c.box(x0, x1, 0.820, 0.880, DOOR_F - 0.001, DOOR_F + 0.011, slot="metal", bev=0.002, seg=1))
    a, b = sorted((s * 0.070, s * 0.105))
    p.add(name, c.box(a, b, 0.160, 1.560, DOOR_F - 0.001, DOOR_F + 0.009, slot="metal", bev=0.002, seg=1))
    # strap hinges on the face, running in from the outer edges
    for y in (0.300, 0.850, 1.400):
        xa, xb = sorted((s * 0.300, s * 0.565))
        p.add(name, c.box(xa, xb, y - 0.032, y + 0.032, DOOR_F - 0.001, DOOR_F + 0.008, slot="plastic", bev=0.001,
                          seg=1))
        for bx in (s * 0.330, s * 0.430, s * 0.530):
            p.add(name, kit.cyl(0.008, DOOR_F + 0.006, DOOR_F + 0.012, (bx, y), "z", 8, slot="metal", bev=0.001))
    # the blank plate above the rib
    p.add(name, c.box(cx - 0.140, cx + 0.140, 1.170, 1.280, DOOR_F - 0.001, DOOR_F + 0.004, slot="enamel", bev=0.001,
                      seg=1))
    p.add(name, c.box(cx - 0.110, cx + 0.110, 1.195, 1.255, DOOR_F + 0.003, DOOR_F + 0.005, slot="fabric", bev=0))
    # hinge leaves let into the back of the hanging edge, and locking bolts on the meeting edge
    for y in (0.300, 0.850, 1.400):
        a, b = sorted((s * 0.525, s * 0.565))
        p.add(name, c.box(a, b, y - 0.038, y + 0.038, FACE - 0.003, FACE + 0.003, slot="metal", bev=0.001, seg=1))
    for y in (0.400, 1.200):
        p.add(name, kit.cyl(0.011, FACE - 0.045, FACE, (s * 0.035, y), "z", 10, slot="metal", bev=0.001))


def hasp(p):
    # the hasp plate and staple at the meeting edges, and the padlock hanging from it on the right door
    p.add("door_r", c.box(0.030, 0.150, 0.930, 1.010, DOOR_F - 0.001, DOOR_F + 0.007, slot="metal", bev=0.001,
                          seg=1))
    p.add("door_l", c.box(-0.150, -0.030, 0.930, 1.010, DOOR_F - 0.001, DOOR_F + 0.005, slot="metal", bev=0.001,
                          seg=1))
    p.add("door_r", c.tube([(0.045, 0.970, DOOR_F + 0.006), (0.045, 0.970, DOOR_F + 0.030),
                            (0.085, 0.970, DOOR_F + 0.030), (0.085, 0.970, DOOR_F + 0.006)], 0.007, 8, closed=False,
                           slot="metal"))
    p.add("door_r", c.box(0.038, 0.092, 0.875, 0.945, DOOR_F + 0.012, DOOR_F + 0.038, slot="plastic", bev=0.004))
    p.add("door_r", c.box(0.052, 0.078, 0.905, 0.925, DOOR_F + 0.037, DOOR_F + 0.040, slot="metal", bev=0.001, seg=1))


def contents(p):
    # wooden crates on the shelves and the floor, two sealed tins on the middle shelf
    levels = [Y0 + 0.020, SHELVES[0], SHELVES[1], SHELVES[2]]
    for li, y in enumerate(levels):
        for i, cx in enumerate((-0.285, 0.285)):
            w, h, dep = 0.440, (0.300 if li == 0 else 0.250 if li < 3 else 0.120), 0.280
            p.add("clutter", c.box(cx - w / 2, cx + w / 2, y, y + h, -0.190, -0.190 + dep, slot="wood", bev=0.003,
                                   seg=1))
            p.add("clutter", c.box(cx - w / 2 - 0.005, cx + w / 2 + 0.005, y + h, y + h + 0.024, -0.196,
                                   -0.190 + dep + 0.005, slot="plastic", bev=0.002, seg=1))
            p.add("clutter", c.box(cx - w / 2 - 0.004, cx + w / 2 + 0.004, y + h * 0.48, y + h * 0.48 + 0.030,
                                   -0.194, -0.190 + dep + 0.004, slot="fabric", bev=0.001, seg=1))
    for y in (SHELVES[1], levels[0]):
        p.add("clutter", kit.cyl(0.055, y, y + 0.170, (0.0, 0.125), "y", 16, slot="fabric", bev=0.002))
        p.add("clutter", kit.cyl(0.058, y + 0.170, y + 0.186, (0.0, 0.125), "y", 16, slot="plastic", bev=0.001))


def explosives_locker(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"explosives_locker_{state}", "explosives_locker", state, f"explosives_locker_{other}",
               lootable=True)
    carcass(p)
    for name, s, swing in (("door_l", -1, -OPEN), ("door_r", 1, OPEN)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    hasp(p)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"explosives_locker_closed": lambda: explosives_locker("closed"),
            "explosives_locker_open": lambda: explosives_locker("open")}
