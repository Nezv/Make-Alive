"""The spinning greeting card rack (S107 batch 68): `greeting_card_rack`. 0.60 x 1.75 x 0.60 m.

A wire spinner on a four-toed base: a centre pole, four faces each with five wire pockets holding folded cards (hearts,
suns, balloons, stripes: no words) over envelopes, and a little roof sign."""
import math

import common as c
from common import kit

W, H, D = 0.60, 1.75, 0.60
HW = W / 2


def art(k, x, y, z):
    """A picture on a card face at z, centred x, y."""
    def poly(pts, slot):
        return kit.section([(x + u, y + v) for u, v in pts], z, z + 0.0012, slot=slot, bev=0, seg=1)

    def round_(u, v, r, slot):
        return kit.cyl(r, z, z + 0.0012, (x + u, y + v), "z", 12, slot=slot, bev=0)

    if k == 0:
        return [poly([(0, -0.025), (0.028, 0.004), (0.022, 0.022), (0.008, 0.022), (0, 0.010), (-0.008, 0.022),
                      (-0.022, 0.022), (-0.028, 0.004)], "plastic")]
    if k == 1:
        return [round_(0, 0.008, 0.018, "fabric"), poly([(-0.038, -0.035), (0.038, -0.035), (0.0, -0.008)], "plastic")]
    if k == 2:
        return [round_(-0.013, 0.012, 0.015, "plastic"), round_(0.015, 0.022, 0.014, "wood"),
                poly([(-0.014, -0.003), (-0.012, -0.003), (0.001, -0.040), (-0.001, -0.040)], "plastic"),
                poly([(0.014, 0.008), (0.016, 0.008), (0.001, -0.040), (-0.001, -0.040)], "plastic")]
    return [poly([(-0.042, v), (0.042, v), (0.042, v + 0.012), (-0.042, v + 0.012)], "fabric")
            for v in (-0.030, -0.004, 0.022)]


def greeting_card_rack():
    p = c.Prop("greeting_card_rack", "greeting_card_rack")
    add = lambda *q: p.add("body", *q)
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        dx, dz = math.sin(a), math.cos(a)
        add(c.tube([(0, 0.11, 0), (dx * 0.10, 0.075, dz * 0.10), (dx * 0.34, 0.022, dz * 0.34)], 0.014, 8,
                   closed=False, slot="metal"))
        add(kit.cyl(0.026, 0.0, 0.014, (dx * 0.34, dz * 0.34), "y", 12, slot="plastic", bev=0.002))
    add(kit.cyl(0.035, 0.07, 0.15, (0, 0), "y", 16, slot="metal", bev=0.004))
    add(kit.cyl(0.016, 0.11, 1.62, (0, 0), "y", 14, slot="metal", bev=0))
    for y in (0.34, 1.60):
        add(kit.cyl(0.050, y, y + 0.025, (0, 0), "y", 20, slot="plastic", bev=0.003))
    for side in range(4):
        got = []
        z = 0.150
        for x in (-0.135, 0.0, 0.135):
            got.append(kit.cyl(0.0035, 0.37, 1.59, (x, z - 0.022), "y", 6, slot="metal", bev=0))
        for y in (0.36, 1.60):
            for x in (-0.135, 0.135):
                got.append(c.tube([(0, y, 0.0), (x, y, z - 0.022)], 0.004, 5, closed=False, slot="metal"))
        for row in range(5):
            y = 0.40 + 0.238 * row
            got.append(c.tube([(-0.138, y, z - 0.022), (-0.138, y, z + 0.022), (-0.138, y + 0.045, z + 0.026),
                               (0.138, y + 0.045, z + 0.026), (0.138, y, z + 0.022), (0.138, y, z - 0.022)], 0.0032, 5,
                              closed=False, slot="metal"))
            got.append(c.box(-0.138, 0.138, y - 0.004, y, z - 0.022, z + 0.022, "metal", 0))
            for col in (0, 1):
                x = -0.068 + 0.136 * col
                h = 0.170 if (row + col + side) % 3 else 0.150
                got.append(c.box(x - 0.058, x + 0.058, y, y + h - 0.030, z - 0.016, z - 0.008, "paper", 0.0006, 1))
                got.append(c.box(x - 0.055, x + 0.055, y, y + h, z + 0.002, z + 0.008, "enamel", 0.0008, 1))
                got += art((row * 2 + col + side) % 4, x, y + h - 0.055, z + 0.008)
        for q in got:
            q.rot("Y", math.pi / 2 * side, (0, 0, 0))
        add(*got)
    add(kit.cyl(0.010, 1.62, 1.66, (0, 0), "y", 10, slot="metal", bev=0))
    for turn in (0.0, math.pi / 2):
        sign = c.box(-0.16, 0.16, 1.65, H, -0.006, 0.006, "plastic", 0.004)
        add(sign.rot("Y", turn))
    for s in (-1, 1):
        add(c.box(-0.12, 0.12, 1.675, 1.725, s * 0.006 - 0.001, s * 0.006 + 0.001, "paper", 0))
        add(c.box(s * 0.006 - 0.001, s * 0.006 + 0.001, 1.675, 1.725, -0.12, 0.12, "paper", 0))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, 1.10, 0.18)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"greeting_card_rack": greeting_card_rack}
