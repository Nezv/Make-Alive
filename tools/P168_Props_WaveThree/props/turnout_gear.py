"""A firefighter's turnout gear on its open stand (P373 batch 64): `turnout_gear`. 0.72 x 1.95 x 0.56 m.

A tube-steel stand with a wire back: the helmet and gloves on the top shelf, the coat with its reflective bands on a
hanger, and below it the bunker trousers standing in their boots."""
import math

import common as c
from common import kit

W, H, D = 0.72, 1.95, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ring(cx, y, cz, rx, rz, n=16, p=2.6):
    """A squarish ellipse at height y."""
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        out.append((cx + rx * math.copysign(abs(ca) ** (2 / p), ca), y, cz + rz * math.copysign(abs(sa) ** (2 / p), sa)))
    return out


def body(p, rows, slot="fabric", n=16, cx=0.0, cz=0.0):
    p.add("body", c.loft([ring(cx + r[3] if len(r) > 3 else cx, r[0], cz, r[1], r[2], n) for r in rows], slot))


def stand(p):
    for sx in (-1, 1):
        x = sx * 0.34
        for z in (-0.255, 0.235):
            h = H - 0.02 if z < 0 else 1.72
            p.add("body", kit.cyl(0.016, 0.0, h, (x, z), "y", 10, slot="metal", bev=0.002))
        for y in (0.09, 1.00, 1.72):
            p.add("body", c.box(x - 0.010, x + 0.010, y - 0.012, y + 0.012, -0.255, 0.235, slot="metal", bev=0.002, seg=1))
    for y in (0.09, 1.72):
        for z in (-0.255, -0.17, -0.085, 0.0, 0.085, 0.17, 0.235):
            p.add("body", kit.cyl(0.007, -0.34, 0.34, (y, z), "x", 8, slot="metal", bev=0))
    # wire back and the hanger bar
    for x in (-0.255, -0.17, -0.085, 0.0, 0.085, 0.17, 0.255):
        p.add("body", kit.cyl(0.004, 0.09, H - 0.03, (x, -0.262), "y", 6, slot="metal", bev=0))
    for y in (0.55, 1.20, H - 0.03):
        p.add("body", kit.cyl(0.009, -0.34, 0.34, (y, -0.262), "x", 8, slot="metal", bev=0))
    p.add("body", kit.cyl(0.011, -0.34, 0.34, (1.665, -0.10), "x", 10, slot="metal", bev=0))
    # the name plate
    p.add("body", c.box(-0.11, 0.11, 1.90, 1.945, -0.262, -0.250, slot="paper", bev=0.002, seg=1))
    for i, w in enumerate((0.022, 0.016, 0.022, 0.012, 0.02, 0.018)):
        x = -0.085 + i * 0.030
        p.add("body", c.box(x, x + w, 1.912, 1.933, -0.250, -0.248, slot="plastic", bev=0))


def coat(p):
    cz = -0.085
    body(p, [(0.90, 0.215, 0.105), (0.93, 0.225, 0.115), (1.15, 0.205, 0.108), (1.40, 0.225, 0.115),
             (1.50, 0.235, 0.100), (1.555, 0.180, 0.080), (1.585, 0.085, 0.060)], n=20, cz=cz)
    # reflective bands round the hem and the chest, bright and dull lines
    for y, rx, rz in ((0.965, 0.228, 0.118), (1.33, 0.224, 0.117)):
        for dy, h, slot in ((0.0, 0.018, "enamel"), (0.018, 0.022, "paper"), (0.040, 0.018, "enamel")):
            body(p, [(y + dy, rx, rz), (y + dy + h, rx, rz)], slot, n=20, cz=cz)
    # storm flap, clasps and pockets
    p.add("body", c.box(-0.030, 0.038, 0.91, 1.53, cz + 0.095, cz + 0.128, slot="fabric", bev=0.006))
    for i in range(5):
        y = 1.04 + 0.105 * i
        p.add("body", c.box(-0.018, 0.030, y, y + 0.022, cz + 0.128, cz + 0.138, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.065, s * 0.180))
        p.add("body", c.box(x0, x1, 1.035, 1.165, cz + 0.085, cz + 0.130, slot="fabric", bev=0.008))
        p.add("body", c.box(x0 - 0.004, x1 + 0.004, 1.165, 1.195, cz + 0.090, cz + 0.138, slot="fabric", bev=0.006))
    # radio pocket and its antenna
    p.add("body", c.box(0.075, 0.140, 1.385, 1.490, cz + 0.095, cz + 0.132, slot="plastic", bev=0.006))
    p.add("body", kit.cyl(0.006, 1.490, 1.565, (0.125, cz + 0.115), "y", 8, slot="plastic", bev=0))
    # the collar
    body(p, [(1.56, 0.095, 0.075), (1.625, 0.085, 0.070), (1.635, 0.070, 0.055)], n=16, cz=cz)
    # sleeves hanging at the sides, with cuffs and bands
    for s in (-1, 1):
        path = [(1.505, 0.180, 0.070), (1.40, 0.262, 0.064), (1.15, 0.285, 0.056), (0.93, 0.290, 0.052)]
        p.add("body", c.loft([ring(s * x, y, cz, r, r, 12, 2.0)[::s] for y, x, r in path], "fabric"))
        for dy, h, slot in ((0.0, 0.018, "enamel"), (0.018, 0.022, "paper"), (0.040, 0.018, "enamel")):
            y = 0.975 + dy
            p.add("body", c.loft([ring(s * 0.289, y, cz, 0.058, 0.058, 12, 2.0),
                                  ring(s * 0.289, y + h, cz, 0.058, 0.058, 12, 2.0)], slot))
        p.add("body", c.loft([ring(s * 0.290, 0.905, cz, 0.042, 0.042, 12, 2.0),
                              ring(s * 0.290, 0.940, cz, 0.046, 0.046, 12, 2.0)], "plastic"))
    # the hanger
    p.add("body", c.tube([(-0.17, 1.575, cz), (0.0, 1.64, cz), (0.17, 1.575, cz)], 0.012, 8, closed=False, slot="wood"))
    p.add("body", c.tube([(0.0, 1.635, cz), (0.0, 1.690, cz - 0.005), (0.0, 1.682, cz - 0.04)], 0.005, 6,
                         closed=False, slot="metal"))


def boots(p):
    for s in (-1, 1):
        x = s * 0.130
        y = 0.097
        p.add("body", kit.plan([(x - 0.072, -0.11, 0.05), (x + 0.072, -0.11, 0.05), (x + 0.078, 0.22, 0.072),
                                (x - 0.078, 0.22, 0.072)], y, y + 0.030, slot="plastic", bev=0.004))
        for i in range(6):
            z = -0.085 + i * 0.055
            p.add("body", c.box(x - 0.079, x + 0.079, y, y + 0.012, z, z + 0.018, slot="plastic", bev=0.002, seg=1))
        p.add("body", kit.prism([(-0.105, y + 0.028, 0.01), (0.215, y + 0.028, 0.035), (0.205, y + 0.105, 0.055),
                                 (0.080, y + 0.140, 0.03), (0.030, y + 0.24), (-0.100, y + 0.24, 0.02)],
                                x - 0.065, x + 0.065, slot="plastic", bev=0.016, seg=2))
        # toe cap and the shaft with its yellow top
        p.add("body", kit.prism([(0.150, y + 0.030), (0.219, y + 0.030, 0.03), (0.208, y + 0.100, 0.045), (0.150, y + 0.112)],
                                x - 0.067, x + 0.067, slot="metal", bev=0.012, seg=2))
        body(p, [(y + 0.23, 0.066, 0.068), (y + 0.30, 0.070, 0.074)], "plastic", n=14, cx=x, cz=-0.035)
        # the trouser leg standing in the boot
        cx = s * 0.125
        body(p, [(0.315, 0.084, 0.092), (0.345, 0.096, 0.104), (0.385, 0.082, 0.090), (0.440, 0.092, 0.098),
                 (0.600, 0.100, 0.100), (0.660, 0.112, 0.102)], "fabric", n=14, cx=cx, cz=-0.040)
        for dy, h, slot in ((0.0, 0.016, "enamel"), (0.016, 0.022, "paper"), (0.038, 0.016, "enamel")):
            body(p, [(0.455 + dy, 0.097, 0.102), (0.455 + dy + h, 0.097, 0.102)], slot, n=14, cx=cx, cz=-0.040)
        p.add("body", c.box(cx - 0.052, cx + 0.052, 0.515, 0.600, 0.040, 0.072, slot="fabric", bev=0.012))
    # the seat and waist held up under the coat, its belt and red-brown braces
    body(p, [(0.640, 0.215, 0.102), (0.760, 0.222, 0.108), (0.860, 0.205, 0.098)], "fabric", n=20, cz=-0.040)
    body(p, [(0.815, 0.213, 0.108), (0.848, 0.213, 0.108)], "plastic", n=20, cz=-0.040)
    p.add("body", c.box(-0.030, 0.030, 0.808, 0.855, 0.058, 0.082, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.012, 0.012, 0.660, 0.808, 0.052, 0.074, slot="fabric", bev=0.004))
    for s in (-1, 1):
        p.add("body", c.tube([(s * 0.13, 0.845, 0.066), (s * 0.19, 0.760, 0.090), (s * 0.235, 0.600, 0.075),
                              (s * 0.215, 0.430, 0.060), (s * 0.190, 0.600, 0.040), (s * 0.150, 0.800, 0.062)],
                             0.013, 6, closed=False, slot="wood"))


def helmet(p):
    cx, cy, cz = -0.11, 1.727, -0.02
    shell = [(cy + 0.028, 0.128, 0.150), (cy + 0.075, 0.122, 0.142), (cy + 0.120, 0.100, 0.118),
             (cy + 0.148, 0.062, 0.075), (cy + 0.160, 0.015, 0.018)]
    body(p, shell, "enamel", n=20, cx=cx, cz=cz)
    # the brim, long at the back
    p.add("body", c.loft([ring(cx, cy + 0.010, cz - 0.022, 0.148, 0.195, 24, 2.2),
                          ring(cx, cy + 0.022, cz - 0.022, 0.148, 0.195, 24, 2.2),
                          ring(cx, cy + 0.034, cz, 0.126, 0.148, 24, 2.2)], "enamel"))
    # crests over the dome
    for dx in (-0.045, 0.0, 0.045):
        k = 1 - (dx / 0.12) ** 2
        pts = [(cx + dx, cy + 0.04 + 0.122 * math.sin(a) * k, cz + 0.143 * math.cos(a)) for a in
               [math.pi * i / 10 for i in range(1, 10)]]
        p.add("body", c.tube(pts, 0.009, 6, closed=False, slot="enamel"))
    # the front shield and the raised visor
    p.add("body", kit.section([(cx - 0.038, cy + 0.065), (cx, cy + 0.048), (cx + 0.038, cy + 0.065),
                               (cx + 0.042, cy + 0.135, 0.018), (cx - 0.042, cy + 0.135, 0.018)],
                              cz + 0.132, cz + 0.150, slot="metal", bev=0.003))
    p.add("body", kit.section([(cx - 0.020, cy + 0.075), (cx + 0.020, cy + 0.075), (cx + 0.026, cy + 0.115),
                               (cx - 0.026, cy + 0.115)], cz + 0.150, cz + 0.154, slot="paper", bev=0))
    p.add("body", c.tube([(cx + 0.11 * math.sin(a), cy + 0.048, cz + 0.155 * math.cos(a)) for a in
                          [-1.05 + 2.1 * i / 10 for i in range(11)]], 0.012, 6, closed=False, slot="plastic"))
    # gloves beside it
    for k, x in enumerate((0.11, 0.22)):
        y = 1.727 + 0.004 * k
        p.add("body", kit.plan([(x - 0.048, -0.10, 0.02), (x + 0.048, -0.10, 0.02), (x + 0.055, 0.06, 0.04),
                                (x - 0.055, 0.06, 0.04)], y, y + 0.045, slot="wood", bev=0.012))
        for i in range(4):
            fx = x - 0.036 + 0.024 * i
            p.add("body", c.tube([(fx, y + 0.022, 0.05), (fx, y + 0.016, 0.135 - 0.008 * abs(i - 1.5))], 0.012, 8,
                                 closed=False, slot="wood"))
        p.add("body", c.box(x - 0.05, x + 0.05, y, y + 0.052, -0.115, -0.065, slot="paper", bev=0.010))


def turnout_gear():
    p = c.Prop("turnout_gear", "turnout_gear")
    stand(p)
    coat(p)
    boots(p)
    helmet(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK - 0.0, FRONT)]
    return p


BUILDERS = {"turnout_gear": turnout_gear}
