"""The sealed transit crate (S107 batch 44), lootable: `sealed_crate_closed` and
`sealed_crate_open`. 0.89 x 0.46 x 0.58 m (end handles and latches included).

Free standing in the military store and ammo rooms: a squared transit crate
on two skids, dark plastic wall panels in tiles between aluminium corner and
rim extrusions, stiffening ribs front and back, three latch clasps on the
front, recessed carry handles on the ends and a skirted lid on a back hinge.
Shut, sealed inner boxes are inside (`clutter`); open, the lid is back and
the crate empty. Its metal-edged casework sets it apart from the planked
`ammo_crate` and the small tapered `plastic_tote`."""
import math

import common as c
from common import kit

W, H, D = 0.89, 0.46, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BX, BZ = 0.400, 0.260               # the body's own half width and depth, inside the lid
RIM = 0.335                         # the top of the body walls
LID_B, LID_T = 0.440, 0.460         # the lid top panel
HINGE = (0.0, RIM + 0.006, -BZ - 0.010)
OPEN = -math.radians(102)           # axis x: the lid's front edge swings up and back
XS = (-BX, -0.130, 0.130, BX)       # wall tile edges, one tile under each centre latch
YS = (0.035, 0.120, 0.150, 0.260, 0.290, RIM)   # wall tile rows, split at the ribs
LATCH_X = (-0.270, 0.0, 0.270)


def walls(p):
    # skids under the floor
    for z in (-0.160, 0.160):
        p.add("body", c.box(-BX, BX, 0.0, 0.035, z - 0.045, z + 0.045, slot="plastic",
                            bev=0.002, seg=1))
    p.add("body", c.box(-BX + 0.020, BX - 0.020, 0.035, 0.055, -BZ + 0.020, BZ - 0.020,
                        slot="plastic", bev=0.001, seg=1))
    # front and back panel tiles; the rib rows stand proud in a lighter slot
    for sz in (-1, 1):
        z0, z1 = (BZ - 0.018, BZ) if sz > 0 else (-BZ, -BZ + 0.018)
        for i in range(3):
            for j in range(len(YS) - 1):
                rib = j in (1, 3)
                za, zb = (z0, z1 + 0.007) if rib and sz > 0 else ((z0 - 0.007, z1) if rib else (z0, z1))
                p.add("body", c.box(XS[i], XS[i + 1], YS[j], YS[j + 1], za, zb,
                                    slot="fabric" if rib else "plastic", bev=0.001, seg=1))
    # end panels in two tiles along z, ribs in the same rows
    for s in (-1, 1):
        x0, x1 = sorted((s * (BX - 0.018), s * BX))
        for za, zb in ((-BZ + 0.018, 0.0), (0.0, BZ - 0.018)):
            for j in range(len(YS) - 1):
                p.add("body", c.box(x0, x1, YS[j], YS[j + 1], za, zb,
                                    slot="fabric" if j in (1, 3) else "plastic", bev=0.001, seg=1))
    # aluminium corner angles and the rim and foot extrusions round the body
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (BX - 0.015), sz * (BZ - 0.015)
            p.add("body", c.box(x - 0.018, x + 0.018, 0.035, RIM, z - 0.018, z + 0.018,
                                slot="metal", bev=0.002, seg=1))
    for sz in (-1, 1):
        for ya, yb in ((0.035, 0.060), (RIM - 0.025, RIM)):
            z0, z1 = sorted((sz * (BZ - 0.004), sz * (BZ + 0.002)))
            p.add("body", c.box(-BX, BX, ya, yb, z0, z1, slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (BX - 0.002), s * (BX + 0.004)))
        for ya, yb in ((0.035, 0.060), (RIM - 0.025, RIM)):
            p.add("body", c.box(x0, x1, ya, yb, -BZ, BZ, slot="metal", bev=0.001, seg=1))
    # a blank data plate in the front centre tile and the latch bases it sits between
    p.add("body", c.box(-0.100, 0.100, 0.180, 0.240, BZ, BZ + 0.004, slot="enamel", bev=0.0008, seg=1))
    for cx in LATCH_X:
        p.add("body", c.box(cx - 0.026, cx + 0.026, 0.285, RIM, BZ + 0.002, BZ + 0.009,
                            slot="metal", bev=0.001, seg=1))
    # recessed end handles: a dark well on each end face and a bar across it
    for s in (-1, 1):
        x0, x1 = sorted((s * BX, s * (BX + 0.006)))
        p.add("body", c.box(x0, x1, 0.165, 0.235, -0.095, 0.095, slot="plastic", bev=0.001, seg=1))
        p.add("body", c.tube([(s * (BX + 0.004), 0.200, -0.080), (s * (BX + 0.026), 0.200, 0.0),
                              (s * (BX + 0.004), 0.200, 0.080)], 0.011, 10, closed=False,
                             slot="metal"))
    # hinge knuckles on the lid's axis along the back top edge
    for cx in (-0.270, 0.270):
        p.add("body", kit.lathe([(cx - 0.045, 0.012), (cx + 0.045, 0.012)], HINGE, "x", 10,
                                slot="metal", bev=0))
        p.add("body", c.box(cx - 0.042, cx + 0.042, RIM - 0.045, RIM + 0.002, -BZ - 0.004, -BZ + 0.004,
                            slot="metal", bev=0.001, seg=1))


def lid(p):
    d = "lid"
    # skirt panels in the body's tile columns, with a metal top edge band
    for sz in (-1, 1):
        z0, z1 = (BZ + 0.004, BZ + 0.022) if sz > 0 else (-BZ - 0.022, -BZ - 0.004)
        for i in range(3):
            p.add(d, c.box(XS[i] - 0.018 if i == 0 else XS[i], XS[i + 1] + 0.018 if i == 2 else XS[i + 1],
                           RIM - 0.020, 0.425, z0, z1, slot="plastic", bev=0.001, seg=1))
            p.add(d, c.box(XS[i] - 0.018 if i == 0 else XS[i], XS[i + 1] + 0.018 if i == 2 else XS[i + 1],
                           0.425, LID_B, z0, z1, slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (BX + 0.004), s * (BX + 0.022)))
        p.add(d, c.box(x0, x1, RIM - 0.020, 0.425, -BZ - 0.004, BZ + 0.004, slot="plastic",
                       bev=0.001, seg=1))
        p.add(d, c.box(x0, x1, 0.425, LID_B, -BZ - 0.004, BZ + 0.004, slot="metal", bev=0.001, seg=1))
    # corner caps over the skirt corners, and the tiled top panel under a metal edge
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (BX + 0.004), sz * (BZ + 0.004)
            p.add(d, c.box(x - 0.020, x + 0.020, RIM - 0.020, LID_B, z - 0.020, z + 0.020,
                           slot="plastic", bev=0.003, seg=1))
    for i in range(3):
        for za, zb in ((-BZ - 0.022, 0.0), (0.0, BZ + 0.022)):
            p.add(d, c.box(XS[i] - 0.018 if i == 0 else XS[i], XS[i + 1] + 0.018 if i == 2 else XS[i + 1],
                           LID_B, LID_T, za, zb, slot="fabric", bev=0.001, seg=1))
    # the gasket under the top panel, seen when the lid is up
    p.add(d, c.box(-BX + 0.010, BX - 0.010, LID_B - 0.010, LID_B, BZ - 0.014, BZ - 0.004,
                   slot="plastic", bev=0, seg=1))
    p.add(d, c.box(-BX + 0.010, BX - 0.010, LID_B - 0.010, LID_B, -BZ + 0.004, -BZ + 0.014,
                   slot="plastic", bev=0, seg=1))
    # latch clasps down the front skirt meeting the bases on the body
    for cx in LATCH_X:
        p.add(d, c.box(cx - 0.021, cx + 0.021, RIM - 0.010, 0.420, BZ + 0.020, BZ + 0.027,
                       slot="metal", bev=0.001, seg=1))
        p.add(d, c.box(cx - 0.021, cx + 0.021, 0.355, 0.375, BZ + 0.025, FRONT - 0.001,
                       slot="plastic", bev=0.001, seg=1))
    # hinge leaves on the back skirt
    for cx in (-0.270, 0.270):
        p.add(d, c.box(cx - 0.042, cx + 0.042, RIM - 0.015, RIM + 0.040, -BZ - 0.022, -BZ - 0.014,
                       slot="metal", bev=0.001, seg=1))


def contents(p):
    # three sealed inner boxes strapped inside the shut crate
    for i, x in enumerate((-0.240, 0.0, 0.240)):
        slot = ("fabric", "paper", "wood")[i]
        p.add("clutter", c.box(x - 0.105, x + 0.105, 0.060, 0.230, -0.170, 0.170, slot=slot,
                               bev=0.004, seg=1))
        p.add("clutter", c.box(x - 0.020, x + 0.020, 0.055, 0.235, -0.175, 0.175, slot="plastic",
                               bev=0.001, seg=1))
        p.add("clutter", c.box(x - 0.050, x + 0.050, 0.230, 0.260, -0.060, 0.060, slot="enamel",
                               bev=0.001, seg=1))


def sealed_crate(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"sealed_crate_{state}", "sealed_crate", state, f"sealed_crate_{other}", lootable=True)
    walls(p)
    lid(p)
    p.hinge("lid", HINGE, OPEN if state == "open" else 0.0, axis="x")
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.28, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sealed_crate_closed": lambda: sealed_crate("closed"),
            "sealed_crate_open": lambda: sealed_crate("open")}
