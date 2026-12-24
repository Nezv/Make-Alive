"""The staff break table (P373 batch 64): `break_table`. 1.20 x 0.75 x 0.80 m.

Stands free in a room: a laminate top with a dark edge band, a steel apron and four round legs with levelling feet,
and what a shift left on it: mugs, a vacuum flask, a folded paper, a plate with a pizza crust."""
import math

import common as c
from common import kit

W, H, D = 1.20, 0.75, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def table(p):
    p.add("body", kit.plan([(-HW, BACK, 0.06), (HW, BACK, 0.06), (HW, FRONT, 0.06), (-HW, FRONT, 0.06)],
                           H - 0.035, H - 0.004, slot="plastic", bev=0.004))
    p.add("body", kit.plan([(-HW + 0.012, BACK + 0.012, 0.05), (HW - 0.012, BACK + 0.012, 0.05),
                            (HW - 0.012, FRONT - 0.012, 0.05), (-HW + 0.012, FRONT - 0.012, 0.05)],
                           H - 0.006, H, slot="wood", bev=0.001, seg=1))
    for s in (-1, 1):
        p.add("body", c.box(-0.50, 0.50, H - 0.095, H - 0.035, s * 0.310 - 0.012, s * 0.310 + 0.012, slot="metal", bev=0.003))
        p.add("body", c.box(s * 0.510 - 0.012, s * 0.510 + 0.012, H - 0.095, H - 0.035, -0.31, 0.31, slot="metal", bev=0.003))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.510, sz * 0.310
            p.add("body", kit.cyl(0.028, 0.025, H - 0.035, (x, z), "y", 14, slot="metal", bev=0.002))
            p.add("body", kit.lathe([(0.0, 0.030), (0.012, 0.032), (0.028, 0.022)], (x, 0, z), "y", 14, slot="plastic", bev=0))


def mug(p, x, z, slot, turn):
    p.add("clutter", kit.lathe([(0.0, 0.034), (0.006, 0.041), (0.095, 0.043), (0.095, 0.037), (0.012, 0.034)], (x, H, z), "y",
                               18, slot=slot, bev=0))
    p.add("clutter", kit.cyl(0.035, H + 0.060, H + 0.063, (x, z), "y", 14, slot="plastic", bev=0))
    ca, sa = math.cos(turn), math.sin(turn)
    p.add("clutter", c.tube([(x + ca * r, H + y, z + sa * r) for r, y in
                             ((0.040, 0.078), (0.064, 0.072), (0.068, 0.048), (0.058, 0.028), (0.040, 0.022))], 0.007, 6,
                            closed=False, slot=slot))


def things(p):
    mug(p, -0.34, 0.20, "enamel", 0.6)
    mug(p, 0.12, -0.17, "fabric", 2.4)
    mug(p, 0.40, 0.14, "enamel", -0.8)
    # the flask
    at = (-0.10, H, -0.12)
    p.add("clutter", kit.lathe([(0.0, 0.046), (0.006, 0.050), (0.220, 0.050), (0.245, 0.034), (0.255, 0.034)], at, "y", 18,
                               slot="metal", bev=0))
    p.add("clutter", kit.lathe([(0.250, 0.038), (0.300, 0.036), (0.306, 0.028)], at, "y", 16, slot="plastic", bev=0))
    # the folded newspaper with its columns
    paper = [c.box(-0.150, 0.150, H, H + 0.009, -0.110, 0.110, slot="paper", bev=0.001, seg=1),
             c.box(-0.130, 0.130, H + 0.009, H + 0.0100, -0.095, -0.065, slot="plastic", bev=0)]
    for col in range(3):
        for row in range(7):
            x = -0.130 + 0.090 * col
            z = -0.045 + 0.020 * row
            paper.append(c.box(x, x + 0.078, H + 0.009, H + 0.0097, z, z + 0.007, slot="fabric", bev=0))
    for q in paper:
        q.rot("Y", 0.25, (0.0, H, 0.0))
        q.move(-0.20, 0.0, 0.06)
    p.add("clutter", *paper)
    # a plate with a crust and a crumpled napkin
    at = (0.22, H, 0.17)
    p.add("clutter", kit.lathe([(0.0, 0.070), (0.004, 0.080), (0.016, 0.115), (0.020, 0.113), (0.009, 0.078), (0.008, 0.0)],
                               at, "y", 24, slot="enamel", bev=0))
    p.add("clutter", c.tube([(0.165, H + 0.020, 0.170), (0.195, H + 0.022, 0.205), (0.235, H + 0.022, 0.215),
                             (0.275, H + 0.020, 0.200)], 0.012, 7, closed=False, slot="wood"))
    size = (0.085, 0.040, 0.070)
    p.add("clutter", c.soft_box(size, 0.012, lambda q: q + c.Vector((
        0.44 + 0.008 * math.sin(q.z * 140), H + 0.020 + 0.006 * math.sin(q.x * 160) * (q.y > 0), -0.14)),
        flat=(4, 1, 4), round_=1, slot="paper"))


def break_table():
    p = c.Prop("break_table", "break_table")
    table(p)
    things(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"break_table": break_table}
