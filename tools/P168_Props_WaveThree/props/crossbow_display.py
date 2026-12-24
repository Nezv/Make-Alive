"""The crossbow wall display (batch 66), not lootable: `crossbow_display`. 1.40 x 1.20 x 0.22 m.

It hangs on the wall: origin at its own bottom, flat backed, hung with its foot about 0.8 m up. A slotted wall board
in a frame with two crossbows mounted nose up on pegs, a sight on each, a bolt rack with bolts between them and blank
price tags under them."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 1.40, 1.20, 0.22
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BOARD = BACK + 0.028
Z = BOARD + 0.060            # the crossbows' middle plane


def board(p):
    g.box(p, -HW + 0.040, HW - 0.040, 0.040, H - 0.040, BACK, BOARD, "wood", 0.001)
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, BOARD + 0.012), (0.006, BOARD + 0.018),
                                                  (0.040, BOARD + 0.018), (0.046, BOARD), (0.046, BACK)], slot="enamel"))
    for i in range(9):
        y = 0.150 + 0.115 * i
        g.box(p, -HW + 0.048, HW - 0.048, y - 0.004, y + 0.004, BOARD, BOARD + 0.0012, "plastic", 0)


def crossbow(p, cx, slot):
    def poly(pts, z0, z1, s, bev=0.006):
        p.add("body", kit.section([(cx + x, y) for x, y in pts], z0, z1, slot=s, bev=bev, seg=2))

    # the stock: butt at the bottom with a thumbhole, grip, fore-end up to the riser
    poly([(-0.045, 0.110), (0.070, 0.110), (0.085, 0.140), (0.035, 0.330), (0.020, 0.420), (-0.028, 0.420),
          (-0.062, 0.300)], Z - 0.022, Z + 0.022, slot)
    g.box(p, cx - 0.052, cx + 0.078, 0.092, 0.114, Z - 0.026, Z + 0.026, "plastic", 0.006)
    for dy, r in ((0.215, 0.020), (0.260, 0.016)):
        p.add("body", c.disc((cx - 0.004, dy, Z + 0.0232), "+z", r, 16, slot="plastic"))
    poly([(-0.028, 0.415), (0.022, 0.415), (0.030, 0.820), (-0.030, 0.820)], Z - 0.026, Z + 0.020, slot)
    poly([(0.018, 0.360), (0.052, 0.355), (0.085, 0.265), (0.050, 0.255)], Z - 0.015, Z + 0.015, "plastic")
    g.bar(p, [(cx + 0.028, 0.405, Z), (cx + 0.070, 0.385, Z), (cx + 0.062, 0.340, Z), (cx + 0.035, 0.335, Z)], 0.006,
          "metal", 0.02, 6)
    g.bar(p, [(cx + 0.028, 0.395, Z), (cx + 0.042, 0.360, Z)], 0.004, "metal", 0, 6)
    # rail with the groove
    g.box(p, cx - 0.018, cx + 0.018, 0.440, 0.900, Z + 0.018, Z + 0.032, "metal", 0.002)
    g.box(p, cx - 0.003, cx + 0.003, 0.460, 0.895, Z + 0.032, Z + 0.033, "plastic", 0)
    # riser, limbs, cams, string and cables
    g.box(p, cx - 0.085, cx + 0.085, 0.805, 0.880, Z - 0.026, Z + 0.022, "metal", 0.014, 2)
    for s in (-1, 1):
        limb = [(s * 0.070, 0.868), (s * 0.160, 0.866), (s * 0.235, 0.832), (s * 0.285, 0.775)]
        for dz in (-0.012, 0.010):
            p.add("body", g.taper([(cx + x, y, Z + dz) for x, y in limb], [0.017, 0.014, 0.011, 0.009], 6, "plastic"))
        g.cyl(p, "z", Z - 0.006, Z + 0.006, (cx + s * 0.285, 0.772), 0.033, "metal", 20)
        g.cyl(p, "z", Z - 0.009, Z + 0.009, (cx + s * 0.285, 0.772), 0.009, "enamel", 8)
        g.bar(p, [(cx + s * 0.285, 0.740, Z + 0.036), (cx, 0.570, Z + 0.038)], 0.0028, "paper", 0, 5)
        g.bar(p, [(cx + s * 0.285, 0.803, Z), (cx - s * 0.285, 0.750, Z - 0.004)], 0.0022, "paper", 0, 5)
    g.box(p, cx - 0.020, cx + 0.020, 0.548, 0.590, Z + 0.028, Z + 0.046, "plastic", 0.004)
    # foot stirrup
    g.bar(p, [(cx - 0.040, 0.870, Z), (cx - 0.062, 0.975, Z), (cx - 0.045, 1.035, Z), (cx + 0.045, 1.035, Z),
              (cx + 0.062, 0.975, Z), (cx + 0.040, 0.870, Z)], 0.009, "metal", 0.035, 8)
    # the scope on two rings
    z = Z + 0.072
    p.add("body", kit.lathe([(0.400, 0.022), (0.455, 0.022), (0.480, 0.015), (0.610, 0.015), (0.635, 0.024), (0.690, 0.024)],
                            (cx, 0, z), "y", 16, slot="plastic", bev=0.001, seg=1))
    for y in (0.485, 0.595):
        g.cyl(p, "y", y, y + 0.014, (cx, z), 0.019, "metal", 16)
        g.box(p, cx - 0.008, cx + 0.008, y, y + 0.014, Z + 0.030, z - 0.010, "metal", 0.001)
    g.cyl(p, "x", cx + 0.012, cx + 0.028, (0.545, z), 0.010, "metal", 10)
    # the two pegs that carry it, and a price tag
    for x, y in ((-0.062, 0.792), (0.062, 0.792)):
        g.cyl(p, "z", BOARD, Z + 0.014, (cx + x, y), 0.009, "metal", 10)
        g.cyl(p, "z", Z + 0.014, Z + 0.022, (cx + x, y), 0.014, "enamel", 10)
    g.cyl(p, "z", BOARD, Z - 0.020, (cx - 0.012, 0.425), 0.010, "metal", 10)
    g.box(p, cx - 0.070, cx + 0.070, 0.050, 0.085, BOARD + 0.014, BOARD + 0.020, "paper", 0.001)


def bolts(p):
    for y in (0.420, 0.720):
        g.box(p, -0.085, 0.085, y, y + 0.030, BOARD, BOARD + 0.045, "plastic", 0.006)
    for i in range(5):
        x = -0.060 + 0.030 * i
        z = BOARD + 0.052
        g.cyl(p, "y", 0.330, 0.790, (x, z), 0.0048, "metal", 8, 0)
        p.add("body", g.taper([(x, 0.790, z), (x, 0.815, z), (x, 0.850, z)], [0.006, 0.009, 0.0006], 6, "metal"))
        for dx in (-1, 1):
            vane = [(x + dx * 0.004, 0.345), (x + dx * 0.016, 0.335), (x + dx * 0.014, 0.385), (x + dx * 0.004, 0.425)]
            p.add("body", kit.section(vane, z - 0.001, z + 0.001, slot="paper" if i % 2 else "fabric", bev=0))


def crossbow_display():
    p = c.Prop("crossbow_display", "crossbow_display")
    board(p)
    crossbow(p, -0.350, "fabric")
    crossbow(p, 0.350, "enamel")
    bolts(p)
    return g.finish(p, W, H, D, 0.55)


BUILDERS = {"crossbow_display": crossbow_display}
