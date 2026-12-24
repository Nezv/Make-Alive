"""The choir robe rack (P373 batch 62): `robe_rack`. 1.50 x 1.78 x 0.68 m.

A steel garment rail on castors with a top shelf, hung with seven choir robes seen edge-on and a little turned:
deep folds, wide sleeves, a contrasting stole over each shoulder, wire hangers, one empty hanger at the end."""
import math

import common as c
from common import kit

W, H, D = 1.50, 1.78, 0.68
HW = W / 2
RAIL = 1.580


def hanger(p, x, turn):
    pts = [(0.0, RAIL - 0.085, -0.225), (0.0, RAIL - 0.030, 0.0), (0.0, RAIL - 0.085, 0.225)]
    for q in (c.tube(pts + [(0.0, RAIL - 0.092, 0.0)], 0.006, 6, slot="metal"),
              c.tube([(0.0, RAIL - 0.030, 0.0), (0.0, RAIL, 0.0), (0.012, RAIL + 0.022, 0.0), (0.0, RAIL + 0.036, 0.0),
                      (-0.018, RAIL + 0.022, 0.0), (-0.018, RAIL + 0.008, 0.0)], 0.0035, 6, closed=False, slot="metal")):
        p.add("body", q.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.0, 0.0))


def robe(p, x, turn, length, seed):
    """A robe hanging across the rail: rings from the neck down, width along z, thickness along x."""
    n = 40

    def ring(y, hw, t, fold):
        out = []
        for i in range(n):
            a = math.tau * i / n
            cz, cx = math.cos(a), math.sin(a)
            z = hw * math.copysign(abs(cz) ** 0.8, cz)
            wave = fold * math.sin(a * 9 + seed)
            out.append(((t + wave) * cx, y, z + 0.4 * wave * cz))
        return out

    top = RAIL - 0.028
    rows = [ring(top, 0.055, 0.020, 0.0), ring(top - 0.050, 0.165, 0.028, 0.001), ring(top - 0.095, 0.245, 0.034, 0.003),
            ring(top - 0.330, 0.200, 0.040, 0.008), ring(top - 0.650, 0.215, 0.042, 0.014),
            ring(top - length + 0.020, 0.260, 0.050, 0.020), ring(top - length, 0.262, 0.050, 0.020)]
    q = c.loft(rows, "fabric")
    p.add("body", q.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.0, 0.0))
    # sleeves: wide, hanging from the shoulders front and back
    for s in (-1, 1):
        sl = []
        for y, z, hz, t in ((top - 0.085, 0.215, 0.030, 0.022), (top - 0.300, 0.245, 0.045, 0.032),
                            (top - 0.640, 0.262, 0.070, 0.040), (top - 0.700, 0.258, 0.066, 0.036)):
            sl.append([(t * math.sin(math.tau * i / 16), y, s * z + hz * math.cos(math.tau * i / 16)) for i in range(16)])
        p.add("body", c.loft(sl, "fabric").rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.0, 0.0))
    # the stole: a pale band over each shoulder, down the front
    for side in (-1, 1):
        pts = [(side * 0.024, top - 0.010, 0.040), (side * 0.040, top - 0.090, 0.150), (side * 0.047, top - 0.250, 0.180),
               (side * 0.052, top - 0.500, 0.185), (side * 0.060, top - 0.800, 0.195)]
        band = [[(px, y, z - 0.028), (px + side * 0.005, y, z - 0.028), (px + side * 0.005, y, z + 0.028),
                 (px, y, z + 0.028)] for px, y, z in pts]
        p.add("body", c.loft(band, "paper").rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.0, 0.0))
    hanger(p, x, turn)


def rack(p):
    for s in (-1, 1):
        x = s * 0.715
        p.add("body", kit.cyl(0.018, 0.110, 1.740, (x, 0.0), "y", 14, slot="metal", bev=0.002))
        p.add("body", c.box(x - 0.025, x + 0.025, 0.095, 0.135, -0.300, 0.300, slot="metal", bev=0.008))
        for z in (-0.270, 0.270):
            p.add("body", c.box(x - 0.016, x + 0.016, 0.070, 0.097, z - 0.016, z + 0.016, slot="metal", bev=0.003, seg=1))
            p.add("body", kit.cyl(0.040, x - 0.014, x + 0.014, (0.040, z), "x", 16, slot="plastic", bev=0.006, seg=1))
            p.add("body", kit.cyl(0.012, x - 0.022, x + 0.022, (0.040, z), "x", 8, slot="metal", bev=0.001, seg=1))
        p.add("body", kit.lathe([(1.740, 0.024), (1.765, 0.024), (H, 0.012)], (x, 0.0, 0.0), "y", 14, slot="plastic"))
    p.add("body", kit.cyl(0.014, -0.715, 0.715, (RAIL, 0.0), "x", 14, slot="metal", bev=0))
    p.add("body", kit.cyl(0.014, -0.715, 0.715, (0.135, 0.0), "x", 12, slot="metal", bev=0))
    for z in (-0.135, -0.045, 0.045, 0.135):
        p.add("body", kit.cyl(0.009, -0.715, 0.715, (1.720, z), "x", 8, slot="metal", bev=0))
    for x in (-0.715, 0.715):
        p.add("body", c.box(x - 0.010, x + 0.010, 1.695, 1.715, -0.150, 0.150, slot="metal", bev=0.003))


def robe_rack():
    p = c.Prop("robe_rack", "robe_rack")
    rack(p)
    for i, (x, turn, length) in enumerate(((-0.565, 0.10, 1.230), (-0.405, -0.16, 1.190), (-0.240, 0.20, 1.250),
                                           (-0.075, 0.05, 1.210), (0.095, -0.22, 1.240), (0.265, 0.14, 1.180),
                                           (0.430, -0.08, 1.230))):
        robe(p, x, turn, length, i * 1.7)
    hanger(p, 0.600, 0.35)
    # two folded books' boxes of spare collars on the shelf
    p.add("body", c.box(-0.500, -0.150, 1.729, 1.775, -0.130, 0.130, slot="paper", bev=0.005))
    p.add("body", c.box(0.120, 0.430, 1.729, 1.760, -0.110, 0.120, slot="fabric", bev=0.010, seg=3))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 1.20, 0.27)
    p.col = [(-0.750, 0.750, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"robe_rack": robe_rack}
