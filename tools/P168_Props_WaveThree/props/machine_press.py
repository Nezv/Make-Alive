"""The hydraulic workshop press (P373), not lootable: `machine_press`. 1.30 x 2.20 x 0.90 m.

An H frame of two deep columns with rows of pin holes on channel feet, a welded crown carrying the cylinder with its
hoses, a ram and punch over a slotted bed held by thick pins, a bent part on V blocks, a pump unit with motor, tank,
gauge and lever on the right, and a control box with buttons and a stop mushroom."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 1.30, 2.20, 0.90
CX = -0.12                     # the frame's middle


def frame(p):
    for s in (-1, 1):
        x = CX + s * 0.40
        k.bx(p, x - 0.065, x + 0.065, 0.08, 1.98, -0.13, 0.13, "enamel", 0.008)
        k.bx(p, x - 0.035, x + 0.035, 0.12, 1.66, 0.13, 0.136, "enamel", 0.002)
        for i in range(10):
            p.add("body", c.disc((x, 0.30 + i * 0.13, 0.137), "+z", 0.024, 12, "plastic"))
        # feet
        k.bx(p, x - 0.075, x + 0.075, 0.0, 0.09, -0.45, 0.45, "enamel", 0.012)
        for z in (-0.38, 0.38):
            k.bolts(p, [(x, 0.09, z)], "+y", 0.024, 0.016)
        for z in (-1, 1):
            p.add("body", kit.prism([(z * 0.13, 0.09), (z * 0.34, 0.09), (z * 0.13, 0.42)], x - 0.012, x + 0.012,
                                    slot="enamel", bev=0.003))
    k.bx(p, CX - 0.335, CX + 0.335, 0.22, 0.32, -0.09, 0.09, "enamel", 0.008)
    for y0, y1, z0, z1 in ((1.70, 1.98, 0.10, 0.15), (1.70, 1.98, -0.15, -0.10)):
        k.bx(p, CX - 0.48, CX + 0.48, y0, y1, z0, z1, "enamel", 0.010)
        zf = z1 if z0 > 0 else z0
        k.bolts(p, [(CX + s * x, y, zf) for s in (-1, 1) for x in (0.37, 0.44) for y in (1.76, 1.92)],
                "+z" if z0 > 0 else "-z", 0.020, 0.014)
    k.bx(p, CX - 0.33, CX + 0.33, 1.72, 1.80, -0.10, 0.10, "metal", 0.006)
    # warning plate with stripes
    k.bx(p, CX - 0.24, CX + 0.24, 1.84, 1.93, 0.15, 0.154, "paper", 0.001)
    for i in range(6):
        x = CX - 0.215 + i * 0.075
        p.add("body", kit.section([(x, 1.845), (x + 0.030, 1.845), (x + 0.070, 1.925), (x + 0.040, 1.925)], 0.1535,
                                  0.156, slot="plastic", bev=0))


def ram(p):
    k.cyl(p, 0.105, 1.55, 2.05, (CX, 0.0), "y", 28, "enamel", 0.010)
    k.cyl(p, 0.125, 2.05, 2.11, (CX, 0.0), "y", 28, "metal", 0.008)
    k.bolts(p, [(CX + 0.095 * math.cos(i), 2.11, 0.095 * math.sin(i)) for i in [j * math.pi / 3 for j in range(6)]],
            "+y", 0.014, 0.012)
    k.cyl(p, 0.092, 1.50, 1.55, (CX, 0.0), "y", 28, "metal", 0.006)
    k.cyl(p, 0.055, 1.22, 1.50, (CX, 0.0), "y", 24, "metal")
    k.cyl(p, 0.085, 1.16, 1.22, (CX, 0.0), "y", 24, "metal", 0.010)
    k.lathe(p, [(1.06, 0.022), (1.09, 0.040), (1.16, 0.040)], (CX, 0, 0.0), "y", 20)
    k.hose(p, [(CX + 0.10, 2.00, 0.02), (CX + 0.28, 2.16, 0.02), (CX + 0.52, 2.06, -0.02), (0.50, 1.60, -0.10),
               (0.48, 0.90, -0.12)], 0.017)
    k.hose(p, [(CX + 0.10, 1.62, 0.04), (CX + 0.24, 1.60, 0.16), (CX + 0.50, 1.50, 0.12), (0.52, 1.20, 0.02),
               (0.42, 0.90, -0.08)], 0.017)


def bed(p):
    y = 0.82
    for z in (-0.155, 0.155):
        k.bx(p, CX - 0.45, CX + 0.45, y - 0.09, y + 0.06, z - 0.022, z + 0.022, "metal", 0.006)
        for s in (-1, 1):
            k.cyl(p, 0.030, *sorted((z, z + (0.075 if z > 0 else -0.075))), (CX + s * 0.40, y - 0.02), "z", 14)
    for x in (-0.26, 0.26):
        k.bx(p, CX + x - 0.07, CX + x + 0.07, y + 0.06, y + 0.10, -0.175, 0.175, "metal", 0.005)
    # V blocks and the work
    for s in (-1, 1):
        x = CX + s * 0.18
        p.add("body", kit.section([(x - 0.055, y + 0.10), (x + 0.055, y + 0.10), (x + 0.055, y + 0.18),
                                   (x + 0.035, y + 0.18), (x, y + 0.135), (x - 0.035, y + 0.18),
                                   (x - 0.055, y + 0.18)], -0.07, 0.07, slot="metal", bev=0.003))
    k.cyl(p, 0.030, CX - 0.34, CX + 0.34, (y + 0.195, 0.0), "x", 16, "metal")


def pump(p):
    k.bx(p, 0.36, 0.65, 0.50, 0.78, -0.16, 0.12, "enamel", 0.035, 2)            # tank
    k.cyl(p, 0.085, 0.78, 1.02, (0.53, -0.04), "y", 24, "metal", 0.008)          # motor
    for i in range(9):
        k.cyl(p, 0.098, 0.80 + i * 0.022, 0.808 + i * 0.022, (0.53, -0.04), "y", 24, "metal", 0.001)
    k.cyl(p, 0.070, 1.02, 1.07, (0.53, -0.04), "y", 24, "plastic", 0.012)
    k.bx(p, 0.33, 0.45, 0.40, 0.50, -0.10, 0.06, "metal", 0.006)
    k.rod(p, (0.33, 0.45, -0.02), (0.35, 0.45, -0.02), 0.03)
    # gauge
    k.rod(p, (0.42, 0.78, 0.07), (0.42, 0.92, 0.09), 0.012)
    k.cyl(p, 0.070, 0.07, 0.115, (0.42, 0.98), "z", 28, "metal", 0.006)
    k.cyl(p, 0.058, 0.115, 0.118, (0.42, 0.98), "z", 28, "paper", 0)
    for i in range(9):
        a = math.radians(225 - i * 33.75)
        k.rod(p, (0.42 + 0.042 * math.cos(a), 0.98 + 0.042 * math.sin(a), 0.119),
              (0.42 + 0.054 * math.cos(a), 0.98 + 0.054 * math.sin(a), 0.119), 0.0022, "plastic", 4)
    k.rod(p, (0.42, 0.98, 0.121), (0.453, 1.01, 0.121), 0.003, "plastic", 4)
    k.rod(p, (0.60, 0.62, 0.12), (0.62, 1.00, 0.35), 0.013)
    k.rod(p, (0.62, 1.00, 0.35), (0.625, 1.10, 0.41), 0.022, "plastic", 10)
    # control box on the right column
    k.bx(p, 0.35, 0.55, 1.22, 1.52, -0.05, 0.14, "plastic", 0.020, 2)
    k.lathe(p, [(0.0, 0.020), (0.022, 0.020), (0.026, 0.042), (0.046, 0.030)], (0.45, 1.44, 0.14), "z", 20, "paper")
    for x, slot in ((0.41, "enamel"), (0.49, "metal")):
        k.cyl(p, 0.024, 0.14, 0.158, (x, 1.33), "z", 16, slot, 0.004)
    k.bx(p, 0.39, 0.51, 1.245, 1.275, 0.14, 0.143, "paper", 0)


def machine_press():
    p = k.prop("machine_press")
    frame(p)
    ram(p)
    bed(p)
    pump(p)
    return k.done(p, W, H, D, interact_y=1.05)


BUILDERS = {"machine_press": machine_press}
