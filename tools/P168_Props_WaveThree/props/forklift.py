"""The counterbalance forklift (P373), not lootable: `forklift`. 1.24 x 2.20 x 3.00 m.

Forks towards the front: mast rails with cross members, carriage with a load backrest and two L forks, tilt and lift
rams with chains and hoses; a body with a rounded counterweight, engine cover, seat, steering wheel, levers, lamps,
an overhead guard with a beacon, and four tyres."""
import common as c
from common import kit
import kit69 as k

W, H, D = 1.24, 2.20, 3.00
BZ0, BZ1 = -1.50, 0.40          # the truck behind the mast


def body(p):
    # counterweight: rounded at the back
    pts = [(-0.55, -1.00), (-0.55, -1.34, 0.0), (-0.40, -1.50, 0.0), (0.40, -1.50, 0.0), (0.55, -1.34), (0.55, -1.00)]
    p.add("body", kit.plan([(x, z, 0.14) for x, z, *_ in pts], 0.20, 1.12, slot="enamel", bev=0.025, seg=2))
    k.bx(p, -0.40, 0.40, 0.55, 0.60, -1.499, -1.49, "plastic")
    for i in range(6):
        k.bx(p, -0.28, 0.28, 0.68 + i * 0.045, 0.70 + i * 0.045, -1.499, -1.49, "plastic", 0.002)
    k.bx(p, -0.09, 0.09, 0.24, 0.36, -1.499, -1.47, "metal", 0.008)       # tow pin
    k.cyl(p, 0.022, 0.20, 0.42, (0.0, -1.476), "y", 10)
    # chassis and side steps
    k.bx(p, -0.36, 0.36, 0.20, 0.75, -1.02, 0.35, "enamel", 0.02)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.36, s * 0.56))
        k.bx(p, x0, x1, 0.34, 0.42, -0.55, 0.00, "metal", 0.006)
        for i in range(5):
            k.bx(p, x0 + 0.02, x1 - 0.02, 0.42, 0.428, -0.50 + i * 0.10, -0.47 + i * 0.10, "plastic", 0.001)
        x0, x1 = sorted((s * 0.34, s * 0.555))
        k.bx(p, x0, x1, 0.62, 1.00, -1.02, -0.55, "enamel", 0.04)          # rear fenders/tanks
        # front fender arching over the drive wheel
        arc = [(-0.02, 0.50), (0.02, 0.70), (0.14, 0.76), (0.34, 0.76), (0.46, 0.66)]
        for (z0, y0), (z1, y1) in zip(arc, arc[1:]):
            k.beam(p, (s * 0.47, y0, z0), (s * 0.47, y1, z1), 0.19, 0.035, "enamel")
    # engine hood under the seat
    p.add("body", kit.prism([(-1.02, 0.75), (-0.40, 0.75), (-0.40, 1.03, 0.07), (-1.02, 1.12, 0.03)], -0.40, 0.40,
                            slot="enamel", bev=0.01, seg=2))
    for s in (-1, 1):
        for i in range(5):
            x0, x1 = sorted((s * 0.40, s * 0.406))
            k.bx(p, x0, x1, 0.80 + i * 0.035, 0.815 + i * 0.035, -0.90, -0.60, "plastic", 0)
    # floor plate and dash
    k.bx(p, -0.36, 0.36, 0.55, 0.59, -0.40, 0.30, "plastic", 0.004)
    p.add("body", kit.prism([(0.14, 0.59), (0.40, 0.59), (0.40, 1.18, 0.05), (0.24, 1.20, 0.04)], -0.50, 0.50,
                            slot="enamel", bev=0.012, seg=2))
    k.bx(p, -0.20, 0.20, 1.19, 1.215, 0.25, 0.37, "plastic", 0.006)
    for x in (-0.12, 0.0, 0.12):
        k.cyl(p, 0.035, 1.215, 1.224, (x, 0.31), "y", 14, "paper")
    # seat
    for dy, z, size in ((1.14, -0.68, (0.46, 0.12, 0.42)), (1.38, -0.88, (0.44, 0.44, 0.11))):
        off = c.Vector((0.0, dy + (0.0 if size[1] < 0.2 else 0.02), z))
        p.add("body", c.soft_box(size, 0.045, lambda q, off=off: q + off, flat=(5, 2, 5), round_=2, slot="fabric"))
    # steering column and wheel, tilted back
    k.rod(p, (0.0, 0.95, 0.20), (0.0, 1.31, -0.08), 0.032, "plastic", 10)
    ring = []
    import math
    for i in range(24):
        a = 2 * math.pi * i / 24
        ring.append((0.17 * math.cos(a), 1.32 + 0.11 * math.sin(a), -0.09 + 0.128 * math.sin(a)))
    p.add("body", c.tube(ring, 0.018, 8, slot="plastic"))
    for i in (0, 9, 15):
        k.rod(p, (0.0, 1.32, -0.09), ring[i], 0.011, "metal")
    k.cyl(p, 0.022, 0.16, 0.20, (1.36, -0.05), "x", 10, "plastic")
    # levers
    for i, x in enumerate((0.27, 0.34, 0.41)):
        k.rod(p, (x, 1.10, 0.26), (x, 1.38, 0.10), 0.009)
        k.lathe(p, [(-0.025, 0.010), (-0.012, 0.024), (0.012, 0.024), (0.025, 0.010)], (x, 1.40, 0.09), "y", 10, "plastic")


def guard(p):
    for s in (-1, 1):
        x = s * 0.49
        k.beam(p, (x, 1.00, 0.34), (x, 2.08, 0.16), 0.055, 0.075, "plastic", 0.01)
        k.beam(p, (x, 1.00, -1.03), (x, 2.10, -0.98), 0.055, 0.075, "plastic", 0.01)
        k.beam(p, (x, 2.09, 0.19), (x, 2.11, -1.03), 0.06, 0.06, "plastic", 0.012)
        # work lamps
        k.bx(p, x - 0.065, x + 0.065, 1.86, 1.97, 0.20, 0.28, "plastic", 0.02)
        k.bx(p, x - 0.048, x + 0.048, 1.875, 1.955, 0.28, 0.292, "enamel", 0.006)
        k.bx(p, x - 0.07, x + 0.07, 0.93, 1.02, -1.52 + 0.02, -1.44, "plastic", 0.012)
    for z in (0.17, -0.10, -0.33, -0.56, -0.79, -1.01):
        k.beam(p, (-0.49, 2.11, z), (0.49, 2.11, z), 0.055, 0.032, "plastic", 0.006)
    k.cyl(p, 0.06, 2.12, 2.14, (0.30, -0.85), "y", 14, "metal")
    k.lathe(p, [(0.0, 0.048), (0.035, 0.046), (0.055, 0.030), (0.060, 0.0)], (0.30, 2.14, -0.85), "y", 14, "enamel")
    # exhaust
    k.rod(p, (-0.30, 0.45, -1.49), (-0.30, 0.45, -1.52 + 0.025), 0.04, "metal", 12)


def mast(p):
    for s in (-1, 1):
        x = s * 0.36
        k.bx(p, x - 0.045, x + 0.045, 0.14, 2.18, 0.46, 0.55, "metal", 0.006)
        k.bx(p, x - 0.014, x + 0.014, 0.14, 2.18, 0.55, 0.557, "plastic", 0)
        k.bx(p, x - s * 0.080 - 0.030, x - s * 0.080 + 0.030, 0.25, 2.12, 0.47, 0.53, "metal", 0.006)
        # tilt ram and lift chain
        k.rod(p, (s * 0.30, 0.66, 0.02), (s * 0.30, 0.82, 0.30), 0.040, "plastic", 12)
        k.rod(p, (s * 0.30, 0.82, 0.30), (s * 0.30, 0.90, 0.46), 0.022, "metal", 10)
        for i in range(24):
            y = 0.62 + i * 0.062
            k.bx(p, s * 0.175 - 0.014, s * 0.175 + 0.014, y, y + 0.050, 0.548, 0.560 + 0.004 * (i % 2), "plastic", 0.002)
        k.lathe(p, [(-0.022, 0.02), (-0.022, 0.055), (0.022, 0.055), (0.022, 0.02)], (s * 0.175, 2.11, 0.55), "x", 16)
        k.hose(p, [(s * 0.12, 0.75, 0.42), (s * 0.13, 1.4, 0.44), (s * 0.20, 1.95, 0.44), (s * 0.24, 1.5, 0.45),
                   (s * 0.27, 1.0, 0.46)], 0.012)
    for y in (0.20, 1.10, 2.14):
        k.bx(p, -0.34, 0.34, y - 0.04, y + 0.04, 0.45, 0.50, "metal", 0.006)
    k.cyl(p, 0.050, 0.16, 1.35, (0.0, 0.49), "y", 16, "plastic")
    k.cyl(p, 0.030, 1.35, 2.12, (0.0, 0.49), "y", 12)


def carriage(p):
    for y in (0.22, 0.56):
        k.bx(p, -0.53, 0.53, y - 0.06, y + 0.06, 0.565, 0.615, "metal", 0.008)
        k.bolts(p, [(x, y, 0.615) for x in (-0.45, -0.05, 0.05, 0.45)], "+z", 0.014)
    # load backrest
    for x in (-0.50, -0.25, 0.0, 0.25, 0.50):
        k.bx(p, x - 0.016, x + 0.016, 0.62, 1.32, 0.575, 0.605, "metal", 0.004)
    for y in (0.96, 1.32):
        k.bx(p, -0.53, 0.53, y - 0.022, y + 0.022, 0.572, 0.608, "metal", 0.006)
    for s in (-1, 1):
        x = s * 0.27
        p.add("body", kit.prism([(0.615, 0.0), (1.50, 0.0), (1.50, 0.018), (0.95, 0.055), (0.675, 0.065, 0.03),
                                 (0.675, 0.66), (0.615, 0.66)], x - 0.060, x + 0.060, slot="metal", bev=0.006, seg=1))


def forklift():
    p = k.prop("forklift")
    body(p)
    guard(p)
    mast(p)
    carriage(p)
    for s in (-1, 1):
        k.wheel(p, s * 0.50, 0.31, 0.19, 0.31, 0.22, "enamel")
        k.wheel(p, s * 0.45, 0.24, -1.08, 0.24, 0.17, "enamel")
    hw, hd = W / 2, D / 2
    col = [(-0.62, 0.62, 0.0, 1.20, -hd, 0.42), (-0.55, 0.55, 1.20, H, -1.10, 0.35), (-0.55, 0.55, 0.0, H, 0.42, 0.66),
           (-0.34, 0.34, 0.0, 0.07, 0.66, hd), (-hw, hw, 0.0, 0.62, -0.1, 0.5)]
    return k.done(p, W, H, D, col, 1.1, 0.5)


BUILDERS = {"forklift": forklift}
