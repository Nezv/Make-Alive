"""The church organ (P373 batch 62): `organ`. 2.20 x 2.60 x 1.35 m.

A small church organ: a wooden case with a rank of metal pipes in three towers behind, a console with two manuals
of real keys, rows of stop knobs, a music desk with an open score, pedalboard with long pedals and swell shoes,
and the organist's bench."""
import common as c
from common import kit
from functools import partial

box = partial(c.box, seg=1)
W, H, D = 2.20, 2.60, 1.35
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CASE_F = -0.280


def pipe(p, x, z, y0, top, r):
    mouth = y0 + 0.140
    prof = [(y0, r * 0.30), (mouth - 0.015, r), (mouth, r), (top, r), (top, r * 0.82), (top - 0.04, r * 0.82)]
    p.add("body", kit.lathe(prof, (x, 0.0, z), "y", 14, slot="metal"))
    p.add("body", box(x - r * 0.62, x + r * 0.62, mouth, mouth + 0.012, z + r - 0.006, z + r + 0.002,
                        slot="plastic", bev=0))


def case(p):
    z0 = BACK
    p.add("body", box(-HW + 0.040, HW - 0.040, 0.0, 1.220, z0, CASE_F - 0.030, bev=0.006))
    p.add("body", box(-HW, HW, 1.220, 1.300, z0, CASE_F + 0.020, bev=0.014, seg=3))
    for i in range(5):
        cx = -0.820 + 0.410 * i
        p.add("body", c.frame_loft(cx - 0.180, cx + 0.180, 0.120, 1.150,
                                   [(0.0, CASE_F - 0.032), (0.0, CASE_F - 0.012), (0.020, CASE_F - 0.008),
                                    (0.040, CASE_F - 0.030)]))
    # three towers of pipes between posts, each under a crown
    for x in (-HW + 0.030, -0.475, 0.475, HW - 0.030):
        p.add("body", box(x - 0.030, x + 0.030, 1.300, 2.360 if abs(x) > 0.6 else 2.520, -0.480, CASE_F,
                            bev=0.008))
    for cx, hw, top in ((-0.758, 0.253, 2.360), (0.0, 0.445, 2.520), (0.758, 0.253, 2.360)):
        p.add("body", box(cx - hw - 0.045, cx + hw + 0.045, top, top + 0.055, -0.500, CASE_F + 0.015, bev=0.012))
        p.add("body", box(cx - hw - 0.020, cx + hw + 0.020, top - 0.080, top, -0.470, CASE_F - 0.010, bev=0.004))
        for k in range(int(hw * 2 / 0.075)):
            x = cx - hw + 0.045 + 0.074 * k
            p.add("body", box(x - 0.012, x + 0.012, top - 0.140, top - 0.080, CASE_F - 0.030, CASE_F - 0.014, bev=0.006))
        p.add("body", box(cx - hw, cx + hw, 1.300, 2.000, z0, z0 + 0.030, slot="fabric", bev=0.002))
    p.add("body", kit.prism([(-0.400, 2.575), (-0.370, 2.575), (-0.370, 2.600), (-0.400, 2.600)], -0.10, 0.10,
                            slot="wood", bev=0.004))
    for i in range(10):
        x = -0.380 + 0.0844 * i
        t = 1.0 - abs(i - 4.5) / 4.5
        pipe(p, x, -0.385, 1.300, 1.960 + 0.450 * t, 0.038)
    for s in (-1, 1):
        for i in range(6):
            x = s * (0.758 - 0.200 + 0.080 * i)
            pipe(p, x, -0.385, 1.300, 1.850 + 0.075 * (i if s > 0 else 5 - i), 0.035)


def manual(p, y, z_back, z_front):
    n = 36
    x0, w = -0.540, 1.080 / n
    for i in range(n):
        x = x0 + i * w
        p.add("body", box(x + 0.001, x + w - 0.001, y, y + 0.022, z_back, z_front, slot="enamel", bev=0))
        if i % 7 in (0, 1, 3, 4, 5) and i < n - 1:
            p.add("body", box(x + w * 0.68, x + w * 1.32, y + 0.020, y + 0.037, z_back, z_front - 0.055,
                                slot="plastic", bev=0))


def console(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.600, s * 0.700))
        side = [(CASE_F - 0.040, 0.0), (0.200, 0.0), (0.200, 0.090), (0.060, 0.120), (0.060, 0.680), (0.230, 0.720),
                (0.230, 0.820), (0.000, 0.920), (-0.060, 1.130), (CASE_F - 0.040, 1.130)]
        p.add("body", kit.prism(side, x0, x1, slot="wood", bev=0.008))
    # key bed and the two manuals
    p.add("body", box(-0.600, 0.600, 0.680, 0.745, CASE_F - 0.030, 0.220, bev=0.006))
    manual(p, 0.748, 0.030, 0.195)
    p.add("body", box(-0.600, 0.600, 0.745, 0.815, CASE_F - 0.030, 0.030, bev=0.004))
    manual(p, 0.818, -0.100, 0.045)
    p.add("body", box(-0.600, 0.600, 0.815, 0.885, CASE_F - 0.030, -0.100, bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.542, s * 0.600))
        p.add("body", box(x0, x1, 0.745, 0.865, -0.030, 0.205, bev=0.008))
    p.add("body", box(-0.600, 0.600, 0.885, 0.990, CASE_F - 0.030, -0.130, bev=0.006))
    for row, y in enumerate((0.915, 0.960)):
        for s in (-1, 1):
            for i in range(7):
                x = s * (0.110 + 0.066 * i)
                p.add("body", kit.cyl(0.008, -0.132, -0.100, (x, y), "z", 8, slot="metal", bev=0))
                p.add("body", kit.cyl(0.019, -0.106, -0.090, (x, y), "z", 10, slot="enamel", bev=0))
    # the music desk and its score
    tilt, pivot = -0.22, (0.0, 1.000, -0.150)
    desk = [box(-0.420, 0.420, 1.000, 1.280, -0.166, -0.148, bev=0.004),
            box(-0.420, 0.420, 1.000, 1.018, -0.150, -0.095, bev=0.003),
            box(-0.215, -0.003, 1.020, 1.260, -0.146, -0.140, slot="paper", bev=0.001),
            box(0.003, 0.215, 1.020, 1.260, -0.146, -0.140, slot="paper", bev=0.001)]
    for x in (-0.195, 0.022):
        for i in range(5):
            desk.append(box(x, x + 0.172, 1.050 + 0.040 * i, 1.056 + 0.040 * i, -0.140, -0.1394, slot="plastic", bev=0))
    for q in desk:
        p.add("body", q.rot("X", tilt, pivot))
    p.add("body", box(-0.600, 0.600, 0.990, 1.000, CASE_F - 0.030, -0.120, bev=0.002))


def pedals(p):
    p.add("body", box(-0.600, 0.600, 0.0, 0.045, CASE_F - 0.030, -0.160, bev=0.006))
    p.add("body", box(-0.600, 0.600, 0.0, 0.035, 0.255, 0.310, bev=0.006))
    for i in range(17):
        x = -0.520 + 0.065 * i
        p.add("body", box(x - 0.014, x + 0.014, 0.035, 0.065, -0.170, 0.300, bev=0.005, seg=1))
        if i % 7 in (0, 1, 3, 4, 5) and i < 16:
            p.add("body", box(x + 0.020, x + 0.045, 0.060, 0.100, -0.170, 0.050, slot="plastic", bev=0.006, seg=1))
    for x in (-0.060, 0.075):
        q = box(x - 0.045, x + 0.045, 0.190, 0.212, -0.230, -0.090, slot="metal", bev=0.006)
        p.add("body", q.rot("X", 0.45, (x, 0.200, -0.160)))
        p.add("body", box(x - 0.020, x + 0.020, 0.045, 0.200, -0.200, -0.170, slot="metal", bev=0.003))


def bench(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.610, s * 0.660))
        side = [(0.345, 0.0), (0.675, 0.0), (0.675, 0.050), (0.580, 0.100), (0.600, 0.540), (0.420, 0.540),
                (0.440, 0.100), (0.345, 0.050)]
        p.add("body", kit.prism(side, x0, x1, slot="wood", bev=0.006))
    p.add("body", box(-0.610, 0.610, 0.180, 0.240, 0.490, 0.525, bev=0.005))
    p.add("body", box(-0.690, 0.690, 0.540, 0.580, 0.370, 0.650, bev=0.010, seg=3))
    p.add("body", c.soft_box((1.240, 0.045, 0.240), 0.018, flat=(10, 1, 3), round_=2)
          .move(0.0, 0.600, 0.510))


def organ():
    p = c.Prop("organ", "organ")
    case(p)
    console(p)
    pedals(p)
    bench(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.78, 0.20)
    p.col = [(-HW, HW, 0.0, 1.30, BACK, CASE_F + 0.020), (-HW, HW, 1.30, H, BACK, CASE_F + 0.020),
             (-0.700, 0.700, 0.0, 1.13, CASE_F + 0.020, 0.310), (-0.690, 0.690, 0.0, 0.625, 0.345, FRONT)]
    return p


BUILDERS = {"organ": organ}
