"""The engine lathe (P373), not lootable: `lathe`. 2.00 x 1.40 x 0.85 m.

Two cabinet pedestals and a chip tray, a ribbed bed with its ways, lead screw and feed rod, a headstock on the left
with a three-jaw chuck holding a bar, speed levers and plates, a carriage with apron, cross slide, tool post and
handwheels, a tailstock, a splash guard at the back and a jointed work lamp."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 2.00, 1.40, 0.85
AY, AZ = 1.13, -0.04            # the spindle's axis


def stand(p):
    for x0, x1 in ((-0.96, -0.44), (0.50, 0.94)):
        k.bx(p, x0, x1, 0.04, 0.68, -0.30, 0.22, "enamel", 0.025, 2)
        k.bx(p, x0 - 0.02, x1 + 0.02, 0.0, 0.04, -0.32, 0.25, "metal", 0.006)
        k.bolts(p, [(x0 + 0.03, 0.04, 0.235), (x1 - 0.03, 0.04, 0.235)], "+y", 0.014)
        k.bx(p, x0 + 0.05, x1 - 0.05, 0.11, 0.60, 0.22, 0.228, "enamel", 0.004)        # door
        k.bx(p, x1 - 0.11, x1 - 0.085, 0.32, 0.44, 0.228, 0.248, "plastic", 0.006)
        for i in range(5):
            k.bx(p, x0 + 0.10, x1 - 0.16, 0.16 + i * 0.028, 0.172 + i * 0.028, 0.228, 0.231, "plastic", 0)
    # chip tray
    k.bx(p, -0.98, 0.98, 0.68, 0.70, -0.34, 0.36, "metal", 0.004)
    for z0, z1 in ((-0.34, -0.32), (0.34, 0.36)):
        k.bx(p, -0.98, 0.98, 0.70, 0.75, z0, z1, "metal", 0.004)
    for x in (-0.97, 0.97):
        k.bx(p, x - 0.01, x + 0.01, 0.70, 0.75, -0.32, 0.34, "metal", 0.004)
    # swarf
    for i in range(16):
        x, z = -0.30 + i * 0.062, 0.02 + 0.11 * math.sin(i * 2.3)
        pts = [(x + 0.016 * math.cos(t * 1.5) + t * 0.004, 0.712 + 0.010 * math.sin(t * 1.5), z + t * 0.003)
               for t in range(10)]
        p.add("body", c.tube(pts, 0.0028, 3, closed=False, slot="metal"))


def bed(p):
    for x0, x1 in ((-0.80, -0.55), (0.60, 0.86)):
        k.bx(p, x0, x1, 0.70, 0.80, -0.17, 0.10, "enamel", 0.015)
    for z in (-0.13, 0.07):
        k.bx(p, -0.90, 0.92, 0.80, 0.93, z - 0.035, z + 0.035, "enamel", 0.008)
        k.bx(p, -0.45, 0.92, 0.93, 0.955, z - 0.022, z + 0.022, "metal", 0.004)
    for x in (-0.88, -0.45, -0.05, 0.35, 0.75, 0.89):
        k.bx(p, x - 0.02, x + 0.02, 0.81, 0.91, -0.10, 0.04, "enamel", 0.004)
    # lead screw and feed rod, with their bearing at the right end
    k.cyl(p, 0.015, -0.45, 0.93, (0.875, 0.125), "x", 10)
    for i in range(62):
        k.cyl(p, 0.019, -0.43 + i * 0.020, -0.422 + i * 0.020, (0.875, 0.125), "x", 8, "metal", 0)
    k.cyl(p, 0.011, -0.45, 0.93, (0.815, 0.135), "x", 8)
    k.bx(p, 0.88, 0.95, 0.78, 0.91, 0.09, 0.16, "enamel", 0.012)


def headstock(p):
    k.bx(p, -0.94, -0.48, 0.80, 1.30, -0.22, 0.16, "enamel", 0.04, 3)
    k.bx(p, -0.985, -0.94, 0.82, 1.24, -0.18, 0.13, "enamel", 0.018, 2)       # gear cover
    k.bx(p, -0.88, -0.56, 1.22, 1.27, 0.16, 0.166, "paper", 0.001)            # speed plate
    for i in range(3):
        k.bx(p, -0.85, -0.59 - i * 0.04, 1.252 - i * 0.014, 1.258 - i * 0.014, 0.165, 0.168, "plastic", 0)
    for x, a in ((-0.84, 0.5), (-0.66, -0.4)):
        k.cyl(p, 0.045, 0.16, 0.185, (x, 1.14), "z", 18)
        tip = (x + 0.11 * math.sin(a), 1.14 - 0.11 * math.cos(a), 0.215)
        k.rod(p, (x, 1.14, 0.19), tip, 0.011)
        k.lathe(p, [(-0.018, 0.0), (-0.012, 0.022), (0.012, 0.022), (0.018, 0.0)], (tip[0], tip[1], 0.220), "z", 12,
                "plastic")
    for x, slot in ((-0.80, "plastic"), (-0.72, "paper"), (-0.64, "plastic")):
        k.cyl(p, 0.020, 0.16, 0.180, (x, 0.94), "z", 14, slot)
    # spindle, chuck and the work
    k.lathe(p, [(-0.48, 0.085), (-0.46, 0.085), (-0.46, 0.065), (-0.43, 0.065), (-0.43, 0.135), (-0.36, 0.135),
                (-0.355, 0.128), (-0.352, 0.045)], (0, AY, AZ), "x", 32)
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.3
        for j, (r0, r1, x1) in enumerate(((0.038, 0.070, -0.305), (0.070, 0.100, -0.325), (0.100, 0.128, -0.340))):
            jaw = c.box(-0.355, x1, AY + r0, AY + r1, AZ - 0.022, AZ + 0.022, slot="metal", bev=0.003, seg=1)
            p.add("body", jaw.rot_x(a, (0, AY, AZ)))
    k.cyl(p, 0.038, -0.36, -0.05, (AY, AZ), "x", 20)
    k.cyl(p, 0.028, -0.05, 0.02, (AY, AZ), "x", 20)


def carriage(p):
    x = 0.12
    k.bx(p, x - 0.15, x + 0.15, 0.955, 0.99, -0.20, 0.16, "metal", 0.006)       # saddle
    k.bx(p, x - 0.17, x + 0.17, 0.74 + 0.02, 0.955, 0.155, 0.215, "enamel", 0.014, 2)    # apron
    k.handwheel(p, (x - 0.08, 0.85, 0.27), 0.085, "z")
    k.rod(p, (x - 0.08, 0.85, 0.21), (x - 0.08, 0.85, 0.27), 0.015)
    k.rod(p, (x + 0.09, 0.84, 0.21), (x + 0.15, 0.77, 0.28), 0.010)
    k.lathe(p, [(-0.02, 0.0), (-0.012, 0.022), (0.012, 0.022), (0.02, 0.0)], (x + 0.155, 0.765, 0.29), "z", 10, "plastic")
    k.bx(p, x - 0.07, x + 0.07, 0.99, 1.04, -0.18, 0.17, "metal", 0.005)        # cross slide
    k.handwheel(p, (x, 1.015, 0.24), 0.060, "z", tube_r=0.008)
    k.rod(p, (x, 1.015, 0.17), (x, 1.015, 0.24), 0.012)
    k.bx(p, x - 0.05, x + 0.09, 1.04, 1.075, -0.085, 0.035, "metal", 0.005)     # compound
    k.handwheel(p, (x + 0.14, 1.057, -0.025), 0.035, "x", tube_r=0.006)
    k.bx(p, x - 0.05, x + 0.03, 1.075, 1.145, -0.07, 0.01, "metal", 0.006)      # tool post
    k.bx(p, x - 0.13, x - 0.02, 1.105, 1.130, -0.05, -0.025, "metal", 0.002)
    k.bolts(p, [(x - 0.03, 1.145, -0.05), (x + 0.01, 1.145, -0.05), (x - 0.03, 1.145, -0.01)], "+y", 0.009, 0.018)
    k.rod(p, (x - 0.01, 1.14, -0.03), (x + 0.07, 1.20, 0.05), 0.008)


def tailstock(p):
    k.bx(p, 0.55, 0.78, 0.955, 1.00, -0.16, 0.10, "enamel", 0.008)
    k.bx(p, 0.58, 0.76, 1.00, 1.09, -0.10, 0.04, "enamel", 0.02, 2)
    k.cyl(p, 0.062, 0.54, 0.79, (AY, AZ), "x", 20, "enamel", 0.008)
    k.cyl(p, 0.030, 0.44, 0.54, (AY, AZ), "x", 16)
    k.lathe(p, [(0.36, 0.0), (0.41, 0.022), (0.44, 0.022)], (0, AY, AZ), "x", 16)
    k.handwheel(p, (0.84, AY, AZ), 0.075, "x")
    k.rod(p, (0.66, 1.19, AZ), (0.70, 1.28, 0.06), 0.009)
    k.cyl(p, 0.016, 1.255, 1.30, (0.70, 0.06), "y", 10, "plastic")


def back(p):
    k.bx(p, -0.48, 0.96, 0.75, 1.30, -0.345, -0.32, "enamel", 0.008)
    k.bx(p, -0.48, 0.96, 1.28, 1.31, -0.34, -0.30, "metal", 0.006)
    # work lamp
    k.rod(p, (-0.30, 1.31, -0.32), (-0.20, 1.385 - 0.02, -0.22), 0.010)
    k.rod(p, (-0.20, 1.365, -0.22), (0.00, 1.35, -0.14), 0.010)
    k.lathe(p, [(-0.035, 0.022), (0.0, 0.028), (0.045, 0.058), (0.040, 0.058), (0.0, 0.022)], (0.02, 1.335, -0.12),
            "y", 16, "plastic")
    # red stop mushroom and power box
    k.bx(p, 0.72, 0.90, 1.14, 1.26, -0.32, -0.27, "plastic", 0.012)
    k.lathe(p, [(0.0, 0.016), (0.018, 0.016), (0.020, 0.032), (0.034, 0.024)], (0.77, 1.20, -0.27), "z", 16, "paper")
    k.cyl(p, 0.014, -0.27, -0.255, (0.85, 1.20), "z", 10, "metal")


def lathe():
    p = k.prop("lathe")
    stand(p)
    bed(p)
    headstock(p)
    carriage(p)
    tailstock(p)
    back(p)
    hw, hd = W / 2, D / 2
    col = [(-hw, hw, 0.0, 1.0, -hd, hd), (-hw, hw, 1.0, H, -hd, 0.24)]
    return k.done(p, W, H, D, col)


BUILDERS = {"lathe": lathe}
