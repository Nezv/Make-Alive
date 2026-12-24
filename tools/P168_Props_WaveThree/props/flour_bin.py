"""The rolling flour bin under its slanted lid (P373 batch 64): `flour_bin`. 0.47 x 0.80 x 0.70 m.

A white tapered ingredient bin on four casters: a rimmed top, the rear lid flat and the front flap slanting down
with its hand grip, flour showing in the gap, a scoop hung on the side and a blank label."""
import common as c
from common import kit

W, H, D = 0.47, 0.80, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def rect(u, y, z0, z1):
    return [(-u, y, z0), (u, y, z0), (u, y, z1), (-u, y, z1)]


def flour_bin():
    p = c.Prop("flour_bin", "flour_bin")
    for sx in (-1, 1):
        for z in (-0.27, 0.27):
            x = sx * 0.160
            p.add("body", kit.cyl(0.042, x - 0.016, x + 0.016, (0.042, z), "x", 14, slot="plastic", bev=0.005))
            p.add("body", c.box(x - 0.024, x + 0.024, 0.058, 0.105, z - 0.024, z + 0.024, slot="metal", bev=0.005))
    # the tub: low at the front, high at the back
    rings = [rect(0.185, 0.100, -0.305, 0.270), rect(0.198, 0.125, -0.322, 0.292), rect(0.215, 0.600, -0.342, 0.338)]
    rings.append([(-0.215, 0.730, -0.342), (0.215, 0.730, -0.342), (0.215, 0.620, 0.338), (-0.215, 0.620, 0.338)])
    p.add("body", c.loft(rings, "enamel", 0.014, 3))
    # the rim round the slanted top
    rim = [(-0.216, 0.732, -0.338), (0.216, 0.732, -0.338), (0.216, 0.622, 0.338), (-0.216, 0.622, 0.338)]
    p.add("body", c.tube(rim, 0.012, 8, slot="enamel"))

    def top(z):
        return 0.730 - (z + 0.342) / 0.680 * 0.110

    def slab(z0, z1, x, lo, hi, slot, bev=0.004):
        p.add("body", kit.prism([(z0, top(z0) + lo), (z1, top(z1) + lo), (z1, top(z1) + hi), (z0, top(z0) + hi)],
                                -x, x, slot=slot, bev=bev, seg=2))

    slab(-0.338, -0.050, 0.222, 0.008, 0.026, "plastic")      # the fixed rear lid
    slab(-0.050, -0.010, 0.200, 0.000, 0.012, "paper", 0.002)   # flour in the gap
    slab(-0.010, 0.345, 0.224, 0.012, 0.030, "metal")          # the sliding front lid
    slab(0.250, 0.290, 0.085, 0.030, 0.052, "plastic", 0.008)
    slab(-0.062, -0.040, 0.215, 0.022, 0.036, "plastic")
    # the handle bar at the back
    for s in (-1, 1):
        p.add("body", c.box(s * 0.150 - 0.012, s * 0.150 + 0.012, 0.740, 0.790, -0.350, -0.318, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.014, -0.175, 0.175, (0.786, -0.334), "x", 12, slot="metal", bev=0.004))
    # the label and the scoop on the right side
    p.add("body", c.box(-0.110, 0.110, 0.360, 0.500, 0.318, 0.337, slot="paper", bev=0.002, seg=1))
    p.add("body", c.box(-0.080, 0.080, 0.445, 0.470, 0.337, 0.340, slot="plastic", bev=0))
    for i, w in enumerate((0.070, 0.055)):
        p.add("body", c.box(-w, w, 0.410 - 0.026 * i, 0.419 - 0.026 * i, 0.337, 0.339, slot="plastic", bev=0))
    p.add("body", c.box(0.205, 0.227, 0.555, 0.575, -0.016, 0.016, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.010, 0.470, 0.575, (0.222, 0.0), "y", 8, slot="metal", bev=0.002))
    p.add("body", kit.lathe([(0.350, 0.006), (0.362, 0.020), (0.470, 0.022), (0.476, 0.012)], (0.207, 0, 0.0), "y", 14,
                            slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.65, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"flour_bin": flour_bin}
