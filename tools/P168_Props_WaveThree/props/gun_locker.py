"""The gun locker (S107 batch 50), lootable: `gun_locker_closed` and `gun_locker_open`.
0.72 x 1.70 x 0.42 m.

A narrow steel gun locker against the armoury wall, flat backed: a banded
carcass, one door with a pressed X brace across its face, external hinges
down the left edge, a vertical pull handle and lock cylinder at the right,
and vent slits low on the door. Inside, a top shelf carries a pistol case
and a foam-lined rack holds two long guns butt-down. Shut, the guns are in
the rack (`clutter`); open, the door stands wide and the locker is bare.
Narrower than the `weapon_locker`, with the X-braced door and pull handle
instead of its lever and dial."""
import math

import common as c
from common import kit

W, H, D = 0.72, 1.70, 0.42
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, Y1 = 0.070, 1.620
FACE = 0.150
DOOR_Z0, DOOR_Z1 = 0.162, 0.190
HINGE_X, HINGE_Z = -0.335, 0.178
OPEN = math.radians(108)
BANDS = ((0.070, 0.510), (0.510, 0.900), (0.900, 1.270), (1.270, 1.620))


def carcass(p):
    p.add("body", c.box(-0.330, 0.330, 0.0, Y0, BACK + 0.015, 0.110, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.330, s * HW))
        for ya, yb in BANDS:
            p.add("body", c.box(x0, x1, ya, yb, BACK, DOOR_Z0, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.330, 0.330, Y0, Y0 + 0.018, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.330, 0.330, Y1 - 0.018, Y1, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, Y1, H, BACK, DOOR_Z0, slot="metal", bev=0.004, seg=1))
    # the banded back, its inner face in enamel boards so the open locker reads light inside
    for ya, yb in BANDS:
        p.add("body", c.box(-0.324, 0.324, ya, yb, BACK, BACK + 0.014, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(-0.318, 0.318, ya + 0.003, yb - 0.003, BACK + 0.014, BACK + 0.026,
                            slot="enamel", bev=0.001, seg=1))
    # the top shelf, and the foam-lined gun rack: a barrel rail above, a butt rail below
    p.add("body", c.box(-0.324, 0.324, 1.320, 1.342, BACK + 0.026, FACE - 0.012, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.318, 0.318, 1.240, 1.292, 0.005, 0.045, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.318, 0.318, 0.900, 0.940, 0.005, 0.045, slot="plastic", bev=0.002, seg=1))
    for x in (-0.170, 0.0, 0.170):
        p.add("body", c.box(x - 0.010, x + 0.010, 1.240, 1.292, 0.005, 0.045, slot="fabric",
                            bev=0.001, seg=1))
    # external hinge barrels on the door's axis along the left edge
    for y in (0.320, 0.850, 1.380):
        p.add("body", kit.cyl(0.020, y - 0.075, y + 0.075, (HINGE_X, HINGE_Z), "y", 12,
                              slot="metal", bev=0.001))
        p.add("body", c.box(-0.330, -0.300, y - 0.045, y + 0.045, FACE, DOOR_Z0, slot="metal",
                            bev=0.001, seg=1))


def door(p):
    d = "door"
    # the slab in tiles split at the brace crossing and handle heights
    ys = (Y0, 0.780, 0.920, 1.540, Y1)
    xs = (-0.330, -0.060, 0.150, 0.330)
    for i in range(3):
        for j in range(4):
            p.add(d, c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], DOOR_Z0, DOOR_Z1, slot="metal",
                           bev=0.001, seg=1))
    # the pressed X brace across the face: two diagonal ribs crossing at the centre
    for s in (-1, 1):
        rib = c.box(-0.270, 0.270, 0.830, 0.870, DOOR_Z1 - 0.001, DOOR_Z1 + 0.010, slot="metal",
                    bev=0.002, seg=1)
        p.add(d, rib.rot("Z", s * math.radians(52), (0.0, 0.850, DOOR_Z1 + 0.004)))
    p.add(d, kit.cyl(0.045, DOOR_Z1 + 0.006, DOOR_Z1 + 0.014, (0.0, 0.850), "z", 16, slot="plastic",
                     bev=0.002))
    # a pressed border round the door face and a blank maker's plate at the top
    for a, b, ya, yb in ((-0.285, -0.268, 0.120, 1.570), (0.268, 0.285, 0.120, 1.570),
                         (-0.285, 0.285, 0.120, 0.137), (-0.285, 0.285, 1.553, 1.570)):
        p.add(d, c.box(a, b, ya, yb, DOOR_Z1 - 0.001, DOOR_Z1 + 0.005, slot="plastic", bev=0.001, seg=1))
    p.add(d, c.box(-0.110, 0.110, 1.490, 1.545, DOOR_Z1 - 0.001, DOOR_Z1 + 0.005, slot="enamel",
                   bev=0.001, seg=1))
    # vent slits low on the door face
    for yy in (0.170, 0.205):
        p.add(d, c.box(-0.140, 0.140, yy, yy + 0.016, DOOR_Z1 + 0.004, DOOR_Z1 + 0.007,
                       slot="plastic", bev=0.001, seg=1))
    # the vertical pull handle on two bosses at the right, and the lock cylinder below it
    hx = 0.255
    for yy in (0.980, 1.130):
        p.add(d, kit.cyl(0.009, DOOR_Z1 + 0.004, DOOR_Z1 + 0.012, (hx, yy), "z", 10, slot="metal", bev=0.001))
    p.add(d, kit.cyl(0.013, 0.975, 1.135, (hx, DOOR_Z1 + 0.006), "y", 12, slot="metal", bev=0.001))
    p.add(d, kit.cyl(0.020, DOOR_Z1 + 0.004, DOOR_Z1 + 0.016, (hx, 0.880), "z", 14, slot="plastic", bev=0.002))
    p.add(d, kit.cyl(0.007, DOOR_Z1 + 0.014, DOOR_Z1 + 0.020, (hx, 0.880), "z", 10, slot="metal", bev=0.001))
    # hinge leaves on the back of the hanging edge, and the door's inner liner in bands
    for y in (0.320, 0.850, 1.380):
        p.add(d, c.box(-0.328, -0.295, y - 0.045, y + 0.045, DOOR_Z0 - 0.002, DOOR_Z0 + 0.002,
                       slot="metal", bev=0.001, seg=1))
    for ya, yb in BANDS:
        p.add(d, c.box(-0.300, 0.300, ya, yb, DOOR_Z0 - 0.014, DOOR_Z0 - 0.002, slot="enamel",
                       bev=0.001, seg=1))


def contents(p):
    # two long guns butt-down in the foam rack, and a pistol case on the top shelf
    for cx in (-0.150, 0.120):
        stock = [(-0.018, 0.092), (0.055, 0.092), (0.045, 0.380), (0.008, 0.620), (-0.018, 0.620)]
        p.add("clutter", kit.prism(stock, cx - 0.016, cx + 0.016, slot="wood", bev=0.002, seg=1))
        p.add("clutter", kit.cyl(0.007, 0.540, 1.240, (cx, 0.002), "y", 10, slot="metal", bev=0.001))
        p.add("clutter", c.box(cx - 0.018, cx + 0.018, 0.620, 0.680, -0.004, 0.024, slot="metal",
                               bev=0.002, seg=1))
    p.add("clutter", c.box(-0.220, 0.020, 1.342, 1.462, -0.090, 0.060, slot="plastic", bev=0.004, seg=1))
    p.add("clutter", c.box(-0.220, 0.020, 1.462, 1.480, -0.090, 0.060, slot="metal", bev=0.002, seg=1))
    p.add("clutter", c.box(0.080, 0.280, 1.342, 1.440, -0.070, 0.050, slot="fabric", bev=0.003, seg=1))


def gun_locker(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"gun_locker_{state}", "gun_locker", state, f"gun_locker_{other}", lootable=True)
    carcass(p)
    door(p)
    p.hinge("door", (HINGE_X, 0.0, HINGE_Z), -OPEN if state == "open" else 0.0, axis="y")
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.255, 1.050, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"gun_locker_closed": lambda: gun_locker("closed"),
            "gun_locker_open": lambda: gun_locker("open")}
