"""The stovetop kettle (P373), not lootable: `kettle`. 0.33 x 0.27 x 0.21 m.

Hand sized: a domed steel pot, a gooseneck spout with a whistle cap to -x, a lid with a knob and a dark arched
handle on two lugs."""
import math

import common as c
from common import kit

W, H, D = 0.33, 0.270, 0.21
HW = W / 2


def kettle():
    p = c.Prop("kettle", "kettle")
    cx = 0.030
    p.add("body", kit.lathe([(0.0, 0.085), (0.006, 0.096), (0.030, 0.103), (0.075, 0.100), (0.115, 0.082),
                             (0.140, 0.055), (0.146, 0.048)], (cx, 0, 0), "y", 28, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.145, 0.050), (0.152, 0.048), (0.162, 0.030), (0.168, 0.010), (0.168, 0.008),
                             (0.180, 0.008), (0.184, 0.018), (0.196, 0.015), (0.200, 0.0)], (cx, 0, 0), "y", 20,
                            slot="metal", bev=0))
    p.add("body", kit.lathe([(0.181, 0.010), (0.184, 0.0195), (0.197, 0.016), (0.201, 0.0)], (cx, 0, 0), "y", 16,
                            slot="plastic", bev=0))
    # the spout, tapering up and out
    pts = [(cx - 0.085, 0.050), (cx - 0.130, 0.078), (cx - 0.150, 0.118), (cx - 0.170, 0.145)]
    rad = [0.024, 0.018, 0.013, 0.011]
    rings = []
    for i, ((x, y), r) in enumerate(zip(pts, rad)):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        t = c.Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
        u = c.Vector((-t.y, t.x, 0))
        rings.append([c.Vector((x, y, 0)) + (u * math.cos(k * math.pi / 6) + c.Vector((0, 0, 1)) * math.sin(k * math.pi / 6)) * r
                      for k in range(12)])
    p.add("body", c.loft(rings, "metal"))
    p.add("body", c.tube([(cx - 0.165, 0.139, 0), (cx - 0.180, 0.158, 0)], 0.015, 10, closed=False, slot="plastic"))
    for x in (cx - 0.060, cx + 0.060):
        p.add("body", c.box(x - 0.006, x + 0.006, 0.125, 0.172, -0.012, 0.012, slot="metal", bev=0.003, seg=1))
    arch = [(cx + 0.062 * math.cos(a), 0.165 + 0.093 * math.sin(a), 0.0) for a in [math.pi * i / 14 for i in range(15)]]
    p.add("body", c.tube(arch, 0.006, 8, closed=False, slot="metal"))
    p.add("body", c.tube(arch[4:11], 0.012, 10, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.3)
    p.anchors["interact"] = (0.0, 0.14, D / 2)
    p.col = [(-HW - 0.035, HW + 0.035, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"kettle": kettle}
