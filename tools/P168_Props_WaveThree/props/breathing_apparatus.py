"""The breathing apparatus set on its wall bracket (P373 batch 64): `breathing_apparatus`. 0.49 x 0.84 x 0.30 m.

Hung on the wall, origin at its own bottom: a black carrying frame with the air cylinder strapped to it, valve and
hand knob below, padded shoulder straps and waist belt hanging, the hose to the full face mask hooked at the side."""
import math

import common as c
from common import kit

W, H, D = 0.49, 0.84, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CX = -0.045                    # the cylinder's middle
CZ = 0.000


def strap(p, pts, w=0.055, t=0.014, slot="fabric"):
    """A flat webbing strap along 3D points, its width across x."""
    rings = []
    for x, y, z in pts:
        rings.append([(x - w / 2, y, z - t / 2), (x + w / 2, y, z - t / 2), (x + w / 2, y, z + t / 2), (x - w / 2, y, z + t / 2)])
    p.add("body", c.loft(rings, slot, 0.003, 1))


def cylinder(p):
    p.add("body", kit.lathe([(0.200, 0.030), (0.215, 0.062), (0.245, 0.082), (0.280, 0.087), (0.680, 0.087),
                             (0.720, 0.078), (0.745, 0.055), (0.755, 0.020)], (CX, 0, CZ), "y", 24, slot="enamel", bev=0))
    for y in (0.36, 0.64):
        p.add("body", kit.lathe([(y, 0.086), (y, 0.093), (y + 0.045, 0.093), (y + 0.045, 0.086)], (CX, 0, CZ), "y", 24,
                                closed=True, slot="metal", bev=0))
        p.add("body", c.box(CX - 0.025, CX + 0.025, y + 0.004, y + 0.041, CZ + 0.088, CZ + 0.104, slot="plastic", bev=0.003, seg=1))
    # the label
    p.add("body", kit.lathe([(0.45, 0.0882), (0.57, 0.0882)], (CX, 0, CZ), "y", 24, slot="paper", bev=0))
    # the valve and its knob, below
    p.add("body", kit.cyl(0.024, 0.150, 0.205, (CX, CZ), "y", 14, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.015, CX, CX + 0.060, (0.175, CZ), "x", 10, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.034, CX + 0.055, CX + 0.095, (0.175, CZ), "x", 8, slot="plastic", bev=0.006))
    p.add("body", kit.cyl(0.020, CZ, CZ + 0.045, (CX - 0.028, 0.172), "z", 12, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.016, CZ + 0.044, CZ + 0.050, (CX - 0.028, 0.172), "z", 12, slot="paper", bev=0))


def frame(p):
    p.add("body", kit.section([(CX - 0.105, 0.19, 0.04), (CX + 0.105, 0.19, 0.04), (CX + 0.135, 0.52, 0.04),
                               (CX + 0.095, 0.78, 0.05), (CX - 0.095, 0.78, 0.05), (CX - 0.135, 0.52, 0.04)],
                              -0.118, -0.088, slot="plastic", bev=0.008))
    # carrying handle slot, the wall bracket and hook
    p.add("body", c.tube([(CX - 0.055, 0.775, -0.103), (CX - 0.045, 0.825, -0.103), (CX + 0.045, 0.825, -0.103),
                          (CX + 0.055, 0.775, -0.103)], 0.013, 8, closed=False, slot="plastic"))
    p.add("body", c.box(CX - 0.085, CX + 0.085, 0.66, 0.84, BACK, BACK + 0.014, slot="metal", bev=0.004))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.010, BACK + 0.014, BACK + 0.022, (CX + sx * 0.062, 0.815), "z", 8, slot="plastic", bev=0))
        p.add("body", c.box(CX + sx * 0.070 - 0.010, CX + sx * 0.070 + 0.010, 0.70, 0.725, BACK, -0.105, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(CX - 0.11, CX + 0.11, 0.17, 0.195, BACK, 0.02, slot="metal", bev=0.003))


def harness(p):
    for s in (-1, 1):
        x = CX + s * 0.115
        strap(p, [(CX + s * 0.072, 0.770, -0.095), (x, 0.735, 0.010), (x + s * 0.012, 0.620, 0.095),
                  (x + s * 0.012, 0.440, 0.108), (x, 0.300, 0.085)], 0.052, 0.022)
        strap(p, [(x, 0.305, 0.085), (x + s * 0.004, 0.170, 0.070), (x + s * 0.008, 0.050, 0.062)], 0.030, 0.008, "plastic")
        p.add("body", c.box(x - 0.026, x + 0.026, 0.285, 0.320, 0.075, 0.100, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(x + s * 0.010 - 0.022, x + s * 0.010 + 0.022, 0.50, 0.522, 0.110, 0.128, slot="paper", bev=0.002, seg=1))
        # waist belt halves, hanging
        strap(p, [(CX + s * 0.10, 0.235, -0.095), (CX + s * 0.165, 0.225, -0.030), (CX + s * 0.175, 0.140, 0.040),
                  (CX + s * 0.160, 0.000, 0.050)], 0.045, 0.018)
        p.add("body", c.box(CX + s * 0.160 - 0.028, CX + s * 0.160 + 0.028, 0.0, 0.055, 0.036, 0.066, slot="plastic", bev=0.006))


def mask(p):
    x, y, z = 0.155, 0.40, 0.050
    # hook and the face piece
    p.add("body", c.box(x - 0.012, x + 0.012, y + 0.135, y + 0.155, BACK, z, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(x - 0.014, x + 0.014, y + 0.09, y + 0.16, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    def oval(rx, ry, zz, dy=0.0):
        return [(x + rx * math.cos(2 * math.pi * i / 20), y + dy + ry * math.sin(2 * math.pi * i / 20), zz) for i in range(20)]
    p.add("body", c.loft([oval(0.060, 0.085, z - 0.040), oval(0.078, 0.105, z), oval(0.072, 0.098, z + 0.030),
                          oval(0.048, 0.072, z + 0.055), oval(0.020, 0.030, z + 0.062)], "plastic"))
    p.add("body", c.loft([oval(0.055, 0.055, z + 0.040, 0.030), oval(0.050, 0.048, z + 0.066, 0.030),
                          oval(0.030, 0.026, z + 0.074, 0.030)], "metal"))
    p.add("body", c.tube(oval(0.058, 0.057, z + 0.048, 0.030), 0.008, 6, slot="plastic"))
    p.add("body", kit.cyl(0.032, z + 0.045, z + 0.095, (x, y - 0.060), "z", 14, slot="metal", bev=0.005))
    p.add("body", kit.cyl(0.018, z + 0.095, z + 0.100, (x, y - 0.060), "z", 12, slot="enamel", bev=0))
    for s in (-1, 1):
        p.add("body", c.tube([(x + s * 0.070, y + 0.035, z - 0.01), (x + s * 0.045, y + 0.120, z - 0.03),
                              (x, y + 0.150, z - 0.02)], 0.008, 6, closed=False, slot="fabric"))
    # the hose, from the mask down and round to the frame
    p.add("body", c.tube([(x, y - 0.075, z + 0.060), (x + 0.02, y - 0.17, z + 0.075), (x + 0.02, y - 0.28, z + 0.05),
                          (x - 0.06, y - 0.30, z - 0.04), (CX + 0.08, 0.20, -0.09)], 0.015, 8, closed=False, slot="plastic"))


def breathing_apparatus():
    p = c.Prop("breathing_apparatus", "breathing_apparatus")
    frame(p)
    cylinder(p)
    harness(p)
    mask(p)
    p.anchors["front"] = (0.0, 0.42, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"breathing_apparatus": breathing_apparatus}
