"""The weapon locker (S107 batch 39), lootable: `weapon_locker_closed` and `weapon_locker_open`.
0.94 x 1.82 x 0.56 m.

A heavy single-compartment steel locker against the wall: banded sides and a
banded back, a shelf and rifle rack rails inside, and one thick reinforced
door on three heavy hinges with a locking lever, dial and vent slits top and
bottom. Shut, three rifles stand in the rack and cases sit on the shelf
(`clutter`); open, the door stands wide and the locker is bare. One door and
one compartment, unlike the three-door `locker`."""
import math

import common as c
from common import kit

W, H, D = 0.94, 1.82, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, Y1 = 0.070, 1.750
FACE = 0.170
DOOR_Z0, DOOR_Z1 = 0.185, 0.215
HINGE_X, HINGE_Z = -0.450, 0.200
OPEN = math.radians(106)
BANDS = ((0.070, 0.350), (0.350, 0.650), (0.650, 0.950), (0.950, 1.250), (1.250, 1.550), (1.550, 1.750))


def carcass(p):
    p.add("body", c.box(-0.440, 0.440, 0.0, Y0, BACK + 0.010, 0.130, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.430, s * HW))
        for ya, yb in BANDS:
            p.add("body", c.box(x0, x1, ya, yb, BACK, DOOR_Z0, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.430, 0.430, Y0, Y0 + 0.018, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.430, 0.430, Y1 - 0.018, Y1, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, Y1, H, BACK, DOOR_Z0, slot="metal", bev=0.004, seg=1))
    # the banded back, its inner face in enamel boards so the open locker reads light inside
    n = 6
    bw = 0.86 / n
    for i in range(n):
        x = -0.430 + i * bw
        for ya, yb in BANDS:
            p.add("body", c.box(x, x + bw, ya, yb, BACK, BACK + 0.012, slot="metal", bev=0.001, seg=1))
    for ya, yb in BANDS:
        p.add("body", c.box(-0.424, 0.424, ya, yb, BACK + 0.012, BACK + 0.026, slot="enamel", bev=0.001, seg=1))
    # shelf with a front lip, and the rifle rack: a barrel rail and a butt rail
    p.add("body", c.box(-0.424, 0.424, 1.260, 1.282, BACK + 0.026, FACE - 0.010, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.424, 0.424, 1.260, 1.310, FACE - 0.026, FACE - 0.010, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.424, 0.424, 0.920, 0.980, 0.060, 0.105, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.424, 0.424, 0.110, 0.140, 0.060, 0.105, slot="metal", bev=0.002, seg=1))
    for x in (-0.290, -0.100, 0.100, 0.290):
        p.add("body", c.box(x - 0.008, x + 0.008, 0.980, 1.025, 0.060, 0.105, slot="plastic", bev=0.001, seg=1))
    # heavy hinge knuckles on the door's axis along the left edge
    for y in (0.350, 0.950, 1.550):
        p.add("body", kit.lathe([(-0.045, 0.019), (0.045, 0.019)], (HINGE_X, y, HINGE_Z), "y", 12, slot="metal",
                                bev=0))
        p.add("body", c.box(-0.440, -0.410, y - 0.034, y + 0.034, FACE, DOOR_Z0, slot="metal", bev=0.001, seg=1))


def door(p, name):
    # the thick door as two slabs meeting behind the lock plate (one seam, at handle
    # height, not a stack of drawer fronts), with a reinforced frame and two vertical
    # stiffening ribs standing proud of its face
    for ya, yb in ((Y0, 0.950), (0.950, Y1)):
        p.add(name, c.box(-0.440, 0.440, ya, yb, DOOR_Z0, DOOR_Z1, slot="metal", bev=0.002, seg=1))
    for a, b in ((-0.440, -0.400), (0.400, 0.440)):
        p.add(name, c.box(a, b, Y0, Y1, DOOR_Z1 - 0.001, DOOR_Z1 + 0.010, slot="metal", bev=0.002, seg=1))
    for a, b in ((Y0, Y0 + 0.060), (Y1 - 0.060, Y1)):
        p.add(name, c.box(-0.440, 0.440, a, b, DOOR_Z1 - 0.001, DOOR_Z1 + 0.010, slot="metal", bev=0.002, seg=1))
    for a, b in ((-0.155, -0.120), (0.120, 0.155)):
        p.add(name, c.box(a, b, Y0 + 0.060, Y1 - 0.060, DOOR_Z1 - 0.001, DOOR_Z1 + 0.009, slot="metal",
                          bev=0.002, seg=1))
    p.add(name, c.box(0.180, 0.440, 0.922, 0.978, DOOR_Z1 - 0.001, DOOR_Z1 + 0.008, slot="plastic", bev=0.002,
                      seg=1))
    # vent slits top and bottom of the door face
    for y in (1.620, 1.655, 1.690):
        p.add(name, c.box(-0.160, 0.160, y, y + 0.016, DOOR_Z1 + 0.009, DOOR_Z1 + 0.012, slot="plastic",
                          bev=0.001, seg=1))
    for y in (0.150, 0.185, 0.220):
        p.add(name, c.box(-0.160, 0.160, y, y + 0.016, DOOR_Z1 + 0.009, DOOR_Z1 + 0.012, slot="plastic",
                          bev=0.001, seg=1))
    # the locking lever on its hub at the right side, dial above it, key plate below
    hx, hy = 0.320, 1.020
    p.add(name, kit.cyl(0.043, DOOR_Z1 + 0.008, DOOR_Z1 + 0.034, (hx, hy), "z", 18, slot="plastic", bev=0.002))
    lever = c.box(hx - 0.019, hx + 0.019, hy - 0.175, hy + 0.030, DOOR_Z1 + 0.030, DOOR_Z1 + 0.050, slot="metal",
                  bev=0.003, seg=1)
    p.add(name, lever.rot("Z", -0.55, (hx, hy, DOOR_Z1 + 0.038)))
    p.add(name, kit.cyl(0.023, DOOR_Z1 + 0.046, DOOR_Z1 + 0.064, (hx - 0.083, hy - 0.136), "z", 14,
                        slot="plastic", bev=0.002))
    p.add(name, kit.cyl(0.029, DOOR_Z1 + 0.008, DOOR_Z1 + 0.026, (hx, 1.270), "z", 18, slot="metal", bev=0.002))
    p.add(name, kit.cyl(0.011, DOOR_Z1 + 0.024, DOOR_Z1 + 0.030, (hx, 1.270), "z", 10, slot="plastic", bev=0))
    p.add(name, c.box(hx - 0.030, hx + 0.030, 0.860, 0.920, DOOR_Z1 + 0.008, DOOR_Z1 + 0.013, slot="enamel",
                      bev=0.001, seg=1))
    # hinge leaves let into the back of the hanging edge, and the door's inner liner
    for y in (0.350, 0.950, 1.550):
        p.add(name, c.box(-0.438, -0.404, y - 0.034, y + 0.034, DOOR_Z0 - 0.002, DOOR_Z0 + 0.002, slot="metal",
                          bev=0.0005, seg=1))
    for ya, yb in BANDS:
        p.add(name, c.box(-0.400, 0.400, ya, yb, DOOR_Z0 - 0.014, DOOR_Z0 - 0.002, slot="enamel", bev=0.001, seg=1))


def contents(p):
    # three rifles standing butt-down in the rack, stocks to the front
    for cx in (-0.235, 0.0, 0.235):
        stock = [(-0.020, 0.140), (0.055, 0.140), (0.048, 0.380), (0.010, 0.640), (-0.020, 0.640)]
        p.add("clutter", kit.prism(stock, cx - 0.017, cx + 0.017, slot="wood", bev=0.002, seg=1))
        p.add("clutter", kit.cyl(0.0075, 0.560, 1.230, (cx, 0.012), "y", 10, slot="metal", bev=0.001))
        p.add("clutter", c.box(cx - 0.020, cx + 0.020, 0.640, 0.700, 0.008, 0.032, slot="metal", bev=0.002, seg=1))
        p.add("clutter", kit.cyl(0.013, -0.050, 0.010, (cx, 0.860), "z", 10, slot="plastic", bev=0.001))
    # a pistol case and two ammo boxes on the shelf
    p.add("clutter", c.box(-0.360, -0.060, 1.282, 1.410, -0.120, 0.060, slot="plastic", bev=0.004, seg=1))
    p.add("clutter", c.box(-0.360, -0.060, 1.410, 1.428, -0.120, 0.060, slot="metal", bev=0.002, seg=1))
    for i, x in enumerate((0.060, 0.230)):
        p.add("clutter", c.box(x, x + 0.150, 1.282, 1.282 + 0.105 + 0.025 * i, -0.090, 0.040,
                               slot="enamel" if i else "wood", bev=0.003, seg=1))
        p.add("clutter", c.box(x, x + 0.150, 1.282 + 0.105 + 0.025 * i, 1.282 + 0.113 + 0.025 * i,
                               -0.090, 0.040, slot="metal", bev=0.001, seg=1))


def weapon_locker(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"weapon_locker_{state}", "weapon_locker", state, f"weapon_locker_{other}", lootable=True)
    carcass(p)
    door(p, "door")
    p.hinge("door", (HINGE_X, 0.0, HINGE_Z), -OPEN if state == "open" else 0.0, axis="y")
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.320, 1.020, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"weapon_locker_closed": lambda: weapon_locker("closed"),
            "weapon_locker_open": lambda: weapon_locker("open")}
