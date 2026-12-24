"""A petrol-less site cement mixer (P373, batch 71), not lootable: `cement_mixer`. 1.30 x 1.40 x 0.90 m.

A tilted drum with its open mouth and paddles, a toothed ring round its belly, the yoke on two A frames, a motor box
with vents and cable, the tipping hand wheel, two wheels and a foot."""
import math

import common as c
from common import kit

W, H, D = 1.30, 1.40, 1.00
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PIVOT = (0.0, 0.88, 0.0)
TILT = -0.75                    # the mouth tips towards +x


def drum(p):
    y0 = PIVOT[1]
    outer = [(-0.34, 0.0), (-0.34, 0.19), (-0.30, 0.245), (-0.10, 0.335), (0.06, 0.335), (0.34, 0.215),
             (0.40, 0.215), (0.40, 0.195), (0.34, 0.195), (0.06, 0.315), (-0.10, 0.315), (-0.29, 0.228),
             (-0.31, 0.0)]
    got = [kit.lathe(outer, (0, y0, 0), "y", 24, slot="enamel", bev=0)]
    for t, r in ((-0.30, 0.252), (0.40, 0.224)):
        got.append(kit.lathe([(t - 0.018, r - 0.02), (t - 0.018, r), (t + 0.012, r), (t + 0.012, r - 0.02)],
                             (0, y0, 0), "y", 24, closed=True, slot="metal", bev=0))
    # the gear ring
    got.append(kit.lathe([(-0.06, 0.33), (-0.06, 0.358), (-0.02, 0.358), (-0.02, 0.33)], (0, y0, 0), "y", 24,
                         closed=True, slot="metal", bev=0))
    for i in range(44):
        a = 2 * math.pi * i / 44
        t = c.box(0.355, 0.376, y0 - 0.058, y0 - 0.022, -0.012, 0.012, slot="metal", bev=0)
        got.append(t.rot("Y", a))
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.4
        blade = c.box(0.17, 0.295, y0 - 0.14, y0 + 0.16, -0.008, 0.008, slot="metal", bev=0.002, seg=1)
        got.append(blade.rot("Y", a))
    for q in got:
        q.rot("Z", TILT, PIVOT)
    p.add("body", *got)


def frame(p):
    def rod(a, b, r=0.024, slot="metal"):
        p.add("body", c.tube([a, b], r, 8, closed=False, slot=slot))

    for z in (-0.40, 0.40):
        # an A frame each side, from foot and axle up to the yoke
        rod((-0.34, 0.20, z), (0.0, 0.90, z), 0.028)
        rod((0.38, 0.03, z), (0.0, 0.90, z), 0.028)
        rod((-0.46, 0.20, z), (0.42, 0.20, z), 0.022)
        p.add("body", kit.cyl(0.050, z - 0.03, z + 0.03, (0.0, 0.90), "z", 14, slot="metal", bev=0.006))
        p.add("body", c.box(0.33, 0.43, 0.0, 0.035, z - 0.05, z + 0.05, slot="metal", bev=0.006, seg=1))
    rod((-0.46, 0.20, -0.40), (-0.46, 0.20, 0.40))
    rod((0.42, 0.20, -0.40), (0.42, 0.20, 0.40))
    # the yoke under the drum, turned on the pins
    d = c.Vector((math.cos(TILT), math.sin(TILT), 0.0))
    foot = c.Vector(PIVOT) - c.Vector((-math.sin(TILT), math.cos(TILT), 0.0)) * 0.39
    for z in (-1, 1):
        rod((0.0, 0.90, z * 0.40), (foot.x, foot.y, z * 0.38), 0.026)
    rod((foot.x, foot.y, -0.38), (foot.x, foot.y, 0.38), 0.026)
    # wheels
    for s in (-1, 1):
        at = (-0.46, 0.17, s * 0.43)
        p.add("body", kit.lathe([(-0.035, 0.09), (-0.040, 0.14), (-0.022, 0.17), (0.022, 0.17), (0.040, 0.14),
                                 (0.035, 0.09)], at, "z", 24, closed=True, slot="plastic", bev=0))
        p.add("body", kit.cyl(0.095, s * 0.43 - 0.022, s * 0.43 + 0.022, (-0.46, 0.17), "z", 18, slot="enamel", bev=0.004))
        a, b = sorted((s * 0.445, s * 0.45))
        p.add("body", kit.cyl(0.028, a - 0.008, b, (-0.46, 0.17), "z", 10, slot="metal", bev=0.002))
    rod((-0.46, 0.17, -0.42), (-0.46, 0.17, 0.42), 0.015)


def drive(p):
    # the motor housing on the left of the yoke
    p.add("body", c.box(-0.62, -0.34, 0.50, 0.80, 0.14, 0.38, slot="enamel", bev=0.040, seg=2))
    for i in range(5):
        y = 0.56 + 0.04 * i
        p.add("body", c.box(-0.575, -0.385, y, y + 0.018, 0.378, 0.388, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.625, -0.615, 0.60, 0.72, 0.20, 0.30, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.022, -0.637, -0.62, (0.66, 0.25), "x", 10, slot="metal", bev=0.002))
    p.add("body", c.box(-0.46, -0.22, 0.60, 0.66, 0.20, 0.32, slot="metal", bev=0.006, seg=1))
    p.add("body", c.tube([(-0.55, 0.50, 0.26), (-0.60, 0.30, 0.30), (-0.55, 0.03, 0.34), (-0.25, 0.012, 0.40),
                          (0.10, 0.012, 0.33)], 0.010, 6, closed=False, slot="plastic"))
    # the tipping wheel on the front side
    at = c.Vector((0.0, 0.90, 0.438))
    ring = [at + c.Vector((math.cos(2 * math.pi * i / 24), math.sin(2 * math.pi * i / 24), 0)) * 0.17 for i in range(24)]
    p.add("body", c.tube(ring, 0.012, 8, slot="metal"))
    for i in (2, 10, 18):
        p.add("body", c.tube([at, ring[i]], 0.008, 6, closed=False, slot="metal"))


def cement_mixer():
    p = c.Prop("cement_mixer", "cement_mixer")
    drum(p)
    frame(p)
    drive(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cement_mixer": cement_mixer}
