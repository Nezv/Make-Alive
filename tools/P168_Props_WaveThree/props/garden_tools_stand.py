"""The garden tool stand (P373), not lootable: `garden_tools_stand`. 1.30 x 1.75 x 0.55 m.

A steel floor rack with a slotted top rail and a divided foot tray against the wall, standing in it a shovel, spade,
garden fork, leaf rake, bow rake, hoe, broom and shears, with a coiled hose, a watering can, gloves and pots."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 1.30, 1.75, 0.55


def stand(p):
    for x in (-0.60, 0.60):
        k.rod(p, (x, 0.0, -0.25), (x, 1.32, -0.25), 0.020)
        k.rod(p, (x, 0.02, -0.25), (x, 0.02, 0.255), 0.020)
        k.rod(p, (x, 0.02, 0.20), (x, 0.18, 0.20), 0.016)
        k.rod(p, (x, 1.18, -0.25), (x, 1.18, -0.08), 0.014)
    for y, z in ((0.04, -0.25), (0.18, 0.20), (0.75, -0.25), (1.18, -0.08), (1.30, -0.25)):
        k.rod(p, (-0.60, y, z), (0.60, y, z), 0.014)
    k.bx(p, -0.60, 0.60, 0.035, 0.050, -0.24, 0.20, "metal", 0.003)
    for i in range(10):
        x = -0.54 + i * 0.12
        k.rod(p, (x, 1.18, -0.25), (x, 1.18, -0.075), 0.007)


def shaft(p, x, top, z0, z1, y0, grip="d", slot="wood"):
    """A tool's handle from y0 to top, leaning back on the rail."""
    k.rod(p, (x, y0, z0), (x, top, z1), 0.0165, slot, 10)

    def z(y):
        return z0 + (z1 - z0) * (y - y0) / (top - y0)

    if grip == "d":
        for dx in (-0.052, 0.052):
            k.rod(p, (x, top - 0.02, z(top - 0.02)), (x + dx, top + 0.075, z1), 0.009, "plastic", 8)
        k.rod(p, (x - 0.06, top + 0.078, z1), (x + 0.06, top + 0.078, z1), 0.016, "plastic", 10)
    elif grip == "knob":
        k.rod(p, (x, top - 0.09, z(top - 0.09)), (x, top + 0.01, z1), 0.020, "plastic", 10)
    return z


def tools(p):
    # shovel: a dished round-nosed blade
    x = -0.47
    shaft(p, x, 1.14, 0.09, -0.11, 0.36)
    pts = [(x - 0.11, 0.33), (x - 0.04, 0.345), (x - 0.025, 0.40), (x + 0.025, 0.40), (x + 0.04, 0.345),
           (x + 0.11, 0.33), (x + 0.10, 0.17, 0.05), (x, 0.055, 0.03), (x - 0.10, 0.17, 0.05)]
    p.add("body", kit.section([q[:2] for q in pts], 0.085, 0.097, slot="metal", bev=0.004))
    for s in (-1, 1):
        k.rod(p, (x + s * 0.105, 0.32, 0.102), (x + s * 0.092, 0.17, 0.110), 0.008)
    k.rod(p, (x, 0.22, 0.097), (x, 0.42, 0.088), 0.022, "metal", 10)
    # spade: square blade with treads
    x = -0.27
    shaft(p, x, 1.10, 0.08, -0.11, 0.38)
    k.bx(p, x - 0.085, x + 0.085, 0.05, 0.32, 0.075, 0.087, "enamel", 0.004)
    for s in (-1, 1):
        k.bx(p, x + s * 0.055 - 0.030, x + s * 0.055 + 0.030, 0.315, 0.330, 0.065, 0.100, "enamel", 0.004)
    k.rod(p, (x, 0.22, 0.082), (x, 0.42, 0.074), 0.022, "enamel", 10)
    # fork
    x = -0.09
    shaft(p, x, 1.08, 0.07, -0.11, 0.37)
    k.rod(p, (x - 0.078, 0.30, 0.070), (x + 0.078, 0.30, 0.070), 0.014)
    k.rod(p, (x, 0.30, 0.070), (x, 0.40, 0.068), 0.022, "metal", 10)
    for i in range(4):
        dx = -0.075 + i * 0.05
        k.rod(p, (x + dx, 0.30, 0.070), (x + dx, 0.12, 0.078), 0.009)
        k.rod(p, (x + dx, 0.12, 0.078), (x + dx, 0.05, 0.084), 0.004, "metal", 6)
    # leaf rake: head up
    x = 0.10
    shaft(p, x, 1.40, 0.12, -0.075, 0.05, "none")
    for i in range(11):
        a = math.radians(-35 + i * 7)
        tip = (x + 0.33 * math.sin(a), 1.38 + 0.33 * math.cos(a), -0.07)
        k.rod(p, (x, 1.37, -0.072), tip, 0.0045, "metal", 6)
        k.rod(p, tip, (tip[0] + 0.012 * math.sin(a), tip[1] + 0.012, -0.030), 0.0045, "metal", 6)
    k.bx(p, x - 0.085, x + 0.085, 1.49, 1.51, -0.078, -0.064, "plastic", 0.003)
    k.rod(p, (x, 1.33, -0.07), (x, 1.43, -0.072), 0.022, "plastic", 10)
    # bow rake: head up
    x = 0.36
    shaft(p, x, 1.50, 0.12, -0.075, 0.05, "none")
    k.bx(p, x - 0.19, x + 0.19, 1.635, 1.665, -0.090, -0.065, "metal", 0.004)
    for s in (-1, 1):
        k.hose(p, [(x, 1.49, -0.074), (x + s * 0.06, 1.52, -0.076), (x + s * 0.14, 1.57, -0.078),
                   (x + s * 0.17, 1.64, -0.078)], 0.008, "metal")
    for i in range(12):
        dx = -0.175 + i * 0.0318
        k.rod(p, (x + dx, 1.65, -0.068), (x + dx, 1.65, 0.0), 0.005, "metal", 6)
    # hoe
    x = 0.50
    shaft(p, x, 1.36, 0.13, -0.09, 0.14, "knob")
    k.hose(p, [(x, 0.16, 0.128), (x, 0.10, 0.14), (x, 0.11, 0.18)], 0.010, "metal")
    k.bx(p, x - 0.072, x + 0.072, 0.05, 0.13, 0.180, 0.190, "metal", 0.003)


def extras(p):
    # broom, shears and hose on the frame
    x = -0.575
    k.rod(p, (x, 0.20, 0.155), (x + 0.0, 1.45, -0.14), 0.014, "wood", 10)
    k.bx(p, x - 0.045, x + 0.075, 0.155, 0.20, 0.10, 0.215, "plastic", 0.008)
    for i in range(6):
        for j in range(5):
            bx, bz = x - 0.035 + i * 0.020, 0.115 + j * 0.022
            k.rod(p, (bx, 0.16, bz), (bx + (i - 2.5) * 0.002, 0.052, bz), 0.006, "fabric", 4)
    # hose coil hung at the right end
    cx, cy, z = 0.30, 0.66, -0.20
    for j, r in enumerate((0.165, 0.145, 0.175)):
        ring = [(cx + r * math.cos(2 * math.pi * i / 28), cy - 0.08 + r * math.sin(2 * math.pi * i / 28),
                 z + j * 0.024) for i in range(28)]
        p.add("body", c.tube(ring, 0.014, 6, slot="plastic"))
    k.hose(p, [(cx + 0.17, cy - 0.08, z + 0.05), (cx + 0.20, 0.45, z + 0.08), (cx + 0.17, 0.35, z + 0.10)], 0.014)
    k.rod(p, (cx + 0.17, 0.35, z + 0.10), (cx + 0.15, 0.28, z + 0.12), 0.022, "metal", 10)
    k.rod(p, (cx, 0.75, -0.25), (cx, 0.75, -0.14), 0.012)
    # watering can
    x, y, z = -0.36, 0.76, -0.17
    k.bx(p, x - 0.14, x + 0.14, y - 0.012, y, -0.24, -0.08, "metal", 0.002)
    k.lathe(p, [(0.0, 0.068), (0.008, 0.078), (0.17, 0.072), (0.175, 0.060)], (x, y, z), "y", 22, "enamel")
    k.hose(p, [(x + 0.06, y + 0.035, z), (x + 0.14, y + 0.12, z), (x + 0.20, y + 0.20, z)], 0.014, "enamel", 8)
    k.lathe(p, [(0.0, 0.016), (0.035, 0.040), (0.045, 0.038)], (x + 0.20, y + 0.19, z), "y", 14, "enamel")
    k.hose(p, [(x - 0.03, y + 0.17, z), (x - 0.07, y + 0.25, z), (x - 0.13, y + 0.18, z), (x - 0.07, y + 0.05, z)],
           0.010, "enamel", 8)
    # gloves over the rail
    for i, x in enumerate((-0.19, -0.11)):
        k.bx(p, x - 0.030, x + 0.030, 1.205, 1.318, -0.238, -0.218, "fabric", 0.008)
        for f in range(4):
            fx = x - 0.022 + f * 0.015
            k.rod(p, (fx, 1.21, -0.228), (fx, 1.14 + 0.008 * abs(f - 1), -0.224), 0.0065, "fabric", 6)
        k.rod(p, (x + 0.025, 1.25, -0.228), (x + 0.052, 1.20, -0.224), 0.008, "fabric", 6)
        k.bx(p, x - 0.031, x + 0.031, 1.30, 1.325, -0.265, -0.215, "plastic", 0.006)
    # pots on the tray
    for x, z, s in ((0.14, 0.11, 1.0), (0.29, 0.10, 0.8), (-0.37, -0.12, 0.9)):
        for j in range(2):
            k.lathe(p, [(0.0, 0.040 * s), (0.085 * s, 0.062 * s), (0.087 * s, 0.070 * s), (0.105 * s, 0.070 * s),
                        (0.105 * s, 0.060 * s), (0.02, 0.040 * s)], (x, 0.05 + j * 0.035 * s, z), "y", 18, "wood")
    # seed packets on the top rail
    for i in range(4):
        x = -0.52 + i * 0.085
        k.bx(p, x - 0.035, x + 0.035, 1.19, 1.29, -0.240, -0.232, "paper", 0)
        k.bx(p, x - 0.025, x + 0.025, 1.215, 1.255, -0.233, -0.230, ("fabric", "wood")[i % 2], 0)


def garden_tools_stand():
    p = k.prop("garden_tools_stand")
    stand(p)
    tools(p)
    extras(p)
    hw, hd = W / 2, D / 2
    col = [(-hw, hw, 0.0, 1.32, -hd, hd), (-0.45, 0.60, 1.32, H, -hd, 0.03)]
    return k.done(p, W, H, D, col, 1.0)


BUILDERS = {"garden_tools_stand": garden_tools_stand}
