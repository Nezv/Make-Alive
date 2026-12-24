"""The MIG welder on its cart (P373), not lootable: `welding_set`. 0.70 x 1.55 x 1.00 m.

A cart with two big wheels and two castors and a push handle, the welder with dials, display, sockets and vents, a
gas cylinder chained at the back with its valve and regulator gauges, the torch on its coiled cable, the earth clamp,
a welding mask hung on the handle and a wire spool below."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 0.70, 1.55, 1.00


def cart(p):
    k.bx(p, -0.24, 0.24, 0.17, 0.20, -0.46, 0.38, "metal", 0.008)
    for s in (-1, 1):
        k.wheel(p, s * 0.30, 0.15, -0.30, 0.15, 0.07)
        k.cyl(p, 0.055, *sorted((s * 0.17, s * 0.215)), (0.055, 0.31), "x", 16, "plastic", 0.006)
        for x in (s * 0.155, s * 0.23):
            k.bx(p, x - 0.008, x + 0.008, 0.05, 0.17, 0.29, 0.33, "metal", 0.002)
        k.rod(p, (s * 0.22, 0.19, 0.36), (s * 0.22, 0.95, 0.36), 0.016)
        k.rod(p, (s * 0.22, 0.95, 0.36), (s * 0.22, 1.02, 0.44), 0.016)
        k.rod(p, (s * 0.22, 0.19, -0.16), (s * 0.22, 0.60, -0.16), 0.016)
    k.rod(p, (-0.265, 0.15, -0.30), (0.265, 0.15, -0.30), 0.012)
    k.rod(p, (-0.22, 1.02, 0.44), (0.22, 1.02, 0.44), 0.018)
    k.bx(p, -0.23, 0.23, 0.58, 0.60, -0.16, 0.37, "metal", 0.004)


def welder(p):
    k.bx(p, -0.20, 0.20, 0.60, 1.00, -0.14, 0.31, "enamel", 0.03, 2)
    k.bx(p, -0.17, 0.17, 0.63, 0.96, 0.31, 0.318, "plastic", 0.006)
    k.bx(p, -0.08, 0.08, 0.875, 0.935, 0.318, 0.322, "paper", 0.001)
    for i in range(3):
        k.bx(p, -0.05 + i * 0.038, -0.025 + i * 0.038, 0.888, 0.922, 0.321, 0.324, "plastic", 0)
    for x in (-0.085, 0.085):
        k.cyl(p, 0.040, 0.318, 0.345, (x, 0.80), "z", 20, "metal", 0.005)
        k.bx(p, x - 0.004, x + 0.004, 0.80, 0.838, 0.344, 0.348, "plastic", 0)
        for j in range(7):
            a = math.radians(210 - j * 40)
            k.bx(p, x + 0.052 * math.cos(a) - 0.004, x + 0.052 * math.cos(a) + 0.004, 0.80 + 0.052 * math.sin(a) - 0.004,
                 0.80 + 0.052 * math.sin(a) + 0.004, 0.317, 0.320, "enamel", 0)
    for x in (-0.09, 0.02, 0.11):
        k.cyl(p, 0.025, 0.318, 0.340, (x, 0.68), "z", 14, "metal", 0.004)
    for s in (-1, 1):
        for i in range(7):
            x0, x1 = sorted((s * 0.20, s * 0.204))
            k.bx(p, x0, x1, 0.67 + i * 0.038, 0.688 + i * 0.038, -0.09, 0.14, "plastic", 0)
    k.rod(p, (0.0, 1.05, -0.07), (0.0, 1.05, 0.23), 0.016, "plastic")
    for z in (-0.07, 0.23):
        k.rod(p, (0.0, 0.99, z), (0.0, 1.05, z), 0.014, "plastic")


def cylinder(p):
    z = -0.33
    k.lathe(p, [(0.20, 0.10), (0.215, 0.115), (1.16, 0.115), (1.22, 0.10), (1.27, 0.055), (1.29, 0.035),
                (1.33, 0.035)], (0, 0, z), "y", 28, "enamel")
    k.lathe(p, [(1.04, 0.117), (1.09, 0.117)], (0, 0, z), "y", 28, "paper")
    k.cyl(p, 0.030, 1.33, 1.39, (0.0, z), "y", 8, "metal", 0.004)
    k.handwheel(p, (0.0, 1.42, z), 0.04, "y", tube_r=0.006)
    k.rod(p, (0.0, 1.36, z), (0.08, 1.36, z), 0.014)
    k.cyl(p, 0.030, 0.06, 0.11, (1.36, z), "x", 14, "metal", 0.004)
    for x, y in ((0.055, 1.44), (0.145, 1.39)):
        k.rod(p, (0.085, 1.36, z), (x, y, z), 0.008)
        k.cyl(p, 0.040, z - 0.005, z + 0.035, (x, y), "z", 20, "metal", 0.004)
        k.cyl(p, 0.033, z + 0.035, z + 0.038, (x, y), "z", 20, "paper", 0)
        k.rod(p, (x, y, z + 0.040), (x + 0.018, y + 0.016, z + 0.040), 0.0025, "plastic", 4)
    for y in (0.55, 0.95):
        ring = [(0.122 * math.cos(2 * math.pi * i / 20), y, z + 0.122 * math.sin(2 * math.pi * i / 20))
                for i in range(20)]
        p.add("body", c.tube(ring, 0.008, 5, slot="metal"))
    for s in (-1, 1):
        k.rod(p, (s * 0.12, 0.19, z), (s * 0.12, 0.96, z), 0.012)
    k.hose(p, [(0.10, 1.36, z), (0.19, 1.25, z), (0.22, 0.90, -0.28), (0.14, 0.70, -0.20), (0.05, 0.72, -0.14)], 0.010,
           "fabric")


def leads(p):
    # torch cable coiled on a hook at the right, torch hanging
    for j, (dx, r) in enumerate(((0.245, 0.135), (0.262, 0.120), (0.278, 0.128))):
        ring = [(dx, 0.68 + r * math.sin(2 * math.pi * i / 22), 0.10 + r * 0.9 * math.cos(2 * math.pi * i / 22))
                for i in range(22)]
        p.add("body", c.tube(ring, 0.011, 6, slot="plastic"))
    k.rod(p, (0.19, 0.815, 0.10), (0.30, 0.815, 0.10), 0.009)
    k.hose(p, [(0.11, 0.68, 0.33), (0.24, 0.64, 0.38), (0.30, 0.66, 0.28), (0.275, 0.70, 0.22)], 0.012)
    k.hose(p, [(0.27, 0.56, 0.12), (0.30, 0.45, 0.22), (0.31, 0.52, 0.32), (0.30, 0.66, 0.34)], 0.012)
    k.rod(p, (0.30, 0.66, 0.34), (0.30, 0.79, 0.36), 0.020, "plastic", 10)
    k.rod(p, (0.30, 0.79, 0.36), (0.30, 0.86, 0.40), 0.012)
    k.rod(p, (0.30, 0.86, 0.40), (0.30, 0.885, 0.43), 0.017, "metal", 10)
    # earth clamp
    k.hose(p, [(-0.09, 0.68, 0.34), (-0.20, 0.55, 0.42), (-0.29, 0.35, 0.34), (-0.28, 0.45, 0.20),
               (-0.25, 0.80, 0.10)], 0.012)
    for dz in (-0.014, 0.014):
        k.beam(p, (-0.245, 0.80, 0.10 + dz), (-0.245, 0.93, 0.10 - dz * 1.3), 0.020, 0.012, "metal", 0.003)
    k.rod(p, (-0.19, 0.86, 0.10), (-0.25, 0.86, 0.10), 0.008)
    # wire spool on the lower deck
    for x in (-0.06, 0.04):
        k.cyl(p, 0.11, x, x + 0.012, (0.315, 0.06), "x", 24, "plastic", 0.002)
    k.cyl(p, 0.085, -0.048, 0.04, (0.315, 0.06), "x", 24, "metal", 0)


def mask(p):
    y, z = 0.80, 0.415
    k.rod(p, (-0.05, 1.02, 0.44), (-0.05, y + 0.14, z), 0.006, "fabric", 6)
    p.add("body", kit.section([(-0.17, y - 0.10, 0.06), (-0.03, y - 0.10, 0.06), (0.03, y + 0.06),
                               (-0.01, y + 0.15, 0.06), (-0.19, y + 0.15, 0.06), (-0.23, y + 0.06)], z, z + 0.055,
                              slot="plastic", bev=0.022, seg=3))
    k.bx(p, -0.165, -0.035, y + 0.015, y + 0.085, z + 0.052, z + 0.062, "metal", 0.004)
    k.bx(p, -0.150, -0.050, y + 0.028, y + 0.072, z + 0.061, z + 0.064, "enamel", 0.002)


def welding_set():
    p = k.prop("welding_set")
    cart(p)
    welder(p)
    cylinder(p)
    leads(p)
    mask(p)
    hw, hd = W / 2, D / 2
    col = [(-hw, hw, 0.0, 1.07, -hd, hd), (-0.20, 0.22, 1.07, H, -0.46, -0.20)]
    return k.done(p, W, H, D, col, 0.9)


BUILDERS = {"welding_set": welding_set}
