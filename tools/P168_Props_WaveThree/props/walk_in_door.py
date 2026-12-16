"""The walk-in cooler door (S107 batch 57), not lootable: `walk_in_door`. 1.00 x 2.10 x 0.20 m.

A shut insulated door in its steel frame, set in the wall of the pizzeria's cold room: a white panel with a dark
gasket border, a stainless kick plate, two heavy hinge straps on the left, a lever latch with a pull loop and a
safety release on the right, a round dial thermometer at eye height and a threshold plate on the floor."""
import common as c
from common import kit

W, H, D = 1.00, 2.10, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.040                      # the door's face
JAMB = 0.070


def frame(p):
    p.add("body", c.box(-HW, -HW + JAMB, 0.0, H, BACK, FRONT, slot="metal", bev=0.004))
    p.add("body", c.box(HW - JAMB, HW, 0.0, H, BACK, FRONT, slot="metal", bev=0.004))
    p.add("body", c.box(-HW + JAMB, HW - JAMB, H - 0.090, H, BACK, FRONT, slot="metal", bev=0.004))
    # the sill
    p.add("body", c.box(-HW + JAMB, HW - JAMB, 0.0, 0.020, BACK, FRONT, slot="metal", bev=0.003))


def door(p):
    x0, x1 = -HW + JAMB + 0.004, HW - JAMB - 0.004
    y0, y1 = 0.026, H - 0.094
    p.add("body", c.box(x0, x1, y0, y1, BACK + 0.030, FACE - 0.010, slot="enamel", bev=0.006))
    # the gasket border, proud of the panel
    for xa, xb, ya, yb in ((x0, x0 + 0.030, y0, y1), (x1 - 0.030, x1, y0, y1),
                           (x0 + 0.030, x1 - 0.030, y1 - 0.030, y1), (x0 + 0.030, x1 - 0.030, y0, y0 + 0.030)):
        p.add("body", c.box(xa, xb, ya, yb, FACE - 0.010, FACE, slot="plastic", bev=0.002, seg=1))
    # the stainless kick plate and a bumper strip above it
    p.add("body", c.box(x0 + 0.030, x1 - 0.030, y0 + 0.030, 0.290, FACE, FACE + 0.006, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(x0 + 0.030, x1 - 0.030, 0.290, 0.310, FACE, FACE + 0.004, slot="plastic", bev=0.001, seg=1))
    # hinge straps on the left, wrapped round the edge
    for y in (0.40, 1.65):
        p.add("body", c.box(x0, x0 + 0.20, y, y + 0.090, FACE, FACE + 0.014, slot="metal", bev=0.003, seg=1))
        p.add("body", kit.cyl(0.020, y - 0.005, y + 0.095, (x0 - 0.012, FACE - 0.005), "y", 10, slot="metal", bev=0))
    # the latch: a base plate, a lever and the pull loop, on the right at hand height
    hx = x1 - 0.100
    p.add("body", c.box(hx - 0.060, hx + 0.060, 0.93, 1.20, FACE, FACE + 0.014, slot="metal", bev=0.004))
    p.add("body", c.box(hx - 0.020, hx + 0.020, 0.97, 1.12, FACE + 0.014, FACE + 0.028, slot="plastic", bev=0.004,
                        seg=1))
    for y in (0.99, 1.10):
        p.add("body", c.box(hx - 0.012, hx + 0.012, y - 0.008, y + 0.008, FACE + 0.028, FACE + 0.056, slot="metal",
                            bev=0.002, seg=1))
    p.add("body", kit.cyl(0.011, 0.99, 1.10, (hx, FACE + 0.048), "y", 8, slot="metal", bev=0))
    # the inside release, a red-ish knob (a plain disc) under the latch
    p.add("body", kit.cyl(0.022, FACE + 0.018, FACE + 0.030, (hx, 0.84), "z", 12, slot="plastic", bev=0.001))
    # the thermometer: a ring and a pale face with a needle
    p.add("body", kit.lathe([(FACE + 0.0, 0.045), (FACE + 0.012, 0.047), (FACE + 0.018, 0.040)], (-0.02, 1.58, 0.0), "z",
                            20, slot="metal", bev=0))
    p.add("body", kit.cyl(0.037, FACE + 0.012, FACE + 0.017, (-0.02, 1.58), "z", 20, slot="paper", bev=0))
    p.add("body", c.box(-0.022, -0.018, 1.58, 1.610, FACE + 0.017, FACE + 0.020, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(-0.02, 0.012, 1.576, 1.584, FACE + 0.017, FACE + 0.020, slot="plastic", bev=0, seg=1))


def walk_in_door():
    p = c.Prop("walk_in_door", "walk_in_door")
    frame(p)
    door(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.8)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"walk_in_door": walk_in_door}
