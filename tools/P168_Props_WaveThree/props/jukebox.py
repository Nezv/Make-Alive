"""The arched jukebox (P373), not lootable: `jukebox`. 0.90 x 1.55 x 0.66 m.

A wooden cabinet with a round top, concentric arched light tubes, a domed window over a record stack and arm, a
sloped shelf of selection buttons and title cards, a coin slot and a slatted speaker front."""
import math

import common as c
from common import kit

W, H, D = 0.90, 1.55, 0.66
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CY = 1.10           # the arch's centre


def arch(r, y0, n=24):
    return [(r, y0)] + [(r * math.cos(math.pi * i / n), CY + r * math.sin(math.pi * i / n)) for i in range(n + 1)] + [(-r, y0)]


def cabinet(p):
    p.add("body", c.box(-0.440, 0.440, 0.0, 0.090, BACK, 0.270, slot="plastic", bev=0.010))
    p.add("body", kit.section(arch(0.440, 0.090), BACK, 0.180, slot="wood", bev=0.018, seg=3))
    # pillars and tubes framing the front
    for r, rad, slot in ((0.405, 0.030, "enamel"), (0.350, 0.018, "metal"), (0.312, 0.022, "paper")):
        pts = [(x, y, 0.190) for x, y in arch(r, 0.110 if r > 0.36 else 0.700)]
        p.add("body", c.tube(pts, rad, 10, closed=False, slot=slot))
    for s in (-1, 1):
        for y in (0.130, 0.420, 0.720, 0.960):
            p.add("body", kit.cyl(0.040, y - 0.016, y + 0.016, (s * 0.405, 0.190), "y", 14, slot="metal", bev=0.004))


def window(p):
    p.add("body", kit.section(arch(0.285, 0.960), 0.178, 0.186, slot="plastic", bev=0))
    # the record stack on edge and the tone arm
    p.add("body", c.box(-0.230, 0.230, 0.985, 1.030, 0.186, 0.240, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.150, 0.186, 0.200, (0.0, 1.180), "z", 36, slot="plastic", bev=0.002))
    for r in (0.132, 0.108, 0.084):
        p.add("body", kit.lathe([(0.200, r), (0.202, r - 0.003), (0.200, r - 0.006)], (0, 1.180, 0), "z", 36,
                                slot="metal", bev=0))
    p.add("body", kit.cyl(0.050, 0.200, 0.204, (0.0, 1.180), "z", 24, slot="paper", bev=0))
    p.add("body", kit.cyl(0.008, 0.204, 0.214, (0.0, 1.180), "z", 10, slot="metal", bev=0))
    p.add("body", c.tube([(0.200, 1.040, 0.210), (0.195, 1.170, 0.222), (0.100, 1.215, 0.215)], 0.008, 8,
                         closed=False, slot="metal"))
    for s in (-1, 1):
        for i in range(6):
            p.add("body", c.box(s * 0.215 - 0.035, s * 0.215 + 0.035, 1.060 + i * 0.022, 1.070 + i * 0.022, 0.186, 0.215,
                                slot="enamel", bev=0.001, seg=1))


def controls(p):
    p.add("body", kit.prism([(0.150, 0.700), (0.330, 0.720, 0.012), (0.330, 0.760, 0.012), (0.180, 0.950, 0.012),
                             (0.150, 0.950)], -0.340, 0.340, slot="metal", bev=0.004))
    a = math.atan2(0.150, 0.190)
    mid = (0.0, 0.855, 0.255)
    n = c.Vector((0.0, math.sin(a), math.cos(a)))
    up = c.Vector((0.0, math.cos(a), -math.sin(a)))

    def on(x, v, w, h, t, slot):
        o = c.Vector(mid) + up * v
        piece = c.box(x - w / 2, x + w / 2, o.y - h / 2, o.y + h / 2, o.z - 0.002, o.z + t, slot=slot, bev=0.002, seg=1)
        return piece.rot_x(-a, (x, o.y, o.z))

    for i in range(4):
        for v in (0.030, 0.085):
            p.add("body", on(-0.240 + i * 0.160, v, 0.140, 0.042, 0.004, "paper"))
            p.add("body", on(-0.240 + i * 0.160, v + 0.004, 0.090, 0.005, 0.006, "plastic"))
    for i in range(10):
        p.add("body", on(-0.270 + i * 0.060, -0.055, 0.038, 0.040, 0.022, "enamel"))


def front(p):
    p.add("body", c.box(-0.300, 0.300, 0.140, 0.660, 0.180, 0.192, slot="fabric", bev=0.004))
    p.add("body", c.frame_loft(-0.335, 0.335, 0.110, 0.690, [(0.0, 0.180), (0.0, 0.208), (0.012, 0.218), (0.035, 0.192)],
                               slot="metal"))
    for i in range(-3, 4):
        h = 0.480 - abs(i) * 0.035
        p.add("body", c.box(i * 0.080 - 0.012, i * 0.080 + 0.012, 0.150, 0.150 + h, 0.190, 0.214, slot="metal", bev=0.008))
    p.add("body", kit.cyl(0.090, 0.190, 0.224, (0.0, 0.330), "z", 28, slot="wood", bev=0.008))
    p.add("body", kit.cyl(0.055, 0.224, 0.232, (0.0, 0.330), "z", 24, slot="enamel", bev=0.003))
    p.add("body", c.box(0.230, 0.300, 0.610, 0.655, 0.190, 0.226, slot="metal", bev=0.004))
    p.add("body", c.box(0.262, 0.268, 0.620, 0.646, 0.226, 0.228, slot="plastic", bev=0))


def jukebox():
    p = c.Prop("jukebox", "jukebox")
    cabinet(p)
    window(p)
    controls(p)
    front(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"jukebox": jukebox}
