"""The mounted deer antlers (batch 66), not lootable: `mounted_antlers`. 0.76 x 0.66 x 0.32 m.

A trophy on the wall: origin at its own bottom, flat backed, hung about 1.8 m up. A wooden shield plaque with a
stepped edge, the skull cap in a fur cover, two branching antlers with rough burrs and a blank brass plate."""
import common as c
from common import kit
import gym66kit as g

W, H, D = 0.76, 0.66, 0.32
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def shield(p):
    def outline(k):
        pts = [(-0.135, 0.270), (-0.075, 0.292), (0.0, 0.278), (0.075, 0.292), (0.135, 0.270), (0.122, 0.150),
               (0.085, 0.065), (0.0, -0.0025), (-0.085, 0.065), (-0.122, 0.150)]
        return [(x * k, 0.140 + (y - 0.140) * k) for x, y in pts]

    p.add("body", kit.section(outline(1.0), BACK, BACK + 0.018, slot="wood", bev=0.006, seg=2))
    p.add("body", kit.section(outline(0.82), BACK + 0.016, BACK + 0.032, slot="wood", bev=0.006, seg=2))
    g.box(p, -0.050, 0.050, 0.060, 0.092, BACK + 0.030, BACK + 0.036, "metal", 0.002)


def skull(p):
    z = BACK + 0.030
    p.add("body", g.taper([(0, 0.105, z + 0.035), (0, 0.140, z + 0.045), (0, 0.200, z + 0.040), (0, 0.250, z + 0.038),
                           (0, 0.285, z + 0.030)], [0.008, 0.028, 0.048, 0.056, 0.028], 14, "fabric"))
    g.box(p, -0.040, 0.040, 0.170, 0.260, z, z + 0.035, "fabric", 0.012, 2)


def antler(p, s):
    def limb(pts, radii):
        pts = [(s * x, y, BACK + z) for x, y, z in pts]
        p.add("body", g.taper(pts, radii, 8, "paper"))

    base = (0.040, 0.265, 0.070)
    for k, r in enumerate((0.027, 0.023)):       # the burr
        y = 0.270 + 0.009 * k
        pts = [(s * (0.040 + 0.002 * k) + r * c.math.cos(a * 0.7854), y + 0.004 * (a % 2) - s * r * 0.3 * c.math.cos(a * 0.7854),
                BACK + 0.072 + r * c.math.sin(a * 0.7854)) for a in range(8)]
        p.add("body", c.tube(pts, 0.007, 5, closed=True, slot="paper"))
    # the main beam: up and out, then curving forward and in
    limb([base, (0.085, 0.330, 0.095), (0.180, 0.385, 0.105), (0.270, 0.445, 0.120), (0.325, 0.525, 0.160),
          (0.315, 0.590, 0.215), (0.270, 0.630, 0.265)], [0.022, 0.021, 0.019, 0.017, 0.014, 0.010, 0.003])
    # the tines
    limb([(0.072, 0.318, 0.092), (0.075, 0.355, 0.160), (0.062, 0.415, 0.190)], [0.013, 0.009, 0.002])
    limb([(0.168, 0.378, 0.104), (0.158, 0.480, 0.130), (0.165, 0.590, 0.140)], [0.015, 0.009, 0.002])
    limb([(0.265, 0.442, 0.119), (0.268, 0.540, 0.105), (0.245, 0.655, 0.115)], [0.013, 0.008, 0.002])
    limb([(0.322, 0.517, 0.155), (0.368, 0.580, 0.165), (0.374, 0.645, 0.180)], [0.010, 0.007, 0.002])


def mounted_antlers():
    p = c.Prop("mounted_antlers", "mounted_antlers")
    shield(p)
    skull(p)
    antler(p, 1)
    antler(p, -1)
    return g.finish(p, W, H, D, 0.20)


BUILDERS = {"mounted_antlers": mounted_antlers}
