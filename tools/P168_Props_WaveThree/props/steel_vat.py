"""The stainless process vat (P373), not lootable: `steel_vat`. 1.50 x 2.20 x 1.60 m.

A round tank on four splayed legs with foot pads, welded bands, a domed bottom with its outlet and butterfly valve, a
domed lid with a hatch and clamps, a stirrer motor on top, a feed pipe, a sight tube up the front, a thermometer, a
rating plate and a ladder on the right."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 1.50, 2.20, 1.60
R = 0.62
CX, CZ = -0.07, -0.08


def tank(p):
    at = (CX, 0, CZ)
    k.lathe(p, [(0.42, 0.075), (0.52, 0.30), (0.62, R - 0.04), (0.66, R), (1.68, R), (1.70, R + 0.015),
                (1.725, R + 0.015), (1.73, R - 0.02), (1.83, R * 0.66), (1.88, R * 0.30), (1.89, 0.0)], at, "y", 40,
            "enamel")
    for y in (0.72, 1.17, 1.62):
        k.lathe(p, [(y - 0.022, R), (y - 0.014, R + 0.014), (y + 0.014, R + 0.014), (y + 0.022, R)], at, "y", 40,
                "metal")
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        top = (CX + 0.55 * math.cos(a), 0.80, CZ + 0.55 * math.sin(a))
        foot = (CX + 0.63 * math.cos(a), 0.02, CZ + 0.63 * math.sin(a))
        k.rod(p, foot, top, 0.042, "metal", 14)
        k.cyl(p, 0.08, 0.0, 0.025, (foot[0], foot[2]), "y", 16, "metal", 0.004)
    for i in range(4):
        a, b = math.pi / 4 + i * math.pi / 2, math.pi * 3 / 4 + i * math.pi / 2
        k.rod(p, (CX + 0.60 * math.cos(a), 0.28, CZ + 0.60 * math.sin(a)),
              (CX + 0.60 * math.cos(b), 0.28, CZ + 0.60 * math.sin(b)), 0.020)


def fittings(p):
    # outlet, valve and tap
    k.cyl(p, 0.065, 0.24, 0.45, (CX, CZ), "y", 20, "metal", 0.004)
    k.rod(p, (CX, 0.26, CZ), (CX, 0.26, 0.66), 0.05, "metal", 16)
    for z in (0.36, 0.52):
        k.cyl(p, 0.085, z, z + 0.030, (CX, 0.26), "z", 20, "metal", 0.004)
    k.rod(p, (CX, 0.30, 0.45), (CX, 0.42, 0.45), 0.014)
    k.beam(p, (CX, 0.42, 0.45), (CX + 0.19, 0.42, 0.50), 0.028, 0.018, "plastic", 0.006)
    k.cyl(p, 0.062, 0.66, 0.70, (CX, 0.26), "z", 8, "metal", 0.005)
    # hatch with clamps
    k.cyl(p, 0.21, 1.78, 1.90, (CX + 0.02, CZ + 0.27), "y", 28, "metal", 0.010)
    k.cyl(p, 0.23, 1.90, 1.925, (CX + 0.02, CZ + 0.27), "y", 28, "enamel", 0.008)
    for i in range(6):
        a = i * math.pi / 3
        k.bx(p, CX + 0.02 + 0.23 * math.cos(a) - 0.022, CX + 0.02 + 0.23 * math.cos(a) + 0.022, 1.87, 1.94,
             CZ + 0.27 + 0.23 * math.sin(a) - 0.022, CZ + 0.27 + 0.23 * math.sin(a) + 0.022, "metal", 0.006)
    k.rod(p, (CX - 0.07, 1.96, CZ + 0.27), (CX + 0.11, 1.96, CZ + 0.27), 0.012, "plastic")
    for x in (CX - 0.07, CX + 0.11):
        k.rod(p, (x, 1.92, CZ + 0.27), (x, 1.96, CZ + 0.27), 0.010)
    # stirrer
    k.cyl(p, 0.14, 1.87, 1.92, (CX, CZ - 0.14), "y", 24, "metal", 0.008)
    k.cyl(p, 0.09, 1.92, 2.01, (CX, CZ - 0.14), "y", 20, "metal", 0.012)
    k.cyl(p, 0.11, 2.01, 2.17, (CX, CZ - 0.14), "y", 24, "plastic", 0.015)
    for i in range(12):
        a = i * math.pi / 6
        k.bx(p, CX + 0.11 * math.cos(a) - 0.007, CX + 0.11 * math.cos(a) + 0.007, 2.03, 2.15,
             CZ - 0.14 + 0.11 * math.sin(a) - 0.007, CZ - 0.14 + 0.11 * math.sin(a) + 0.007, "plastic", 0)
    k.cyl(p, 0.075, 2.17, 2.20, (CX, CZ - 0.14), "y", 20, "metal", 0.006)
    # feed pipe from the back
    k.hose(p, [(CX - 0.28, 1.82, CZ - 0.15), (CX - 0.30, 2.02, CZ - 0.20), (CX - 0.34, 2.08, CZ - 0.42),
               (CX - 0.36, 1.90, -0.715), (CX - 0.36, 1.00, -0.715), (CX - 0.36, 0.10, -0.715)], 0.040, "metal", 10)
    # sight tube
    x, z = CX - 0.25, CZ + math.sqrt(R * R - 0.25 ** 2) + 0.045
    k.rod(p, (x, 0.74, z), (x, 1.58, z), 0.016, "plastic", 10)
    for y in (0.74, 1.58):
        k.cyl(p, 0.028, y - 0.03, y + 0.03, (x, z), "y", 12)
        k.rod(p, (x, y, z - 0.07), (x, y, z), 0.018)
    for i in range(9):
        k.bx(p, x + 0.025, x + 0.050 + 0.020 * (i % 2 == 0), 0.82 + i * 0.085, 0.826 + i * 0.085, z - 0.050, z - 0.035,
             "plastic", 0)
    # thermometer and plate
    zf = CZ + R
    k.cyl(p, 0.075, zf - 0.02, zf + 0.055, (CX + 0.13, 1.42), "z", 28, "metal", 0.008)
    k.cyl(p, 0.060, zf + 0.055, zf + 0.058, (CX + 0.13, 1.42), "z", 28, "paper", 0)
    k.rod(p, (CX + 0.13, 1.42, zf + 0.061), (CX + 0.165, 1.45, zf + 0.061), 0.004, "plastic", 4)
    k.bx(p, CX - 0.04, CX + 0.22, 0.90, 1.06, zf - 0.012, zf + 0.008, "metal", 0.003)
    for i in range(4):
        k.bx(p, CX - 0.01, CX + 0.17 - i * 0.02, 1.025 - i * 0.032, 1.035 - i * 0.032, zf + 0.007, zf + 0.010,
             "plastic", 0)


def ladder(p):
    for z in (CZ - 0.18, CZ + 0.18):
        k.rod(p, (0.72, 0.0, z), (0.61, 1.92, z), 0.022, "metal", 10)
        k.rod(p, (0.61, 1.92, z), (0.50, 2.03, z), 0.022, "metal", 10)
        k.rod(p, (0.50, 2.03, z), (0.45, 1.84, z), 0.022, "metal", 10)
        for y in (0.72, 1.62):
            k.rod(p, (CX + 0.58, y, z), (0.72 - 0.11 * y / 1.92, y, z), 0.014)
    for i in range(6):
        y = 0.28 + i * 0.29
        k.rod(p, (0.72 - 0.11 * y / 1.92, y, CZ - 0.18), (0.72 - 0.11 * y / 1.92, y, CZ + 0.18), 0.016)


def steel_vat():
    p = k.prop("steel_vat")
    tank(p)
    fittings(p)
    ladder(p)
    hw, hd = W / 2, D / 2
    col = [(-hw, hw, 0.0, 1.75, -hd, 0.57), (-hw, hw, 1.75, H, -hd, 0.45), (CX - 0.2, CX + 0.2, 0.0, 0.5, 0.5, hd)]
    return k.done(p, W, H, D, col, 1.2)


BUILDERS = {"steel_vat": steel_vat}
