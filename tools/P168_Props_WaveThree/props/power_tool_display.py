"""The power tool display (P373), not lootable: `power_tool_display`. 1.30 x 2.00 x 0.55 m.

A shop stand: a base cabinet with stacked tool cases, a pegboard with a header sign, cordless drills, a circular saw
and an angle grinder hung on brackets, price cards, and on the deck a mitre saw, a jigsaw and batteries on a charger."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 1.30, 2.00, 0.55
BZ = -0.235                     # the pegboard's face


def stand(p):
    k.bx(p, -0.65, 0.65, 0.0, 0.08, -0.275, 0.23, "plastic", 0.006)
    for x in (-0.63, 0.63):
        k.bx(p, x - 0.02, x + 0.02, 0.08, 1.98, -0.275, -0.225, "metal", 0.003)
    k.bx(p, -0.61, 0.61, 0.08, 1.75, -0.260, BZ, "enamel", 0.002)
    for i in range(17):
        for j in range(17):
            p.add("body", c.disc((-0.56 + i * 0.07, 0.95 + j * 0.048, BZ + 0.0006), "+z", 0.007, 6, "plastic"))
    k.bx(p, -0.65, 0.65, 1.77, 2.00, -0.275, -0.19, "plastic", 0.012)
    k.bx(p, -0.52, 0.52, 1.81, 1.96, -0.19, -0.184, "paper", 0.002)
    for i in range(9):
        x = -0.40 + i * 0.09
        k.bx(p, x, x + 0.065, 1.85, 1.92, -0.185, -0.181, "plastic", 0)
    # deck and the shelf below
    k.bx(p, -0.65, 0.65, 0.76, 0.80, -0.235, 0.275, "wood", 0.006)
    k.bx(p, -0.63, 0.63, 0.40, 0.425, -0.235, 0.23, "metal", 0.003)
    for x in (-0.63, 0.63):
        k.bx(p, x - 0.02, x + 0.02, 0.08, 0.76, 0.19, 0.23, "metal", 0.003)


def case(p, x, y, w, h, slot, z=0.0):
    k.bx(p, x - w / 2, x + w / 2, y, y + h, z - 0.17, z + 0.17, slot, 0.022, 2)
    k.bx(p, x - w / 2 - 0.002, x + w / 2 + 0.002, y + h * 0.58, y + h * 0.63, z - 0.172, z + 0.172, "metal", 0.001)
    for dx in (-w * 0.28, w * 0.28):
        k.bx(p, x + dx - 0.025, x + dx + 0.025, y + h * 0.45, y + h * 0.75, z + 0.17, z + 0.182, "metal", 0.003)
    k.bx(p, x - 0.07, x + 0.07, y + h * 0.20, y + h * 0.42, z + 0.17, z + 0.173, "paper", 0)


def drill(p, x, y, z, s=1):
    """A cordless drill seen from its side, chuck along s*x."""
    k.cyl(p, 0.047, *sorted((x - s * 0.085, x + s * 0.060)), (y, z), "x", 16, "enamel", 0.016)
    k.cyl(p, 0.049, *sorted((x - s * 0.040, x + s * 0.005)), (y, z), "x", 16, "plastic", 0.003)
    k.cyl(p, 0.034, *sorted((x + s * 0.060, x + s * 0.090)), (y, z), "x", 16, "plastic", 0.005)
    k.cyl(p, 0.022, *sorted((x + s * 0.090, x + s * 0.120)), (y, z), "x", 14, "metal", 0.003)
    k.cyl(p, 0.006, *sorted((x + s * 0.120, x + s * 0.170)), (y, z), "x", 8, "metal", 0)
    k.beam(p, (x - s * 0.02, y - 0.030, z), (x - s * 0.060, y - 0.150, z), 0.040, 0.046, "plastic", 0.012)
    k.bx(p, x - 0.008 - s * 0.000, x + 0.012, y - 0.075, y - 0.045, z - 0.010, z + 0.010, "metal", 0.003) if s > 0 else \
        k.bx(p, x - 0.012, x + 0.008, y - 0.075, y - 0.045, z - 0.010, z + 0.010, "metal", 0.003)
    k.bx(p, x - s * 0.065 - 0.050, x - s * 0.065 + 0.050, y - 0.205, y - 0.140, z - 0.038, z + 0.038, "enamel", 0.012)


def hook(p, x, y, z1=-0.185):
    k.rod(p, (x, y, BZ), (x, y, z1), 0.005)
    k.rod(p, (x, y, z1), (x, y + 0.02, z1 + 0.006), 0.005)


def card(p, x, y):
    k.bx(p, x - 0.045, x + 0.045, y, y + 0.050, BZ, BZ + 0.006, "paper", 0)
    k.bx(p, x - 0.030, x + 0.022, y + 0.018, y + 0.032, BZ + 0.005, BZ + 0.008, "plastic", 0)


def circular_saw(p, x, y, z):
    k.cyl(p, 0.105, z - 0.004, z + 0.004, (x, y), "z", 36, "metal", 0)
    for i in range(30):
        a = 2 * math.pi * i / 30
        k.rod(p, (x + 0.100 * math.cos(a), y + 0.100 * math.sin(a), z),
              (x + 0.117 * math.cos(a + 0.09), y + 0.117 * math.sin(a + 0.09), z), 0.0035, "metal", 4)
    guard = [(x + 0.128 * math.cos(math.radians(a)), y + 0.128 * math.sin(math.radians(a))) for a in range(0, 181, 15)]
    p.add("body", kit.section(guard, z - 0.018, z + 0.026, slot="enamel", bev=0.006, seg=1))
    k.cyl(p, 0.030, z + 0.004, z + 0.040, (x, y), "z", 14, "plastic", 0.004)
    k.cyl(p, 0.055, z + 0.01, z + 0.085, (x - 0.035, y + 0.065), "z", 18, "plastic", 0.015)
    k.hose(p, [(x - 0.10, y + 0.09, z + 0.025), (x - 0.06, y + 0.185, z + 0.025), (x + 0.04, y + 0.18, z + 0.025),
               (x + 0.08, y + 0.11, z + 0.025)], 0.018, "plastic", 8)
    k.bx(p, x - 0.14, x + 0.15, y - 0.018, y - 0.006, z + 0.008, z + 0.070, "metal", 0.003)


def grinder(p, x, y, z):
    k.cyl(p, 0.036, x - 0.12, x + 0.07, (y, z), "x", 16, "enamel", 0.014)
    k.cyl(p, 0.030, x - 0.20, x - 0.12, (y, z), "x", 14, "plastic", 0.012)
    k.bx(p, x + 0.065, x + 0.125, y - 0.040, y + 0.040, z - 0.035, z + 0.035, "metal", 0.012)
    k.cyl(p, 0.066, z + 0.038, z + 0.048, (x + 0.095, y), "z", 28, "fabric", 0.002)
    k.cyl(p, 0.016, z + 0.048, z + 0.060, (x + 0.095, y), "z", 6, "metal", 0.002)
    k.rod(p, (x + 0.095, y + 0.030, z), (x + 0.095, y + 0.125, z), 0.017, "plastic", 10)


def wall(p):
    for x, y in ((-0.43, 1.63), (-0.09, 1.63), (0.25, 1.63)):
        drill(p, x, y, -0.185)
        hook(p, x - 0.02, y - 0.050, -0.20)
        hook(p, x + 0.03, y - 0.050, -0.20)
        card(p, x + 0.07, y - 0.19)
    hook(p, 0.51, 1.66)
    k.lathe(p, [(-0.012, 0.038), (-0.012, 0.070), (0.012, 0.070), (0.012, 0.038)], (0.51, 1.58, -0.195), "z", 24,
            "metal", True)
    for y in (1.55, 1.46):
        k.bx(p, 0.47, 0.55, y - 0.05, y, -0.232, -0.19, "plastic", 0.006)
    circular_saw(p, -0.35, 1.18, -0.20)
    card(p, -0.11, 1.08)
    grinder(p, 0.20, 1.24, -0.185)
    hook(p, 0.15, 1.19, -0.20)
    hook(p, 0.25, 1.19, -0.20)
    card(p, 0.20, 1.09)
    for i, x in enumerate((0.42, 0.47, 0.52, 0.57)):
        k.cyl(p, 0.007, 1.20, 1.36 + 0.02 * i, (x, -0.215), "y", 8, "metal", 0)
    k.bx(p, 0.39, 0.60, 1.25, 1.29, -0.235, -0.205, "plastic", 0.004)


def mitre_saw(p, x, z):
    y = 0.80
    k.bx(p, x - 0.23, x + 0.23, y, y + 0.055, z - 0.10, z + 0.13, "metal", 0.012)
    k.cyl(p, 0.13, y + 0.055, y + 0.068, (x, z + 0.02), "y", 30, "metal", 0.003)
    k.bx(p, x - 0.23, x + 0.23, y + 0.055, y + 0.12, z - 0.09, z - 0.06, "enamel", 0.005)
    k.rod(p, (x, y + 0.05, z - 0.13), (x, y + 0.27, z - 0.13), 0.035, "metal", 12)
    k.beam(p, (x, y + 0.27, z - 0.14), (x, y + 0.32, z + 0.03), 0.055, 0.050, "enamel", 0.014)
    k.cyl(p, 0.115, x - 0.006, x + 0.006, (y + 0.23, z + 0.04), "x", 32, "metal", 0)
    guard = [(z + 0.04 + 0.135 * math.cos(math.radians(a)), y + 0.23 + 0.135 * math.sin(math.radians(a)))
             for a in range(0, 181, 15)]
    p.add("body", kit.prism(guard, x - 0.030, x + 0.030, slot="enamel", bev=0.008))
    k.cyl(p, 0.052, x + 0.02, x + 0.14, (y + 0.32, z - 0.01), "x", 18, "plastic", 0.014)
    k.hose(p, [(x, y + 0.36, z + 0.05), (x, y + 0.40, z + 0.13), (x, y + 0.33, z + 0.17), (x, y + 0.29, z + 0.12)],
           0.018, "plastic", 8)


def deck(p):
    mitre_saw(p, -0.34, 0.06)
    y = 0.80
    # jigsaw
    x = 0.12
    k.bx(p, x - 0.10, x + 0.09, y, y + 0.010, 0.08, 0.17, "metal", 0.002)
    k.bx(p, x - 0.09, x + 0.07, y + 0.010, y + 0.085, 0.09, 0.16, "enamel", 0.022, 2)
    k.hose(p, [(x - 0.07, y + 0.08, 0.125), (x - 0.04, y + 0.155, 0.125), (x + 0.04, y + 0.145, 0.125),
               (x + 0.055, y + 0.075, 0.125)], 0.018, "plastic", 8)
    # charger and batteries
    k.bx(p, 0.28, 0.45, y, y + 0.055, -0.14, 0.02, "plastic", 0.014)
    k.bx(p, 0.31, 0.42, y + 0.055, y + 0.135, -0.11, -0.01, "enamel", 0.014)
    k.bx(p, 0.33, 0.40, y + 0.010, y + 0.035, 0.019, 0.023, "paper", 0)
    for x in (0.50, 0.585):
        k.bx(p, x - 0.036, x + 0.036, y, y + 0.075, 0.03, 0.14, "enamel", 0.012)
        k.bx(p, x - 0.025, x + 0.025, y + 0.075, y + 0.10, 0.05, 0.11, "plastic", 0.006)
    case(p, 0.45, 0.425, 0.34, 0.14, "plastic", 0.01)
    case(p, 0.45, 0.567, 0.34, 0.12, "enamel", 0.01)
    case(p, 0.00, 0.425, 0.44, 0.20, "enamel", 0.01)
    case(p, -0.45, 0.425, 0.34, 0.17, "plastic", 0.01)
    case(p, -0.33, 0.08, 0.52, 0.24, "plastic")
    case(p, 0.30, 0.08, 0.48, 0.18, "enamel")
    case(p, 0.30, 0.262, 0.44, 0.12, "plastic")


def power_tool_display():
    p = k.prop("power_tool_display")
    stand(p)
    wall(p)
    deck(p)
    hw, hd = W / 2, D / 2
    col = [(-hw, hw, 0.0, 1.20, -hd, hd), (-hw, hw, 1.20, H, -hd, -0.08)]
    return k.done(p, W, H, D, col, 1.0)


BUILDERS = {"power_tool_display": power_tool_display}
