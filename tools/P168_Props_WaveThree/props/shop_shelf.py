"""The shop's wall unit of goods (S107), lootable: `shop_shelf_closed` (full) and `shop_shelf_open` (stripped).
1.20 x 1.80 x 0.50 m. Its goods (`row`) are also the gondola's and the end stand's.

A dark recessed kick, a deep base deck, two sloped end panels, a boarded back on slotted uprights, four shelves on
brackets, each with a price rail and tickets, and a cap along the top."""
import random

import common as c
from common import kit

W, H, D = 1.20, 1.80, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SIDE = 0.025
DECK = 0.160                                   # the top of the base deck
LEVELS = (0.540, 0.900, 1.230, 1.510)          # the tops of the shelves
SHELF_F = 0.155


# ------------------------------------------------------------------ the goods

def _can(x, y, z, r, h, slot):
    out = [kit.cyl(r, y, y + h, (x, z), "y", 8, slot=slot, bev=0)]
    out.append(kit.cyl(r + 0.0015, y + 0.22 * h, y + 0.78 * h, (x, z), "y", 8,
                       slot="paper" if slot != "paper" else "wood", bev=0))
    return out


def _bottle(x, y, z, r, h, slot):
    prof = [(0.0, r * 0.9), (0.012, r), (0.62 * h, r), (0.80 * h, r * 0.40), (0.91 * h, r * 0.40)]
    cap = "enamel" if slot == "plastic" else "plastic"
    return [kit.lathe(prof, (x, y, z), "y", 8, slot=slot, bev=0),
            kit.cyl(r * 0.50, y + 0.90 * h, y + h, (x, z), "y", 8, slot=cap, bev=0),
            kit.cyl(r + 0.0015, y + 0.22 * h, y + 0.48 * h, (x, z), "y", 8,
                    slot="paper" if slot != "paper" else "fabric", bev=0)]


def _jar(x, y, z, r, h, slot):
    prof = [(0.0, r * 0.88), (0.012, r), (0.74 * h, r), (0.84 * h, r * 0.82)]
    return [kit.lathe(prof, (x, y, z), "y", 8, slot=slot, bev=0),
            kit.cyl(r * 0.88, y + 0.83 * h, y + h, (x, z), "y", 8, slot="metal", bev=0)]


def _carton(x, y, z, w, h, d, slot):
    label = {"paper": "plastic", "wood": "paper", "fabric": "enamel", "enamel": "fabric", "plastic": "paper"}[slot]
    return [c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0),
            c.box(x - w * 0.36, x + w * 0.36, y + h * 0.30, y + h * 0.72, z + d / 2 - 0.004, z + d / 2 + 0.002,
                  slot=label, bev=0)]


def _bag(x, y, z, w, h, d, slot):
    """A filled sack: square at the foot, full in the middle, crimped flat at the top."""
    rings = []
    for t, sw, sd in ((0.0, 0.86, 0.70), (0.30, 1.0, 1.0), (0.80, 0.90, 0.55), (0.88, 0.86, 0.16), (1.0, 0.92, 0.16)):
        a, b, yy = w * sw / 2, d * sd / 2, y + h * t
        rings.append([(x - a, yy, z - b), (x + a, yy, z - b), (x + a, yy, z + b), (x - a, yy, z + b)])
    return [c.loft(rings, slot)]


# kind -> (width, height, depth, shape, the slots it comes in)
GOODS = {
    "can": (0.076, 0.110, 0.076, _can, ("metal", "plastic", "wood")),
    "tin": (0.100, 0.085, 0.100, _can, ("metal", "fabric", "plastic")),
    "bottle": (0.082, 0.290, 0.082, _bottle, ("plastic", "wood", "metal", "enamel")),
    "small_bottle": (0.066, 0.215, 0.066, _bottle, ("plastic", "wood", "fabric")),
    "jar": (0.088, 0.135, 0.088, _jar, ("wood", "fabric", "plastic", "paper")),
    "cereal": (0.078, 0.250, 0.110, _carton, ("paper", "wood", "fabric", "plastic")),
    "packet": (0.110, 0.150, 0.075, _carton, ("paper", "wood", "enamel", "plastic")),
    "bag": (0.150, 0.220, 0.105, _bag, ("paper", "fabric", "wood")),
}


def row(p, x0, x1, y, front, back, kinds, seed, max_h=0.30):
    """A shelf's run of goods, in blocks of one kind: a front line and, where there is room, one behind. Some places
    are already empty, so the row does not look stamped out."""
    rnd = random.Random(seed)
    x = x0
    i = seed
    while True:
        kind = kinds[i % len(kinds)]
        i += 1
        w, h, d, shape, slots = GOODS[kind]
        h = min(h, max_h)
        room = int((x1 - x + 0.006) / (w + 0.006))
        if room < 1:
            if all(GOODS[k][0] > x1 - x for k in kinds):
                break
            continue
        n = min(room, rnd.randint(2, 4))
        slot = rnd.choice(slots)
        part = "boxes" if shape is _carton else "clutter"
        for k in range(n):
            cx = x + w / 2 + k * (w + 0.006)
            z = front - d / 2 - rnd.uniform(0.0, 0.012)
            size = (w, h, d) if shape in (_carton, _bag) else (w / 2, h)
            p.add(part, *shape(cx, y, z, *size, slot))
            z2 = z - d - 0.014
            if z2 - d / 2 >= back and k % 2 == 0:
                p.add(part, *shape(cx + 0.012, y, z2, *size, slot))
        x += n * (w + 0.006) + 0.012


def rail(p, x0, x1, y, z, seed):
    """The price strip on a shelf's front edge at height y (the shelf's top), with a few tickets in it."""
    p.add("body", c.box(x0, x1, y - 0.036, y + 0.006, z - 0.002, z + 0.010, slot="plastic", bev=0.002, seg=1))
    rnd = random.Random(seed)
    span = x1 - x0
    n = max(2, int(span / 0.26))
    for k in range(n):
        cx = x0 + span * (k + 0.5) / n + rnd.uniform(-0.03, 0.03)
        p.add("body", c.box(cx - 0.032, cx + 0.032, y - 0.029, y - 0.001, z + 0.007, z + 0.0125, slot="paper", bev=0))


def bracket(p, x, y, z0, z1):
    """The pressed arm under a shelf."""
    prof = [(z0, y - 0.022), (z1 - 0.015, y - 0.022), (z1 - 0.015, y - 0.034), (z0, y - 0.095)]
    p.add("body", kit.prism(prof, x - 0.006, x + 0.006, slot="metal", bev=0.0012, seg=1))


# ------------------------------------------------------------------ the unit

def carcass(p):
    inner = HW - SIDE
    for s in (-1, 1):
        x0, x1 = sorted((s * inner, s * HW))
        prof = [(BACK, 0.0), (FRONT, 0.0), (FRONT, 0.230, 0.04), (0.185, 0.420, 0.06), (0.175, H, 0.03), (BACK, H)]
        p.add("body", kit.prism(prof, x0, x1, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-inner, inner, 0.0, 0.115, BACK + 0.03, FRONT - 0.045, slot="plastic", bev=0.003))
    for k in range(9):                                       # the vent slats of the kick
        x = -0.40 + k * 0.10
        p.add("body", c.box(x - 0.030, x + 0.030, 0.045, 0.070, FRONT - 0.047, FRONT - 0.041, slot="metal", bev=0.001,
                            seg=1))
    p.add("body", c.box(-inner, inner, 0.112, DECK, BACK + 0.012, FRONT - 0.012, slot="enamel", bev=0.003))
    rail(p, -inner, inner, DECK, FRONT - 0.012, 3)
    n = 5
    bw = 2 * inner / n
    for i in range(n):
        x = -inner + i * bw
        p.add("body", c.box(x, x + bw, DECK, H - 0.03, BACK, BACK + 0.014, slot="enamel", bev=0.003, seg=1))
    for x in (-inner + 0.015, 0.0, inner - 0.015):
        p.add("body", c.box(x - 0.014, x + 0.014, DECK, H - 0.03, BACK + 0.012, BACK + 0.024, slot="metal", bev=0.0015,
                            seg=1))
        for k in range(24):
            y = 0.24 + 0.062 * k
            p.add("body", c.box(x - 0.005, x + 0.005, y, y + 0.026, BACK + 0.022, BACK + 0.0252, slot="plastic", bev=0))
    for k, y in enumerate(LEVELS):
        p.add("body", c.box(-inner, inner, y - 0.022, y, BACK + 0.018, SHELF_F, slot="enamel", bev=0.003))
        rail(p, -inner, inner, y, SHELF_F, 11 + k)
        for x in (-inner + 0.012, 0.0, inner - 0.012):
            bracket(p, x, y, BACK + 0.02, SHELF_F - 0.04)
    p.add("body", c.box(-inner, inner, H - 0.045, H, BACK, BACK + 0.085, slot="enamel", bev=0.006))
    p.add("body", c.box(-inner, inner, H - 0.040, H - 0.008, BACK + 0.083, BACK + 0.090, slot="plastic", bev=0.001))


def goods(p):
    x0, x1 = -HW + SIDE + 0.012, HW - SIDE - 0.012
    back = BACK + 0.028
    row(p, x0, x1, DECK, FRONT - 0.020, back + 0.12, ("bag", "bottle", "tin"), 1, 0.30)
    row(p, x0, x1, LEVELS[0], SHELF_F - 0.006, back, ("bottle", "jar", "bottle"), 5, 0.29)
    row(p, x0, x1, LEVELS[1], SHELF_F - 0.006, back, ("can", "packet", "tin"), 8)
    row(p, x0, x1, LEVELS[2], SHELF_F - 0.006, back, ("cereal", "small_bottle", "jar"), 12, 0.245)
    row(p, x0, x1, LEVELS[3], SHELF_F - 0.006, back, ("packet", "cereal", "can"), 16, 0.245)


def shop_shelf(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"shop_shelf_{state}", "shop_shelf", state, f"shop_shelf_{other}", lootable=True)
    carcass(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shop_shelf_closed": lambda: shop_shelf("closed"), "shop_shelf_open": lambda: shop_shelf("open")}
