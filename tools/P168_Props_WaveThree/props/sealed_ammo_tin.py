"""The sealed ammunition tin (S107 batch 44), lootable: `sealed_ammo_tin_closed` and
`sealed_ammo_tin_open`. 0.42 x 0.244 x 0.26 m (the latch clasps set the depth).

Free standing in the military ammo store: a folded steel ammo can, its body
walls tiled in columns under the pressed ribs, a rolled rim and gasket, a
skirted lid on a back hinge with two front latch clasps, a blank data plate
and a bail carry handle on top. Shut, ammo packs are inside (`clutter`);
open, the lid is back and the tin empty. Much smaller and all-metal beside
the planked `ammo_crate`, with a hinged lid where that one is nailed shut."""
import math

import common as c
from common import kit

W, H, D = 0.42, 0.244, 0.26
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BX, BZ = 0.200, 0.110               # the body's own half width and depth, inside the lid skirt
LZ = 0.120                          # the lid skirt's half depth; the clasps reach past it to FRONT
RIM = 0.185                         # the top of the body walls
LID_B, LID_T = 0.198, 0.220         # the lid top panel
HINGE = (0.0, RIM + 0.006, -BZ - 0.006)
OPEN = -math.radians(104)           # axis x: the lid's front edge swings up and back
FXS = (-BX, -0.110, 0.110, BX)      # front/back wall tile edges, split at plate and latch centres


def body(p):
    # foot band and floor, then the hollow walls lined in dark plastic
    p.add("body", c.box(-BX + 0.012, BX - 0.012, 0.0, 0.018, -BZ + 0.012, BZ - 0.012,
                        slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-BX + 0.004, BX - 0.004, 0.018, 0.034, -BZ + 0.004, BZ - 0.004,
                        slot="plastic", bev=0.001, seg=1))
    # front and back walls in tiled columns, split where the plate and latches sit
    for sz in (-1, 1):
        z0, z1 = sorted((sz * (BZ - 0.012), sz * BZ)) if sz > 0 else sorted((sz * BZ, sz * (BZ - 0.012)))
        for a, b in zip(FXS, FXS[1:]):
            p.add("body", c.box(a, b, 0.018, RIM, z0, z1, slot="metal", bev=0.0015, seg=1))
        zi0, zi1 = sorted((sz * (BZ - 0.017), sz * (BZ - 0.012))) if sz > 0 else \
            sorted((sz * (BZ - 0.012), sz * (BZ - 0.017)))
        for a, b in zip(FXS, FXS[1:]):
            p.add("body", c.box(a, b, 0.034, RIM - 0.004, zi0, zi1, slot="plastic", bev=0, seg=1))
    # end walls, two tiles each, with their liners
    for s in (-1, 1):
        x0, x1 = sorted((s * (BX - 0.012), s * BX))
        for za, zb in ((-BZ + 0.012, 0.0), (0.0, BZ - 0.012)):
            p.add("body", c.box(x0, x1, 0.018, RIM, za, zb, slot="metal", bev=0.0015, seg=1))
        xi0, xi1 = sorted((s * (BX - 0.017), s * (BX - 0.012)))
        p.add("body", c.box(xi0, xi1, 0.034, RIM - 0.004, -BZ + 0.017, BZ - 0.017,
                            slot="plastic", bev=0, seg=1))
    # pressed vertical ribs on the front, back and ends
    for x in (-0.155, -0.055, 0.055, 0.155):
        p.add("body", c.box(x - 0.011, x + 0.011, 0.045, RIM - 0.030, BZ - 0.001, BZ + 0.006,
                            slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(x - 0.011, x + 0.011, 0.045, RIM - 0.030, -BZ - 0.006, -BZ + 0.001,
                            slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (BX + 0.001), s * (BX + 0.006)))
        p.add("body", c.box(x0, x1, 0.045, RIM - 0.030, -0.011, 0.011, slot="metal", bev=0.001, seg=1))
    # the rolled rim round the top and the gasket the lid seals against
    p.add("body", c.box(-BX - 0.004, BX + 0.004, RIM - 0.014, RIM + 0.004, BZ - 0.006, BZ + 0.006,
                        slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-BX - 0.004, BX + 0.004, RIM - 0.014, RIM + 0.004, -BZ - 0.006, -BZ + 0.006,
                        slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (BX - 0.006), s * (BX + 0.004)))
        p.add("body", c.box(x0, x1, RIM - 0.014, RIM + 0.004, -BZ - 0.006, BZ + 0.006,
                            slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-BX + 0.020, BX - 0.020, RIM + 0.002, RIM + 0.008, BZ - 0.020, BZ - 0.012,
                        slot="plastic", bev=0.0005, seg=1))
    p.add("body", c.box(-BX + 0.020, BX - 0.020, RIM + 0.002, RIM + 0.008, -BZ + 0.012, -BZ + 0.020,
                        slot="plastic", bev=0.0005, seg=1))
    # the blank data plate on the front, mounted over the ribs, and the latch bases
    p.add("body", c.box(-0.095, 0.095, 0.082, 0.128, BZ + 0.005, BZ + 0.010, slot="enamel", bev=0.0008, seg=1))
    for x in (-0.082, 0.082):
        p.add("body", kit.cyl(0.004, BZ + 0.009, BZ + 0.013, (x, 0.105), "z", 8, slot="plastic", bev=0))
    for cx in (-0.125, 0.125):
        p.add("body", c.box(cx - 0.021, cx + 0.021, 0.150, RIM, BZ, BZ + 0.007, slot="metal",
                            bev=0.001, seg=1))
    # hinge knuckles on the lid's own axis along the back top edge
    for cx in (-0.120, 0.120):
        p.add("body", kit.lathe([(cx - 0.042, 0.010), (cx + 0.042, 0.010)], HINGE, "x", 10,
                                slot="metal", bev=0))
        p.add("body", c.box(cx - 0.040, cx + 0.040, RIM - 0.035, RIM + 0.002, -BZ - 0.004, -BZ + 0.002,
                            slot="metal", bev=0.001, seg=1))


def lid(p):
    d = "lid"
    # skirt front, back and ends, standing outside the body walls
    p.add(d, c.box(-HW, HW, RIM - 0.012, LID_T, BZ + 0.002, LZ, slot="metal", bev=0.002, seg=1))
    p.add(d, c.box(-HW, HW, RIM - 0.012, LID_T, -LZ, -BZ - 0.002, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * BX + s * 0.002, s * HW))
        p.add(d, c.box(x0, x1, RIM - 0.012, LID_T, -BZ - 0.002, BZ + 0.002, slot="metal",
                       bev=0.002, seg=1))
    # the top panel in tiles split at the handle lugs, and the gasket under it
    xs = (-HW, -0.140, 0.140, HW)
    zs = (-LZ, -0.040, 0.040, LZ)
    for i in range(3):
        for j in range(3):
            p.add(d, c.box(xs[i], xs[i + 1], LID_B, LID_T, zs[j], zs[j + 1], slot="metal",
                           bev=0.001, seg=1))
    p.add(d, c.box(-BX + 0.014, BX - 0.014, LID_B - 0.008, LID_B, BZ - 0.016, BZ - 0.006,
                   slot="plastic", bev=0, seg=1))
    p.add(d, c.box(-BX + 0.014, BX - 0.014, LID_B - 0.008, LID_B, -BZ + 0.006, -BZ + 0.016,
                   slot="plastic", bev=0, seg=1))
    # latch clasps coming down the front skirt to meet the bases on the body
    for cx in (-0.125, 0.125):
        p.add(d, c.box(cx - 0.017, cx + 0.017, RIM - 0.005, LID_T - 0.006, LZ - 0.001, LZ + 0.005,
                       slot="plastic", bev=0.001, seg=1))
        p.add(d, c.box(cx - 0.017, cx + 0.017, 0.190, 0.204, LZ + 0.003, LZ + 0.009,
                       slot="metal", bev=0.001, seg=1))
    # hinge leaves on the back skirt, on the hinge axis
    for cx in (-0.120, 0.120):
        p.add(d, c.box(cx - 0.040, cx + 0.040, RIM - 0.010, RIM + 0.035, -LZ + 0.002, -LZ + 0.008,
                       slot="metal", bev=0.001, seg=1))
    # the bail handle lying on the lid: two lugs, arms and a gripped bar along x
    for cx in (-0.135, 0.135):
        p.add(d, c.box(cx - 0.016, cx + 0.016, LID_T, LID_T + 0.010, -0.022, 0.022,
                       slot="metal", bev=0.001, seg=1))
    p.add(d, c.tube([(-0.135, LID_T + 0.006, 0.0), (-0.135, LID_T + 0.012, 0.0),
                     (0.135, LID_T + 0.012, 0.0), (0.135, LID_T + 0.006, 0.0)],
                    0.007, 10, closed=False, slot="metal"))
    p.add(d, kit.cyl(0.011, -0.075, 0.075, (LID_T + 0.012, 0.0), "x", 14, slot="plastic", bev=0.001))


def contents(p):
    # ammo packs in two layers, below the rim in the shut tin
    for layer, y in enumerate((0.036, 0.098)):
        for i, x in enumerate((-0.115, 0.0, 0.115)):
            slot = ("fabric", "paper", "wood")[i % 3] if layer == 0 else ("paper", "fabric", "enamel")[i % 3]
            p.add("clutter", c.box(x - 0.048, x + 0.048, y, y + 0.054, -BZ + 0.030, BZ - 0.030,
                                   slot=slot, bev=0.003, seg=1))
            p.add("clutter", c.box(x - 0.048, x + 0.048, y + 0.020, y + 0.034, BZ - 0.026, BZ - 0.022,
                                   slot="plastic", bev=0.0005, seg=1))


def sealed_ammo_tin(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"sealed_ammo_tin_{state}", "sealed_ammo_tin", state, f"sealed_ammo_tin_{other}",
               lootable=True)
    body(p)
    lid(p)
    p.hinge("lid", HINGE, OPEN if state == "open" else 0.0, axis="x")
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.15, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sealed_ammo_tin_closed": lambda: sealed_ammo_tin("closed"),
            "sealed_ammo_tin_open": lambda: sealed_ammo_tin("open")}
