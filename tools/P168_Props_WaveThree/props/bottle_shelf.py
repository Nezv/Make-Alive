"""The back-bar bottle shelf (P373), lootable: `bottle_shelf_closed` (stocked) and `bottle_shelf_open` (searched).
1.40 x 2.05 x 0.48 m.

A floor unit against the wall: a base cabinet with two panelled doors under a counter lip, a framed panelled back,
three open shelves with a low rail, a cornice. Stocked: bottles of several shapes and glasses. Searched: the doors
stand open, the shelves are bare but for a bottle lying down and a couple of glasses."""
import math

import common as c
from common import kit

W, H, D = 1.40, 2.05, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.980, 1.330, 1.680)      # the counter and the shelf tops


def unit(p):
    p.add("body", c.box(-0.670, 0.670, 0.0, 0.090, BACK, 0.150, slot="plastic", bev=0.003))
    for s in (-1, 1):
        a, b = sorted((s * 0.640, s * 0.675))
        p.add("body", c.box(a, b, 0.090, 0.930, BACK, 0.180, slot="wood", bev=0.003))
        a, b = sorted((s * 0.630, s * 0.670))
        p.add("body", c.box(a, b, 0.980, 1.940, BACK, -0.020, slot="wood", bev=0.004))
    p.add("body", c.box(-0.640, 0.640, 0.090, 0.125, BACK, 0.180, slot="wood"))
    p.add("body", c.box(-0.640, 0.640, 0.500, 0.520, BACK + 0.02, 0.150, slot="wood"))
    p.add("body", c.box(-0.640, 0.640, 0.125, 0.930, BACK, BACK + 0.020, slot="wood", bev=0))
    p.add("body", c.box(-0.012, 0.012, 0.125, 0.930, 0.140, 0.180, slot="wood"))
    p.add("body", c.box(-HW, HW, 0.930, 0.980, BACK, FRONT, slot="wood", bev=0.012, seg=3))
    p.add("body", c.box(-0.690, 0.690, 0.912, 0.930, BACK, 0.215, slot="metal", bev=0.003))
    # panelled back above the counter
    p.add("body", c.box(-0.630, 0.630, 0.980, 1.940, BACK, BACK + 0.015, slot="wood", bev=0))
    for i in range(3):
        x0 = -0.620 + i * 0.416
        p.add("body", c.frame_loft(x0, x0 + 0.408, 1.000, 1.920, [(0.0, BACK + 0.015), (0.008, BACK + 0.028),
                                                                  (0.030, BACK + 0.028), (0.042, BACK + 0.015)],
                                   slot="wood"))
    for y in LEVELS[1:]:
        p.add("body", c.box(-0.630, 0.630, y - 0.030, y, BACK + 0.015, -0.020, slot="wood", bev=0.004))
        for x in (-0.600, -0.2, 0.2, 0.600):
            p.add("body", kit.cyl(0.005, y, y + 0.040, (x, -0.032), "y", 8, slot="metal", bev=0))
        p.add("body", kit.cyl(0.006, -0.630, 0.630, (y + 0.042, -0.032), "x", 8, slot="metal", bev=0))
    p.add("body", c.box(-0.670, 0.670, 1.940, 1.990, BACK, 0.000, slot="wood", bev=0.004))
    p.add("body", c.plan_loft(HW, BACK, 0.030, [(0.030, 1.990), (0.030, 2.000), (0.004, 2.030), (0.004, H)]))


def doors(p, state):
    for s, name in ((-1, "door_l"), (1, "door_r")):
        a, b = sorted((s * 0.014, s * 0.638))
        p.add(name, c.box(a, b, 0.128, 0.905, 0.182, 0.200, slot="wood", bev=0.003))
        p.add(name, c.frame_loft(a, b, 0.128, 0.905, [(0.040, 0.200), (0.055, 0.212), (0.075, 0.212), (0.092, 0.200)],
                                 slot="wood"))
        p.add(name, c.box(a + 0.115, b - 0.115, 0.243, 0.790, 0.200, 0.207, slot="wood", bev=0.004))
        hx = s * 0.065
        for y in (0.620, 0.740):
            p.add(name, kit.cyl(0.006, 0.200, 0.226, (hx, y), "z", 8, slot="metal", bev=0))
        p.add(name, kit.cyl(0.010, 0.600, 0.760, (hx, 0.228), "y", 12, slot="metal", bev=0.002))
        p.hinge(name, (s * 0.640, 0.0, 0.200), s * 1.75 if state == "open" else 0.0)


def bottle(x, y, z, kind, slot, n=10):
    prof, top, lab = {
        "tall": ([(0.0, 0.030), (0.008, 0.035), (0.190, 0.035), (0.235, 0.014), (0.300, 0.013)], 0.300, (0.060, 0.140, 0.035)),
        "squat": ([(0.0, 0.040), (0.010, 0.050), (0.130, 0.050), (0.170, 0.017), (0.210, 0.015)], 0.210, (0.035, 0.105, 0.050)),
        "slim": ([(0.0, 0.024), (0.008, 0.028), (0.150, 0.028), (0.250, 0.011), (0.320, 0.012)], 0.320, (0.045, 0.125, 0.028)),
    }[kind]
    out = [kit.lathe(prof, (x, y, z), "y", n, slot=slot, bev=0),
           kit.lathe([(top, 0.017), (top + 0.022, 0.016)], (x, y, z), "y", n, slot="metal", bev=0)]
    y0, y1, r = lab
    out.append(kit.lathe([(y0, r + 0.0012), (y1, r + 0.0012)], (x, y, z), "y", n, slot="paper" if slot != "paper" else "plastic", bev=0))
    return out


def square_bottle(x, y, z, slot):
    return [c.box(x - 0.040, x + 0.040, y, y + 0.180, z - 0.030, z + 0.030, slot=slot, bev=0.010, seg=2),
            kit.lathe([(0.180, 0.020), (0.205, 0.013), (0.240, 0.013)], (x, y, z), "y", 10, slot=slot, bev=0),
            kit.cyl(0.016, y + 0.240, y + 0.262, (x, z), "y", 10, slot="metal", bev=0),
            c.box(x - 0.028, x + 0.028, y + 0.040, y + 0.130, z + 0.030, z + 0.0312, slot="enamel", bev=0)]


def glass(x, y, z):
    return kit.lathe([(0.0, 0.026), (0.095, 0.034), (0.095, 0.030), (0.010, 0.023)], (x, y, z), "y", 10,
                     slot="enamel", bev=0)


def stock(p):
    kinds = ["tall", "squat", "slim", "square", "tall", "slim", "squat"]
    slots = ["fabric", "wood", "plastic", "enamel", "metal", "wood", "fabric", "plastic"]
    for row, (y, zs) in enumerate(zip(LEVELS[1:], (-0.130, -0.130))):
        x, i = -0.555, row * 3
        while x < 0.57:
            k, s = kinds[i % len(kinds)], slots[(i * 3 + row) % len(slots)]
            if k == "square":
                p.add("clutter", *square_bottle(x, y, zs, s))
            else:
                p.add("clutter", *bottle(x, y, zs + (0.02 if i % 2 else -0.015), k, s))
            x += 0.112
            i += 1
    for i, x in enumerate((-0.540, -0.435, -0.330, 0.250, 0.350, 0.460, 0.560)):
        p.add("clutter", *bottle(x, LEVELS[0], -0.120 + 0.03 * (i % 2), kinds[(i + 4) % 3], slots[i]))
    for i in range(5):
        for z in (-0.070, 0.020):
            p.add("clutter", glass(-0.170 + i * 0.080, LEVELS[0], z))
    for y in (0.125, 0.520):
        for i in range(8):
            p.add("clutter", *bottle(-0.560 + i * 0.160, y, -0.02, "tall", slots[i], 8))


def leftovers(p):
    for prof, slot in (([(-0.150, 0.033), (-0.140, 0.035), (0.040, 0.035), (0.085, 0.014), (0.150, 0.013)], "fabric"),):
        p.add("clutter", kit.lathe(prof, (0.250, LEVELS[1] + 0.035, -0.120), "x", 12, slot=slot, bev=0))
    p.add("clutter", glass(-0.350, LEVELS[0], 0.020), glass(-0.230, LEVELS[2], -0.110))


def bottle_shelf(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"bottle_shelf_{state}", "bottle_shelf", state, f"bottle_shelf_{other}", lootable=True)
    unit(p)
    doors(p, state)
    stock(p) if state == "closed" else leftovers(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.15, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bottle_shelf_closed": lambda: bottle_shelf("closed"), "bottle_shelf_open": lambda: bottle_shelf("open")}
