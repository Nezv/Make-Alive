"""The single stage reloading press (batch 66), not lootable: `reloading_press`. 0.40 x 0.46 x 0.34 m.

It stands on a work bench (origin at its foot): a plank mounting board with a cast C frame bolted to it, the ram with
its shell holder, the sizing die with its lock ring, the powder measure with a hopper, the long lever with a ball
knob, and a loading block of cartridges and a box of bullets beside it."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.40, 0.46, 0.34
PX = -0.040                  # the press's middle
RZ = 0.010                   # the ram's axis


def turned(p, x, z, prof, slot="metal", n=16, bev=0.0006):
    p.add("body", kit.lathe(prof, (x, 0, z), "y", n, slot=slot, bev=bev, seg=1))


def board(p):
    g.box(p, -0.200, 0.200, 0.0, 0.026, -0.150, 0.110, "wood", 0.004, 2)
    for x, z in ((PX - 0.072, -0.095), (PX + 0.072, -0.095), (PX - 0.072, 0.040), (PX + 0.072, 0.040)):
        turned(p, x, z, [(0.040, 0.011), (0.047, 0.011)], "metal", 6)


def casting(p):
    g.box(p, PX - 0.090, PX + 0.090, 0.026, 0.042, -0.112, 0.058, "enamel", 0.008, 2)
    # the C frame: a side profile (z, y), open towards the front
    side = [(-0.100, 0.040), (0.050, 0.040, 0.015), (0.045, 0.092, 0.015), (-0.038, 0.105, 0.025), (-0.040, 0.235, 0.025),
            (0.040, 0.245, 0.012), (0.042, 0.292, 0.018), (-0.070, 0.296, 0.040), (-0.098, 0.230, 0.040)]
    p.add("body", kit.prism(side, PX - 0.032, PX + 0.032, slot="enamel", bev=0.008, seg=2))
    for s in (-1, 1):            # the casting's raised web
        a, b = sorted((PX + s * 0.031, PX + s * 0.037))
        g.box(p, a, b, 0.095, 0.245, -0.082, -0.060, "enamel", 0.003)
    # ram guide, ram and shell holder
    turned(p, PX, RZ, [(0.040, 0.030), (0.100, 0.030), (0.108, 0.024)], "enamel", 20, 0.002)
    turned(p, PX, RZ, [(0.100, 0.017), (0.168, 0.017)], "metal", 20)
    turned(p, PX, RZ, [(0.168, 0.012), (0.176, 0.021), (0.188, 0.021), (0.190, 0.017)], "metal", 16)
    turned(p, PX, RZ, [(0.190, 0.006), (0.206, 0.006), (0.214, 0.0045), (0.224, 0.001)], "wood", 10, 0)
    # the die above with its lock ring
    turned(p, PX, RZ, [(0.232, 0.014), (0.240, 0.019), (0.300, 0.019)], "metal", 16)
    turned(p, PX, RZ, [(0.296, 0.027), (0.312, 0.027)], "plastic", 12, 0.002)
    turned(p, PX, RZ, [(0.312, 0.016), (0.356, 0.016), (0.358, 0.011), (0.372, 0.011)], "metal", 16)
    # spent primer tube and arm
    g.bar(p, [(PX + 0.012, 0.120, RZ + 0.018), (PX + 0.055, 0.115, 0.070), (PX + 0.058, 0.040, 0.088)], 0.007, "plastic",
          0.02, 8)


def lever(p):
    y, z = 0.072, -0.005
    for s in (-1, 1):
        a, b = sorted((PX + s * 0.034, PX + s * 0.046))
        g.box(p, a, b, y - 0.020, y + 0.040, z - 0.020, z + 0.025, "metal", 0.004)
    g.cyl(p, "x", PX - 0.052, PX + 0.062, (y, z), 0.009, "metal", 10)
    g.bar(p, [(PX + 0.055, y, z), (PX + 0.070, y + 0.040, 0.050), (PX + 0.090, y + 0.190, 0.135)], 0.010, "metal", 0.03, 10)
    top = c.Vector((PX + 0.092, y + 0.206, 0.142))
    turned(p, top.x, top.z, [(top.y - 0.026, 0.009), (top.y - 0.018, 0.023), (top.y, 0.028), (top.y + 0.018, 0.022),
                             (top.y + 0.028, 0.006)], "plastic", 16, 0)


def measure(p):
    """The powder measure on its own post at the back right."""
    x, z = 0.110, -0.090
    turned(p, x, z, [(0.026, 0.028), (0.036, 0.028), (0.040, 0.011), (0.220, 0.011)], "metal", 14)
    g.box(p, x - 0.032, x + 0.032, 0.215, 0.270, z - 0.028, z + 0.028, "enamel", 0.010, 2)
    turned(p, x, z, [(0.268, 0.020), (0.285, 0.020), (0.292, 0.038), (0.425, 0.038), (0.430, 0.030)], "paper", 18)
    turned(p, x, z, [(0.428, 0.041), (0.450, 0.041), (0.460, 0.030)], "plastic", 18, 0.002)
    g.cyl(p, "x", x + 0.030, x + 0.052, (0.243, z), 0.022, "metal", 14)
    g.bar(p, [(x + 0.048, 0.243, z), (x + 0.064, 0.205, z + 0.040)], 0.005, "metal", 0, 8)
    g.cyl(p, "x", x + 0.056, x + 0.084, (0.203, z + 0.042), 0.010, "plastic", 10)
    g.bar(p, [(x, 0.220, z + 0.020), (x, 0.190, z + 0.050), (x, 0.150, z + 0.058)], 0.006, "metal", 0.02, 8)


def extras(p):
    g.box(p, 0.055, 0.185, 0.026, 0.044, 0.010, 0.095, "wood", 0.003)      # the loading block
    for i in range(5):
        for j in range(3):
            if (i, j) in ((4, 2), (3, 2)):
                continue
            x, z = 0.070 + 0.025 * i, 0.027 + 0.025 * j
            turned(p, x, z, [(0.044, 0.0065), (0.072, 0.0062), (0.080, 0.0045)], "metal", 8, 0)
            turned(p, x, z, [(0.080, 0.0043), (0.087, 0.0036), (0.093, 0.0008)], "wood", 8, 0)
    g.box(p, -0.190, -0.130, 0.026, 0.060, 0.020, 0.095, "paper", 0.003)
    g.box(p, -0.180, -0.140, 0.060, 0.0612, 0.040, 0.075, "enamel", 0)


def reloading_press():
    p = c.Prop("reloading_press", "reloading_press")
    board(p)
    casting(p)
    lever(p)
    measure(p)
    extras(p)
    return g.finish(p, W, H, D, 0.20, 0.10, front=0.5)


BUILDERS = {"reloading_press": reloading_press}
