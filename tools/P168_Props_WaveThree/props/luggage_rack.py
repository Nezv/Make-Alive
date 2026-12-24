"""The folding hotel luggage rack (P373), not lootable: `luggage_rack`. 0.68 x 0.62 x 0.48 m.

Two crossed wooden X frames on a centre bolt, two top rails with webbing straps tacked over them, low stretchers, and
a raised back rail that keeps a case off the wall. Stands on the floor against the wall."""
import math

import common as c
from common import kit

W, H, D = 0.68, 0.62, 0.48
BACK, FRONT = -D / 2, D / 2
TOP = 0.490


def beam(p, x, a, b, sec=0.032, slot="wood"):
    """A square bar in the plane x, from a (z, y) to b."""
    (z0, y0), (z1, y1) = a, b
    n = math.hypot(z1 - z0, y1 - y0)
    uz, uy = -(y1 - y0) / n * sec / 2, (z1 - z0) / n * sec / 2
    p.add("body", kit.prism([(z0 - uz, y0 - uy), (z1 - uz, y1 - uy), (z1 + uz, y1 + uy), (z0 + uz, y0 + uy)],
                            x - 0.014, x + 0.014, slot=slot, bev=0.003, seg=2))


def luggage_rack():
    p = c.Prop("luggage_rack", "luggage_rack")
    for x in (-0.300, 0.300):
        inner = x - math.copysign(0.029, x)
        beam(p, x, (-0.175, 0.020), (0.175, TOP - 0.020))
        beam(p, inner, (0.175, 0.020), (-0.175, TOP - 0.020))
        p.add("body", kit.cyl(0.012, min(x, inner) - 0.020, max(x, inner) + 0.020, (0.255, 0.0), "x", 12, slot="metal", bev=0.003))
        for z in (-0.175, 0.175):
            p.add("body", kit.cyl(0.018, x - 0.020, x + 0.020, (0.018, z), "x", 12, slot="wood", bev=0.003))
    for z in (-0.175, 0.175):
        p.add("body", c.box(-W / 2, W / 2, TOP - 0.022, TOP + 0.018, z - 0.022, z + 0.022, slot="wood", bev=0.010, seg=3))
        p.add("body", c.tube([(-0.300, 0.105, z * 0.66), (0.300, 0.105, z * 0.66)], 0.011, 10, closed=False, slot="wood"))
    for i, x in enumerate((-0.230, -0.078, 0.078, 0.230)):
        p.add("body", c.box(x - 0.032, x + 0.032, TOP + 0.017, TOP + 0.022, -0.190, 0.190, slot="fabric", bev=0.0015, seg=1))
        for s in (-1, 1):        # over the rail's outer side, tacked
            x0, x1 = sorted((s * 0.195, s * 0.200))
            p.add("body", c.box(x - 0.032, x + 0.032, TOP - 0.020, TOP + 0.020, x0, x1, slot="fabric", bev=0.0015, seg=1))
            for dx in (-0.018, 0.018):
                p.add("body", kit.cyl(0.006, *sorted((s * 0.199, s * 0.204)), (x + dx, TOP - 0.006), "z", 8, slot="metal", bev=0.001))
        for dx in (-0.022, 0.022):   # stitching
            p.add("body", c.box(x + dx - 0.0015, x + dx + 0.0015, TOP + 0.021, TOP + 0.0232, -0.180, 0.180, slot="paper", bev=0, seg=1))
    for x in (-0.300, 0.300):       # the back rail on its posts
        beam(p, x, (-0.180, TOP), (-0.215, H - 0.030), 0.028)
    p.add("body", c.box(-W / 2, W / 2, H - 0.050, H, -0.232, -0.206, slot="wood", bev=0.008, seg=3))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, TOP + 0.02, BACK, FRONT), (-W / 2, W / 2, TOP + 0.02, H, BACK, -0.19)]
    return p


BUILDERS = {"luggage_rack": luggage_rack}
