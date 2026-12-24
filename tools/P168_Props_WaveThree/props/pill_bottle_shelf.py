"""The dispensary's pill bottle unit (S107 batch 68), lootable: `pill_bottle_shelf_closed` / `_open`.
0.95 x 1.90 x 0.36 m.

A white cabinet: a lower cupboard with two hinged doors, above it open shelves with a front rail and label strips.
Closed: the shelves crowded with pill bottles (screw caps, wrap labels), jars and cartons, the doors shut. Open: the
doors swung out, shelves bare but for a fallen bottle or two."""
import math
import random

import common as c
from common import kit

W, H, D = 0.95, 1.90, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZF = FRONT - 0.030                          # the carcass front
SHELVES = (0.86, 1.11, 1.36, 1.61)


def bottle(x, y, z, r, h, slot, cap, n=9):
    return [kit.lathe([(0.0, r * 0.9), (0.006, r), (h * 0.72, r), (h * 0.82, r * 0.62), (h * 0.86, r * 0.62)],
                      (x, y, z), "y", n, slot=slot, bev=0),
            kit.lathe([(h * 0.20, r + 0.0008), (h * 0.62, r + 0.0008)], (x, y, z), "y", n, slot="paper", bev=0),
            kit.lathe([(h * 0.85, r * 0.72), (h, r * 0.72)], (x, y, z), "y", n, slot=cap, bev=0)]


def carcass(p):
    add = lambda *q: p.add("body", *q)
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.022), s * HW))
        add(c.box(x0, x1, 0.0, H - 0.03, BACK, ZF, "enamel", 0.004))
    add(c.box(-HW + 0.022, HW - 0.022, 0.07, H - 0.03, BACK, BACK + 0.012, "enamel", 0.001, 1))
    add(c.box(-HW + 0.022, HW - 0.022, 0.0, 0.07, BACK + 0.02, ZF - 0.04, "plastic", 0.003))
    add(c.box(-HW + 0.022, HW - 0.022, 0.07, 0.095, BACK + 0.012, ZF, "enamel", 0.002))
    add(c.box(-HW, HW, 0.80, 0.835, BACK, FRONT, "metal", 0.006))
    add(c.box(-HW + 0.022, HW - 0.022, 0.45, 0.468, BACK + 0.012, ZF - 0.035, "enamel", 0.002))
    add(c.box(-HW, HW, H - 0.04, H, BACK, ZF + 0.008, "enamel", 0.006))
    for y in SHELVES[1:]:
        add(c.box(-HW + 0.022, HW - 0.022, y - 0.020, y, BACK + 0.012, ZF - 0.012, "enamel", 0.0025, 1))
    for y in SHELVES:
        y0 = y if y != SHELVES[0] else 0.835
        add(kit.cyl(0.0045, -HW + 0.022, HW - 0.022, (y0 + 0.035, ZF - 0.016), "x", 8, slot="metal", bev=0))
        if y != SHELVES[0]:
            add(c.box(-HW + 0.022, HW - 0.022, y - 0.022, y + 0.002, ZF - 0.012, ZF - 0.008, "plastic", 0.001, 1))
            for i in range(6):
                x = -0.36 + 0.144 * i
                add(c.box(x - 0.04, x + 0.04, y - 0.018, y - 0.003, ZF - 0.008, ZF - 0.007, "paper", 0))


def doors(p, state):
    for name, s in (("door_left", -1), ("door_right", 1)):
        x0, x1 = sorted((s * 0.002, s * (HW - 0.004)))
        add = lambda *q: p.add(name, *q)
        add(c.box(x0, x1, 0.098, 0.796, ZF, ZF + 0.018, "enamel", 0.003, 1))
        add(c.frame_loft(x0 + 0.045, x1 - 0.045, 0.145, 0.750,
                         [(0.0, ZF + 0.018), (0.008, ZF + 0.023), (0.016, ZF + 0.018)], "enamel"))
        hx = s * 0.040
        add(c.box(hx - 0.007, hx + 0.007, 0.55, 0.70, ZF + 0.028, ZF + 0.030, "metal", 0.001, 1))
        for y in (0.56, 0.69):
            add(kit.cyl(0.005, ZF + 0.018, ZF + 0.029, (hx, y), "z", 8, slot="metal", bev=0))
        for y in (0.20, 0.68):
            add(kit.cyl(0.006, y, y + 0.045, (s * (HW - 0.006), ZF + 0.016), "y", 8, slot="metal", bev=0))
        p.hinge(name, (s * (HW - 0.004), 0.0, ZF + 0.016), s * 1.75 if state == "open" else 0.0)


def stock(p):
    rng = random.Random(6)
    slots = ("plastic", "enamel", "wood", "enamel", "plastic", "fabric")
    for level, y in enumerate(SHELVES):
        y0 = y if level else 0.835
        x = -HW + 0.040
        while x < HW - 0.075:
            r = rng.choice((0.024, 0.029, 0.036))
            h = rng.uniform(0.085, 0.135) + r
            slot = rng.choice(slots)
            cap = "enamel" if slot != "enamel" else "plastic"
            for k in range(rng.choice((2, 3, 3))):
                cx = x + r
                p.add("clutter", *bottle(cx, y0, ZF - 0.060, r, h, slot, cap))
                p.add("clutter", *bottle(cx + rng.uniform(-0.006, 0.006), y0, ZF - 0.140, r, h, slot, cap, 7))
                x += 2 * r + 0.006
                if x > HW - 0.075:
                    break
            x += rng.uniform(0.008, 0.022)
    for i in range(7):
        x = -0.40 + 0.115 * i
        h = 0.13 + 0.05 * (i % 3)
        p.add("clutter", c.box(x, x + 0.095, 0.468, 0.468 + h, -0.10, 0.06, "paper" if i % 2 else "enamel", 0.002, 1),
              c.box(x + 0.012, x + 0.083, 0.468 + h * 0.35, 0.468 + h * 0.68, 0.06, 0.061, "plastic" if i % 3 else "fabric", 0))
    for i in range(4):
        x = -0.34 + 0.22 * i
        p.add("clutter", *bottle(x, 0.095, 0.0, 0.052, 0.24, ("enamel", "plastic", "wood", "enamel")[i],
                                 "plastic" if i % 3 == 0 else "enamel", 12))


def leftovers(p):
    """What the search left: two bottles on their sides."""
    for x, y, turn in ((0.22, SHELVES[1], 0.5), (-0.20, 0.095, -0.9)):
        for q in bottle(x, 0.0, 0.0, 0.029, 0.11, "plastic", "enamel"):
            q.rot("Z", math.pi / 2, (x, 0, 0)).rot("Y", turn, (x, 0, 0)).move(0.0, y + 0.030, -0.02)
            p.add("clutter", q)


def build(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"pill_bottle_shelf_{state}", "pill_bottle_shelf", state, f"pill_bottle_shelf_{other}", lootable=True)
    carcass(p)
    doors(p, state)
    if state == "closed":
        stock(p)
    else:
        leftovers(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pill_bottle_shelf_closed": lambda: build("closed"), "pill_bottle_shelf_open": lambda: build("open")}
