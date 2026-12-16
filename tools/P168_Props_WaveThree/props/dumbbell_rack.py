"""The two-tier dumbbell rack (S107 batch 19): `dumbbell_rack_closed` (full) and `dumbbell_rack_open` (bare).
1.40 x 0.80 x 0.60 m. Two end frames and two sloped tiers of two rails each; five hex dumbbells a tier, lightest left."""
import math

import common as c
from common import kit

W, H, D = 1.40, 0.80, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SIDE = 0.665                      # the end frames' middle
TILT = math.radians(10)           # the front of a tier is lower
TIERS = ((-0.125, 0.640), (0.115, 0.270))     # (z, y) of the handles' axis: upper, lower
XS = (-0.500, -0.265, -0.020, 0.240, 0.515)
GRIP, RAIL_Z = 0.065, 0.043


def frame(p):
    for s in (-1, 1):
        x = s * SIDE
        p.add("body", kit.sweep([(BACK + 0.015, 0.032), (FRONT - 0.015, 0.032)], 0.060, 0.044, x=x,
                                slot="metal", bev=0.004))
        for z in (BACK + 0.030, FRONT - 0.030):
            p.add("body", c.box(x - 0.034, x + 0.034, 0.0, 0.014, z - 0.030, z + 0.030, slot="plastic", bev=0.004))
        p.add("body", kit.sweep([(-0.255, 0.045), (-0.220, 0.785)], 0.050, 0.050, x=x, slot="metal", bev=0.004))
        p.add("body", kit.sweep([(0.235, 0.045), (0.205, 0.235)], 0.050, 0.044, x=x, slot="metal", bev=0.004))
        p.add("body", c.box(x - 0.029, x + 0.029, 0.782, H, -0.249, -0.191, slot="plastic", bev=0.004))
        # the arm that carries each tier
        for z, y in TIERS:
            arm = c.box(x - 0.022, x + 0.022, y - 0.075, y - 0.035, z - 0.105, z + 0.105, slot="metal", bev=0.004)
            p.add("body", arm.rot("X", TILT, (x, y, z)))
    p.add("body", c.box(-SIDE, SIDE, 0.110, 0.150, -0.260, -0.235, slot="metal", bev=0.004))
    for z, y in TIERS:
        for dz in (-RAIL_Z, RAIL_Z):
            rail = c.box(-SIDE, SIDE, y - 0.050, y - 0.015, z + dz - 0.013, z + dz + 0.013, slot="metal", bev=0.003)
            p.add("body", rail.rot("X", TILT, (0, y, z)))


def dumbbell(p, x, y, z, r, t):
    """A hex dumbbell lying front to back: a knurled grip between two heads of radius r and thickness t."""
    pieces = [kit.lathe([(-GRIP - 0.004, 0.019), (-GRIP + 0.012, 0.0145), (GRIP - 0.012, 0.0145),
                         (GRIP + 0.004, 0.019)], (x, y, z), "z", 10, slot="metal", bev=0)]
    for s in (-1, 1):
        a, b = sorted((s * GRIP, s * (GRIP + t)))
        pieces.append(kit.lathe([(a, r * 0.82), (a + 0.012, r), (b - 0.012, r), (b, r * 0.82)], (x, y, z), "z", 6,
                                phase=0.0, slot="plastic", bev=0.003, seg=1))
        e0, e1 = sorted((s * (GRIP + t - 0.002), s * (GRIP + t + 0.006)))
        pieces.append(kit.lathe([(e0, r * 0.34), (e1, r * 0.30)], (x, y, z), "z", 12, slot="metal", bev=0.0015, seg=1))
    for q in pieces:
        p.add("clutter", q.rot("X", TILT, (x, y, z)))


def dumbbell_rack(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"dumbbell_rack_{state}", "dumbbell_rack", state, f"dumbbell_rack_{other}", lootable=True)
    frame(p)
    if state == "closed":
        for tier, (z, y) in enumerate(TIERS):
            for i, x in enumerate(XS):
                k = (i + (0 if tier == 0 else 3)) / 7.0       # the heavier ones below
                dumbbell(p, x, y, z, 0.056 + 0.030 * k, 0.050 + 0.030 * k)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.50, FRONT)
    p.col = [(-HW, HW, 0.0, 0.40, BACK, FRONT), (-HW, HW, 0.40, H, BACK, 0.03)]
    return p


BUILDERS = {"dumbbell_rack_closed": lambda: dumbbell_rack("closed"),
            "dumbbell_rack_open": lambda: dumbbell_rack("open")}
