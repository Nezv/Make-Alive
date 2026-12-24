"""The strapping dispenser cart (P373), not lootable: `strapping_roll`. 0.62 x 1.05 x 0.80 m.

A steel trolley on two wheels and two feet: a big coil of strapping between two round flanges on an axle, the loose
end run through a guide, a tool tray with the tensioner, the sealer and a box of seals, and a push handle."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 0.62, 1.05, 0.80
AY, AZ = 0.42, 0.05             # the coil's axle


def cart(p):
    for s in (-1, 1):
        x = s * 0.17
        k.rod(p, (x, 0.09, -0.22), (x, AY, AZ), 0.018)
        k.rod(p, (x, 0.09, 0.30), (x, AY, AZ), 0.018)
        k.rod(p, (x, 0.09, -0.22), (x, 0.09, 0.30), 0.018)
        k.rod(p, (x, 0.09, -0.22), (x, 1.00, -0.33), 0.018)
        k.rod(p, (x, 0.09, 0.30), (x, 0.010, 0.33), 0.018)
        k.cyl(p, 0.035, 0.0, 0.018, (x, 0.33), "y", 14, "plastic")
        k.wheel(p, s * 0.245, 0.10, -0.24, 0.10, 0.055)
        k.cyl(p, 0.035, *sorted((s * 0.15, s * 0.19)), (AY, AZ), "x", 14)
    k.rod(p, (-0.245, 0.10, -0.24), (0.245, 0.10, -0.24), 0.012)
    k.rod(p, (-0.17, 0.09, 0.30), (0.17, 0.09, 0.30), 0.016)
    k.rod(p, (-0.17, 1.00, -0.33), (0.17, 1.00, -0.33), 0.018)
    k.rod(p, (-0.12, 1.00, -0.33), (0.12, 1.00, -0.33), 0.028, "plastic", 12)


def coil(p):
    k.cyl(p, 0.022, -0.22, 0.22, (AY, AZ), "x", 14)
    for s in (-1, 1):
        x = s * 0.115
        ring = [(x, AY + 0.31 * math.cos(2 * math.pi * i / 28), AZ + 0.31 * math.sin(2 * math.pi * i / 28))
                for i in range(28)]
        p.add("body", c.tube(ring, 0.010, 6, slot="metal"))
        for i in range(6):
            a = math.pi * i / 3 + 0.3
            k.beam(p, (x, AY, AZ), (x, AY + 0.31 * math.cos(a), AZ + 0.31 * math.sin(a)), 0.006, 0.030)
        k.cyl(p, 0.075, *sorted((x, x + s * 0.012)), (AY, AZ), "x", 24, "metal", 0.003)
        k.cyl(p, 0.030, *sorted((x + s * 0.012, x + s * 0.040)), (AY, AZ), "x", 6, "plastic", 0.003)
    k.lathe(p, [(-0.095, 0.11), (-0.095, 0.245), (-0.090, 0.252), (0.090, 0.252), (0.095, 0.245), (0.095, 0.11)],
            (0, AY, AZ), "x", 36, "plastic", True)
    # the windings' edges and the paper core label
    for s in (-1, 1):
        for r in (0.13, 0.155, 0.18, 0.205, 0.23):
            k.lathe(p, [(s * 0.095, r), (s * 0.097, r + 0.004), (s * 0.095, r + 0.008)], (0, AY, AZ), "x", 36, "metal")
        k.lathe(p, [(s * 0.095, 0.085), (s * 0.100, 0.088), (s * 0.100, 0.115), (s * 0.095, 0.118)], (0, AY, AZ),
                "x", 28, "paper")
    # the loose end, over the top and forward to the guide
    path = [(AZ - 0.06, AY + 0.246), (AZ + 0.02, AY + 0.255), (0.24, 0.62), (0.34, 0.45), (0.375, 0.20)]
    for (z0, y0), (z1, y1) in zip(path, path[1:]):
        k.beam(p, (0.03, y0, z0), (0.03, y1, z1), 0.019, 0.003, "plastic", 0)
    for x in (0.008, 0.052):
        k.rod(p, (x, 0.09, 0.30), (x, 0.47, 0.34), 0.006)
    k.rod(p, (0.008, 0.47, 0.34), (0.052, 0.47, 0.34), 0.006)


def tray(p):
    y, z = 0.80, -0.19
    for s in (-1, 1):
        k.rod(p, (s * 0.17, y - 0.02, -0.308), (s * 0.17, y - 0.008, -0.10), 0.010)
    k.bx(p, -0.24, 0.24, y - 0.008, y + 0.004, z - 0.14, z + 0.14, "metal", 0.003)
    for x0, x1, z0, z1 in ((-0.24, 0.24, z + 0.128, z + 0.14), (-0.24, 0.24, z - 0.14, z - 0.128),
                           (-0.24, -0.228, z - 0.128, z + 0.128), (0.228, 0.24, z - 0.128, z + 0.128)):
        k.bx(p, x0, x1, y + 0.004, y + 0.055, z0, z1, "metal", 0.002)
    # tensioner
    k.bx(p, -0.20, -0.06, y + 0.004, y + 0.022, z - 0.04, z + 0.06, "enamel", 0.005)
    k.cyl(p, 0.032, -0.165, -0.095, (y + 0.050, z + 0.02), "x", 16, "metal", 0.004)
    k.beam(p, (-0.13, y + 0.06, z + 0.02), (-0.13, y + 0.125, z - 0.11), 0.035, 0.016, "plastic", 0.005)
    # sealer pliers
    for s in (-1, 1):
        k.rod(p, (0.02, y + 0.014, z), (0.02 + s * 0.045, y + 0.014, z - 0.11), 0.008, "plastic")
        k.rod(p, (0.02, y + 0.014, z), (0.02 - s * 0.020, y + 0.014, z + 0.07), 0.009, "metal")
    k.cyl(p, 0.012, y + 0.004, y + 0.028, (0.02, z), "y", 10)
    k.carton(p, 0.155, y + 0.004, z, 0.11, 0.06, 0.13)


def strapping_roll():
    p = k.prop("strapping_roll")
    cart(p)
    coil(p)
    tray(p)
    hw, hd = W / 2, D / 2
    col = [(-hw, hw, 0.0, 0.76, -0.36, hd), (-0.25, 0.25, 0.76, H, -hd, 0.0)]
    return k.done(p, W, H, D, col, 0.8)


BUILDERS = {"strapping_roll": strapping_roll}
