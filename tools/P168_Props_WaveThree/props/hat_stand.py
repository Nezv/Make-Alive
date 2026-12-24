"""The shop hat stand (S107 batch 68): `hat_stand`. 0.78 x 1.83 x 0.78 m.

A steel pole on a weighted round base, two tiers of four curved arms ending in pegs with head discs, one top peg; on
them brimmed felt hats with bands, baseball caps with peaks and knitted beanies with a bobble."""
import math

import common as c
from common import kit

W, H, D = 0.78, 1.83, 0.78
HW = W / 2


def fedora(x, y, z, slot, band):
    brim = kit.lathe([(0.012, 0.100), (0.0, 0.135), (0.012, 0.142), (0.010, 0.133), (0.018, 0.100)], (x, y, z), "y",
                     28, closed=True, slot=slot, bev=0)
    crown = kit.lathe([(0.014, 0.090), (0.075, 0.084), (0.110, 0.072), (0.118, 0.050), (0.100, 0.0)], (x, y, z), "y",
                      28, slot=slot, bev=0)
    return [brim, crown, kit.lathe([(0.018, 0.0915), (0.045, 0.0885)], (x, y, z), "y", 28, slot=band, bev=0)]


def beanie(x, y, z, slot):
    got = [kit.lathe([(0.0, 0.092), (0.035, 0.096), (0.038, 0.088), (0.090, 0.080), (0.125, 0.055), (0.142, 0.0)],
                     (x, y, z), "y", 24, slot=slot, bev=0),
           kit.lathe([(0.138, 0.0), (0.146, 0.026), (0.164, 0.030), (0.180, 0.018), (0.184, 0.0)], (x, y, z), "y", 14,
                     slot="paper" if slot != "paper" else "plastic", bev=0)]
    for i in range(24):
        a = 2 * math.pi * i / 24
        got.append(c.tube([(x + 0.0965 * math.cos(a), y + 0.003, z + 0.0965 * math.sin(a)),
                           (x + 0.0970 * math.cos(a), y + 0.034, z + 0.0970 * math.sin(a))], 0.0028, 4,
                          closed=False, slot=slot))
    return got


def cap(x, y, z, slot, heading):
    got = [kit.lathe([(0.0, 0.090), (0.040, 0.087), (0.075, 0.068), (0.095, 0.035), (0.100, 0.0)], (x, y, z), "y", 24,
                     slot=slot, bev=0),
           kit.lathe([(0.098, 0.0), (0.100, 0.012), (0.108, 0.008), (0.110, 0.0)], (x, y, z), "y", 10, slot=slot, bev=0)]
    pts = [(x + 0.082 * math.cos(a), z + 0.082 * math.sin(a)) for a in [math.radians(40 + 100 * i / 6) for i in range(7)]]
    pts = pts[::-1] + [(x + 0.070 * math.cos(math.radians(35)), z + 0.125),
                       (x, z + 0.168), (x - 0.070 * math.cos(math.radians(35)), z + 0.125)]
    peak = kit.plan(pts, y + 0.004, y + 0.013, slot=slot, bev=0.002, seg=1)
    for q in got + [peak]:
        q.rot("Y", heading, (x, y, z))
    return got + [peak]


def hat_stand():
    p = c.Prop("hat_stand", "hat_stand")
    add = lambda *q: p.add("body", *q)
    add(kit.lathe([(0.0, 0.235), (0.018, 0.240), (0.035, 0.200), (0.060, 0.045), (0.110, 0.030)], (0, 0, 0), "y", 36,
                  slot="metal", bev=0))
    add(kit.cyl(0.019, 0.10, 1.68, (0, 0), "y", 16, slot="metal", bev=0))
    hats = []
    for y, reach, turn in ((1.05, 0.22, 0.0), (1.42, 0.20, math.pi / 4)):
        add(kit.cyl(0.028, y - 0.090, y - 0.020, (0, 0), "y", 16, slot="plastic", bev=0.003))
        for i in range(4):
            a = turn + math.pi / 2 * i
            dx, dz = math.sin(a), math.cos(a)
            tip = (dx * reach, y + 0.02, dz * reach)
            add(c.tube([(dx * 0.02, y - 0.06, dz * 0.02), (dx * reach * 0.55, y - 0.05, dz * reach * 0.55),
                        (dx * reach * 0.90, y - 0.02, dz * reach * 0.90), tip], 0.010, 8, closed=False, slot="metal"))
            add(kit.lathe([(0.0, 0.012), (0.010, 0.045), (0.022, 0.040), (0.030, 0.0)], tip, "y", 14, slot="wood",
                          bev=0))
            hats.append((tip, a))
    add(kit.lathe([(1.68, 0.020), (1.70, 0.050), (1.715, 0.045), (1.72, 0.0)], (0, 0, 0), "y", 16, slot="wood", bev=0))
    kinds = ["f", "c", "b", "f", "c", None, "f", "b"]
    looks = ["wood", "plastic", "fabric", "plastic", "fabric", None, "fabric", "enamel"]
    for (tip, a), kind, slot in zip(hats, kinds, looks):
        x, y, z = tip
        if kind == "f":
            add(*fedora(x, y - 0.050, z, slot, "enamel" if slot == "plastic" else "plastic"))
        elif kind == "c":
            add(*cap(x, y - 0.040, z, slot, a))
        elif kind == "b":
            add(*beanie(x, y - 0.075, z, slot))
    add(*fedora(0.0, 1.700, 0.0, "paper", "plastic"))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, 1.20, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"hat_stand": hat_stand}
