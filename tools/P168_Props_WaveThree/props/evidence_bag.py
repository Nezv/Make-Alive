"""The evidence bag (S107 batch 50), lootable: `evidence_bag_closed` and `evidence_bag_open`.
0.40 x 0.474 x 0.18 m.

A large paper exhibit bag standing on the evidence-room floor: a bulging
paper body tapering to a sealed top, the seal flap folded over the front
with its tape strip and a blank label plate with ruled lines (no text).
Shut, the flap lies across the top and down the front; open, the flap is
folded back on its hinge and the dark mouth shows the bag is empty, the
same body mesh in both states."""
import math

import common as c
from common import kit
from toilet import rounded

W, H, D = 0.40, 0.474, 0.18
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RIM = 0.460                       # top of the paper body, where the flap hinges
HINGE = (0.0, RIM, BACK + 0.018)
OPEN = -math.radians(112)         # axis x: the flap folds up and back


def body(p):
    # the bulging paper body: rings out to a belly, then in to the sealed rim
    rings = [rounded(y, w, d, r, 0.0) for y, w, d, r in (
        (0.000, 0.340, 0.130, 0.030),
        (0.020, 0.370, 0.155, 0.035),
        (0.160, 0.395, 0.175, 0.045),
        (0.300, 0.385, 0.170, 0.045),
        (0.410, 0.355, 0.150, 0.040),
        (RIM, 0.335, 0.140, 0.035))]
    p.add("body", c.loft(rings, "paper", bev=0.002, seg=1))
    # the dark mouth just above the body's top cap, hidden by the shut flap
    p.add("body", c.box(-0.150, 0.150, RIM - 0.006, RIM + 0.002, -0.055, 0.055,
                        slot="plastic", bev=0.001, seg=1))
    # the blank label plate on the front belly, with three ruled lines (no text)
    p.add("body", c.box(-0.110, 0.110, 0.190, 0.330, 0.080, 0.087, slot="fabric", bev=0.001, seg=1))
    for y in (0.230, 0.260, 0.290):
        p.add("body", c.box(-0.085, 0.085, y, y + 0.005, 0.086, 0.090, slot="enamel", bev=0, seg=1))
    for x in (-0.095, 0.095):
        for y in (0.205, 0.315):
            p.add("body", kit.cyl(0.005, 0.086, 0.090, (x, y), "z", 8, slot="plastic", bev=0))


def flap(p):
    f = "flap"
    # the top fold: a horizontal panel across the mouth on the hinge at the back rim
    p.add(f, c.box(-0.165, 0.165, RIM - 0.002, RIM + 0.010, BACK + 0.018, 0.072,
                   slot="paper", bev=0.002, seg=1))
    # the fold-down front lip, hanging over the body's front below the rim
    p.add(f, c.box(-0.165, 0.165, RIM - 0.095, RIM + 0.001, 0.068, 0.078,
                   slot="paper", bev=0.002, seg=1))
    # the tape seal strip down the centre of the lip and across the top fold
    p.add(f, c.box(-0.030, 0.030, RIM - 0.095, RIM, 0.078, 0.084, slot="plastic", bev=0.001, seg=1))
    p.add(f, c.box(-0.030, 0.030, RIM + 0.009, RIM + 0.014, -0.020, 0.072,
                   slot="plastic", bev=0.001, seg=1))
    # hinge knuckles on the fold line at the back
    for x in (-0.110, 0.110):
        p.add(f, kit.cyl(0.010, x - 0.035, x + 0.035, (RIM, BACK + 0.018), "x", 10,
                         slot="paper", bev=0.001))


def evidence_bag(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"evidence_bag_{state}", "evidence_bag", state, f"evidence_bag_{other}", lootable=True)
    body(p)
    flap(p)
    p.hinge("flap", HINGE, OPEN if state == "open" else 0.0, axis="x")
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.26, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"evidence_bag_closed": lambda: evidence_bag("closed"),
            "evidence_bag_open": lambda: evidence_bag("open")}
