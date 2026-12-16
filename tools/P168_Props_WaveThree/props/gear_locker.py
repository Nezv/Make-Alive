"""The gear locker (S107 batch 42), lootable: `gear_locker_closed` and `gear_locker_open`. 1.10 x 1.90 x 0.58 m.

Against a wall in the military locker room, flat backed: a tall steel carcass with two shelves and a hanging
rail, and a single door of welded mesh in a steel frame hinged at the left, with a lock plate and a pull handle
at the right. Shut, kit bags, folded uniforms, a helmet and boots are inside (`clutter`), seen through the mesh;
open, the door is back and the locker bare. The see-through mesh door keeps it apart from the solid-door lockers."""
import math

import common as c
from common import kit

W, H, D = 1.10, 1.90, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.190                       # the carcass front; the door frame lies on it
DOOR_F = 0.232
HINGE_X, HINGE_Z = -0.525, 0.208
OPEN = math.radians(104)
Y0, Y1 = 0.080, 1.800
SHELVES = (0.850, 1.300)           # the tops of the shelves
BANDS = ((0.080, 0.480), (0.480, 0.850), (0.850, 1.300), (1.300, 1.800))


def carcass(p):
    p.add("body", c.box(-0.500, 0.500, 0.0, Y0, BACK + 0.025, 0.120, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.500, s * HW))
        for ya, yb in BANDS:
            p.add("body", c.box(x0, x1, ya, yb, BACK, FACE, slot="metal", bev=0.002, seg=1))
        fx0, fx1 = sorted((s * 0.470, s * HW))
        p.add("body", c.box(fx0, fx1, Y0, Y1, FACE, FACE + 0.020, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.500, 0.500, Y0, Y0 + 0.020, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.500, 0.500, Y1 - 0.020, Y1, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    # the flat top cap, and a boarded back whose inner face is paler
    p.add("body", c.box(-HW, HW, Y1, H, BACK, DOOR_F, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.030, H, BACK, FACE + 0.010, slot="plastic", bev=0.002, seg=1))
    for i in range(5):
        x = -0.500 + i * 0.200
        for ya, yb in BANDS:
            p.add("body", c.box(x, x + 0.200, ya, yb, BACK, BACK + 0.014, slot="metal", bev=0.001, seg=1))
            p.add("body", c.box(x + 0.004, x + 0.196, ya, yb, BACK + 0.014, BACK + 0.024, slot="enamel", bev=0,
                                seg=1))
    # shelves with front lips, and the hanging rail high up with its drop hooks
    for y in SHELVES:
        p.add("body", c.box(-0.495, 0.495, y - 0.020, y, BACK + 0.030, FACE - 0.005, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-0.495, 0.495, y, y + 0.028, FACE - 0.032, FACE - 0.005, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.011, -0.480, 0.480, (1.685, -0.040), "x", 12, slot="metal", bev=0.001))
    for x in (-0.350, -0.150, 0.050, 0.250):
        p.add("body", kit.cyl(0.006, 1.600, 1.685, (x, -0.040), "y", 8, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.016, 1.585, 1.600, (x, -0.040), "y", 10, slot="plastic", bev=0.001))
    # hinge knuckles on the door's own axis along the left edge
    for y in (0.400, 1.000, 1.620):
        p.add("body", kit.lathe([(-0.050, 0.016), (0.050, 0.016)], (HINGE_X, y, HINGE_Z), "y", 12, slot="metal",
                                bev=0))


def door(p):
    d = "door"
    x0, x1 = -0.515, 0.515
    y0, y1 = 0.110, 1.790
    # the frame: stiles and rails of flat bar, and a mid rail where the lock plate sits
    for a, b in ((x0, x0 + 0.045), (x1 - 0.045, x1)):
        p.add(d, c.box(a, b, y0, y1, FACE, DOOR_F, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((y0, y0 + 0.045), (y1 - 0.045, y1), (0.925, 0.970)):
        p.add(d, c.box(x0, x1, ya, yb, FACE, DOOR_F, slot="metal", bev=0.002, seg=1))
    # the mesh: vertical bars between the rails, horizontal bars between the stiles, in the same plane
    for i in range(9):
        x = -0.420 + i * 0.105
        p.add(d, kit.cyl(0.0075, y0 + 0.040, y1 - 0.040, (x, 0.211), "y", 8, slot="metal", bev=0))
    for y in (0.240, 0.380, 0.520, 0.660, 0.800, 1.100, 1.240, 1.380, 1.520, 1.660):
        p.add(d, kit.cyl(0.0075, x0 + 0.040, x1 - 0.040, (y, 0.211), "x", 8, slot="metal", bev=0))
    # the lock plate and pull handle on the opening edge, at the mid rail
    p.add(d, c.box(0.400, 0.490, 0.885, 1.010, DOOR_F - 0.002, DOOR_F + 0.008, slot="plastic", bev=0.002, seg=1))
    p.add(d, kit.cyl(0.018, DOOR_F + 0.006, DOOR_F + 0.020, (0.445, 0.948), "z", 12, slot="metal", bev=0.001))
    for hy in (0.900, 0.995):
        p.add(d, kit.cyl(0.009, DOOR_F + 0.006, DOOR_F + 0.040, (0.445, hy), "z", 10, slot="metal", bev=0.001))
    p.add(d, kit.cyl(0.010, 0.905, 0.990, (0.445, DOOR_F + 0.038), "y", 10, slot="plastic", bev=0.001))
    # hinge leaves let into the back of the hanging stile
    for y in (0.400, 1.000, 1.620):
        p.add(d, c.box(x0 + 0.004, x0 + 0.042, y - 0.038, y + 0.038, FACE - 0.003, FACE + 0.003, slot="metal",
                       bev=0.001, seg=1))


def contents(p):
    # kit bags lying on the shelves, a helmet and folded uniforms up top, boots on the floor
    def duffel(cx, y, z, turn, slot):
        got = [kit.cyl(0.105, cx - 0.240, cx + 0.240, (y + 0.105, z), "x", 16, slot=slot, bev=0.002)]
        for bx in (-0.150, 0.150):
            got.append(kit.cyl(0.110, cx + bx - 0.016, cx + bx + 0.016, (y + 0.105, z), "x", 16, slot="plastic",
                               bev=0.001))
        for q in got:
            q.rot("Y", turn, (cx, y + 0.105, z))
            p.add("clutter", q)

    duffel(-0.240, 0.100, -0.040, 0.06, "fabric")
    duffel(0.260, SHELVES[0], -0.030, -0.08, "fabric")
    # a second bag upright-ended on the top shelf left, and the helmet beside it
    duffel(-0.270, SHELVES[1], -0.060, 0.04, "enamel")
    helmet = kit.lathe([(0.0, 0.0), (0.010, 0.110), (0.050, 0.145), (0.110, 0.150), (0.150, 0.105),
                        (0.160, 0.0)], (0.250, SHELVES[1], -0.040), "y", 20, slot="fabric", bev=0.001)
    p.add("clutter", helmet)
    p.add("clutter", kit.cyl(0.153, SHELVES[1] + 0.018, SHELVES[1] + 0.032, (0.250, -0.040), "y", 20,
                             slot="plastic", bev=0.001))
    # folded uniforms in stacks on the middle shelf
    for cx in (-0.300, -0.050):
        y = SHELVES[0]
        for slot, h in (("fabric", 0.045), ("enamel", 0.040), ("fabric", 0.045)):
            p.add("clutter", c.box(cx - 0.110, cx + 0.110, y, y + h, -0.140, 0.080, slot=slot, bev=0.010, seg=2))
            y += h + 0.003
    # boots on the floor at the front, toes towards the mesh
    for cx in (-0.360, -0.220, 0.300):
        p.add("clutter", c.box(cx - 0.045, cx + 0.045, 0.100, 0.135, -0.060, 0.140, slot="plastic", bev=0.006, seg=2))
        p.add("clutter", c.box(cx - 0.045, cx + 0.045, 0.135, 0.340, -0.060, 0.005, slot="fabric", bev=0.008, seg=2))


def gear_locker(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"gear_locker_{state}", "gear_locker", state, f"gear_locker_{other}", lootable=True)
    carcass(p)
    door(p)
    p.hinge("door", (HINGE_X, 0.0, HINGE_Z), -OPEN if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.445, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"gear_locker_closed": lambda: gear_locker("closed"),
            "gear_locker_open": lambda: gear_locker("open")}
