"""The dial temperature gauge (S107 batch 59), not lootable: `temperature_gauge`. 0.16 x 0.16 x 0.06 m.

A round dial thermometer for a cooler wall: the origin is at its own bottom, the room lifts it. A steel can and bezel,
a pale face with eleven ticks over a three-quarter sweep, a blue-ish and a red-ish zone tab (plain greys), a needle on a
hub, and a short probe stem out of the back."""
import math

import common as c
from common import kit

W, H, D = 0.16, 0.153, 0.06
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CY = 0.0765


def temperature_gauge():
    p = c.Prop("temperature_gauge", "temperature_gauge")
    p.add("body", kit.cyl(0.072, BACK + 0.012, 0.004, (0.0, CY), "z", 24, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.010, BACK, BACK + 0.012, (0.0, CY), "z", 12, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.004, 0.0765), (0.022, 0.0765), (0.026, 0.0705), (0.026, 0.066), (0.004, 0.066)],
                            (0.0, CY, 0.0), "z", 28, closed=True, slot="metal", bev=0.0008))
    p.add("body", kit.cyl(0.066, 0.002, 0.010, (0.0, CY), "z", 28, slot="enamel", bev=0))
    for i in range(11):
        a = math.radians(225 - 270 * i / 10)
        long_ = i % 5 == 0
        t = c.box(-0.0025 if long_ else -0.0015, 0.0025 if long_ else 0.0015, 0.050, 0.064 if long_ else 0.058,
                  0.010, 0.0118, slot="plastic", bev=0, seg=1)
        # the box stands up from the dial centre; turn it round the centre
        t.move(0, CY - 0.0, 0).rot("Z", a - math.pi / 2, (0.0, CY, 0.0))
        p.add("body", t)
    for a0, a1, slot in ((225, 190, "fabric"), (-20, -45, "plastic")):
        ang = math.radians((a0 + a1) / 2)
        t = c.box(-0.010, 0.010, 0.040, 0.046, 0.010, 0.0116, slot=slot, bev=0, seg=1)
        t.move(0, CY, 0).rot("Z", ang - math.pi / 2, (0.0, CY, 0.0))
        p.add("body", t)
    n = c.box(-0.0022, 0.0022, -0.014, 0.056, 0.0125, 0.0145, slot="plastic", bev=0.0004, seg=1)
    n.move(0, CY, 0).rot("Z", math.radians(35), (0.0, CY, 0.0))
    p.add("body", n)
    p.add("body", kit.cyl(0.008, 0.010, 0.0175, (0.0, CY), "z", 12, slot="metal", bev=0.0005))
    p.anchors["front"] = (0.0, CY, FRONT + 0.35)
    p.anchors["interact"] = (0.0, CY, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"temperature_gauge": temperature_gauge}
