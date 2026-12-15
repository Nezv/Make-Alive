"""The recovery stretcher (S107 batch 38), not lootable: `recovery_stretcher`. 0.78 x 1.58 x 2.12 m.

Free standing in the recovery room, head at the back (-z): a flat padded mattress
with a pillow and a folded blanket on a scissor-lift frame, push handles at both
ends, side rails, an IV pole socketed at the head corner, and four castors under
a low rectangular base. Flat and narrow, unlike `hospital_bed` (raised backrest
and end boards) or `exam_bed` (raised paper-roll head section)."""
import math

import common as c
from common import kit

W, H, D = 0.78, 1.58, 2.12
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.78                     # the mattress platform's top frame


def castor(p, x, z, swing):
    r = 0.075
    wz = z - 0.020
    parts = [kit.cyl(r, x - 0.021, x + 0.021, (r, wz), "x", 18, slot="plastic", bev=0.002),
             kit.cyl(0.011, x - 0.032, x + 0.032, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.030, x + 0.030, 0.092, 0.152, wz - 0.016, wz - 0.012, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.030, x + 0.030, 0.092, 0.152, wz + 0.012, wz + 0.016, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.034, x + 0.034, 0.150, 0.162, wz - 0.024, wz + 0.024, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.018, 0.160, 0.182, (x, z), "y", 12, slot="metal", bev=0.001))


def base_frame(p):
    for x, z, a in ((-0.300, -0.880, 0.35), (0.300, -0.880, -0.20), (-0.300, 0.880, -0.45), (0.300, 0.880, 0.28)):
        castor(p, x, z, a)
    # the low rectangular base frame the castor plates bolt to
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.020, -0.900, 0.900, (sx * 0.300, 0.210), "z", 12, slot="metal", bev=0.001))
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.020, -0.300, 0.300, (0.210, sz * 0.900), "x", 12, slot="metal", bev=0.001))
    # a low storage shelf slung between the base rails
    p.add("body", c.box(-0.280, 0.280, 0.195, 0.212, -0.700, 0.700, slot="metal", bev=0.003, seg=1))
    for i in range(5):
        z = -0.560 + 0.280 * i
        p.add("body", c.box(-0.285, 0.285, 0.212, 0.218, z - 0.030, z + 0.030, slot="plastic", bev=0.001, seg=1))


def scissor_frame(p):
    # X scissor bars on each side, joined by a pivot axle through their crossing
    for sx in (-1, 1):
        x = sx * 0.310
        p.add("body", c.tube([(x, 0.230, -0.620), (x, DECK - 0.030, 0.520)], 0.022, 8, closed=False, slot="metal"))
        p.add("body", c.tube([(x, 0.230, 0.620), (x, DECK - 0.030, -0.520)], 0.022, 8, closed=False, slot="metal"))
        p.add("body", kit.cyl(0.028, x - 0.030, x + 0.030, (0.490, 0.0), "x", 14, slot="plastic", bev=0.001))
        # slider blocks where the bars meet the base and the deck
        for yy, zz in ((0.230, -0.620), (0.230, 0.620), (DECK - 0.030, -0.520), (DECK - 0.030, 0.520)):
            p.add("body", c.box(x - 0.032, x + 0.032, yy - 0.026, yy + 0.026, zz - 0.040, zz + 0.040,
                                slot="plastic", bev=0.002, seg=1))
    # cross axles tying the two sides together at the pivots
    p.add("body", kit.cyl(0.016, -0.340, 0.340, (0.490, 0.0), "x", 12, slot="metal", bev=0.001))
    # the deck frame under the mattress
    p.add("body", c.box(-0.340, 0.340, DECK - 0.045, DECK, -0.960, 0.960, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.320, 0.320, DECK - 0.075, DECK - 0.045, -0.900, 0.900, slot="enamel", bev=0.003, seg=1))
    # the height handwheel on the right side, its rim in the x-y plane
    p.add("body", kit.cyl(0.012, 0.320, 0.375, (0.420, 0.380), "x", 10, slot="metal", bev=0.001))
    rim = [(0.378 + 0.002, 0.420 + 0.055 * math.cos(2 * math.pi * i / 12),
            0.380 + 0.055 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    p.add("body", c.tube(rim, 0.008, 8, closed=True, slot="plastic"))


def mattress(p):
    # one flat padded section the whole length, with a pillow and a folded blanket
    pad = c.soft_box((0.700, 0.130, 1.920), 0.040, flat=(7, 2, 16), round_=2, slot="fabric")
    p.add("body", pad.move(0.0, DECK + 0.065, 0.0))
    pillow = c.soft_box((0.520, 0.110, 0.340), 0.040, flat=(7, 2, 4), round_=2, slot="enamel")
    p.add("body", pillow.move(0.0, DECK + 0.185, -0.730))
    blanket = c.soft_box((0.720, 0.045, 0.520), 0.018, flat=(7, 1, 5), round_=2, slot="fabric")
    p.add("body", blanket.move(0.0, DECK + 0.152, 0.620))
    p.add("body", kit.cyl(0.018, -0.350, 0.350, (DECK + 0.175, 0.370), "x", 12, slot="fabric", bev=0.001))


def rails_and_handles(p):
    # side rails: two horizontal bars on uprights, mid-length on each side
    for s in (-1, 1):
        x = s * 0.370
        for y in (0.985, 0.910):
            p.add("body", kit.cyl(0.016, -0.360, 0.440, (x, y), "z", 12, slot="enamel", bev=0.001))
        for z in (-0.320, 0.000, 0.400):
            p.add("body", kit.cyl(0.011, DECK - 0.020, 0.985, (x, z), "y", 10, slot="metal", bev=0.001))
        p.add("body", c.box(min(x - 0.013, x + 0.013), max(x - 0.013, x + 0.013), DECK - 0.050, DECK + 0.010,
                            -0.360, 0.440, slot="plastic", bev=0.002, seg=1))
    # push handles across both ends, on arms out of the deck frame
    for s in (-1, 1):
        z = s * 1.015
        for x in (-0.260, 0.260):
            za, zb = sorted((s * 0.940, s * 1.015))
            p.add("body", kit.cyl(0.014, za, zb, (x, 0.880), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.016, -0.260, 0.260, (0.880, z), "x", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.019, -0.150, 0.150, (0.880, z), "x", 12, slot="plastic", bev=0.001))


def iv_pole(p):
    # a telescopic IV pole socketed at the head-end left corner of the deck
    x, z = -0.260, -0.920
    p.add("body", kit.cyl(0.026, DECK - 0.060, DECK + 0.040, (x, z), "y", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.013, DECK + 0.020, 1.320, (x, z), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.019, 1.300, 1.345, (x, z), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.009, 1.345, H - 0.020, (x, z), "y", 10, slot="metal", bev=0.001))
    # two hooks at the top, curving out sideways
    for s in (-1, 1):
        p.add("body", c.tube([(x, H - 0.045, z), (x + s * 0.070, H - 0.030, z), (x + s * 0.085, H - 0.075, z)],
                             0.0055, 6, closed=False, slot="metal"))


def recovery_stretcher():
    p = c.Prop("recovery_stretcher", "recovery_stretcher")
    base_frame(p)
    scissor_frame(p)
    mattress(p)
    rails_and_handles(p)
    iv_pole(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (HW, 0.95, 0.10)
    p.col = [(-HW, HW, 0.0, 1.020, BACK, FRONT), (-0.360, -0.160, 1.020, H, -1.010, -0.830)]
    return p


BUILDERS = {"recovery_stretcher": recovery_stretcher}
