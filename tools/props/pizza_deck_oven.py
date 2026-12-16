"""The two-deck pizza oven (S107 batch 56), not lootable: `pizza_deck_oven`. 1.20 x 1.72 x 1.05 m.

A gas deck oven against the kitchen wall: a stainless stand with an undershelf, two stacked chambers each with a
front door (a pull bar on stand-offs and a dark window), a control hood on top with two dials and a thermometer, and
a flue collar at the back."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.72, 1.05
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FZ = 0.445                      # the chambers' front face


def stand(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.545, sz * 0.405
            p.add("body", c.box(x - 0.025, x + 0.025, 0.0, 0.46, z - 0.025, z + 0.025, slot="metal", bev=0.003))
            p.add("body", kit.cyl(0.032, 0.0, 0.016, (x, z), "y", 10, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.57, 0.57, 0.20, 0.225, -0.43, 0.43, slot="metal", bev=0.004))
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.44, 0.50, BACK + 0.02, FZ + 0.01, slot="metal", bev=0.005))


def deck(p, y0):
    y1 = y0 + 0.40
    p.add("body", c.box(-HW, HW, y0, y1, BACK + 0.03, FZ, slot="enamel", bev=0.008))
    # the door: a face slightly proud, its window, the pull bar on stand-offs
    p.add("body", c.box(-0.54, 0.54, y0 + 0.045, y1 - 0.045, FZ, FZ + 0.020, slot="metal", bev=0.004))
    p.add("body", c.box(-0.36, 0.36, y0 + 0.11, y0 + 0.27, FZ + 0.020, FZ + 0.024, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.frame_loft(-0.38, 0.38, y0 + 0.095, y0 + 0.285, [(0.0, FZ + 0.019), (0.0, FZ + 0.026),
                                                                    (0.014, FZ + 0.026), (0.014, FZ + 0.019)],
                               slot="metal"))
    for x in (-0.40, 0.40):
        p.add("body", kit.cyl(0.009, FZ + 0.020, FZ + 0.060, (x, y1 - 0.095), "z", 10, slot="metal", bev=0))
    p.add("body", kit.cyl(0.014, -0.42, 0.42, (y1 - 0.095, FZ + 0.062), "x", 12, slot="metal", bev=0.001))
    # the chamber's seams
    p.add("body", c.box(-HW, HW, y0 + 0.005, y0 + 0.015, FZ - 0.001, FZ + 0.0015, slot="plastic", bev=0, seg=1))


def hood(p):
    y0 = 1.30
    p.add("body", c.box(-HW, HW, y0, 1.50, BACK + 0.03, FZ, slot="enamel", bev=0.008))
    p.add("body", c.box(-0.54, 0.54, y0 + 0.02, 1.48, FZ, FZ + 0.015, slot="metal", bev=0.004))
    for x in (-0.22, 0.14):                                 # two dials with a mark each
        p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.034), (0.008, 0.036), (0.030, 0.028), (0.034, 0.0)],
                                (x, 1.40, FZ + 0.015), "z", 18, slot="plastic", bev=0))
        p.add("body", c.box(x - 0.003, x + 0.003, 1.40 + 0.008, 1.40 + 0.030, FZ + 0.044, FZ + 0.047, slot="enamel",
                            bev=0, seg=1))
    # the thermometer: a dial under glass
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.046), (0.006, 0.050), (0.016, 0.050), (0.018, 0.0)],
                            (0.36, 1.40, FZ + 0.015), "z", 20, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.016, 0.0), (0.016, 0.040)], (0.36, 1.40, FZ + 0.015), "z", 20, slot="paper", bev=0))
    p.add("body", c.box(0.358, 0.362, 1.40, 1.436, FZ + 0.0315, FZ + 0.0335, slot="plastic", bev=0, seg=1)
          .rot("Z", math.radians(-40), (0.36, 1.40, FZ + 0.03)))
    # the flue: a collar on the roof and a stack up the back
    p.add("body", c.box(-0.30, 0.30, 1.50, 1.56, BACK + 0.05, BACK + 0.45, slot="metal", bev=0.005))
    p.add("body", c.box(-0.18, 0.18, 1.56, H, BACK + 0.08, BACK + 0.36, slot="metal", bev=0.004))
    p.add("body", c.box(-0.20, 0.20, H - 0.04, H, BACK + 0.06, BACK + 0.38, slot="metal", bev=0.003))


def pizza_deck_oven():
    p = c.Prop("pizza_deck_oven", "pizza_deck_oven")
    stand(p)
    deck(p, 0.50)
    deck(p, 0.90)
    hood(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.8)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pizza_deck_oven": pizza_deck_oven}
