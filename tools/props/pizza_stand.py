"""The pizza serving stand (S107 batch 56), not lootable: `pizza_stand`. 0.40 x 0.30 x 0.40 m.

A table-top stand for a whole pizza: a heavy round foot, a short stem with a knop and a wide shallow metal dish with a
raised rim, a cut pizza on it. Sits on any table; the origin is at its foot."""
import math

import common as c
from common import kit

W, H, D = 0.40, 0.30, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TRAY_Y = 0.195


def stand(p):
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.110), (0.008, 0.115), (0.018, 0.095), (0.030, 0.060), (0.036, 0.0)],
                            (0.0, 0.0, 0.0), "y", 28, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.030, 0.020), (0.060, 0.026), (0.090, 0.022), (0.110, 0.030), (0.140, 0.034),
                             (0.166, 0.060), (0.190, 0.080)], (0.0, 0.0, 0.0), "y", 20, slot="metal", bev=0))
    # the dish: a shallow cone with a rolled rim
    p.add("body", kit.lathe([(TRAY_Y - 0.020, 0.0), (TRAY_Y - 0.020, 0.075), (TRAY_Y - 0.004, 0.185),
                             (TRAY_Y + 0.004, 0.196), (TRAY_Y + 0.016, 0.198), (TRAY_Y + 0.020, 0.190),
                             (TRAY_Y + 0.010, 0.180), (TRAY_Y + 0.0, 0.0)], (0.0, 0.0, 0.0), "y", 32, slot="metal",
                            bev=0))


def pizza(p):
    y, r = TRAY_Y + 0.001, 0.170
    p.add("clutter", kit.lathe([(y, 0.0), (y, r), (y + 0.012, r + 0.012), (y + 0.024, r + 0.008), (y + 0.018, r - 0.012),
                                (y + 0.008, r - 0.014), (y + 0.008, 0.0)], (0.0, 0.0, 0.0), "y", 30, slot="paper",
                               bev=0))
    for k in range(4):
        a = math.radians(k * 45 + 22.5)
        p.add("clutter", c.box(-0.0016, 0.0016, y + 0.008, y + 0.0105, -r - 0.004, r + 0.004, slot="plastic", bev=0,
                               seg=1).rot("Y", a))
    for k in range(10):
        a = k * 2.399
        rr = 0.03 + 0.12 * ((k * 0.37) % 1.0)
        p.add("clutter", kit.cyl(0.015, y + 0.008, y + 0.015, (rr * math.cos(a), rr * math.sin(a)), "y", 8,
                                 slot="enamel" if k % 2 else "plastic", bev=0))


def pizza_stand():
    p = c.Prop("pizza_stand", "pizza_stand")
    stand(p)
    pizza(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pizza_stand": pizza_stand}
