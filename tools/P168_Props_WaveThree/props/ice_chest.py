"""The shop's chest freezer with two sliding lids (S107), lootable: `ice_chest_closed` and `ice_chest_open`.
1.40 x 0.90 x 0.80 m.

A white tub on a dark plinth with a thick bumper rim, wire dividers inside, fan grilles on both ends, and two lids that
are frames and handles only (no glass slot). Open: the left lid has slid over the right one and the tub is empty."""
import math

import common as c
from common import kit
from drink_cooler import grille

W, H, D = 1.40, 0.90, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
OX, OZ = 0.690, 0.390            # the tub outside
IX, IZ = 0.625, 0.325            # and inside
FLOOR, RIM0, RIM1 = 0.420, 0.810, 0.855
SLIDE = 0.585


def carcass(p):
    p.add("body", c.box(-0.660, 0.660, 0.0, 0.090, -0.370, 0.360, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * OX))
        p.add("body", c.box(x0, x1, 0.085, RIM0, -OZ, OZ, slot="enamel", bev=0.006))
        z0, z1 = sorted((s * IZ, s * OZ))
        p.add("body", c.box(-IX, IX, 0.085, RIM0, z0, z1, slot="enamel", bev=0.004))
    p.add("body", c.box(-IX, IX, 0.085, FLOOR, -IZ, IZ, slot="metal", bev=0))
    # the rim: four bars round the mouth
    for s in (-1, 1):
        x0, x1 = sorted((s * (IX - 0.005), s * HW))
        p.add("body", c.box(x0, x1, RIM0, RIM1, BACK, FRONT, slot="plastic", bev=0.012))
        z0, z1 = sorted((s * (IZ - 0.005), s * FRONT))
        p.add("body", c.box(-IX + 0.005, IX - 0.005, RIM0, RIM1, z0, z1, slot="plastic", bev=0.012))
    # a trim band and the thermostat on the front, the grille low at the left
    p.add("body", c.box(-OX, OX, 0.640, 0.690, OZ, OZ + 0.006, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(0.420, 0.610, 0.150, 0.260, OZ, OZ + 0.005, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.022, OZ + 0.004, OZ + 0.010, (0.470, 0.205), "z", 14, slot="metal", bev=0.001))
    for i in range(5):
        y = 0.145 + 0.027 * i
        p.add("body", c.box(-0.600, -0.250, y, y + 0.012, OZ, OZ + 0.006, slot="plastic", bev=0.001, seg=1))
    for s in (-1, 1):
        for z in (-0.180, 0.180):
            grille(p, s * OX, 0.320, z, 0.105, s)
    # the wire dividers
    for x in (-0.210, 0.210):
        for y in (0.520, 0.640, 0.760):
            p.add("body", c.box(x - 0.005, x + 0.005, y, y + 0.010, -IZ, IZ, slot="metal", bev=0))
        for i in range(6):
            z = -0.300 + 0.120 * i
            p.add("body", c.box(x - 0.005, x + 0.005, FLOOR, 0.765, z - 0.005, z + 0.005, slot="metal", bev=0))


def stock(p):
    for col, x in enumerate((-0.418, 0.0, 0.418)):
        # a solid bed of cartons underneath, then what the eye lands on
        for i in range(2):
            for j in range(3):
                bx, bz = x - 0.092 + 0.184 * i, -0.210 + 0.210 * j
                top = 0.700 + 0.018 * ((i + 2 * j + col) % 3)
                p.add("boxes", c.box(bx - 0.088, bx + 0.088, FLOOR, top, bz - 0.100, bz + 0.100,
                                     slot=("paper", "wood", "fabric")[(col + j) % 3], bev=0.006, seg=1))
                if col == 1:
                    for k, dz in enumerate((-0.048, 0.048)):
                        p.add("clutter", kit.lathe([(0.0, 0.040), (0.075, 0.048), (0.076, 0.052), (0.090, 0.052)],
                                                   (bx, top, bz + dz), "y", 12,
                                                   slot=("plastic", "enamel")[(i + k) % 2], bev=0))
                else:
                    p.add("boxes", c.box(bx - 0.070, bx + 0.070, top, top + 0.045 + 0.020 * ((i + j) % 2),
                                         bz - 0.075, bz + 0.075,
                                         slot=("fabric", "plastic", "paper")[(i + j + col) % 3], bev=0.008, seg=1))


def lid(p, name, x0, x1, y, grip):
    """A frame x0..x1 on its track at height y, with a handle at x = grip."""
    z = 0.345
    for a, b, za, zb in ((x0, x1, -z, -z + 0.040), (x0, x1, z - 0.040, z),
                         (x0, x0 + 0.040, -z + 0.040, z - 0.040), (x1 - 0.040, x1, -z + 0.040, z - 0.040)):
        p.add(name, c.box(a, b, y, y + 0.017, za, zb, slot="metal", bev=0.003))
    p.add(name, c.box(grip - 0.013, grip + 0.013, y + 0.016, y + 0.027, -0.120, 0.120, slot="plastic", bev=0.004))


def ice_chest(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"ice_chest_{state}", "ice_chest", state, f"ice_chest_{other}", lootable=True)
    carcass(p)
    lid(p, "lid_l", -0.640, 0.020, 0.872, -0.015)
    # A prop's part can only turn or pull along z: a half turn about the point midway to where it ends up slides the
    # same mesh across (its handle then leads at the other edge).
    p.hinge("lid_l", (-0.310 + SLIDE / 2, 0.0, 0.0), math.pi if state == "open" else 0.0)
    lid(p, "lid_r", -0.020, 0.640, RIM1, 0.619)
    if state == "closed":
        stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.88, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"ice_chest_closed": lambda: ice_chest("closed"), "ice_chest_open": lambda: ice_chest("open")}
