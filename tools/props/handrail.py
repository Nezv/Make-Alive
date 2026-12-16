"""The stair handrail (S107 batch 53), not lootable: `handrail`. 1.80 x 1.42 x 0.20 m.

On the stairwell wall beside a flight, flat backed, so the origin is at its own bottom and the room lifts it
along the pitch: one stainless rail climbing at stair pitch between returned ends, held off the wall on three
brackets, each a short arm from an oval wall plate out from the wall up to the underside of the rail, with
fixing screws through the plates, and a newel post with a foot plate carrying the low end. Inclined and long,
unlike the short level bathroom `grab_rail`."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.42, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RAIL_Z = 0.030
LOW = (-0.650, 0.420)                # rail centreline ends (x, y), pitch atan(0.90 / 1.30)
HIGH = (0.650, 1.320)
DROP = 0.170                         # a bracket plate's centre this far below the rail above it


def on_rail(t):
    return (LOW[0] + (HIGH[0] - LOW[0]) * t, LOW[1] + (HIGH[1] - LOW[1]) * t)


def handrail():
    p = c.Prop("handrail", "handrail")
    # the rail itself: straight between the ends, each end returned down and back towards the wall
    p.add("body", c.tube([(-0.730, 0.310, -0.005), (-0.700, 0.365, 0.018), (LOW[0], LOW[1], RAIL_Z),
                          (HIGH[0], HIGH[1], RAIL_Z), (0.700, 1.375, 0.018), (0.730, 1.345, -0.005)],
                         0.024, 14, closed=False, slot="metal"))
    # a newel post at the foot of the flight, from the rail's low end down to its foot plate at the origin
    p.add("body", c.tube([(-0.660, 0.024, RAIL_Z), (-0.660, 0.300, RAIL_Z), (-0.657, 0.405, RAIL_Z)],
                         0.016, 12, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.046, 0.0, 0.018, (-0.660, RAIL_Z), "y", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.025, 0.018, 0.052, (-0.660, RAIL_Z), "y", 12, slot="metal", bev=0.001))
    # three brackets: oval wall plate, screws, and a short arm out from the wall up to the rail
    for t in (0.18, 0.50, 0.82):
        x, ry = on_rail(t)
        cy = ry - DROP
        p.add("body", kit.section(kit.ellipse(0.034, 0.085, 20, x, cy), BACK, BACK + 0.018,
                                  slot="metal", bev=0.001, seg=1))
        for sy in (-1, 1):
            p.add("body", kit.cyl(0.007, BACK + 0.017, BACK + 0.021, (x, cy + sy * 0.052), "z", 10,
                                  slot="plastic", bev=0))
        p.add("body", c.tube([(x, cy, BACK + 0.016), (x, cy, -0.010), (x, cy + 0.055, 0.018),
                              (x, ry - 0.018, RAIL_Z)], 0.011, 10, closed=False, slot="metal"))
        p.add("body", kit.cyl(0.019, BACK + 0.014, BACK + 0.034, (x, cy), "z", 12, slot="metal", bev=0.001))
    p.anchors["front"] = (0.0, 0.87, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.87, RAIL_Z)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"handrail": handrail}
