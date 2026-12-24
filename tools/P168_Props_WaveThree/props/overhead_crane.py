"""The mobile gantry crane (P373), not lootable: `overhead_crane`. 3.40 x 3.20 x 1.40 m.

Two A-frame legs on braked castors, an I beam across the top bolted through saddle plates, a trolley on the beam's
lower flange with an electric chain hoist, the load chain and hook, a chain bag, and a push-button pendant hanging on
its cable. The floor under the beam is open."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 3.40, 3.20, 1.40
LX = 1.55
TX = 0.35                       # where the trolley stands


def legs(p):
    for s in (-1, 1):
        x = s * LX
        k.bx(p, x - 0.06, x + 0.06, 0.20, 0.30, -0.66, 0.66, "enamel", 0.010)
        for z in (-0.55, 0.55):
            k.wheel(p, x, 0.09, z, 0.09, 0.075)
            for dx in (-0.055, 0.055):
                k.bx(p, x + dx - 0.008, x + dx + 0.008, 0.07, 0.20, z - 0.04, z + 0.04, "metal", 0.002)
            k.bx(p, x - 0.075, x + 0.075, 0.185, 0.20, z - 0.075, z + 0.075, "metal", 0.002)
        k.beam(p, (x, 0.30, -0.52), (x, 2.82, -0.07), 0.09, 0.08, "enamel", 0.008)
        k.beam(p, (x, 0.30, 0.52), (x, 2.82, 0.07), 0.09, 0.08, "enamel", 0.008)
        k.bx(p, x - 0.045, x + 0.045, 0.30, 2.88, -0.05, 0.05, "enamel", 0.008)
        k.bx(p, x - 0.035, x + 0.035, 1.30, 1.38, -0.36, 0.36, "enamel", 0.006)
        k.bx(p, x - 0.11, x + 0.11, 2.86, 2.90, -0.14, 0.14, "metal", 0.005)
        k.bolts(p, [(x + dx, 2.90, dz) for dx in (-0.08, 0.08) for dz in (-0.11, 0.11)], "+y", 0.016)
        k.beam(p, (x, 2.40, 0.0), (x - s * 0.48, 2.90, 0.0), 0.06, 0.06, "enamel", 0.006)


def beam(p):
    for y0, y1, hz in ((2.90, 2.93, 0.085), (3.17, 3.20, 0.085), (2.93, 3.17, 0.012)):
        k.bx(p, -1.70, 1.70, y0, y1, -hz, hz, "enamel" if hz > 0.02 else "metal", 0.004)
    for x in (-1.66, -0.85, 0.0, 0.85, 1.66):
        k.bx(p, x - 0.010, x + 0.010, 2.93, 3.17, -0.07, 0.07, "enamel", 0.002)
    for s in (-1, 1):
        k.bx(p, s * 1.64 - 0.02, s * 1.64 + 0.02, 2.93, 2.97, -0.10, 0.10, "plastic", 0.006)
    # safe load plate
    k.bx(p, -0.75, -0.30, 2.99, 3.11, 0.014, 0.020, "paper", 0.001)
    for i, x in enumerate((-0.68, -0.60, -0.52, -0.44)):
        k.bx(p, x, x + 0.05, 3.02, 3.08, 0.019, 0.022, "plastic", 0)


def chain(p, x, z, y0, y1, r=0.022):
    n = int((y1 - y0) / (r * 1.45))
    for i in range(n):
        y = y0 + (i + 0.5) * (y1 - y0) / n
        pts = []
        for j in range(8):
            a = 2 * math.pi * j / 8
            u, v = r * 0.62 * math.cos(a), r * math.sin(a)
            pts.append((x + u, y + v, z) if i % 2 == 0 else (x, y + v, z + u))
        p.add("body", c.tube(pts, r * 0.22, 4, slot="metal"))


def hoist(p):
    x = TX
    for s in (-1, 1):
        k.bx(p, x - 0.13, x + 0.13, 2.78, 2.99, *sorted((s * 0.095, s * 0.115)), "metal", 0.006)
        for dx in (-0.08, 0.08):
            k.cyl(p, 0.035, *sorted((s * 0.030, s * 0.095)), (x + dx, 2.965), "z", 14, "plastic", 0.003)
    k.bx(p, x - 0.04, x + 0.04, 2.76, 2.82, -0.115, 0.115, "metal", 0.006)
    k.rod(p, (x, 2.72, 0.0), (x, 2.78, 0.0), 0.022)
    k.bx(p, x - 0.13, x + 0.13, 2.50, 2.72, -0.11, 0.11, "plastic", 0.04, 3)
    k.cyl(p, 0.095, x - 0.30, x - 0.13, (2.61, 0.0), "x", 20, "enamel", 0.015)
    for i in range(5):
        k.cyl(p, 0.102, x - 0.27 + i * 0.026, x - 0.262 + i * 0.026, (2.61, 0.0), "x", 20, "metal", 0)
    k.cyl(p, 0.085, x + 0.13, x + 0.21, (2.61, 0.0), "x", 20, "metal", 0.012)
    k.bx(p, x - 0.07, x + 0.07, 2.57, 2.65, 0.108, 0.114, "paper", 0)
    # load chain, hook block and hook
    chain(p, x + 0.02, 0.0, 1.78, 2.50)
    k.lathe(p, [(1.64, 0.028), (1.66, 0.055), (1.76, 0.050), (1.79, 0.018)], (x + 0.02, 0, 0.0), "y", 18, "enamel")
    k.rod(p, (x + 0.02, 1.58, 0.0), (x + 0.02, 1.65, 0.0), 0.018)
    pts = [(x + 0.02, 1.59, 0.0)] + [(x + 0.02 + 0.062 * math.sin(a), 1.505 - 0.062 * math.cos(a) * -1, 0.0)
                                     for a in []]
    pts += [(x + 0.02 + 0.010, 1.55, 0.0), (x + 0.02 + 0.062, 1.50, 0.0), (x + 0.02 + 0.055, 1.44, 0.0),
            (x + 0.02 - 0.005, 1.41, 0.0), (x + 0.02 - 0.055, 1.445, 0.0), (x + 0.02 - 0.055, 1.50, 0.0)]
    k.hose(p, pts, 0.019, "metal", 8)
    # chain bag
    k.lathe(p, [(2.20, 0.040), (2.24, 0.075), (2.45, 0.082), (2.46, 0.070)], (x - 0.13, 0, 0.0), "y", 14, "fabric")
    k.rod(p, (x - 0.13, 2.45, 0.0), (x - 0.10, 2.52, 0.0), 0.006)
    # pendant
    k.hose(p, [(x + 0.11, 2.52, 0.08), (x + 0.22, 2.20, 0.14), (x + 0.24, 1.75, 0.16), (x + 0.24, 1.38, 0.16)], 0.010)
    k.bx(p, x + 0.205, x + 0.275, 1.16, 1.38, 0.13, 0.19, "enamel", 0.016, 2)
    for y, slot in ((1.33, "plastic"), (1.28, "plastic"), (1.21, "paper")):
        k.cyl(p, 0.017, 0.19, 0.205, (x + 0.24, y), "z", 12, slot, 0.003)


def overhead_crane():
    p = k.prop("overhead_crane")
    legs(p)
    beam(p)
    hoist(p)
    hw, hd = W / 2, D / 2
    col = [(sx * LX - 0.15, sx * LX + 0.15, 0.0, 2.90, -hd, hd) for sx in (-1, 1)]
    col += [(-hw, hw, 2.86, H, -0.15, 0.15), (TX - 0.30, TX + 0.30, 2.20, 2.86, -0.15, 0.20)]
    return k.done(p, W, H, D, col, 1.25)


BUILDERS = {"overhead_crane": overhead_crane}
