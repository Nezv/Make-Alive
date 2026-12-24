"""The handbag display shelving (S107 batch 68): `handbag_shelf`. 1.20 x 1.75 x 0.36 m.

An open wooden unit with side panels, plinth, cornice and three glass-dark shelf boards, each holding handbags of
different make: framed bags with top handles, totes with two straps, and flap satchels with a buckle."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.75, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.12, 0.54, 0.96, 1.38)


def shell(cx, y, w_bot, w_top, h, d_bot, d_top, slot, z=0.01):
    """A bag's body: rounded rings, bulging in the middle."""
    rings = []
    for t, k in ((0.0, 0.92), (0.06, 1.0), (0.35, 1.06), (0.70, 1.02), (0.94, 0.98), (1.0, 0.90)):
        w = (w_bot + (w_top - w_bot) * t) * k / 2
        d = (d_bot + (d_top - d_bot) * t) * k / 2
        o = kit.fillet(kit.rrect(2 * w, 2 * d, min(d * 0.8, 0.035), cx, z), quarter=4)
        rings.append([(v.x, y + h * t, v.y) for v in o])
    return c.loft(rings, slot)


def arch(cx, y, z, half, rise, r, slot):
    return c.tube([(cx - half * math.cos(math.pi * i / 14), y + rise * math.sin(math.pi * i / 14) ** 0.8, z)
                   for i in range(15)], r, 7, closed=False, slot=slot)


def tote(cx, y, slot, trim):
    got = [shell(cx, y, 0.24, 0.30, 0.24, 0.12, 0.09, slot)]
    for z in (-0.02, 0.04):
        got.append(arch(cx, y + 0.215, z, 0.068, 0.135, 0.0075, trim))
        for s in (-1, 1):
            got.append(c.box(cx + s * 0.068 - 0.014, cx + s * 0.068 + 0.014, y + 0.165, y + 0.230,
                             z + 0.030 if z > 0 else z - 0.034, z + 0.040 if z > 0 else z - 0.028, trim, 0.003, 1))
    got.append(c.box(cx - 0.012, cx + 0.012, y + 0.135, y + 0.170, 0.066, 0.072, "metal", 0.004))
    return got


def framed(cx, y, slot, trim):
    got = [shell(cx, y, 0.28, 0.22, 0.19, 0.14, 0.05, slot)]
    got.append(c.box(cx - 0.108, cx + 0.108, y + 0.180, y + 0.198, -0.014, 0.034, "metal", 0.006))
    for s in (-1, 1):
        got.append(kit.cyl(0.008, y + 0.196, y + 0.214, (cx + s * 0.012, 0.01), "y", 8, slot="metal", bev=0.002))
    got.append(arch(cx, y + 0.19, -0.012, 0.070, 0.085, 0.008, trim))
    return got


def satchel(cx, y, slot, trim):
    got = [shell(cx, y, 0.29, 0.27, 0.19, 0.10, 0.085, slot)]
    flap = [(cx - 0.140, y + 0.195), (cx + 0.140, y + 0.195), (cx + 0.138, y + 0.105, 0.030),
            (cx, y + 0.075, 0.05), (cx - 0.138, y + 0.105, 0.030)]
    got.append(kit.section(flap, 0.058, 0.072, slot=trim, bev=0.003, seg=1))
    got.append(c.box(cx - 0.140, cx + 0.140, y + 0.185, y + 0.200, -0.040, 0.070, trim, 0.005))
    got.append(c.box(cx - 0.014, cx + 0.014, y + 0.070, y + 0.135, 0.072, 0.077, trim, 0.002, 1))
    got.append(c.frame_loft(cx - 0.020, cx + 0.020, y + 0.085, y + 0.115,
                            [(0.0, 0.076), (0.0, 0.083), (0.005, 0.083), (0.005, 0.076)], "metal"))
    got.append(arch(cx, y + 0.19, 0.0, 0.060, 0.065, 0.009, trim))
    return got


def handbag_shelf():
    p = c.Prop("handbag_shelf", "handbag_shelf")
    add = lambda *q: p.add("body", *q)
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.035), s * HW))
        add(c.box(x0, x1, 0.0, H - 0.05, BACK, FRONT - 0.02, "wood", 0.005))
    add(c.box(-HW + 0.035, HW - 0.035, 0.08, H - 0.05, BACK, BACK + 0.015, "enamel", 0.001, 1))
    add(c.box(-HW + 0.035, HW - 0.035, 0.0, 0.08, BACK + 0.02, FRONT - 0.05, "plastic", 0.003))
    add(c.plan_loft(HW, BACK, FRONT, [(0.020, H - 0.06), (0.020, H - 0.045), (0.0, H - 0.025), (0.0, H)], "wood"))
    for i, y in enumerate(LEVELS):
        add(c.box(-HW + 0.035, HW - 0.035, y - 0.030, y, BACK + 0.015, FRONT - 0.025, "wood", 0.004))
        add(c.box(-HW + 0.035, HW - 0.035, y - 0.024, y - 0.006, FRONT - 0.025, FRONT - 0.018, "metal", 0.002, 1))
    looks = (((tote, "wood", "plastic"), (satchel, "plastic", "plastic"), (tote, "fabric", "wood")),
             ((framed, "plastic", "plastic"), (tote, "paper", "wood"), (satchel, "wood", "wood")),
             ((satchel, "fabric", "plastic"), (framed, "enamel", "wood"), (tote, "plastic", "plastic")),
             ((framed, "wood", "wood"), (satchel, "paper", "fabric"), (framed, "fabric", "plastic")))
    for n, (y, row) in enumerate(zip(LEVELS, looks)):
        for i, (make, slot, trim) in enumerate(row):
            cx = -0.37 + 0.37 * i + 0.012 * math.sin(n * 3 + i * 5)
            got = make(cx, y, slot, trim)
            for q in got:
                q.rot("Y", 0.16 * math.sin(n * 2 + i * 3 + 1), (cx, y, 0.01))
            add(*got)
            add(c.box(cx + 0.11, cx + 0.16, y - 0.026, y - 0.002, FRONT - 0.018, FRONT - 0.016, "enamel", 0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"handbag_shelf": handbag_shelf}
