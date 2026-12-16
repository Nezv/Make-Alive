"""The medication cart (S107 batch 36), not lootable: `med_cart`. 1.00 x 1.10 x 0.58 m.

Free standing at the nurse station: a mobile cabinet on large castors with four drawers down its front,
a work deck on top with a raised rim on three sides, a medicine organiser and bottles at its back corner,
a chart holder clipped to the left end and a push handle across the right end. The 1.00 m width includes
the handle and the chart holder standing proud of the cabinet's ends."""
import math

import common as c
from common import kit

W, H, D = 1.00, 1.10, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BW = 0.420                      # half the cabinet body; the ends carry handle and chart out to HW
DECK = 0.940                    # the work deck's top face
DRAWERS = ((0.205, 0.365), (0.385, 0.550), (0.570, 0.730), (0.750, 0.900))   # undersides and tops, bottom to top


def castor(p, x, z, swing):
    r, trail = 0.068, 0.022
    wz = z - trail
    parts = [kit.cyl(r, x - 0.021, x + 0.021, (r, wz), "x", 18, slot="plastic", bev=0.002),
             kit.cyl(0.011, x - 0.033, x + 0.033, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.032, x + 0.032, 0.082, 0.152, wz - 0.016, wz - 0.012, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.032, x + 0.032, 0.082, 0.152, wz + 0.011, wz + 0.015, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.018, 0.150, 0.175, (x, z), "y", 12, slot="metal", bev=0.001))


def cabinet(p):
    # the kick frame on the castors, recessed at the front
    p.add("body", c.box(-0.360, 0.360, 0.165, 0.205, -0.220, 0.170, slot="plastic", bev=0.004))
    p.add("body", c.box(-BW, BW, 0.205, 0.215, BACK + 0.015, 0.230, slot="metal", bev=0.002, seg=1))
    # the carcass: sides, a boarded back (it stands free), a floor and rails between the drawers
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (BW - 0.045), sx * BW))
        p.add("body", c.box(x0, x1, 0.205, DECK - 0.035, BACK, FRONT - 0.045, slot="enamel", bev=0.005, seg=2))
    p.add("body", c.box(-(BW - 0.045), BW - 0.045, 0.205, DECK - 0.035, BACK, BACK + 0.018, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-(BW - 0.045), BW - 0.045, 0.205, 0.225, BACK + 0.018, FRONT - 0.045, slot="metal", bev=0.002, seg=1))
    for y in (0.365, 0.550, 0.730):
        p.add("body", c.box(-(BW - 0.045), BW - 0.045, y, y + 0.020, FRONT - 0.045, FRONT - 0.028, slot="enamel",
                            bev=0.001, seg=1))
    # corner bumpers down both front corners, the cart's protection in doorways
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.016, 0.225, DECK - 0.050, (sx * (BW - 0.012), FRONT - 0.045), "y", 12,
                              slot="plastic", bev=0.001))


def drawers(p):
    face = FRONT - 0.048      # the carcass front; drawer fronts and pulls stand proud of it, inside FRONT
    for i, (y0, y1) in enumerate(DRAWERS):
        p.add("body", c.box(-(BW - 0.055), BW - 0.055, y0 + 0.006, y1 - 0.006, face, face + 0.020, slot="enamel",
                            bev=0.005, seg=2))
        # recessed pull: a horizontal metal bar on two posts near the top of the front
        hy = y1 - 0.045
        for x in (-0.140, 0.140):
            p.add("body", kit.cyl(0.009, face + 0.018, FRONT - 0.016, (x, hy), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.011, -0.155, 0.155, (hy, FRONT - 0.016), "x", 12, slot="metal", bev=0.001))
        # the blank label holder above the pull (no text) and, on two drawers, a lock
        p.add("body", c.box(-0.085, 0.085, y1 - 0.115, y1 - 0.085, face + 0.020, face + 0.026, slot="metal",
                            bev=0.001, seg=1))
        p.add("body", c.box(-0.075, 0.075, y1 - 0.112, y1 - 0.088, face + 0.026, face + 0.028, slot="paper", bev=0, seg=1))
        if i in (1, 3):
            p.add("body", kit.lathe([(face + 0.019, 0.016), (face + 0.024, 0.012)], (0.300, y1 - 0.045, 0), "z", 12,
                                    slot="plastic", bev=0))


def deck(p):
    # the work deck with a rolled front edge and a rim rail on the back and both ends
    p.add("body", c.box(-BW, BW, DECK - 0.035, DECK, BACK, FRONT, slot="metal", bev=0.006, seg=2))
    p.add("body", kit.cyl(0.014, -BW, BW, (DECK - 0.016, FRONT - 0.016), "x", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-BW, BW, DECK, DECK + 0.075, BACK + 0.018, BACK + 0.036, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.010, -BW, BW, (DECK + 0.075, BACK + 0.027), "x", 10, slot="metal", bev=0.001))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (BW - 0.018), sx * BW))
        p.add("body", c.box(x0, x1, DECK, DECK + 0.075, BACK, FRONT - 0.055, slot="metal", bev=0.002, seg=1))
    # the medicine organiser at the back-left of the deck: a low tray with dividers and bottles
    p.add("body", c.box(-0.395, -0.075, DECK, DECK + 0.018, -0.235, -0.025, slot="plastic", bev=0.003))
    for x in (-0.295, -0.195):
        p.add("body", c.box(x - 0.006, x + 0.006, DECK, DECK + 0.055, -0.230, -0.030, slot="plastic", bev=0.001, seg=1))
    for x, slot in ((-0.365, "enamel"), (-0.275, "fabric"), (-0.185, "enamel"), (-0.095, "paper")):
        p.add("body", kit.lathe([(DECK + 0.018, 0.030), (DECK + 0.100, 0.032), (DECK + 0.122, 0.018),
                                 (DECK + 0.135, 0.018)], (x, 0, -0.130), "y", 14, slot=slot, bev=0))
        p.add("body", kit.cyl(0.033, DECK + 0.052, DECK + 0.080, (x, -0.130), "y", 14, slot="paper", bev=0))
    # a kidney dish and a stack of cups at the front-right of the deck
    p.add("body", kit.lathe([(DECK, 0.055), (DECK + 0.006, 0.085), (DECK + 0.030, 0.100), (DECK + 0.036, 0.094),
                             (DECK + 0.010, 0.070)], (0.260, 0, 0.120), "y", 20, slot="metal", bev=0))
    for i in range(3):
        p.add("body", kit.lathe([(DECK + i * 0.028, 0.030), (DECK + i * 0.028 + 0.024, 0.034)],
                                (0.060, 0, 0.150), "y", 16, slot="paper", bev=0))
    # the push handle across the right end, on arms from the deck's end rail, within the stated width
    for z in (-0.180, 0.180):
        p.add("body", kit.cyl(0.013, BW, HW - 0.032, (DECK - 0.020, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.180, 0.180, (HW - 0.032, DECK - 0.020), "z", 12, slot="plastic", bev=0.001))
    # the chart holder clipped to the left end: a board with a paper chart and a clip, on two hooks over the end rail
    for z in (-0.110, 0.110):
        p.add("body", c.box(-HW + 0.040, -BW, DECK - 0.030, DECK - 0.005, z - 0.010, z + 0.010, slot="metal",
                            bev=0.001, seg=1))
    p.add("body", c.box(-HW + 0.005, -HW + 0.028, 0.480, DECK - 0.070, -0.150, 0.150, slot="wood", bev=0.004))
    p.add("body", c.box(-HW + 0.001, -HW + 0.005, 0.510, DECK - 0.100, -0.125, 0.125, slot="paper", bev=0.001, seg=1))
    p.add("body", c.box(-HW, -HW + 0.009, DECK - 0.115, DECK - 0.075, -0.045, 0.045, slot="metal", bev=0.002, seg=1))
    # a sharps bin clipped low on the left end, below the chart
    p.add("body", c.box(-HW + 0.010, -BW + 0.020, 0.300, 0.465, -0.090, 0.090, slot="plastic", bev=0.005))
    p.add("body", c.box(-HW + 0.006, -HW + 0.014, 0.430, 0.465, -0.090, 0.090, slot="fabric", bev=0.002, seg=1))


def med_cart():
    p = c.Prop("med_cart", "med_cart")
    for x, z, a in ((-0.330, -0.190, 0.35), (0.330, -0.190, -0.20), (-0.330, 0.190, -0.45), (0.330, 0.190, 0.28)):
        castor(p, x, z, a)
    cabinet(p)
    drawers(p)
    deck(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, DECK, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"med_cart": med_cart}
