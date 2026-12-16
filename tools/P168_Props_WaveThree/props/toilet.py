"""The close-coupled toilet (S107), single: `toilet`. 0.40 x 0.80 x 0.70 m.

A china pan on a bolted foot with its trap behind, the cistern on the pan's back deck with its own lid and a lever, a
dark seat and lid on two hinge posts (the lid is its own hinged part, shut), and the supply pipe to the wall.
oval() and rounded() are shared with the washbasin and the bathtub."""
import math

import common as c
from common import kit

W, H, D = 0.40, 0.80, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def oval(y, hw, zb, zf, e=2.4, n=32, cx=0.0):
    """A level superellipse ring: e 2 is an ellipse, higher is squarer."""
    zc, hd = (zb + zf) / 2, (zf - zb) / 2

    def f(v):
        return math.copysign(abs(v) ** (2 / e), v)

    return [(cx + hw * f(math.cos(2 * math.pi * (i + 0.5) / n)), y, zc + hd * f(math.sin(2 * math.pi * (i + 0.5) / n)))
            for i in range(n)]


def rounded(y, w, d, r, zc=0.0):
    """A level rounded rectangle ring."""
    return [(v.x, y, v.y) for v in kit.fillet(kit.rrect(w, d, r, 0.0, zc))]


def pan(p):
    rings = [oval(y, hw, zb, zf) for y, hw, zb, zf in (
        (0.000, 0.125, -0.120, 0.175), (0.024, 0.125, -0.120, 0.175), (0.042, 0.106, -0.110, 0.150),
        (0.140, 0.093, -0.100, 0.145), (0.215, 0.112, -0.110, 0.205), (0.290, 0.154, -0.140, 0.290),
        (0.350, 0.175, -0.150, 0.330), (0.376, 0.182, -0.155, 0.341), (0.393, 0.180, -0.154, 0.339),
        (0.398, 0.170, -0.142, 0.328), (0.398, 0.140, -0.082, 0.295), (0.384, 0.132, -0.072, 0.286),
        (0.320, 0.115, -0.050, 0.256), (0.250, 0.082, -0.022, 0.195), (0.222, 0.050, 0.000, 0.130))]
    p.add("body", c.loft(rings, "enamel"))
    # the trap going back to the wall, and the deck the cistern sits on
    side = [(-0.300, 0.0), (-0.070, 0.0), (-0.070, 0.315), (-0.230, 0.315), (-0.300, 0.175)]
    p.add("body", kit.prism(side, -0.082, 0.082, r=0.030, slot="enamel", bev=0.022, seg=3))
    p.add("body", c.loft([rounded(y, w, d, 0.035, BACK + d / 2) for y, w, d in (
        (0.292, 0.230, 0.230), (0.330, 0.290, 0.270), (0.399, 0.290, 0.270))], "enamel", bev=0.005, seg=2))
    for s in (-1, 1):
        p.add("body", kit.lathe([(0.022, 0.013), (0.032, 0.012), (0.040, 0.007)], (s * 0.112, 0, 0.030), "y", 10,
                                slot="enamel", bev=0))


def cistern(p):
    p.add("body", c.loft([rounded(y, w, d, 0.030, BACK + d / 2) for y, w, d in (
        (0.398, 0.330, 0.140), (0.424, 0.356, 0.156), (0.756, 0.380, 0.170))], "enamel", bev=0.003, seg=2))
    p.add("body", c.loft([rounded(y, w, d, r, BACK + d / 2) for y, w, d, r in (
        (0.754, 0.390, 0.178, 0.032), (0.760, 0.400, 0.185, 0.036), (0.784, 0.400, 0.185, 0.036),
        (0.796, 0.388, 0.176, 0.032), (0.800, 0.360, 0.155, 0.025))], "enamel"))
    # the lever on the front, left
    z = BACK + 0.168
    x, y = -0.125, 0.695
    p.add("body", kit.lathe([(z - 0.004, 0.021), (z + 0.008, 0.019), (z + 0.014, 0.011)], (x, y, 0), "z", 14,
                            slot="metal", bev=0))
    p.add("body", c.tube([(x, y, z + 0.010), (x, y, z + 0.022), (x + 0.012, y - 0.002, z + 0.027),
                          (x + 0.070, y - 0.014, z + 0.027)], 0.0065, n=8, closed=False, slot="metal"))
    p.add("body", kit.lathe([(x + 0.062, 0.007), (x + 0.070, 0.011), (x + 0.088, 0.011), (x + 0.094, 0.006)],
                            (0, y - 0.0155, z + 0.027), "x", 10, slot="metal", bev=0))


def seat(p):
    rings = [oval(y, hw, zb, zf) for y, hw, zb, zf in (
        (0.399, 0.172, -0.108, 0.337), (0.412, 0.178, -0.112, 0.342), (0.419, 0.170, -0.105, 0.334),
        (0.419, 0.128, -0.064, 0.284), (0.412, 0.121, -0.058, 0.276), (0.399, 0.124, -0.061, 0.279))]
    p.add("body", c.loft(rings + [rings[0]], "plastic", cap0=False, cap1=False))
    p.add("lid", c.loft([oval(y, hw, zb, zf) for y, hw, zb, zf in (
        (0.420, 0.170, -0.105, 0.334), (0.429, 0.178, -0.112, 0.342), (0.438, 0.172, -0.107, 0.336),
        (0.444, 0.135, -0.068, 0.298), (0.447, 0.060, 0.020, 0.200))], "plastic"))
    for s in (-1, 1):
        x = s * 0.075
        p.add("body", kit.lathe([(0.397, 0.017), (0.405, 0.015), (0.428, 0.011)], (x, 0, -0.126), "y", 10,
                                slot="metal", bev=0))
        p.add("lid", kit.cyl(0.008, x - 0.022, x + 0.022, (0.431, -0.122), "x", 10, slot="metal", bev=0.001))
        p.add("lid", c.box(x - 0.014, x + 0.014, 0.428, 0.436, -0.122, -0.085, slot="plastic", bev=0.002))
    p.hinge("lid", (0.0, 0.431, -0.122), 0.0, axis="x")


def supply(p):
    x = 0.156
    p.add("body", c.tube([(x, 0.405, -0.305), (x, 0.200, -0.305), (x, 0.177, -0.311), (x, 0.170, -0.325),
                          (x, 0.170, BACK + 0.004)], 0.0075, n=8, closed=False, slot="metal"))
    p.add("body", kit.lathe([(BACK, 0.024), (BACK + 0.006, 0.022), (BACK + 0.010, 0.012)], (x, 0.170, 0), "z", 12,
                            slot="metal", bev=0))
    # the stop valve and the nut under the cistern
    p.add("body", kit.cyl(0.013, 0.205, 0.245, (x, -0.305), "y", 8, slot="metal", bev=0.0015))
    p.add("body", kit.cyl(0.007, -0.298, -0.275, (x, 0.225), "z", 8, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, 0.382, 0.402, (x, -0.305), "y", 6, slot="metal", bev=0.0015))


def toilet():
    p = c.Prop("toilet", "toilet")
    pan(p)
    cistern(p)
    seat(p)
    supply(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.445, 0.20)
    p.col = [(-HW, HW, 0.0, 0.445, -0.18, FRONT), (-HW, HW, 0.0, H, BACK, -0.18)]
    return p


BUILDERS = {"toilet": toilet}
