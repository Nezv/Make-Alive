"""The tall warehouse pallet rack (P373), not lootable: `pallet_rack_tall`. 2.90 x 4.00 x 1.10 m.

One bay: two braced upright frames on bolted foot plates with slotted front faces, two levels of box beams with safety
pins, and on the floor and the beams pallets of cartons, drums and wrapped loads."""
import common as c
import kit69 as k

W, H, D = 2.90, 4.00, 1.10
UX, FZ = 1.39, 0.50
BEAMS = (1.45, 2.75)


def frames(p):
    for sx in (-1, 1):
        x = sx * UX
        for z in (-FZ, FZ):
            k.bx(p, x - 0.045, x + 0.045, 0.012, H, z - 0.040, z + 0.040, "metal", 0.006)
            k.bx(p, x - 0.060, x + 0.060, 0.0, 0.012, z - 0.050, z + 0.050, "metal", 0.002)
            k.bolts(p, [(x - 0.050, 0.012, z), (x + 0.050, 0.012, z)], "+y", 0.008)
            for i in range(34):
                y = 0.18 + i * 0.11
                zf = z + 0.0395 if z > 0 else z - 0.041
                for dx in (-0.020, 0.014):
                    p.add("body", c.disc((x + dx + 0.003, y, z + 0.0408), "+z", 0.009, 4, "plastic"))
        for y in (0.20, 1.05, 1.90, 2.75, 3.60):
            k.beam(p, (x, y, -FZ), (x, y, FZ), 0.030, 0.045)
        for i, (y0, y1) in enumerate(((0.20, 1.05), (1.05, 1.90), (1.90, 2.75), (2.75, 3.60))):
            a, b = (-FZ, FZ) if i % 2 == 0 else (FZ, -FZ)
            k.beam(p, (x, y0, a), (x, y1, b), 0.026, 0.026)


def beams(p):
    for y in BEAMS:
        for z in (-FZ, FZ):
            k.bx(p, -UX + 0.045, UX - 0.045, y - 0.11, y, z - 0.028, z + 0.028, "enamel", 0.008)
            k.bx(p, -UX + 0.045, UX - 0.045, y - 0.070, y - 0.052, z + 0.028, z + 0.032, "metal", 0.001)
            for sx in (-1, 1):
                x0, x1 = sorted((sx * (UX - 0.13), sx * (UX - 0.045)))
                k.bx(p, x0, x1, y - 0.16, y + 0.02, z + 0.026, z + 0.044, "metal", 0.002)
                k.bolts(p, [(sx * (UX - 0.085), y - 0.135, z + 0.044), (sx * (UX - 0.085), y - 0.01, z + 0.044)], "+z",
                        0.011, 0.006)
        for x in (-0.9, -0.3, 0.3, 0.9):
            k.bx(p, x - 0.03, x + 0.03, y - 0.045, y - 0.012, -FZ + 0.02, FZ - 0.02, "metal")
    # a load label on the lower beam
    k.bx(p, -0.20, 0.20, BEAMS[0] - 0.100, BEAMS[0] - 0.010, FZ + 0.028, FZ + 0.032, "paper", 0.001)
    for i in range(3):
        k.bx(p, -0.17, 0.10 - i * 0.05, BEAMS[0] - 0.038 - i * 0.022, BEAMS[0] - 0.028 - i * 0.022,
             FZ + 0.0315, FZ + 0.0335, "plastic", 0)


def loads(p):
    # floor: drums on a pallet, and a stack of cartons
    k.pallet(p, -0.66, 0.0, 0.0, 1.15, 0.98)
    for x, z in ((-0.95, -0.21), (-0.35, -0.21), (-0.95, 0.20)):
        k.drum(p, x, 0.14, z, 0.27, 0.85, "plastic" if x < -0.5 else "metal")
    k.pallet(p, 0.66, 0.0, 0.0, 1.15, 0.98)
    for i, y in enumerate((0.14, 0.52)):
        for x in (0.39, 0.93):
            for z in (-0.23, 0.23):
                if i == 1 and x > 0.5 and z > 0:
                    continue
                k.carton(p, x, y, z, 0.52, 0.375, 0.44, "paper" if (i + (x > 0.5)) % 2 == 0 else "wood")
    # first level: cartons left, a wrapped load right
    y = BEAMS[0]
    k.pallet(p, -0.66, y, 0.0, 1.15, 1.02)
    for x in (-1.02, -0.66, -0.30):
        for j in range(2):
            k.carton(p, x, y + 0.14 + j * 0.34, 0.02, 0.35, 0.335, 0.80, "paper" if x != -0.66 else "wood")
    k.pallet(p, 0.66, y, 0.0, 1.15, 1.02)
    k.bx(p, 0.14, 1.18, y + 0.14, y + 1.00, -0.45, 0.45, "enamel", 0.07, 2)
    for t in (0.34, 0.60, 0.82):
        k.bx(p, 0.135, 1.185, y + t, y + t + 0.015, -0.455, 0.455, "plastic", 0.001)
    k.bx(p, 0.45, 0.75, y + 0.42, y + 0.56, 0.45, 0.458, "paper", 0.001)
    # top level: sacks left, cartons right
    y = BEAMS[1]
    k.pallet(p, -0.66, y, 0.0, 1.15, 1.02)
    for j in range(3):
        for i, x in enumerate((-0.93, -0.39)):
            size = (0.50, 0.17, 0.86)
            off = c.Vector((x + 0.015 * (j % 2), y + 0.14 + 0.085 + j * 0.165, 0.0))
            p.add("body", c.soft_box(size, 0.075, lambda q, off=off: q + off, flat=(3, 1, 4), round_=2, slot="fabric"))
    k.pallet(p, 0.66, y, 0.0, 1.15, 1.02)
    for x, w, h in ((0.36, 0.48, 0.62), (0.90, 0.52, 0.44)):
        k.carton(p, x, y + 0.14, 0.0, w, h, 0.82)


def pallet_rack_tall():
    p = k.prop("pallet_rack_tall")
    frames(p)
    beams(p)
    loads(p)
    hw, hd = W / 2, D / 2
    col = [(sx * UX - 0.06, sx * UX + 0.06, 0.0, H, -hd, hd) for sx in (-1, 1)]
    col += [(-hw, hw, y - 0.11, y + 0.90, -hd, hd) for y in BEAMS]
    col += [(-hw, hw, 0.0, 1.0, -hd, hd)]
    return k.done(p, W, H, D, col)


BUILDERS = {"pallet_rack_tall": pallet_rack_tall}
