"""The paper grocery bag (S107 batch 16), lootable: `grocery_bag_closed` (full) and `grocery_bag_open` (empty).
0.30 x 0.40 x 0.20 m. A hollow bag with creased side gussets; the goods stand out of its mouth. The goods' shapes are
shared with the shopping basket and cart."""
import math

import common as c
from common import kit

W, H, D = 0.30, 0.40, 0.20


# ------------------------------------------------------------------ goods (also the basket's and the cart's)

def carton(x, y, z, w=0.07, h=0.17, d=0.07, slot="enamel"):
    """A milk or juice carton with its gable and cap."""
    rings = []
    for yy, k in ((y, 1.0), (y + h * 0.80, 1.0), (y + h * 0.95, 0.12), (y + h, 0.12)):
        rings.append([(x - w / 2, yy, z - d / 2 * k), (x + w / 2, yy, z - d / 2 * k),
                      (x + w / 2, yy, z + d / 2 * k), (x - w / 2, yy, z + d / 2 * k)])
    return [c.loft(rings, slot)]


def bottle(x, y, z, r=0.032, h=0.22, slot="plastic"):
    return [kit.lathe([(0.0, r * 0.9), (0.012, r), (h * 0.62, r), (h * 0.78, r * 0.42), (h * 0.90, r * 0.40)],
                      (x, y, z), "y", 12, slot=slot, bev=0),
            kit.cyl(r * 0.52, y + h * 0.89, y + h, (x, z), "y", 10, slot="metal", bev=0)]


def can(x, y, z, r=0.034, h=0.095):
    return [kit.lathe([(0.0, r - 0.003), (0.006, r), (h - 0.006, r), (h, r - 0.003)], (x, y, z), "y", 12,
                      slot="metal", bev=0),
            kit.cyl(r + 0.0012, y + h * 0.2, y + h * 0.8, (x, z), "y", 12, slot="paper", bev=0)]


def loaf(x, y, z, length=0.28, r=0.035, lean=0.0, tip=0.0):
    """A long bread standing on (x, y, z), leant sideways by `lean` and forwards by `tip` (radians)."""
    prof = [(0.0, 0.0), (0.012, r * 0.7), (0.05, r), (length - 0.05, r), (length - 0.012, r * 0.7), (length, 0.0)]
    p = [kit.lathe(prof, (x, y, z), "y", 10, slot="wood", bev=0)]
    for i in range(3):
        p.append(kit.cyl(r + 0.002, y + length * (0.45 + 0.16 * i), y + length * (0.45 + 0.16 * i) + 0.012, (x, z), "y",
                         10, slot="paper", bev=0))
    for q in p:
        q.rot("Z", lean, (x, y, z))
        q.rot("X", tip, (x, y, z))
    return p


def packet(x, y, z, w, h, d, slot="paper", turn=0.0):
    """A box of something, with a darker label band round it."""
    out = [c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.004, seg=1),
           c.box(x - w / 2 - 0.0015, x + w / 2 + 0.0015, y + h * 0.3, y + h * 0.65, z - d / 2 - 0.0015,
                 z + d / 2 + 0.0015, slot="fabric" if slot != "fabric" else "paper", bev=0.001, seg=1)]
    for q in out:
        q.rot("Y", turn, (x, y, z))
    return out


def greens(x, y, z, r=0.035):
    """A leafy head: a few lumpy balls."""
    out = []
    for dx, dy, dz, k in ((0, 0, 0, 1.0), (0.6, 0.35, 0.2, 0.7), (-0.55, 0.45, -0.1, 0.72), (0.05, 0.8, 0.1, 0.65)):
        rr = r * k
        prof = [(-rr, 0.0), (-rr * 0.7, rr * 0.75), (0.0, rr), (rr * 0.7, rr * 0.7), (rr, 0.0)]
        out.append(kit.lathe(prof, (x + dx * r, y + dy * r, z + dz * r), "y", 8, slot="fabric", bev=0))
    return out


# ------------------------------------------------------------------ the bag

def ring(hw, hd, y, pinch):
    """The bag's section: a rectangle with each side folded in by `pinch`."""
    return [(-hw, y, hd), (hw, y, hd), (hw - pinch, y, 0.0), (hw, y, -hd), (-hw, y, -hd), (-hw + pinch, y, 0.0)]


def bag(p):
    t = 0.008
    outer = [ring(0.125, 0.082, 0.0, 0.0), ring(0.135, 0.092, 0.012, 0.002), ring(0.137, 0.088, 0.12, 0.016),
             ring(0.139, 0.084, 0.24, 0.026), ring(0.142, 0.086, 0.292, 0.030)]
    inner = [ring(0.142 - t, 0.086 - t, 0.292, 0.030), ring(0.139 - t, 0.084 - t, 0.24, 0.026),
             ring(0.137 - t, 0.088 - t, 0.12, 0.016), ring(0.135 - t, 0.092 - t, 0.014, 0.002)]
    p.add("body", c.loft(outer + inner, "paper"))
    # the folded-over band at the mouth, front and back
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.084, s * 0.091))
        p.add("body", c.box(-0.140, 0.140, 0.262, 0.290, z0, z1, slot="paper", bev=0.002, seg=1))
    # a printed mark on the front
    p.add("body", kit.cyl(0.045, 0.086, 0.0915, (0.0, 0.145), "z", 20, slot="wood", bev=0))


def goods(p):
    p.add("clutter", *loaf(-0.080, 0.05, -0.030, length=0.34, r=0.030, lean=0.10))
    p.add("clutter", *carton(0.020, 0.185, -0.025, w=0.075, h=0.175, d=0.07))
    p.add("clutter", *bottle(0.092, 0.140, -0.020, r=0.028, h=0.230))
    p.add("clutter", *greens(-0.035, 0.295, 0.030, r=0.040))
    p.add("clutter", *packet(0.045, 0.200, 0.038, 0.085, 0.135, 0.040, slot="fabric", turn=0.15))
    p.add("clutter", *can(-0.088, 0.250, 0.036, r=0.030, h=0.085))
    # what fills the bag under them
    p.add("clutter", c.box(-0.105, 0.105, 0.02, 0.255, -0.065, 0.065, slot="wood", bev=0.01, seg=1))


def grocery_bag(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"grocery_bag_{state}", "grocery_bag", state, f"grocery_bag_{other}", lootable=True)
    bag(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 0.28, D / 2)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"grocery_bag_closed": lambda: grocery_bag("closed"), "grocery_bag_open": lambda: grocery_bag("open")}
