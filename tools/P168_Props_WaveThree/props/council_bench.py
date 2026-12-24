"""The council bench (P373 batch 62): `council_bench`. 3.20 x 1.30 x 1.55 m.

The council's dais desk for three: a low plinth step, a panelled front with a round seal, a counter ledge, a
writing top behind it with name plates, gooseneck microphones, papers, a gavel on its block and water glasses,
end panels, and three high backed leather chairs behind. The members sit at the back and face +z."""
import math

import common as c
from common import kit

W, H, D = 3.20, 1.30, 1.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.790


def desk(p):
    p.add("body", c.box(-HW, HW, 0.0, 0.070, 0.300, FRONT, bev=0.008))
    p.add("body", c.box(-HW + 0.090, HW - 0.090, 0.070, 1.000, 0.450, 0.650, bev=0.006))
    for cx in (-1.060, 0.0, 1.060):
        p.add("body", c.frame_loft(cx - 0.450, cx + 0.450, 0.180, 0.900,
                                   [(0.0, 0.648), (0.0, 0.672), (0.030, 0.680), (0.060, 0.660), (0.072, 0.648)]))
        if cx:
            p.add("body", c.frame_loft(cx - 0.340, cx + 0.340, 0.290, 0.790,
                                       [(0.0, 0.648), (0.040, 0.668)], cap=True))
    # the seal in the middle panel: rings and a star
    p.add("body", kit.cyl(0.230, 0.648, 0.668, (0.0, 0.540), "z", 32, slot="metal", bev=0.006))
    p.add("body", kit.cyl(0.185, 0.666, 0.674, (0.0, 0.540), "z", 32, slot="enamel", bev=0.003))
    star = [((0.150 if i % 2 == 0 else 0.065) * math.sin(math.pi * i / 8),
             0.540 + (0.150 if i % 2 == 0 else 0.065) * math.cos(math.pi * i / 8)) for i in range(16)]
    p.add("body", kit.section(star, 0.673, 0.682, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.042, 0.680, 0.688, (0.0, 0.540), "z", 20, slot="metal", bev=0.003))
    p.add("body", c.box(-HW + 0.060, HW - 0.060, 1.000, 1.045, 0.400, 0.730, bev=0.012, seg=3))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.010), s * (HW - 0.095)))
        side = [(-0.090, 0.0), (0.700, 0.0), (0.700, 1.000), (0.420, 1.000), (0.280, TOP + 0.040), (-0.090, TOP + 0.040)]
        p.add("body", kit.prism(side, x0, x1, slot="wood", bev=0.010))
    p.add("body", c.box(-HW + 0.095, HW - 0.095, TOP - 0.045, TOP, -0.070, 0.452, bev=0.008))
    for x in (-0.515, 0.515):
        p.add("body", c.box(x - 0.022, x + 0.022, 0.0, TOP - 0.045, 0.050, 0.452, bev=0.004))


def things(p):
    for i, x in enumerate((-1.020, 0.0, 1.020)):
        # name plate on the ledge
        p.add("body", kit.prism([(0.580, 1.045), (0.650, 1.045), (0.622, 1.108), (0.608, 1.108)], x - 0.160, x + 0.160,
                                slot="metal", bev=0.003))
        lean = math.atan2(0.028, 0.063)
        card = c.box(x - 0.135, x + 0.135, 1.055, 1.098, 0.6385, 0.641, slot="paper", bev=0)
        p.add("body", card.rot("X", -lean, (0.0, 1.0765, 0.636)))
        # microphone on a bent neck
        mx = x + 0.240
        p.add("body", kit.lathe([(TOP, 0.055), (TOP + 0.018, 0.050), (TOP + 0.028, 0.014)], (mx, 0.0, 0.300), "y", 18,
                                slot="plastic"))
        neck = [(mx, TOP + 0.020, 0.300), (mx, 1.010, 0.300), (mx - 0.020, 1.080, 0.270), (mx - 0.070, 1.130, 0.190),
                (mx - 0.110, 1.135, 0.110)]
        p.add("body", c.tube(neck, 0.0055, 7, closed=False, slot="metal"))
        p.add("body", c.tube([(mx - 0.104, 1.136, 0.122), (mx - 0.140, 1.132, 0.055)], 0.017, 10, closed=False,
                             slot="plastic"))
        # papers, a pen and a glass
        for k in range(3):
            q = c.box(x - 0.140, x + 0.075, TOP + 0.003 * k, TOP + 0.003 * k + 0.0028, 0.010, 0.300, slot="paper", bev=0)
            p.add("body", q.rot("Y", 0.07 * (k - 1) + 0.03 * i, (x - 0.03, 0.0, 0.155)))
        p.add("body", kit.cyl(0.006, x + 0.110, x + 0.250, (TOP + 0.006, 0.090), "x", 8, slot="plastic", bev=0.001))
        glass = [(TOP, 0.028), (TOP + 0.115, 0.036), (TOP + 0.115, 0.032), (TOP + 0.010, 0.025)]
        p.add("body", kit.lathe(glass, (x - 0.290, 0.0, 0.230), "y", 16, slot="enamel"))
    p.add("body", kit.cyl(0.060, TOP, TOP + 0.028, (-0.480, 0.190), "y", 24, slot="wood", bev=0.006))
    p.add("body", kit.cyl(0.033, -0.545, -0.415, (TOP + 0.061, 0.190), "x", 18, slot="wood", bev=0.006))
    p.add("body", kit.cyl(0.011, 0.215, 0.430, (-0.480, TOP + 0.050), "z", 10, slot="wood", bev=0.003))


def chair(p, x, turn):
    parts = []
    for i in range(5):
        a = math.tau * i / 5 + 0.3
        ex, ez = 0.300 * math.cos(a), 0.300 * math.sin(a)
        parts.append(c.tube([(0.0, 0.110, 0.0), (ex, 0.070, ez)], 0.022, 8, closed=False, slot="metal"))
        parts.append(kit.cyl(0.032, 0.0, 0.050, (ex, ez), "y", 12, slot="plastic", bev=0.006, seg=1))
    parts.append(kit.cyl(0.030, 0.090, 0.420, (0.0, 0.0), "y", 16, slot="metal", bev=0.003))
    parts.append(c.soft_box((0.540, 0.110, 0.500), 0.045, flat=(5, 1, 5), round_=2).move(0.0, 0.470, 0.0))
    back = c.soft_box((0.540, 0.740, 0.115), 0.050, flat=(5, 7, 1), round_=2).move(0.0, 0.915, -0.235)
    parts.append(back.rot("X", -0.08, (0.0, 0.550, -0.235)))
    for y in (0.790, 1.040):
        seam = c.box(-0.215, 0.215, y, y + 0.008, -0.182, -0.170, slot="plastic", bev=0.001, seg=1)
        parts.append(seam.rot("X", -0.08, (0.0, 0.550, -0.235)))
    for s in (-1, 1):
        parts.append(c.tube([(s * 0.270, 0.470, 0.090), (s * 0.305, 0.660, 0.110)], 0.018, 8, closed=False, slot="metal"))
        parts.append(c.box(s * 0.305 - 0.038, s * 0.305 + 0.038, 0.655, 0.695, -0.200, 0.200, slot="wood", bev=0.015,
                           seg=2))
    for q in parts:
        p.add("body", q.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.0, -0.385))


def council_bench():
    p = c.Prop("council_bench", "council_bench")
    desk(p)
    things(p)
    for x, turn in ((-1.020, 0.14), (0.0, 0.0), (1.020, -0.20)):
        chair(p, x, turn)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.5)
    p.anchors["interact"] = (0.0, 1.03, FRONT - 0.05)
    p.col = [(-HW, HW, 0.0, 0.070, 0.300, FRONT), (-HW, HW, 0.070, 1.045, 0.400, 0.730),
             (-HW + 0.010, HW - 0.010, 0.0, TOP + 0.040, -0.090, 0.400)]
    p.col += [(x - 0.340, x + 0.340, 0.0, H, BACK, -0.120) for x in (-1.020, 0.0, 1.020)]
    return p


BUILDERS = {"council_bench": council_bench}
