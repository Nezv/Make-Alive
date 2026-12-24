"""The cable crossover (batch 66), not lootable: `cable_machine`. 1.95 x 2.22 x 0.80 m.

Two towers against the wall joined by a top beam with a chin-up bar: each holds a weight stack on guide rods behind a
shroud frame, a front upright with a sliding pulley carriage, the cable and a stirrup handle. The middle is open."""
import common as c
from common import kit
import gym66kit as g

W, H, D = 1.95, 2.22, 0.80
TX = 0.740                  # the towers' middle


def pulley(p, x, y, z):
    g.cyl(p, "x", x - 0.010, x + 0.010, (y, z), 0.050, "plastic", 20, 0.003)
    g.cyl(p, "x", x - 0.022, x + 0.022, (y, z), 0.012, "metal", 10)
    for s in (-1, 1):
        a, b = sorted((x + s * 0.013, x + s * 0.020))
        g.box(p, a, b, y - 0.030, y + 0.045, z - 0.028, z + 0.028, "metal", 0.002)


def tower(p, s):
    x = s * TX
    for dx in (-0.190, 0.190):
        g.box(p, x + dx - 0.030, x + dx + 0.030, 0.0, 2.120, -0.370, -0.310, "enamel", 0.008, 2)
        g.box(p, x + dx - 0.033, x + dx + 0.033, 0.050, 0.110, -0.310, 0.360, "enamel", 0.008)
        g.box(p, x + dx - 0.042, x + dx + 0.042, 0.0, 0.052, 0.320, 0.400, "plastic", 0.012)
        g.box(p, x + dx - 0.042, x + dx + 0.042, 0.0, 0.052, -0.400, -0.320, "plastic", 0.012)
    for y in (0.085, 2.090):
        g.box(p, x - 0.210, x + 0.210, y - 0.035, y + 0.035, -0.375, -0.265, "enamel", 0.008)
    # the weight stack on its two guide rods, with the pin
    for dx in (-0.095, 0.095):
        g.cyl(p, "y", 0.120, 2.060, (x + dx, -0.285), 0.012, "metal", 10)
    for i in range(14):
        y = 0.140 + 0.047 * i
        g.box(p, x - 0.140, x + 0.140, y, y + 0.043, -0.325, -0.245, "metal", 0.006)
        g.box(p, x - 0.022, x + 0.022, y + 0.012, y + 0.030, -0.245, -0.242, "paper", 0.001)
    g.box(p, x - 0.140, x + 0.140, 0.805, 0.860, -0.325, -0.245, "plastic", 0.008)
    g.cyl(p, "z", -0.245, -0.180, (x, 0.140 + 0.047 * 9 + 0.021), 0.010, "metal", 10)
    g.cyl(p, "z", -0.180, -0.160, (x, 0.140 + 0.047 * 9 + 0.021), 0.022, "enamel", 14, 0.004)
    g.bar(p, [(x, 0.860, -0.285), (x, 1.990, -0.285)], 0.005, "plastic", 0, 6)
    pulley(p, x, 2.000, -0.240)
    g.box(p, x - 0.028, x + 0.028, 2.030, 2.075, -0.300, -0.090, "metal", 0.004)
    # the front upright with its row of holes and the carriage
    g.box(p, x - 0.032, x + 0.032, 0.085, 2.120, -0.140, -0.076, "metal", 0.008, 2)
    g.box(p, x - 0.035, x + 0.035, 0.050, 0.110, -0.150, -0.066, "metal", 0.008)
    g.box(p, x - 0.030, x + 0.030, 2.055, 2.125, -0.320, -0.090, "enamel", 0.006)
    for i in range(16):
        p.add("body", c.disc((x, 0.350 + 0.100 * i, -0.0755), "+z", 0.011, 10, slot="plastic"))
    cy = 1.250 if s < 0 else 0.620
    g.box(p, x - 0.050, x + 0.050, cy - 0.070, cy + 0.070, -0.156, -0.050, "plastic", 0.012, 2)
    g.cyl(p, "z", -0.050, -0.020, (x, cy - 0.035), 0.022, "enamel", 14, 0.004)
    g.box(p, x - 0.016, x + 0.016, cy - 0.016, cy + 0.030, -0.052, 0.030, "metal", 0.004)
    pulley(p, x, cy, 0.060)
    pulley(p, x, 2.000, -0.020)
    g.box(p, x - 0.020, x + 0.020, 2.040, 2.085, -0.100, 0.000, "metal", 0.004)
    g.bar(p, [(x, 2.050, -0.240), (x, 2.050, -0.020)], 0.005, "plastic", 0, 6)
    g.bar(p, [(x, 2.000, 0.030), (x, cy + 0.035, 0.095)], 0.005, "plastic", 0, 6)
    # the stirrup handle hanging on the cable's end
    top = cy - 0.200
    g.bar(p, [(x, cy, 0.110), (x, top, 0.110)], 0.005, "plastic", 0, 6)
    g.cyl(p, "y", top - 0.020, top + 0.010, (x, 0.110), 0.018, "metal", 10)
    g.bar(p, [(x, top - 0.015, 0.110), (x - 0.070, top - 0.110, 0.110), (x - 0.070, top - 0.135, 0.110),
              (x + 0.070, top - 0.135, 0.110), (x + 0.070, top - 0.110, 0.110), (x, top - 0.015, 0.110)],
          0.008, "fabric", 0.012, 8)
    g.cyl(p, "x", x - 0.055, x + 0.055, (top - 0.135, 0.110), 0.019, "plastic", 14, 0.004)


def top(p):
    g.box(p, -TX - 0.020, TX + 0.020, 2.120, 2.180, -0.375, -0.305, "enamel", 0.010, 2)
    g.box(p, -0.200, 0.200, 2.130, 2.170, -0.305, -0.300, "paper", 0.002)
    for s in (-1, 1):
        g.bar(p, [(s * 0.420, 2.140, -0.340), (s * 0.420, 2.140, -0.060)], 0.026, "metal", 0, 10)
    g.bar(p, [(-0.560, 2.120, -0.060), (-0.480, 2.195, -0.060), (0.480, 2.195, -0.060), (0.560, 2.120, -0.060)],
          0.018, "metal", 0.04, 10)
    for s in (-1, 1):
        g.bar(p, [(s * 0.200, 2.195, -0.060), (s * 0.370, 2.195, -0.060)], 0.024, "fabric", 0, 10)


def cable_machine():
    p = c.Prop("cable_machine", "cable_machine")
    tower(p, -1)
    tower(p, 1)
    top(p)
    col = []
    for s in (-1, 1):
        a, b = sorted((s * 0.515, s * W / 2))
        col.append((a, b, 0.0, H, -D / 2, -0.02))
        col.append((a, b, 0.0, 0.11, -0.02, D / 2))
    col.append((-0.515, 0.515, 2.11, H, -D / 2, -0.04))
    return g.finish(p, W, H, D, 1.10, -0.04, col=col)


BUILDERS = {"cable_machine": cable_machine}
