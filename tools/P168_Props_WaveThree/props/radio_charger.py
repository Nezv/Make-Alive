"""The multi-bay radio charger (S107 batch 38), not lootable: `radio_charger`. 0.43 x 0.37 x 0.27 m.

Its origin is at its own bottom: it stands on the security desk. A low charging
bank with four cradles along its top, a row of charge lamps and label plates on
its front face, and three handheld radios standing in their cradles (antenna,
knobs and speaker grille); the fourth cradle is empty, showing its contacts."""
import math

import common as c
from common import kit

W, H, D = 0.43, 0.37, 0.27
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BAYS = (-0.156, -0.052, 0.052, 0.156)
DECK = 0.105


def base(p):
    for x in (-0.185, 0.185):
        for z in (-0.105, 0.105):
            p.add("body", kit.cyl(0.017, 0.0, 0.014, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the case, tiled on its front face so the lamps sit on even panels
    p.add("body", c.box(-0.205, 0.205, 0.014, DECK, BACK + 0.012, FRONT - 0.012, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.205, 0.205, DECK, DECK + 0.018, BACK, FRONT, slot="plastic", bev=0.004, seg=1))
    for cx in BAYS:
        # a charge lamp and a blank label plate under each bay, on the front
        p.add("body", kit.cyl(0.009, FRONT - 0.014, FRONT - 0.009, (cx, 0.078), "z", 12,
                              slot="enamel" if cx < 0.1 else "fabric", bev=0))
        p.add("body", c.box(cx - 0.030, cx + 0.030, 0.038, 0.058, FRONT - 0.015, FRONT - 0.011, slot="metal",
                            bev=0.0008, seg=1))
    # cooling slots high on both flanks, standing proud of them
    for s in (-1, 1):
        for i in range(4):
            z = -0.075 + 0.040 * i
            x0, x1 = sorted((s * 0.205, s * 0.209))
            p.add("body", c.box(x0, x1, 0.070, 0.088, z, z + 0.018, slot="fabric", bev=0.0005, seg=1))
    # a cable grommet on the back face, where the mains lead leaves the case
    p.add("body", kit.cyl(0.011, BACK + 0.006, BACK + 0.014, (0.150, 0.055), "z", 12, slot="plastic", bev=0.001))


def cradle(p, cx, occupied):
    # side cheeks, a back support and a front lip make the cradle pocket
    for sx in (-1, 1):
        x0, x1 = sorted((cx + sx * 0.034, cx + sx * 0.042))
        p.add("body", c.box(x0, x1, DECK + 0.018, DECK + 0.085, -0.075, 0.045, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(cx - 0.034, cx + 0.034, DECK + 0.018, DECK + 0.130, -0.075, -0.058, slot="plastic",
                        bev=0.002, seg=1))
    p.add("body", c.box(cx - 0.034, cx + 0.034, DECK + 0.018, DECK + 0.048, 0.030, 0.045, slot="plastic",
                        bev=0.002, seg=1))
    p.add("body", c.box(cx - 0.034, cx + 0.034, DECK + 0.016, DECK + 0.026, -0.058, 0.030, slot="fabric",
                        bev=0.001, seg=1))
    if not occupied:
        # the empty bay: two charging contacts on its floor and back
        for dx in (-0.014, 0.014):
            p.add("body", kit.cyl(0.007, DECK + 0.026, DECK + 0.032, (cx + dx, -0.015), "y", 10, slot="metal", bev=0))
            p.add("body", c.box(cx + dx - 0.006, cx + dx + 0.006, DECK + 0.060, DECK + 0.110, -0.058, -0.052,
                                slot="metal", bev=0.0008, seg=1))


def radio(p, cx):
    y0 = DECK + 0.026
    # handset body standing in the cradle, its top clear of the back support
    p.add("body", c.box(cx - 0.027, cx + 0.027, y0, y0 + 0.145, -0.052, -0.002, slot="plastic", bev=0.006, seg=2))
    # speaker grille: a dark patch with three pale slots on the front
    p.add("body", c.box(cx - 0.018, cx + 0.018, y0 + 0.082, y0 + 0.122, -0.002, 0.0015, slot="fabric",
                        bev=0.0008, seg=1))
    for i in range(3):
        p.add("body", c.box(cx - 0.013, cx + 0.013, y0 + 0.090 + i * 0.011, y0 + 0.095 + i * 0.011, 0.0015, 0.0032,
                            slot="metal", bev=0, seg=1))
    # a small display window high on the front, and the push-to-talk bar on its left side
    p.add("body", c.box(cx - 0.015, cx + 0.015, y0 + 0.126, y0 + 0.140, -0.002, 0.0015, slot="enamel",
                        bev=0.0008, seg=1))
    p.add("body", c.box(cx - 0.033, cx - 0.027, y0 + 0.070, y0 + 0.115, -0.038, -0.014, slot="fabric",
                        bev=0.002, seg=1))
    # channel knob, volume knob and the whip antenna along the top
    p.add("body", kit.cyl(0.011, y0 + 0.145, y0 + 0.162, (cx - 0.016, -0.027), "y", 14, slot="fabric", bev=0.001))
    p.add("body", kit.cyl(0.009, y0 + 0.145, y0 + 0.158, (cx + 0.002, -0.027), "y", 12, slot="plastic", bev=0.001))
    ax = cx + 0.019
    p.add("body", kit.cyl(0.0075, y0 + 0.145, y0 + 0.160, (ax, -0.027), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.0032, y0 + 0.160, H - 0.012, (ax, -0.027), "y", 8, slot="metal", bev=0))
    p.add("body", kit.cyl(0.005, H - 0.018, H - 0.008, (ax, -0.027), "y", 10, slot="plastic", bev=0))


def radio_charger():
    p = c.Prop("radio_charger", "radio_charger")
    base(p)
    for i, cx in enumerate(BAYS):
        occupied = i != 3
        cradle(p, cx, occupied)
        if occupied:
            radio(p, cx)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.16, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"radio_charger": radio_charger}
