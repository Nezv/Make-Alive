"""A compact farm tractor (P373, batch 71), not lootable: `tractor`. 1.90 x 2.45 x 3.30 m, the nose to the front.

Big lugged rear tyres and smaller ribbed front ones on dished rims, a tapered bonnet with a slotted grille and
lamps, the engine block and exhaust stack, mudguards, a sprung seat, steering wheel and levers, a roll bar with a
canopy, footplates, a drawbar and rear linkage."""
import math

import common as c
from common import kit

W, H, D = 1.90, 2.45, 3.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RZ, RR, RW = -0.85, 0.74, 0.36      # rear axle z, radius, tyre width
FZ, FR, FW = 1.15, 0.42, 0.22


def wheel(p, x, z, r, w, lugs):
    s = 1 if x > 0 else -1
    at = (x, r, z)
    ri = r * 0.60
    h = w / 2
    p.add("body", kit.lathe([(-h * 0.80, ri), (-h, ri + 0.05), (-h, r - 0.09), (-h * 0.72, r - 0.035),
                             (h * 0.72, r - 0.035), (h, r - 0.09), (h, ri + 0.05), (h * 0.80, ri)],
                            at, "x", 24, closed=True, slot="plastic", bev=0))
    if lugs:
        n = 16
        for i in range(n):
            for side in (-1, 1):
                a = 2 * math.pi * (i + (0.5 if side > 0 else 0.0)) / n
                lug = c.box(-h * 0.52, h * 0.52, r - 0.045, r, -0.030, 0.030, slot="plastic", bev=0)
                lug.rot("Y", side * 0.55).move(side * h * 0.45, 0, 0)
                p.add("body", lug.rot_x(a).move(x, r, z))
    else:
        for u in (-h * 0.45, 0.0, h * 0.45):
            p.add("body", kit.lathe([(u - 0.016, r - 0.040), (u - 0.008, r), (u + 0.008, r), (u + 0.016, r - 0.040)],
                                    at, "x", 24, slot="plastic", bev=0))
    # the dished rim and hub, outer face towards s
    p.add("body", kit.lathe([(-h * 0.7, ri + 0.012), (h * 0.7, ri + 0.012), (h * 0.7, ri - 0.03),
                             (-h * 0.7, ri - 0.03)], at, "x", 24, closed=True, slot="enamel", bev=0.003))
    p.add("body", kit.lathe(sorted([(s * h * 0.55, ri - 0.02), (s * h * 0.15, ri * 0.55), (s * h * 0.15, 0.0)]),
                            at, "x", 24, slot="enamel", bev=0))
    a, b = sorted((s * h * 0.1, s * h * 0.62))
    p.add("body", kit.cyl(r * 0.16, a, b, (r, z), "x", 16, slot="metal", bev=0.006))
    a, b = sorted((s * h * 0.62, s * h * 0.78))
    p.add("body", kit.cyl(r * 0.07, a, b, (r, z), "x", 10, slot="metal", bev=0.004))
    for i in range(8):
        t = 2 * math.pi * i / 8
        a, b = sorted((s * h * 0.15, s * h * 0.30))
        p.add("body", kit.cyl(0.014, a, b, (r + r * 0.28 * math.cos(t), z + r * 0.28 * math.sin(t)), "x", 6,
                              slot="metal", bev=0))


def chassis(p):
    # transmission, engine and axles
    p.add("body", c.box(-0.19, 0.19, 0.42, 0.88, RZ - 0.25, 0.10, slot="metal", bev=0.050, seg=2))
    p.add("body", c.box(-0.17, 0.17, 0.46, 0.86, 0.10, 0.95, slot="metal", bev=0.025, seg=1))
    for i in range(6):
        z = 0.20 + 0.11 * i
        for s in (-1, 1):
            p.add("body", c.box(s * 0.17 - 0.012, s * 0.17 + 0.012, 0.56, 0.84, z, z + 0.05, slot="metal",
                                bev=0.008, seg=1))
    for s in (-1, 1):
        p.add("body", kit.cyl(0.045, 0.62, 0.90, (s * 0.20, 0.55), "y", 10, slot="plastic", bev=0.004))
    p.add("body", kit.cyl(0.11, -0.78, 0.78, (RR, RZ), "x", 16, slot="metal", bev=0.010))
    p.add("body", c.box(-0.62, 0.62, FR - 0.055, FR + 0.055, FZ - 0.06, FZ + 0.06, slot="metal", bev=0.015, seg=1))
    p.add("body", c.box(-0.09, 0.09, FR, 0.62, FZ - 0.09, FZ + 0.09, slot="metal", bev=0.015, seg=1))
    p.add("body", c.box(-0.20, 0.20, 0.42, 0.62, FZ + 0.12, FRONT - 0.06, slot="plastic", bev=0.020, seg=1))  # weight
    for i in range(3):
        x = -0.12 + 0.12 * i
        p.add("body", c.box(x - 0.008, x + 0.008, 0.415, 0.625, FRONT - 0.075, FRONT - 0.045, slot="metal", bev=0))


def bonnet(p):
    def ring(z, hw, top, bot=0.87):
        return [(-hw, bot, z), (hw, bot, z), (hw, top - 0.09, z), (hw - 0.035, top - 0.030, z),
                (hw - 0.10, top, z), (-hw + 0.10, top, z), (-hw + 0.035, top - 0.030, z), (-hw, top - 0.09, z)]
    p.add("body", c.loft([ring(0.12, 0.30, 1.38), ring(0.90, 0.28, 1.31), ring(1.40, 0.255, 1.24),
                          ring(1.48, 0.235, 1.19)], "enamel", 0.008, 2))
    p.add("body", c.box(-0.19, 0.19, 0.91, 1.13, 1.478, 1.492, slot="plastic", bev=0.004, seg=1))
    for i in range(7):
        y = 0.93 + 0.028 * i
        p.add("body", c.box(-0.175, 0.175, y, y + 0.012, 1.49, 1.502, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        # side louvres and lamps
        for i in range(6):
            z = 0.75 + 0.07 * i
            p.add("body", c.box(s * 0.270 - 0.012, s * 0.270 + 0.012, 0.93, 1.13, z, z + 0.025, slot="plastic",
                                bev=0.003, seg=1))
        p.add("body", kit.cyl(0.062, 1.30, 1.40, (s * 0.34, 1.11), "z", 16, slot="metal", bev=0.012))
        p.add("body", kit.cyl(0.048, 1.398, 1.412, (s * 0.34, 1.11), "z", 16, slot="enamel", bev=0.003))
        p.add("body", c.box(s * 0.30 - 0.05, s * 0.30 + 0.05, 1.095, 1.125, 1.30, 1.34, slot="metal", bev=0.003))
    # filler cap, exhaust stack
    p.add("body", kit.cyl(0.045, 1.31, 1.375, (0.0, 0.75), "y", 14, slot="metal", bev=0.008))
    p.add("body", kit.cyl(0.040, 0.95, 1.45, (-0.20, 0.42), "y", 14, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.075, 1.42, 1.86, (-0.20, 0.42), "y", 18, slot="metal", bev=0.020))
    p.add("body", kit.cyl(0.042, 1.85, 2.08, (-0.20, 0.42), "y", 14, slot="metal", bev=0.003))
    flap = kit.cyl(0.052, 2.085, 2.100, (-0.20, 0.42), "y", 14, slot="plastic", bev=0.002)
    p.add("body", flap.rot_x(-0.35, (-0.20, 2.085, 0.37)))


def cab(p):
    # the dash behind the bonnet
    p.add("body", c.box(-0.29, 0.29, 0.87, 1.36, -0.04, 0.13, slot="enamel", bev=0.030, seg=2))
    for x, r in ((-0.10, 0.055), (0.06, 0.040), (0.17, 0.028)):
        p.add("body", kit.cyl(r, -0.055, -0.035, (x, 1.26), "z", 16, slot="metal", bev=0.004))
        p.add("body", kit.cyl(r * 0.78, -0.058, -0.054, (x, 1.26), "z", 16, slot="paper", bev=0))
    # steering column and wheel
    p.add("body", c.tube([(0.0, 1.20, -0.03), (0.0, 1.46, -0.30)], 0.028, 10, closed=False, slot="metal"))
    centre, tilt = c.Vector((0.0, 1.47, -0.31)), math.radians(45)
    u, v = c.Vector((1, 0, 0)), c.Vector((0, math.cos(tilt), math.sin(tilt)))
    ring = [centre + (u * math.cos(2 * math.pi * i / 16) + v * math.sin(2 * math.pi * i / 16)) * 0.19
            for i in range(16)]
    p.add("body", c.tube(ring, 0.017, 8, slot="plastic"))
    for i in (1, 6, 11):
        p.add("body", c.tube([centre, ring[i]], 0.010, 6, closed=False, slot="metal"))
    # seat on its spring
    p.add("body", kit.cyl(0.07, 0.86, 1.02, (0.0, -0.74), "y", 14, slot="metal", bev=0.006))
    for i in range(4):
        p.add("body", kit.cyl(0.085, 0.89 + 0.033 * i, 0.902 + 0.033 * i, (0.0, -0.74), "y", 14, slot="plastic", bev=0))
    p.add("body", c.soft_box((0.46, 0.09, 0.40), 0.035, lambda q: q + c.Vector((0, 1.065, -0.74)), flat=(3, 1, 3),
                             round_=2, slot="fabric"))
    back = c.soft_box((0.44, 0.34, 0.08), 0.030, lambda q: q + c.Vector((0, 1.27, -0.96)), flat=(3, 3, 1), round_=1)
    p.add("body", back.rot_x(-0.15, (0, 1.10, -0.95)))
    for x, z, t in ((0.26, -0.50, 1.38), (0.32, -0.62, 1.30), (-0.27, -0.55, 1.34)):
        p.add("body", c.tube([(x, 0.80, z + 0.10), (x, t, z - 0.02)], 0.012, 8, closed=False, slot="metal"))
        p.add("body", kit.lathe([(-0.030, 0.0), (-0.018, 0.026), (0.015, 0.028), (0.032, 0.0)], (x, t, z - 0.02),
                                "y", 10, slot="plastic", bev=0))
    for s in (-1, 1):
        # footplates and steps
        p.add("body", c.box(s * 0.36 - 0.17, s * 0.36 + 0.17, 0.66, 0.69, -0.45, 0.15, slot="metal", bev=0.006, seg=1))
        for i in range(7):
            z = -0.40 + 0.075 * i
            p.add("body", c.box(s * 0.36 - 0.15, s * 0.36 + 0.15, 0.69, 0.697, z, z + 0.02, slot="plastic", bev=0))
        p.add("body", c.box(s * 0.56 - 0.09, s * 0.56 + 0.09, 0.40, 0.425, -0.26, -0.04, slot="metal", bev=0.004, seg=1))
        for z in (-0.25, -0.05):
            p.add("body", c.box(s * 0.50 - 0.012, s * 0.50 + 0.012, 0.41, 0.67, z - 0.012, z + 0.012, slot="metal", bev=0))
        # mudguard: a curved shell over the rear tyre, with the flat inner side
        arc = [(RZ + 0.85 * math.cos(math.radians(a)), RR + 0.85 * math.sin(math.radians(a))) for a in range(28, 154, 25)]
        p.add("body", kit.sweep(arc, 0.40, 0.030, x=s * 0.72, r=0.010, slot="enamel", bev=0.003, seg=1))
        side = [(RZ + 0.62, 0.80)] + arc[:4] + [(RZ - 0.55, 1.25)]
        p.add("body", kit.prism(side, s * 0.515, s * 0.535, slot="enamel", bev=0.004, seg=1))
        p.add("body", c.box(s * 0.82 - 0.06, s * 0.82 + 0.06, 1.55, 1.63, RZ - 0.55, RZ - 0.50, slot="plastic",
                            bev=0.012, seg=1))  # tail lamp
        # the roll bar's posts
        p.add("body", c.box(s * 0.46 - 0.030, s * 0.46 + 0.030, 0.80, 2.34, -1.19, -1.13, slot="metal", bev=0.012, seg=2))
        p.add("body", c.tube([(s * 0.46, 1.75, -1.16), (s * 0.46, 2.34, -0.35)], 0.022, 10, closed=False, slot="metal"))
    p.add("body", c.box(-0.49, 0.49, 2.30, 2.36, -1.19, -1.13, slot="metal", bev=0.012, seg=2))
    p.add("body", c.soft_box((1.16, 0.09, 1.20), 0.035, lambda q: q + c.Vector((0, 2.405 - 0.10 * q.x * q.x, -0.72)),
                             flat=(6, 1, 1), round_=2, slot="enamel"))


def rear(p):
    for s in (-1, 1):
        p.add("body", c.tube([(s * 0.30, 0.62, RZ - 0.10), (s * 0.36, 0.50, BACK + 0.08)], 0.028, 8, closed=False,
                             slot="metal"))
        p.add("body", c.tube([(s * 0.24, 0.95, RZ - 0.20), (s * 0.34, 0.54, -1.45)], 0.018, 8, closed=False,
                             slot="metal"))
        p.add("body", kit.cyl(0.045, s * 0.36 - 0.02, s * 0.36 + 0.02, (0.50, BACK + 0.08), "x", 10, slot="metal",
                              bev=0.004))
    p.add("body", c.box(-0.06, 0.06, 0.38, 0.45, BACK, RZ - 0.15, slot="metal", bev=0.012, seg=1))
    p.add("body", kit.cyl(0.020, 0.45, 0.52, (0.0, BACK + 0.06), "y", 10, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.05, RZ - 0.35, RZ - 0.24, (0.0, 0.62), "z", 12, slot="metal", bev=0.006))   # the pto


def tractor():
    p = c.Prop("tractor", "tractor")
    for s in (-1, 1):
        wheel(p, s * 0.74, RZ, RR, RW, True)
        wheel(p, s * 0.70, FZ, FR, FW, False)
    chassis(p)
    bonnet(p)
    cab(p)
    rear(p)
    p.anchors["front"] = (HW + 0.55, 0.0, -0.20)
    p.anchors["interact"] = (0.55, 1.0, -0.20)
    p.col = [(-0.93, -0.53, 0.0, 1.62, RZ - 0.80, RZ + 0.80), (0.53, 0.93, 0.0, 1.62, RZ - 0.80, RZ + 0.80),
             (-0.82, 0.82, 0.0, 0.85, FZ - 0.43, FZ + 0.43), (-0.53, 0.53, 0.0, 1.40, BACK, 0.30),
             (-0.30, 0.30, 0.40, 1.40, 0.30, FRONT), (-0.58, 0.58, 2.20, H, BACK + 0.33, -0.12)]
    return p


BUILDERS = {"tractor": tractor}
