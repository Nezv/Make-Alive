"""The clothes hamper (S107 batch 61), not lootable: `clothes_hamper`. 0.46 x 0.65 x 0.38 m.

A rectangular woven laundry hamper with rounded corners, slightly wider at the top, on four short feet: horizontal weave
bands round the body, a stout rim, a hinged lid with a rope handle, and a fabric liner showing at the rim."""
import math

import common as c
from common import kit

W, H, D = 0.46, 0.65, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ring(w, d, r, y, k=4):
    """A rounded rectangle at height y, w by d across (x, z), corners r with k points: the same count every time."""
    pts = []
    for (cx, cz, a0) in ((w / 2 - r, d / 2 - r, 0), (-(w / 2 - r), d / 2 - r, 90), (-(w / 2 - r), -(d / 2 - r), 180), (w / 2 - r, -(d / 2 - r), 270)):
        for i in range(k + 1):
            a = math.radians(a0 + 90 * i / k)
            pts.append((cx + r * math.cos(a), y, cz + r * math.sin(a)))
    return pts


def hamper(p):
    # four short feet
    for x in (-0.17, 0.17):
        for z in (-0.12, 0.12):
            p.add("body", c.box(x - 0.022, x + 0.022, 0.0, 0.045, z - 0.022, z + 0.022, slot="wood", bev=0.004, seg=1))
    # the body: a tapering rounded box, wider at the top; the back is NOT flat, it stands free
    def w(y):
        return 0.38 + (y - 0.04) / 0.50 * 0.04
    def d(y):
        return 0.30 + (y - 0.04) / 0.50 * 0.04
    ys = [0.040, 0.540]
    p.add("body", c.loft([ring(w(y), d(y), 0.050, y) for y in ys], "wood", 0.0, cap0=True, cap1=True))
    # woven bands standing out of the wall
    for i in range(9):
        y = 0.075 + i * 0.052
        p.add("body", c.loft([ring(w(y) + 0.008, d(y) + 0.008, 0.054, y - 0.012), ring(w(y) + 0.014, d(y) + 0.014, 0.057, y),
                              ring(w(y) + 0.008, d(y) + 0.008, 0.054, y + 0.012)], "wood", 0.0, cap0=False, cap1=False))
    # rim
    p.add("body", c.loft([ring(w(0.54) + 0.024, d(0.54) + 0.024, 0.060, 0.526), ring(w(0.54) + 0.030, d(0.54) + 0.030, 0.063, 0.540),
                          ring(w(0.54) + 0.024, d(0.54) + 0.024, 0.060, 0.556)], "wood", 0.0, cap0=False, cap1=False))
    # the cloth liner bulging over the rim
    p.add("body", c.loft([ring(0.404, 0.324, 0.052, 0.552), ring(0.408, 0.328, 0.055, 0.575), ring(0.396, 0.316, 0.052, 0.590)],
                         "fabric", 0.0, cap0=False, cap1=True))
    # the lid, sitting on the rim, with a rope handle
    p.add("body", c.loft([ring(0.448, 0.368, 0.062, 0.575), ring(0.450, 0.370, 0.063, 0.592), ring(0.420, 0.340, 0.058, 0.610),
                          ring(0.350, 0.270, 0.050, 0.618)], "wood", 0.0, cap0=False, cap1=True))
    p.add("body", c.tube([(-0.085, 0.612, 0.0), (-0.075, 0.640, 0.0), (0.075, 0.640, 0.0), (0.085, 0.612, 0.0)], 0.008, 8,
                         closed=False, slot="fabric"))


def clothes_hamper():
    p = c.Prop("clothes_hamper", "clothes_hamper")
    hamper(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"clothes_hamper": clothes_hamper}
