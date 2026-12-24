"""The hunting clothes rack (batch 66), not lootable: `hunting_clothes_rack`. 1.50 x 1.82 x 0.62 m.

A shop fixture against the wall: a black pipe stand with a wooden shelf of folded caps on top, two camouflage jackets
and a safety vest hung face out, more jackets and trousers edge on beside them, and a base shelf with two pairs of
boots."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 1.50, 1.82, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BAR_Y = 1.530


def stand(p):
    for sx in (-1, 1):
        x = sx * 0.720
        for z in (BACK + 0.030, 0.080):
            g.cyl(p, "y", 0.012, 1.640 if z > 0 else 1.680, (x, z), 0.018, "plastic", 12)
            g.cyl(p, "y", 0.0, 0.016, (x, z), 0.030, "metal", 12)
        g.bar(p, [(x, 1.640, 0.080), (x, 1.640, BACK + 0.030)], 0.018, "plastic", 0, 10)
    g.bar(p, [(-0.720, BAR_Y, 0.080), (0.720, BAR_Y, 0.080)], 0.015, "metal", 0, 12)
    g.box(p, -HW, HW, 1.678, 1.705, BACK, 0.020, "wood", 0.004, 2)
    g.box(p, -0.735, 0.735, 0.190, 0.215, BACK + 0.020, 0.260, "wood", 0.004, 2)
    for sx in (-1, 1):
        g.bar(p, [(sx * 0.720, 0.180, BACK + 0.030), (sx * 0.720, 0.180, 0.250), (sx * 0.720, 0.012, 0.250)], 0.018,
              "plastic", 0.03, 10)


def hanger(p, cx, z, y, half, turn=0.0):
    parts = [c.tube([(cx - half, y - 0.050, z), (cx, y, z), (cx + half, y - 0.050, z)], 0.008, 6, closed=False, slot="wood"),
             c.tube([(cx, y, z), (cx, BAR_Y + 0.016, z), (cx, BAR_Y + 0.030, z + 0.016), (cx, BAR_Y + 0.016, z + 0.030)],
                    0.004, 6, closed=False, slot="metal")]
    for q in parts:
        p.add("body", q.rot("Y", turn, (cx, 0, z)))


def camo(p, cx, z, pts):
    """Flat blotches on a garment's face: (x, y, size, slot)."""
    shape = [(-1.0, -0.2), (-0.45, -0.75), (0.15, -0.35), (0.85, -0.55), (1.0, 0.15), (0.35, 0.35), (0.20, 0.80), (-0.55, 0.45)]
    for i, (x, y, s, slot) in enumerate(pts):
        a = i * 1.9
        out = [(cx + x + s * (u * math.cos(a) - v * math.sin(a)), y + s * 0.75 * (u * math.sin(a) + v * math.cos(a)))
               for u, v in shape]
        p.add("body", kit.section(out, z - 0.001, z + 0.0012 + 0.0001 * (i % 4), slot=slot, bev=0))


def jacket(p, cx, z, slot, spots, vest=False):
    top = 1.445
    o = [(-0.075, top), (0.0, top - 0.060), (0.075, top), (0.215, top - 0.055)]
    if vest:
        o += [(0.160, top - 0.110), (0.150, top - 0.270), (0.200, top - 0.320), (0.205, 0.780), (-0.205, 0.780),
              (-0.200, top - 0.320), (-0.150, top - 0.270), (-0.160, top - 0.110)]
    else:
        o += [(0.262, top - 0.130), (0.305, 0.820), (0.215, 0.800), (0.178, top - 0.280), (0.205, 0.700), (-0.205, 0.700),
              (-0.178, top - 0.280), (-0.215, 0.800), (-0.305, 0.820), (-0.262, top - 0.130)]
    o.append((-0.215, top - 0.055))
    outline = [(cx + a, b) for a, b in o]
    p.add("body", kit.section(outline, z - 0.035, z + 0.035, slot=slot, bev=0.016, seg=2))
    front = z + 0.035
    hanger(p, cx, z, top + 0.028, 0.160)
    low = 0.780 if vest else 0.700
    g.box(p, cx - 0.006, cx + 0.006, low + 0.020, top - 0.075, front, front + 0.006, "plastic", 0.002)      # zipper
    g.box(p, cx - 0.008, cx + 0.008, top - 0.100, top - 0.072, front + 0.005, front + 0.010, "metal", 0.001)
    for s in (-1, 1):           # collar and pockets with flaps
        collar = [(cx + s * 0.012, top - 0.064), (cx + s * 0.082, top + 0.006), (cx + s * 0.120, top - 0.045),
                  (cx + s * 0.050, top - 0.100)]
        p.add("body", kit.section(collar, front - 0.004, front + 0.014, slot="wood" if not vest else "plastic", bev=0.004))
        for y, ph in ((low + 0.070, 0.150), (top - 0.300, 0.085)):
            x = cx + s * 0.096
            g.box(p, x - 0.062, x + 0.062, y, y + ph, front - 0.002, front + 0.012, slot, 0.006, 2)
            g.box(p, x - 0.065, x + 0.065, y + ph - 0.030, y + ph + 0.006, front + 0.010, front + 0.019, slot, 0.003)
            g.cyl(p, "z", front + 0.018, front + 0.023, (x, y + ph - 0.015), 0.007, "plastic", 8)
    if vest:
        for y in (low + 0.050, low + 0.260):
            g.box(p, cx - 0.200, cx + 0.200, y - 0.014, y + 0.014, front + 0.019, front + 0.022, "enamel", 0.001)
    else:
        for s in (-1, 1):
            g.box(p, cx + s * 0.262 - 0.046, cx + s * 0.262 + 0.046, 0.820, 0.870, front - 0.004, front + 0.004, "wood", 0.003)
        camo(p, cx, front + 0.001, spots)


def side_clothes(p):
    """Garments edge on at the two ends: their shoulders and sleeves run front to back."""
    for x, slot, hem, kind in ((-0.660, "fabric", 0.700, 0), (-0.585, "wood", 0.760, 0), (0.585, "fabric", 0.480, 1),
                               (0.660, "plastic", 0.720, 0)):
        def shape(q, x=x, hem=hem):
            t = (q.y + 0.375) / 0.75
            return c.Vector((q.x * (0.6 + 0.4 * t) + x, q.y * (1.420 - hem) / 0.75 + (1.420 + hem) / 2,
                             q.z * (0.86 + 0.14 * t) + 0.075 + 0.008 * math.sin(q.y * 30 + x * 50)))

        if kind == 0:
            p.add("body", c.soft_box((0.062, 0.750, 0.360), 0.028, shape, flat=(1, 8, 4), round_=2, slot=slot))
            for s in (-1, 1):
                g.bar(p, [(x, 1.385, 0.075 + s * 0.170), (x, 1.130, 0.075 + s * 0.198), (x, 0.860, 0.075 + s * 0.190)],
                      0.034, slot, 0.1, 8)
        else:                     # folded trousers over the hanger's bar
            for dx in (-0.022, 0.022):
                g.box(p, x + dx - 0.020, x + dx + 0.020, 0.700, 1.390, -0.060, 0.210, slot, 0.014, 2)
        hanger(p, x, 0.075, 1.450, 0.160, math.pi / 2)


def boots(p, x, slot):
    for dx in (-0.070, 0.070):
        bx = x + dx
        side = [(-0.050, 0.215), (0.230, 0.215), (0.240, 0.260, 0.03), (0.180, 0.305, 0.05), (0.080, 0.330, 0.04),
                (0.060, 0.455, 0.015), (-0.055, 0.455, 0.015)]
        p.add("body", kit.prism([(z, y, *r) for z, y, *r in side], bx - 0.055, bx + 0.055, slot=slot, bev=0.020, seg=2))
        g.box(p, bx - 0.060, bx + 0.060, 0.215, 0.244, -0.058, 0.246, "plastic", 0.007, 2)
        g.box(p, bx - 0.048, bx + 0.048, 0.446, 0.462, -0.048, 0.052, "plastic", 0.007)
        for i in range(4):
            y, z = 0.345 + 0.028 * i, 0.0665 - 0.002 * i
            g.bar(p, [(bx - 0.028, y, z), (bx + 0.028, y + 0.016, z)], 0.0035, "paper", 0, 4)


def hats(p):
    for x, slot in ((-0.520, "fabric"), (-0.250, "wood"), (0.050, "enamel")):
        p.add("body", kit.lathe([(1.705, 0.100), (1.735, 0.096), (1.765, 0.078), (1.790, 0.040), (1.796, 0.0)],
                                (x, 0, -0.160), "y", 20, slot=slot, bev=0))
        g.cyl(p, "y", 1.793, 1.804, (x, -0.160), 0.010, "plastic", 8)
        peak = [(x - 0.075, -0.090), (x + 0.075, -0.090), (x + 0.062, -0.035), (x + 0.030, -0.008), (x - 0.030, -0.008),
                (x - 0.062, -0.035)]
        p.add("body", kit.plan(peak, 1.706, 1.716, slot=slot, bev=0.003))
    for i in range(3):
        g.box(p, 0.300, 0.620, 1.705 + 0.037 * i, 1.705 + 0.037 * i + 0.035, -0.280, -0.030, ("fabric", "wood", "fabric")[i],
              0.014, 2)


SPOTS = [(-0.110, 1.300, 0.060, "wood"), (0.100, 1.335, 0.045, "plastic"), (0.090, 1.200, 0.070, "paper"),
         (-0.080, 1.070, 0.065, "plastic"), (0.075, 1.000, 0.060, "wood"), (-0.115, 0.960, 0.045, "paper"),
         (0.040, 0.830, 0.070, "plastic"), (-0.060, 0.760, 0.050, "wood"), (-0.250, 1.200, 0.032, "plastic"),
         (0.250, 1.130, 0.032, "wood"), (0.265, 0.950, 0.028, "plastic"), (-0.262, 0.970, 0.030, "wood"),
         (-0.050, 1.210, 0.045, "wood"), (0.130, 0.790, 0.040, "paper")]


def hunting_clothes_rack():
    p = c.Prop("hunting_clothes_rack", "hunting_clothes_rack")
    stand(p)
    jacket(p, -0.255, 0.170, "fabric", SPOTS)
    jacket(p, 0.255, 0.075, "enamel", [], vest=True)
    jacket(p, 0.050, -0.040, "wood", [(x, y, s, "fabric" if t == "wood" else t) for x, y, s, t in SPOTS])
    side_clothes(p)
    boots(p, -0.400, "wood")
    boots(p, 0.250, "fabric")
    hats(p)
    return g.finish(p, W, H, D, 1.10)


BUILDERS = {"hunting_clothes_rack": hunting_clothes_rack}
