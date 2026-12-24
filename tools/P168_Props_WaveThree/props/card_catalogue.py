"""The library card catalogue (P373 batch 63), not lootable: `card_catalogue`. 1.04 x 1.39 x 0.66 m.

An oak cabinet of small drawers on a four-leg stand: six columns by seven rows of fronts, each with a brass label
holder, a card and a cup pull with its rod knob, one drawer left pulled out full of index cards and divider tabs, a
pull-out writing slide, a moulded top and a few loose cards on it."""
import common as c
from common import kit

W, H, D = 1.04, 1.39, 0.66
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZF = 0.083                      # the drawer fronts' backs
ZB = -0.327
Y0, ROW, COL = 0.565, 0.100, 0.160
OPEN = (3, 3)                   # column, row of the drawer pulled out


def stand(p):
    for sx in (-1, 1):
        for z in (ZB + 0.040, ZF - 0.030):
            x = sx * 0.465
            rings = [[(x - h, y, z - h), (x + h, y, z - h), (x + h, y, z + h), (x - h, y, z + h)]
                     for y, h in ((0.0, 0.018), (0.300, 0.026), (0.500, 0.032))]
            p.add("body", c.loft(rings, "wood", 0.004, 1))
    for x0, x1, z0, z1 in ((-0.450, 0.450, ZF - 0.040, ZF - 0.018), (-0.450, 0.450, ZB + 0.030, ZB + 0.052),
                           (-0.476, -0.454, ZB + 0.040, ZF - 0.030), (0.454, 0.476, ZB + 0.040, ZF - 0.030)):
        p.add("body", c.box(x0, x1, 0.430, 0.500, z0, z1, slot="wood", bev=0.005, seg=1))
    p.add("body", c.box(-0.465, 0.465, 0.150, 0.172, ZB + 0.040, ZF - 0.030, slot="wood", bev=0.004, seg=1))


def carcass(p):
    p.add("body", c.box(-0.500, 0.500, 0.500, 0.530, ZB, ZF + 0.022, slot="wood", bev=0.008))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.480, s * 0.500))
        p.add("body", c.box(xa, xb, 0.530, 1.285, ZB, ZF + 0.012, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-0.480, 0.480, 0.530, 1.285, ZB, ZB + 0.020, slot="wood", bev=0))
    p.add("body", c.box(-0.480, 0.480, 0.530, 1.285, ZF - 0.020, ZF - 0.004, slot="plastic", bev=0))
    p.add("body", c.plan_loft(0.500, ZB, ZF + 0.022, [(0.0, 1.285), (-0.012, 1.298), (-0.012, 1.318),
                                                      (-0.018, 1.322), (-0.018, 1.340)], slot="wood"))
    # the writing slide under the drawers
    p.add("body", c.box(-0.180, 0.180, 0.532, 0.553, ZF - 0.020, ZF + 0.075, slot="wood", bev=0.004, seg=1))
    p.add("body", kit.cyl(0.010, ZF + 0.075, ZF + 0.095, (0.0, 0.542), "z", 10, slot="metal", bev=0.003))


def front(p, x, y, pull=0.0):
    z = ZF + pull
    p.add("body", c.box(x - 0.076, x + 0.076, y + 0.004, y + ROW - 0.004, z - 0.004, z + 0.016, slot="wood",
                        bev=0.004, seg=1))
    # the label holder with its card
    p.add("body", c.frame_loft(x - 0.038, x + 0.038, y + 0.048, y + 0.084, [(0.0, z + 0.016), (0.0, z + 0.020),
                                                                           (0.006, z + 0.020), (0.006, z + 0.016)],
                               slot="metal"))
    p.add("body", c.box(x - 0.032, x + 0.032, y + 0.054, y + 0.078, z + 0.016, z + 0.017, slot="paper", bev=0))
    p.add("body", c.box(x - 0.028, x + 0.028, y + 0.022, y + 0.034, z + 0.016, z + 0.032, slot="metal", bev=0.005,
                        seg=1))
    p.add("body", kit.cyl(0.006, z + 0.016, z + 0.024, (x, y + 0.012), "z", 8, slot="metal", bev=0))


def drawers(p):
    for i in range(6):
        x = -0.400 + COL * i
        for j in range(7):
            y = Y0 + ROW * j
            if (i, j) != OPEN:
                front(p, x, y)
    i, j = OPEN
    x, y, pull = -0.400 + COL * i, Y0 + ROW * j, 0.210
    front(p, x, y, pull)
    z0, z1 = ZF - 0.010, ZF + pull - 0.004
    p.add("body", c.box(x - 0.070, x + 0.070, y + 0.008, y + 0.016, z0, z1, slot="wood", bev=0))
    for s in (-1, 1):
        xa, xb = sorted((x + s * 0.062, x + s * 0.070))
        p.add("body", c.box(xa, xb, y + 0.016, y + 0.058, z0, z1, slot="wood", bev=0.002, seg=1))
    z = ZF + 0.012
    k = 0
    while z < z1 - 0.006:
        tab = k % 7 == 3
        p.add("body", c.box(x - 0.060, x + 0.060, y + 0.016, y + 0.076 + 0.002 * (k % 3), z, z + 0.0035,
                            slot="paper" if not tab else "fabric", bev=0))
        if tab:
            p.add("body", c.box(x - 0.030, x + 0.006, y + 0.076, y + 0.092, z, z + 0.0035, slot="fabric", bev=0))
        z += 0.0062
        k += 1
    # a few loose cards on the top
    for x, z, a in ((-0.250, -0.050, 0.3), (-0.215, -0.020, -0.2), (0.300, -0.120, 0.9)):
        q = c.box(x - 0.062, x + 0.062, 1.340, 1.3415, z - 0.038, z + 0.038, slot="paper", bev=0)
        p.add("body", q.rot("Y", a, (x, 1.340, z)))
    q = c.box(0.050, 0.230, 1.340, 1.385, -0.200, -0.080, slot="metal", bev=0.006)
    p.add("body", q.rot("Y", -0.15, (0.14, 1.34, -0.14)))


def card_catalogue():
    p = c.Prop("card_catalogue", "card_catalogue")
    stand(p)
    carcass(p)
    drawers(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"card_catalogue": card_catalogue}
