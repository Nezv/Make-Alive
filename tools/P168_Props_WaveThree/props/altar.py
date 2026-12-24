"""The church altar (P373 batch 62): `altar`. 2.10 x 1.68 x 0.95 m.

A stone step, a carved front with three framed panels and corner columns, a thick top slab, a white altar cloth
hanging at the sides with a lace edge, a coloured runner down the front with a cross, two brass candlesticks, an
open book on a slanted rest and a standing cross at the back."""
import common as c
from common import kit

W, H, D = 2.10, 1.68, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 1.02


def base(p):
    p.add("body", c.box(-HW, HW, 0.0, 0.080, BACK, FRONT, slot="enamel", bev=0.010))
    p.add("body", c.box(-0.900, 0.900, 0.080, 0.160, -0.370, 0.340, slot="enamel", bev=0.010))
    p.add("body", c.box(-0.820, 0.820, 0.160, 0.930, -0.320, 0.260, slot="wood", bev=0.004))
    for x in (-0.820, 0.820):
        for z in (-0.320, 0.265):
            prof = [(0.160, 0.065), (0.200, 0.065), (0.225, 0.042), (0.860, 0.038), (0.885, 0.062), (0.930, 0.062)]
            p.add("body", kit.lathe(prof, (x, 0.0, z), "y", 18, slot="enamel"))
    for cx in (-0.500, 0.0, 0.500):
        p.add("body", c.frame_loft(cx - 0.220, cx + 0.220, 0.230, 0.860,
                                   [(0.0, 0.258), (0.0, 0.282), (0.018, 0.290), (0.034, 0.274), (0.046, 0.258)]))
        # a pointed arch inside each panel
        pts = [(cx - 0.110, 0.300), (cx - 0.110, 0.600), (cx - 0.085, 0.680), (cx - 0.045, 0.740), (cx, 0.780),
               (cx + 0.045, 0.740), (cx + 0.085, 0.680), (cx + 0.110, 0.600), (cx + 0.110, 0.300)]
        p.add("body", c.tube([(x, y, 0.262) for x, y in pts], 0.012, 8, slot="wood"))
    p.add("body", c.box(-HW + 0.100, HW - 0.100, 0.930, TOP - 0.008, -0.400, 0.370, slot="enamel", bev=0.014, seg=3))


def cloth(p):
    xe = HW - 0.098
    p.add("body", c.box(-xe, xe, TOP - 0.010, TOP, -0.403, 0.374, slot="paper", bev=0.003))
    for s in (-1, 1):
        # the cloth's fall at each end, in soft folds, with a lace edge
        rows = []
        for y, out in ((TOP, 0.0), (0.800, 0.010), (0.520, 0.018)):
            ring = []
            for i in range(17):
                z = -0.400 + 0.770 * i / 16
                ring.append((s * (xe + 0.002 + out * (i % 2) + 0.004), y, z))
            for i in range(16, -1, -1):
                z = -0.400 + 0.770 * i / 16
                ring.append((s * (xe - 0.004 + out * (i % 2) + 0.004), y, z))
            rows.append(ring)
        p.add("body", c.loft(rows, "paper"))
        p.add("body", c.tube([(s * (xe + 0.006 + 0.018 * (i % 2)), 0.520, -0.400 + 0.770 * i / 16) for i in range(17)],
                             0.009, 6, closed=False, slot="enamel"))
    # the coloured frontal runner with a cross and a fringe
    p.add("body", c.box(-0.150, 0.150, TOP, TOP + 0.004, -0.404, 0.380, slot="fabric", bev=0.001))
    p.add("body", c.box(-0.150, 0.150, 0.420, TOP + 0.004, 0.375, 0.385, slot="fabric", bev=0.002))
    p.add("body", c.box(-0.018, 0.018, 0.560, 0.850, 0.385, 0.390, slot="metal", bev=0.001))
    p.add("body", c.box(-0.085, 0.085, 0.740, 0.776, 0.385, 0.3905, slot="metal", bev=0.001))
    for i in range(19):
        x = -0.144 + 0.016 * i
        p.add("body", c.box(x - 0.004, x + 0.004, 0.375, 0.422, 0.377, 0.383, slot="metal", bev=0.0))


def things(p):
    for s in (-1, 1):
        x = s * 0.700
        prof = [(TOP, 0.085), (TOP + 0.020, 0.080), (TOP + 0.045, 0.030), (TOP + 0.075, 0.018), (TOP + 0.100, 0.034),
                (TOP + 0.125, 0.016), (TOP + 0.300, 0.014), (TOP + 0.320, 0.026), (TOP + 0.335, 0.016),
                (TOP + 0.360, 0.048), (TOP + 0.370, 0.048)]
        p.add("body", kit.lathe(prof, (x, 0.0, -0.100), "y", 20, slot="metal"))
        p.add("body", kit.cyl(0.026, TOP + 0.370, TOP + 0.600, (x, -0.100), "y", 16, slot="enamel", bev=0.004))
        p.add("body", kit.cyl(0.004, TOP + 0.600, TOP + 0.618, (x, -0.100), "y", 6, slot="plastic", bev=0))
    # the standing cross at the back
    for y0, y1, r in ((TOP, TOP + 0.030, 0.100), (TOP + 0.030, TOP + 0.060, 0.070), (TOP + 0.060, TOP + 0.085, 0.040)):
        p.add("body", kit.cyl(r, y0, y1, (0.0, -0.280), "y", 24, slot="metal", bev=0.004))
    p.add("body", c.box(-0.022, 0.022, TOP + 0.080, H, -0.296, -0.264, slot="metal", bev=0.006))
    p.add("body", c.box(-0.175, 0.175, H - 0.200, H - 0.156, -0.2955, -0.2645, slot="metal", bev=0.006))
    p.add("body", kit.cyl(0.048, -0.299, -0.261, (0.0, H - 0.178), "z", 20, slot="metal", bev=0.004))
    # the open book on its slanted rest
    tilt, pivot = -0.42, (0.340, TOP + 0.090, 0.130)
    for part in (c.box(0.170, 0.510, TOP + 0.080, TOP + 0.092, 0.010, 0.250, slot="wood", bev=0.003),
                 c.box(0.180, 0.500, TOP + 0.092, TOP + 0.100, 0.020, 0.240, slot="fabric", bev=0.002),
                 c.box(0.188, 0.338, TOP + 0.100, TOP + 0.122, 0.028, 0.232, slot="paper", bev=0.006),
                 c.box(0.342, 0.492, TOP + 0.100, TOP + 0.122, 0.028, 0.232, slot="paper", bev=0.006),
                 c.box(0.170, 0.510, TOP + 0.092, TOP + 0.108, 0.250, 0.262, slot="wood", bev=0.002)):
        p.add("body", part.rot("X", -tilt, pivot))
    for i in range(7):
        z = 0.055 + 0.024 * i
        for x0 in (0.203, 0.357):
            ln = c.box(x0, x0 + 0.115 - 0.009 * (i % 3), TOP + 0.122, TOP + 0.1228, z, z + 0.006, slot="plastic", bev=0)
            p.add("body", ln.rot("X", -tilt, pivot))
    p.add("body", c.box(0.250, 0.430, TOP, TOP + 0.075, 0.060, 0.090, slot="wood", bev=0.004))


def altar():
    p = c.Prop("altar", "altar")
    base(p)
    cloth(p)
    things(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.5)
    p.anchors["interact"] = (0.0, TOP, FRONT - 0.1)
    p.col = [(-HW, HW, 0.0, 0.080, BACK, FRONT), (-HW + 0.095, HW - 0.095, 0.080, TOP, -0.405, 0.3905),
             (-0.175, 0.175, TOP, H, -0.380, -0.180)]
    return p


BUILDERS = {"altar": altar}
