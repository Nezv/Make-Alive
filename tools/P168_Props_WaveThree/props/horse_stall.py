"""A horse stall (P373, batch 71), not lootable: `horse_stall`. 2.40 x 2.10 x 2.20 m, back to the wall.

Plank partitions with steel bars over them on heavy posts, a front with a fixed half and a gate swung inwards (the
way in stays open and walkable), strap hinges and a latch, straw bedding, a corner hay rack and a water bucket."""
import math
import random

import common as c
from common import kit

W, H, D = 2.40, 2.10, 2.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
POST = 0.055
PLANK_TOP, BAR_TOP = 1.30, 1.85


def post(p, x, z, top=2.05):
    p.add("body", c.box(x - POST, x + POST, 0.0, top, z - POST, z + POST, bev=0.010, seg=1))
    p.add("body", kit.lathe([(0.0, 0.066), (0.025, 0.060), (0.050, 0.0)], (x, top, z), "y", 8, slot="metal", bev=0))


def panel(p, axis, at, a, b, bars=True):
    """A partition from a to b along `axis` ("x" or "z"), standing at `at` on the other."""
    def bx(u0, u1, y0, y1, t, slot="wood", bev=0.005):
        if axis == "x":
            return c.box(u0, u1, y0, y1, at - t, at + t, slot=slot, bev=bev, seg=1)
        return c.box(at - t, at + t, y0, y1, u0, u1, slot=slot, bev=bev, seg=1)
    y = 0.05
    for i in range(7):
        p.add("body", bx(a, b, y, y + 0.170, 0.022 + 0.002 * (i % 2)))
        y += 0.178
    p.add("body", bx(a, b, PLANK_TOP, PLANK_TOP + 0.075, 0.042))
    if bars:
        p.add("body", bx(a, b, BAR_TOP, BAR_TOP + 0.050, 0.025, "metal", 0.004))
        n = int((b - a) / 0.125)
        for i in range(n):
            u = a + (b - a) * (i + 0.5) / n
            xz = (u, at) if axis == "x" else (at, u)
            p.add("body", kit.cyl(0.011, PLANK_TOP + 0.07, BAR_TOP + 0.005, xz, "y", 8, slot="metal", bev=0))


def gate(p):
    """The front's gate, open: it lies inwards along the right wall from the post at x = +1.14."""
    x, z0, z1 = 1.045, FRONT - 1.10, FRONT - 0.13
    for i in range(6):
        y = 0.10 + 0.175 * i
        p.add("body", c.box(x - 0.018, x + 0.018, y, y + 0.165, z0, z1, bev=0.004, seg=1))
    for zz in (z0 + 0.03, z1 - 0.03):
        p.add("body", c.box(x - 0.028, x + 0.028, 0.08, 1.85, zz - 0.026, zz + 0.026, slot="metal", bev=0.004, seg=1))
    for y in (1.16, 1.82):
        p.add("body", c.box(x - 0.025, x + 0.025, y, y + 0.045, z0, z1, slot="metal", bev=0.003, seg=1))
    for i in range(1, 7):
        zz = z0 + (z1 - z0) * i / 7
        p.add("body", kit.cyl(0.010, 1.19, 1.84, (x, zz), "y", 8, slot="metal", bev=0))
    for y in (0.30, 1.00):     # strap hinges
        p.add("body", c.box(x - 0.030, x - 0.018, y, y + 0.045, z1 - 0.34, z1, slot="metal", bev=0.001, seg=1))
        p.add("body", kit.cyl(0.020, y - 0.015, y + 0.060, (x + 0.02, z1 + 0.035), "y", 10, slot="metal", bev=0.002))
        p.add("body", c.box(x - 0.015, HW - 0.12, y + 0.010, y + 0.035, z1, z1 + 0.05, slot="metal", bev=0.001, seg=1))
    # the slide latch at its free end
    p.add("body", c.box(x - 0.040, x - 0.018, 1.02, 1.08, z0 + 0.02, z0 + 0.20, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(x - 0.062, x - 0.040, 1.035, 1.065, z0 + 0.05, z0 + 0.08, slot="metal", bev=0.003, seg=1))


def straw(p):
    rnd = random.Random(3)
    for _ in range(420):
        x, z = rnd.uniform(-1.02, 0.95), rnd.uniform(BACK + 0.14, FRONT - 0.16)
        y = rnd.uniform(0.002, 0.030)
        s = c.box(-0.09, 0.09, 0.0, 0.006, -0.004, 0.004, slot="paper", bev=0)
        p.add("body", s.rot("Y", rnd.uniform(0, 6.3)).rot("Z", rnd.uniform(-0.12, 0.12)).move(x, y + 0.012, z))


def fittings(p):
    # hay rack in the back left corner: a slatted basket holding straw
    x0, x1, zb = -1.02, -0.32, BACK + 0.06
    for y, z in ((1.42, zb + 0.34), (0.92, zb + 0.06), (1.42, zb + 0.01)):
        p.add("body", kit.cyl(0.014, x0, x1, (y, z), "x", 8, slot="metal", bev=0))
    for i in range(8):
        x = x0 + 0.02 + (x1 - x0 - 0.04) * i / 7
        p.add("body", c.tube([(x, 0.92, zb + 0.06), (x, 1.42, zb + 0.34)], 0.008, 6, closed=False, slot="metal"))
    rnd = random.Random(5)
    for _ in range(170):
        x, t = rnd.uniform(x0 + 0.08, x1 - 0.08), rnd.random()
        s = c.box(-0.10, 0.10, -0.003, 0.003, -0.004, 0.004, slot="paper", bev=0)
        s.rot("Z", rnd.uniform(-0.7, 0.7)).rot("Y", rnd.uniform(-0.8, 0.8))
        p.add("body", s.move(x, 1.05 + 0.40 * t, zb + 0.05 + 0.24 * t * rnd.random()))
    # water bucket on a hook
    at = (0.62, 0.62, BACK + 0.21)
    p.add("body", kit.lathe([(0.0, 0.125), (0.27, 0.160), (0.285, 0.170), (0.285, 0.150), (0.03, 0.115)],
                            at, "y", 18, slot="plastic", bev=0))
    p.add("body", c.tube([(at[0] - 0.165, 0.89, at[2]), (at[0], 1.02, BACK + 0.07), (at[0] + 0.165, 0.89, at[2])],
                         0.006, 6, closed=False, slot="metal"))
    p.add("body", c.box(at[0] - 0.02, at[0] + 0.02, 0.99, 1.05, BACK + 0.04, BACK + 0.08, slot="metal", bev=0.002))


def horse_stall():
    p = c.Prop("horse_stall", "horse_stall")
    xs, zb, zf = HW - 0.066, BACK + 0.066, FRONT - 0.066
    for x in (-xs, xs):
        for z in (zb, zf):
            post(p, x, z)
    post(p, 0.0, zf)
    for x in (-xs, xs):
        panel(p, "z", x, zb + POST, zf - POST)
    panel(p, "x", zb, -xs + POST, xs - POST, bars=False)
    panel(p, "x", zf, -xs + POST, -POST)
    # a name board, blank, on the fixed half
    p.add("body", c.box(-0.75, -0.40, 1.08, 1.22, zf + 0.022, zf + 0.040, slot="enamel", bev=0.003, seg=1))
    gate(p)
    straw(p)
    fittings(p)
    p.anchors["front"] = (0.55, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.55, 1.0, FRONT)
    p.col = [(-HW, -HW + 0.13, 0.0, H, BACK, FRONT), (HW - 0.13, HW, 0.0, H, BACK, FRONT),
             (-HW, HW, 0.0, 1.40, BACK, BACK + 0.13), (-HW, 0.055, 0.0, 1.90, FRONT - 0.12, FRONT),
             (1.01, 1.08, 0.0, 1.85, FRONT - 1.10, FRONT - 0.13)]
    return p


BUILDERS = {"horse_stall": horse_stall}
