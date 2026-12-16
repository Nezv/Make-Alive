"""The three-shelf kettlebell rack (S107 batch 19): `kettlebell_rack_closed` (full) and `kettlebell_rack_open` (bare).
1.00 x 1.20 x 0.45 m. Four square posts, three lipped steel trays; heavy bells below, light ones and rolled towels on top."""
import math

import common as c
from common import kit

W, H, D = 1.00, 1.20, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SHELVES = (0.140, 0.575, 1.012)      # the tops of the trays
POST = 0.040


def frame(p):
    for x in (-HW + 0.025, HW - 0.025):
        for z in (BACK + 0.025, FRONT - 0.025):
            p.add("body", c.box(x - POST / 2, x + POST / 2, 0.012, H - 0.012, z - POST / 2, z + POST / 2,
                                slot="metal", bev=0.004))
            for y0 in (0.0, H - 0.014):
                p.add("body", c.box(x - 0.025, x + 0.025, y0, y0 + 0.014, z - 0.025, z + 0.025,
                                    slot="plastic", bev=0.004))
    for y in SHELVES:
        p.add("body", c.box(-HW + 0.030, HW - 0.030, y - 0.016, y, BACK + 0.020, FRONT - 0.020, slot="metal"))
        for z0 in (BACK + 0.008, FRONT - 0.032):
            p.add("body", c.box(-HW + 0.040, HW - 0.040, y - 0.040, y + 0.016, z0, z0 + 0.024,
                                slot="metal", bev=0.004))
        for s in (-1, 1):
            x0, x1 = sorted((s * (HW - 0.037), s * (HW - 0.013)))
            p.add("body", c.box(x0, x1, y - 0.040, y + 0.016, BACK + 0.040, FRONT - 0.040, slot="metal", bev=0.004))
    # the rail across the back, between the lower trays
    p.add("body", c.box(-HW + 0.040, HW - 0.040, 0.300, 0.340, BACK + 0.012, BACK + 0.030, slot="metal", bev=0.003))


def bell(p, x, y, z, r, turn):
    """A kettlebell standing at (x, y, z): a flat-bottomed ball of radius r and a thick bowed handle."""
    prof = [(0.0, r * 0.58), (r * 0.10, r * 0.72), (r * 0.42, r * 0.95), (r * 0.85, r), (r * 1.25, r * 0.90),
            (r * 1.55, r * 0.66), (r * 1.74, r * 0.34), (r * 1.78, 0.0)]
    parts = [kit.lathe(prof, (x, y, z), "y", 14, slot="plastic", bev=0)]
    half = [(0.58, 1.40), (0.70, 1.85), (0.66, 2.25), (0.46, 2.50), (0.18, 2.58)]
    path = [(x - a * r, y + b * r, z) for a, b in half] + [(x + a * r, y + b * r, z) for a, b in reversed(half)]
    parts.append(c.tube(path, r * 0.17, 8, closed=False, slot="plastic"))
    parts.append(kit.lathe([(r * 0.70, r * 1.012), (r * 0.98, r * 1.012)], (x, y, z), "y", 14, slot="metal", bev=0))
    for q in parts:
        p.add("clutter", q.rot("Y", turn, (x, y, z)))


def towel(p, x, y, z, r, length, turn):
    """A rolled towel lying front to back, a dark band round it."""
    a, b = -length / 2, length / 2
    roll = kit.lathe([(a, r * 0.45), (a + 0.004, r * 0.90), (a + 0.016, r), (b - 0.016, r), (b - 0.004, r * 0.90),
                      (b, r * 0.45)], (x, y + r, z), "z", 14, slot="paper", bev=0)
    wrap = kit.lathe([(-0.030, r * 1.025), (0.030, r * 1.025)], (x, y + r, z), "z", 14, slot="fabric", bev=0)
    for q in (roll, wrap):
        p.add("clutter", q.rot("Y", turn, (x, y, z)))


def kettlebell_rack(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"kettlebell_rack_{state}", "kettlebell_rack", state, f"kettlebell_rack_{other}", lootable=True)
    frame(p)
    if state == "closed":
        low, mid, top = SHELVES
        for x, r, a in ((-0.325, 0.098, 0.15), (-0.108, 0.096, -0.2), (0.110, 0.094, 0.05), (0.325, 0.092, -0.1)):
            bell(p, x, low, 0.015, r, a)
        for x, r, a in ((-0.320, 0.082, -0.1), (-0.115, 0.080, 0.25), (0.095, 0.078, -0.05), (0.310, 0.076, 0.2)):
            bell(p, x, mid, 0.020, r, a)
        bell(p, -0.330, top, 0.010, 0.066, 0.2)
        bell(p, -0.165, top, 0.040, 0.062, -0.35)
        towel(p, 0.085, top, 0.0, 0.058, 0.32, 0.06)
        towel(p, 0.225, top, 0.0, 0.058, 0.32, -0.03)
        towel(p, 0.365, top, 0.0, 0.058, 0.32, 0.02)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.70, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"kettlebell_rack_closed": lambda: kettlebell_rack("closed"),
            "kettlebell_rack_open": lambda: kettlebell_rack("open")}
