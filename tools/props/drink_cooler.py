"""The tall glass-door drink fridge (S107), lootable: `drink_cooler_closed` and `drink_cooler_open`. 0.70 x 2.00 x 0.65 m.

A compressor base with a louvred front, white walls, a slanted sign header, fan grilles on the right side, five shelves
of bottles and cans, and one door that is its dark frame and bar handle only (no glass slot)."""
import math

import common as c
from common import kit

W, H, D = 0.70, 2.00, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SO, SI = 0.343, 0.303                       # the side walls
FZ = 0.262                                  # the carcass's front, the door's back
LEVELS = (0.262, 0.560, 0.858, 1.156, 1.454)  # what stands on each shelf starts here


def grille(p, x, y, z, r, s=1):
    """A fan behind a ring and spokes, on a side face at x looking s along x."""
    def at(t0, t1):
        return sorted((x + s * t0, x + s * t1))

    a, b = at(0.0, 0.002)
    p.add("body", kit.cyl(r, a, b, (y, z), "x", 20, slot="plastic", bev=0))
    a, b = at(0.0, 0.007)
    for r0, r1 in ((r - 0.004, r + 0.010), (r * 0.52, r * 0.52 + 0.009)):
        p.add("body", kit.lathe([(a, r0), (a, r1), (b, r1), (b, r0)], (0, y, z), "x", 20, closed=True,
                                slot="metal", bev=0))
    for k in range(3):
        bar = c.box(a, b - 0.001, y - 0.005, y + 0.005, z - r, z + r, slot="metal", bev=0)
        p.add("body", bar.rot_x(math.pi * k / 3, (0, y, z)))
    a, b = at(0.0, 0.007)
    p.add("body", kit.cyl(r * 0.2, a, b, (y, z), "x", 12, slot="metal", bev=0))


def bottle(x, y, z, slot, label="paper", h=0.235, r=0.035, n=8):
    k = h / 0.235
    return [kit.lathe([(0.0, r * 0.84), (0.010 * k, r), (0.148 * k, r), (0.200 * k, r * 0.40), (0.218 * k, r * 0.40),
                       (0.219 * k, r * 0.50), (h, r * 0.50)], (x, y, z), "y", n, slot=slot, bev=0),
            kit.lathe([(0.055 * k, r + 0.0015), (0.120 * k, r + 0.0015)], (x, y, z), "y", n, slot=label, bev=0)]


def can(x, y, z, slot, h=0.115, r=0.033, n=8):
    return [kit.lathe([(0.0, r * 0.82), (0.008, r), (h - 0.008, r), (h, r * 0.82)], (x, y, z), "y", n,
                      slot=slot, bev=0),
            kit.lathe([(h, r * 0.62), (h + 0.002, r * 0.62)], (x, y, z), "y", n, slot="metal", bev=0)]


def carcass(p):
    for x in (-0.30, 0.30):
        for z in (-0.28, 0.24):
            p.add("body", kit.cyl(0.020, 0.0, 0.034, (x, z), "y", 12, slot="plastic", bev=0))
    p.add("body", c.box(-SO, SO, 0.030, 0.240, BACK, 0.300, slot="enamel", bev=0.005))
    p.add("body", c.box(-0.295, 0.295, 0.062, 0.205, 0.300, 0.302, slot="plastic", bev=0))
    for i in range(6):
        y = 0.072 + 0.023 * i
        p.add("body", c.box(-0.290, 0.290, y, y + 0.010, 0.301, 0.308, slot="metal", bev=0.0015, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * SI, s * SO))
        p.add("body", c.box(x0, x1, 0.240, 1.760, BACK, FZ, slot="enamel", bev=0.003))
    p.add("body", c.box(-SI, SI, 0.240, 1.760, BACK, BACK + 0.030, slot="enamel", bev=0))
    p.add("body", c.box(-SI, SI, 0.240, 0.262, BACK + 0.030, FZ, slot="metal", bev=0.002))
    # the air duct up the back
    for i in range(14):
        y = 0.320 + 0.100 * i
        p.add("body", c.box(-0.250, 0.250, y, y + 0.012, BACK + 0.030, BACK + 0.034, slot="plastic", bev=0))
    # the header, its face leaning back, with a blank sign
    head = [(BACK, 1.755), (0.300, 1.755), (0.325, 1.800), (0.270, H, 0.012), (BACK, H)]
    p.add("body", kit.prism(head, -SO, SO, slot="enamel", bev=0.004, seg=2))
    mid, lean = (0.0, 1.900, 0.2975), -math.atan2(0.055, 0.200)
    for hx, hy, t, slot in ((0.300, 0.078, 0.004, "plastic"), (0.235, 0.040, 0.007, "paper")):
        sign = c.box(-hx, hx, mid[1] - hy, mid[1] + hy, mid[2] - 0.004, mid[2] + t, slot=slot, bev=0.0015, seg=1)
        p.add("body", sign.rot_x(lean, mid))
    p.add("body", c.box(-0.270, 0.270, 1.728, 1.755, 0.190, 0.240, slot="paper", bev=0.004))   # the lamp
    for y in LEVELS[1:]:
        p.add("body", c.box(-SI, SI, y - 0.016, y, BACK + 0.030, 0.235, slot="metal", bev=0.0015, seg=1))
        p.add("body", c.box(-SI, SI, y - 0.032, y + 0.006, 0.235, 0.244, slot="plastic", bev=0.0015, seg=1))
        for i in range(4):
            x = -0.225 + 0.150 * i
            p.add("body", c.box(x - 0.030, x + 0.030, y - 0.025, y - 0.003, 0.244, 0.246, slot="paper", bev=0))
    for s in (-1, 1):
        for y in (0.55, 0.90):
            grille(p, s * SO, y, -0.02, 0.092, s)
        for i in range(10):
            y = 1.15 + 0.038 * i
            x0, x1 = sorted((s * SO, s * (SO + 0.004)))
            p.add("body", c.box(x0, x1, y, y + 0.012, -0.220, 0.180, slot="plastic", bev=0))


def stock(p):
    kinds = [("plastic", "paper", "bottle"), ("wood", "enamel", "bottle"), ("fabric", None, "can"),
             ("metal", "plastic", "bottle"), ("wood", None, "can")]
    for y, (slot, label, kind) in zip(LEVELS, kinds):
        for row, z in enumerate((0.185, 0.100)):
            for i in range(7):
                x = -0.255 + 0.085 * i
                if kind == "bottle":
                    p.add("clutter", *bottle(x, y, z, slot, label))
                else:
                    s = slot if (i // 2) % 2 == 0 else "plastic"
                    p.add("clutter", *can(x, y, z, s))
                    if row == 0:
                        p.add("clutter", *can(x, y + 0.119, z, s))


def door(p):
    prof = [(0.0, FZ), (0.0, 0.294), (0.006, 0.300), (0.042, 0.300), (0.052, 0.288), (0.052, FZ)]
    p.add("door", c.frame_loft(-SO, SO, 0.250, 1.750, prof, slot="plastic"))
    for x0, x1, y0, y1 in ((-0.291, -0.283, 0.302, 1.698), (0.283, 0.291, 0.302, 1.698),
                           (-0.283, 0.283, 0.302, 0.310), (-0.283, 0.283, 1.690, 1.698)):
        p.add("door", c.box(x0, x1, y0, y1, 0.272, 0.282, slot="metal", bev=0))      # the pane's seat
    for y in (0.800, 1.360):
        p.add("door", c.box(0.308, 0.326, y, y + 0.030, 0.298, 0.316, slot="metal", bev=0.002))
    p.add("door", kit.cyl(0.011, 0.775, 1.415, (0.317, 0.314), "y", 12, slot="metal", bev=0.002))


def drink_cooler(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"drink_cooler_{state}", "drink_cooler", state, f"drink_cooler_{other}", lootable=True)
    carcass(p)
    door(p)
    p.hinge("door", (-SO, 0.0, 0.298), -1.90 if state == "open" else 0.0)
    if state == "closed":
        stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"drink_cooler_closed": lambda: drink_cooler("closed"), "drink_cooler_open": lambda: drink_cooler("open")}
