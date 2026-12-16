"""The ammunition cabinet (S107 batch 40), lootable: `ammo_cabinet_closed` and `ammo_cabinet_open`. 1.00 x 1.85 x 0.50 m (with the hasp staple).

Against a wall in the military weapons vault, flat backed: a riveted steel carcass with three shelves, one heavy
door on strap hinges at the right carrying louvre vents top and bottom, a padlock hasp and a blank plate,
the locking bolts standing out of its back edge. Shut, the shelves are full of ammunition cans (`clutter`); open, the
door is back and the cabinet bare. The single steel door and the vents keep it apart from the wooden cabinet and the
safe."""
import math

import common as c
from common import kit

W, H, D = 1.00, 1.85, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.175                      # the carcass front; the door lies on it
HINGE_X, HINGE_Z = 0.472, 0.205
OPEN = math.radians(112)
SHELVES = (0.480, 0.930, 1.380)   # the tops of the shelves inside


def carcass(p):
    p.add("body", c.box(-0.460, 0.460, 0.0, 0.070, BACK + 0.020, 0.120, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.440, s * HW))
        p.add("body", c.box(x0, x1, 0.070, H, BACK, FACE, slot="metal", bev=0.004, seg=1))          # sides
        x0, x1 = sorted((s * 0.415, s * HW))
        p.add("body", c.box(x0, x1, 0.070, H, FACE, FACE + 0.025, slot="metal", bev=0.002, seg=1))  # face frame
    p.add("body", c.box(-0.440, 0.440, H - 0.045, H, BACK, FACE, slot="metal", bev=0.003, seg=1))   # top
    p.add("body", c.box(-0.440, 0.440, 0.070, 0.105, BACK, FACE, slot="metal", bev=0.002, seg=1))   # floor
    p.add("body", c.box(-0.440, 0.440, 0.105, H - 0.045, BACK, BACK + 0.018, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.415, 0.415, H - 0.045, H, FACE, FACE + 0.025, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.415, 0.415, 0.070, 0.120, FACE, FACE + 0.025, slot="metal", bev=0.002, seg=1))
    for y in SHELVES:
        p.add("body", c.box(-0.435, 0.435, y - 0.022, y, BACK + 0.025, 0.160, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-0.435, 0.435, y, y + 0.024, 0.132, 0.160, slot="plastic", bev=0.001, seg=1))
    # rivets down the face frame and round the top plate
    for s in (-1, 1):
        for y in (0.250, 0.650, 1.050, 1.450, 1.750):
            p.add("body", kit.cyl(0.007, FACE + 0.020, FACE + 0.030, (s * 0.457, y), "z", 8, slot="metal", bev=0.001))
    # hinge knuckles on the door's own axis, at the right edge
    for y in (0.350, 0.950, 1.550):
        p.add("body", kit.lathe([(-0.060, 0.016), (0.060, 0.016)], (HINGE_X, y, HINGE_Z), "y", 10,
                                slot="plastic", bev=0))


def door(p):
    d = "door"
    p.add(d, c.box(-0.465, 0.465, 0.095, 1.815, FACE, FACE + 0.048, slot="metal", bev=0.006, seg=2))
    # a pressed frame line near the edge
    for x0, x1, y0, y1 in ((-0.405, -0.385, 0.155, 1.755), (0.385, 0.405, 0.155, 1.755),
                           (-0.405, 0.405, 0.155, 0.178), (-0.405, 0.405, 1.732, 1.755)):
        p.add(d, c.box(x0, x1, y0, y1, FACE + 0.048, FACE + 0.053, slot="plastic", bev=0.001, seg=1))
    # louvre vents: five slots top and bottom, dark against the steel
    for y0 in (1.560, 1.620, 1.680):
        p.add(d, c.box(-0.300, 0.300, y0, y0 + 0.028, FACE + 0.048, FACE + 0.052, slot="plastic", bev=0.001, seg=1))
    for y0 in (0.230, 0.290, 0.350):
        p.add(d, c.box(-0.300, 0.300, y0, y0 + 0.028, FACE + 0.048, FACE + 0.052, slot="plastic", bev=0.001, seg=1))
    # the blank plate, the hasp and its staple, at the opening edge
    p.add(d, c.box(-0.340, -0.060, 0.890, 1.020, FACE + 0.048, FACE + 0.054, slot="enamel", bev=0.002, seg=1))
    p.add(d, c.box(-0.440, -0.330, 0.915, 0.995, FACE + 0.048, FACE + 0.058, slot="metal", bev=0.002, seg=1))
    p.add(d, kit.cyl(0.012, -0.363, -0.339, (0.955, FACE + 0.062), "x", 8, slot="plastic", bev=0))
    p.add(d, c.tube([(-0.410, 0.955, FACE + 0.056), (-0.410, 0.955, FACE + 0.068), (-0.360, 0.955, FACE + 0.068),
                     (-0.360, 0.955, FACE + 0.056)], 0.007, 8, closed=False, slot="metal"))
    # strap hinge leaves on the front, bolts standing out of the back edge
    for y in (0.350, 0.950, 1.550):
        p.add(d, c.box(0.300, 0.465, y - 0.035, y + 0.035, FACE + 0.048, FACE + 0.056, slot="plastic", bev=0.001, seg=1))
        p.add(d, c.box(0.438, 0.468, y - 0.035, y + 0.035, FACE - 0.004, FACE + 0.004, slot="metal", bev=0.001, seg=1))
    for y in (0.450, 0.950, 1.450):
        p.add(d, kit.cyl(0.011, 0.150, FACE, (-0.432, y), "z", 10, slot="metal", bev=0.001))


def contents(p):
    # ammunition cans in rows on every shelf and the floor: body, lid strip and wire handle
    levels = [(0.105, 3), *[(y, 3) for y in SHELVES]]
    for li, (y, count) in enumerate(levels):
        for i in range(count):
            x = -0.285 + i * 0.285
            w, h, dep = 0.250, 0.150 if li < 3 else 0.130, 0.170
            slot = "fabric" if (i + li) % 2 else "metal"
            p.add("clutter", c.box(x - w / 2, x + w / 2, y, y + h, -0.140, -0.140 + dep, slot=slot, bev=0.005, seg=1))
            p.add("clutter", c.box(x - w / 2 - 0.006, x + w / 2 + 0.006, y + h, y + h + 0.022,
                                   -0.146, -0.140 + dep + 0.006, slot="plastic", bev=0.002, seg=1))
            p.add("clutter", c.tube([(x - 0.070, y + h + 0.020, -0.055), (x, y + h + 0.070, -0.055),
                                     (x + 0.070, y + h + 0.020, -0.055)], 0.005, 6, closed=False, slot="metal"))


def ammo_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"ammo_cabinet_{state}", "ammo_cabinet", state, f"ammo_cabinet_{other}", lootable=True)
    carcass(p)
    door(p)
    p.hinge("door", (HINGE_X, 0.0, HINGE_Z), OPEN if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (-0.385, 0.955, FRONT)
    p.col = [(-HW, HW, 0.0, H, -0.252, 0.252)]
    return p


BUILDERS = {"ammo_cabinet_closed": lambda: ammo_cabinet("closed"),
            "ammo_cabinet_open": lambda: ammo_cabinet("open")}
