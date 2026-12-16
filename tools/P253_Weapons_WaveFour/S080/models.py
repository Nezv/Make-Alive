"""The five quiet weapons (S080), real sizes in metres, in kit.py's axes: the origin in the main hand, the weapon
pointing -z, the striking edge facing -y.

Anchors on each: `grip` (the main hand, at the origin), `edge` (where the blow lands best, on the striking
surface), `edge_start` and `edge_end` (the ends of the striking surface, near and far: sweep a trace between
them). Two-handed ones also have `support` (the other hand)."""
import math

from kit import Weapon, bar, blade, disc, loft, plate, smooth_curve, sweep, turned

STEEL = (0.42, 0.44, 0.47)
BRIGHT = (0.86, 0.87, 0.90)
BLACK = (0.022, 0.022, 0.026)
RUBBER = (0.018, 0.018, 0.020)
WALNUT = (0.12, 0.048, 0.018)
ASH = (0.50, 0.29, 0.11)
HICKORY = (0.36, 0.17, 0.055)
RED = (0.36, 0.014, 0.008)
DARK_RED = (0.17, 0.012, 0.009)
COATING = (0.045, 0.052, 0.060)
BLUE = (0.016, 0.065, 0.19)


def kitchen_knife():
    """A chef's knife, 20 cm blade, 33 cm over all: riveted black scales on a full tang, a bright ground edge."""
    w = Weapon("kitchen_knife", "Kitchen knife",
               {"metal": STEEL, "metal_worn": BRIGHT, "polymer": BLACK})
    heel, tip = -0.070, -0.272
    spine = smooth_curve([(heel, 0.0135), (-0.120, 0.0138), (-0.180, 0.0128), (-0.235, 0.0085), (tip, -0.002)], 18)
    edge = smooth_curve([(heel, -0.0335), (-0.115, -0.0335), (-0.170, -0.0285), (-0.230, -0.0165), (tip, -0.002)], 18)
    grind = [(s[0] * 0.5 + e[0] * 0.5, e[1] + (s[1] - e[1]) * 0.42) for s, e in zip(spine, edge)]
    n = len(spine)
    thick = [0.0017 * (1 - 0.6 * (i / (n - 1)) ** 2) for i in range(n)]
    thick[-1] = 0.0
    w.add(blade([spine, grind, edge], [thick, [t * 0.85 for t in thick], 0.0],
                ["metal", "metal_worn", "metal"]))
    # the bolster: the thick collar between blade and handle, its front leaning down to the heel
    w.add(loft([[(x * hx, y, z) for x, y, z in ring] for ring, hx in (
        ([(1, -0.0150, -0.058), (1, 0.0140, -0.058), (-1, 0.0140, -0.058), (-1, -0.0150, -0.058)], 0.0090),
        ([(1, -0.0170, -0.064), (1, 0.0140, -0.064), (-1, 0.0140, -0.064), (-1, -0.0170, -0.064)], 0.0072),
        ([(1, -0.0235, -0.074), (1, 0.0135, -0.071), (-1, 0.0135, -0.071), (-1, -0.0235, -0.074)], 0.0019))],
        "metal", 0.0009))
    # tang: a steel strip showing along the top and bottom of the handle, then the two scales
    outline = [(-0.060, 0.0137), (0.000, 0.0142), (0.045, 0.0128), (0.062, 0.0095), (0.064, -0.0150),
               (0.055, -0.0188), (0.040, -0.0140), (0.012, -0.0122), (-0.022, -0.0140), (-0.044, -0.0128),
               (-0.060, -0.0150)]
    w.add(plate(outline, 0.0022, "metal", 0.0006))
    scale = [(-0.058, 0.0128), (0.000, 0.0133), (0.044, 0.0119), (0.059, 0.0088), (0.061, -0.0143),
             (0.055, -0.0176), (0.040, -0.0130), (0.012, -0.0112), (-0.022, -0.0130), (-0.044, -0.0118),
             (-0.058, -0.0140)]
    cz, cy = 0.0, -0.001
    for side in (1, -1):
        inner = [(side * 0.0022, y, z) for z, y in scale]
        mid = [(side * 0.0078, y, z) for z, y in scale]
        outer = [(side * 0.0100, cy + (y - cy) * 0.74, cz + (z - cz) * 0.975) for z, y in scale]
        w.add(loft([inner, mid, outer], "polymer", 0.0005))
    for z in (-0.038, 0.000, 0.038):
        w.add(disc(z, -0.0002 if z < 0.03 else -0.0018, 0.0042, 0.0100))
    w.anchor(grip=(0, 0, 0), edge=(0, -0.0310, -0.145), edge_start=(0, -0.0335, heel), edge_end=(0, -0.002, tip))
    return w


def machete():
    """A 46 cm blade that widens towards the point, black coated with a bright edge, wooden scales, 60 cm over all."""
    w = Weapon("machete", "Machete",
               {"metal": STEEL, "metal_worn": BRIGHT, "wood": WALNUT, "paint": COATING})
    heel, tip = -0.066, -0.528
    spine = smooth_curve([(heel, 0.0165), (-0.200, 0.0195), (-0.340, 0.0245), (-0.440, 0.0265), (-0.495, 0.0230),
                          (-0.520, 0.0135), (tip, 0.0005)], 22)
    edge = smooth_curve([(heel, -0.0215), (-0.092, -0.0245), (-0.200, -0.0305), (-0.340, -0.0430),
                         (-0.430, -0.0480), (-0.492, -0.0340), (tip, 0.0005)], 22)
    n = len(spine)
    shoulder = [(s[0] * 0.30 + e[0] * 0.70, e[1] + (s[1] - e[1]) * 0.30) for s, e in zip(spine, edge)]
    flat = [(s[0] * 0.62 + e[0] * 0.38, e[1] + (s[1] - e[1]) * 0.64) for s, e in zip(spine, edge)]
    thick = [0.0021 - 0.0008 * (i / (n - 1)) for i in range(n)]
    thick[-1] = 0.0
    thick[-2] *= 0.7
    # spine -> a bare flat strip along the middle -> the coated cheek's end -> the ground edge
    w.add(blade([spine, flat, shoulder, edge], [thick, thick, [t * 0.9 for t in thick], 0.0],
                ["paint", "paint", "metal_worn", "paint"]))
    tang = [(-0.070, 0.0160), (0.030, 0.0150), (0.062, 0.0140), (0.074, 0.0050), (0.076, -0.0300),
            (0.064, -0.0335), (0.050, -0.0210), (0.020, -0.0170), (-0.030, -0.0195), (-0.070, -0.0215)]
    w.add(plate(tang, 0.0022, "metal", 0.0006))
    scale = [(-0.060, 0.0150), (0.030, 0.0140), (0.059, 0.0128), (0.070, 0.0045), (0.072, -0.0285),
             (0.064, -0.0312), (0.049, -0.0196), (0.020, -0.0158), (-0.030, -0.0182), (-0.060, -0.0200)]
    for side in (1, -1):
        inner = [(side * 0.0022, y, z) for z, y in scale]
        mid = [(side * 0.0095, y, z) for z, y in scale]
        outer = [(side * 0.0132, -0.003 + (y + 0.003) * 0.74, z * 0.97) for z, y in scale]
        w.add(loft([inner, mid, outer], "wood", 0.0007))
    for z, y in ((-0.040, -0.0020), (0.008, -0.0008), (0.052, -0.0060)):
        w.add(disc(z, y, 0.0048, 0.0132))
    w.anchor(grip=(0, 0, 0), edge=(0, -0.0462, -0.390), edge_start=(0, -0.0245, -0.092), edge_end=(0, -0.0340, -0.492))
    return w


def baseball_bat():
    """An ash bat, 84 cm, 6.6 cm barrel: taped grip, a knob, two painted bands and a hollowed end."""
    w = Weapon("baseball_bat", "Baseball bat",
               {"wood": ASH, "rubber": RUBBER, "paint": DARK_RED})
    butt = 0.100  # the knob's end, behind the hand

    def z(s):
        return butt - s

    profile = [(0.000, 0.0150), (0.004, 0.0245), (0.017, 0.0258), (0.023, 0.0215), (0.032, 0.0138),
               (0.060, 0.0124), (0.300, 0.0126), (0.380, 0.0146), (0.460, 0.0188), (0.540, 0.0244),
               (0.575, 0.0268), (0.581, 0.0270), (0.601, 0.0284), (0.607, 0.0288), (0.619, 0.0295),
               (0.625, 0.0299), (0.680, 0.0322), (0.750, 0.0331), (0.815, 0.0330), (0.832, 0.0312),
               (0.840, 0.0272), (0.840, 0.0200), (0.828, 0.0160)]
    painted = {10, 14}  # the two bands, by segment of the profile
    w.add(turned([(z(s), r) for s, r in profile], lambda a, i: "paint" if a in painted else "wood", n=20))
    # the tape: slanted overlapping turns, each lifting at one end
    start, step = 0.045, 0.0255
    for k in range(9):
        s0 = start + k * step
        w.add(turned([(z(s0), 0.0128), (z(s0 + 0.002), 0.0146), (z(s0 + step + 0.001), 0.0134),
                      (z(s0 + step + 0.002), 0.0124)], "rubber", n=14, shear=0.0045, caps=False))
    w.anchor(grip=(0, 0, 0), support=(0, 0, z(0.200)), edge=(0, -0.0325, z(0.710)),
             edge_start=(0, -0.0244, z(0.540)), edge_end=(0, -0.0320, z(0.825)))
    return w


def fire_axe():
    """A pick-head fire axe, 86 cm: red head with a bright bit and spike, a hickory haft with a swelling foot."""
    w = Weapon("fire_axe", "Fire axe",
               {"metal": STEEL, "metal_worn": BRIGHT, "wood": HICKORY, "rubber": RUBBER, "paint": RED})
    butt = 0.100

    def z(s):
        return butt - s

    # haft: (s, y bottom, y top, half width)
    haft = [(0.000, -0.0350, 0.0180, 0.0125), (0.012, -0.0385, 0.0195, 0.0150), (0.045, -0.0270, 0.0178, 0.0142),
            (0.090, -0.0185, 0.0165, 0.0125), (0.200, -0.0172, 0.0160, 0.0122), (0.400, -0.0180, 0.0168, 0.0128),
            (0.620, -0.0170, 0.0170, 0.0122), (0.730, -0.0185, 0.0185, 0.0132), (0.842, -0.0200, 0.0200, 0.0135)]
    w.add(bar([(z(s), y0, y1, hx) for s, y0, y1, hx in haft], "wood", 0.0016))
    # a rubber sleeve over the main hand
    sleeve = [(0.040, -0.0292, 0.0196, 0.0158), (0.050, -0.0275, 0.0194, 0.0155), (0.092, -0.0200, 0.0180, 0.0138),
              (0.165, -0.0188, 0.0175, 0.0135), (0.172, -0.0178, 0.0165, 0.0126)]
    w.add(bar([(z(s), y0, y1, hx) for s, y0, y1, hx in sleeve], "rubber", 0.0008))
    # the eye: the head's block around the haft
    s0, s1 = 0.752, 0.838
    w.add(bar([(z(s0), -0.0245, 0.0245, 0.0175), (z(s0 + 0.008), -0.0275, 0.0275, 0.0200),
               (z(s1 - 0.008), -0.0275, 0.0275, 0.0200), (z(s1), -0.0245, 0.0245, 0.0175)], "paint", 0.0015, 0.28))
    # the bit: columns from the side nearest the hand (heel) to the top of the head (toe)
    n = 13
    u = [i / (n - 1) for i in range(n)]
    root = [(z(s0 + 0.006 + (s1 - s0 - 0.012) * t), -0.022) for t in u]
    waist = smooth_curve([(z(0.760), -0.062), (z(0.795), -0.058), (z(0.832), -0.062)], n)
    grind = smooth_curve([(z(0.716), -0.112), (z(0.755), -0.128), (z(0.800), -0.131), (z(0.846), -0.120)], n)
    edge = smooth_curve([(z(0.704), -0.130), (z(0.748), -0.152), (z(0.802), -0.157), (z(0.854), -0.140)], n)
    w.add(blade([root, waist, grind, edge], [0.0170, 0.0085, 0.0052, 0.0],
                ["paint", "paint", "metal_worn", "paint"], 0.0008))
    # the pick: a four-sided spike, drooping a little, its last third bare
    mid = z(0.795)

    def ring(y, zc, hz, hx):
        return [(hx, y, zc), (0.0, y, zc + hz), (-hx, y, zc), (0.0, y, zc - hz)]

    spike = [ring(0.022, mid, 0.034, 0.0165), ring(0.052, mid + 0.001, 0.0200, 0.0112),
             ring(0.090, mid + 0.005, 0.0120, 0.0074), ring(0.112, mid + 0.009, 0.0078, 0.0050),
             ring(0.140, mid + 0.017, 0.0006, 0.0005)]
    w.add(loft(spike, lambda a, i: "paint" if a < 2 else "metal_worn", 0.0))
    # the wedge showing in the top of the eye
    w.add(plate([(z(0.838), -0.0120), (z(0.8425), -0.0105), (z(0.8425), 0.0105), (z(0.838), 0.0120)], 0.0035,
                "metal"))
    w.anchor(grip=(0, 0, 0), support=(0, 0, z(0.420)), edge=(0, -0.1568, z(0.800)),
             edge_start=(0, -0.1300, z(0.704)), edge_end=(0, -0.1400, z(0.854)))
    return w


def crowbar():
    """A 75 cm wrecking bar: six-sided stock, a goose neck ending in a split claw, a flat chisel at the other end."""
    w = Weapon("crowbar", "Crowbar",
               {"metal": STEEL, "metal_worn": BRIGHT, "paint": BLUE})

    def hexa(hx, hy):
        """Six sides, hx half across x, hy half in the bending plane."""
        return [(hx, -hy * 0.55), (hx, hy * 0.55), (0.0, hy), (-hx, hy * 0.55), (-hx, -hy * 0.55), (0.0, -hy)]

    R = 0.0132
    # chisel end (behind the hand) to the start of the neck
    path = [(0.112, -0.0165), (0.098, -0.0120), (0.070, -0.0028), (0.048, 0.0), (-0.520, 0.0)]
    secs = [hexa(0.0182, 0.0012), hexa(0.0176, 0.0040), hexa(0.0140, 0.0090), hexa(R, R), hexa(R, R)]
    # the goose neck: an arc turning down and back
    cz, cy, rad = -0.545, -0.056, 0.056
    path.append((cz, cy + rad))
    secs.append(hexa(R, R))
    for deg in range(105, 211, 15):
        a = math.radians(deg)
        path.append((cz + rad * math.cos(a), cy + rad * math.sin(a)))
        t = max(0.0, (deg - 150) / 60)  # the neck flattens into the claw
        secs.append(hexa(R + 0.0058 * t, R - 0.0056 * t))
    w.add(sweep(path, secs, lambda a, i: "metal_worn" if a < 2 else "paint", bev=0.0008))
    # the claw: two prongs leaving a V between them, bare at the points
    a = math.radians(210)
    p0 = (cz + rad * math.cos(a), cy + rad * math.sin(a))
    along = (-math.sin(a), math.cos(a))
    inward = (-math.cos(a), -math.sin(a))
    # (along, bend inwards, half width, half thickness, how far off the centre)
    reach = [(0.000, 0.0000, 0.0092, 0.0076, 0.0094), (0.020, 0.0034, 0.0068, 0.0060, 0.0100),
             (0.040, 0.0105, 0.0048, 0.0040, 0.0120), (0.060, 0.0210, 0.0024, 0.0010, 0.0142)]
    for side in (1, -1):
        pts, ss, xs = [], [], []
        for d, bend, hx, hy, off in reach:
            pts.append((p0[0] + along[0] * d + inward[0] * bend, p0[1] + along[1] * d + inward[1] * bend))
            ss.append([(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)])
            xs.append(side * off)
        w.add(sweep(pts, ss, lambda seg, i: "paint" if seg == 0 else "metal_worn", x=xs, bev=0.0006))
    tip_z, tip_y = pts[-1]
    w.anchor(grip=(0, 0, 0), support=(0, 0, -0.240), edge=(0, tip_y, tip_z),
             edge_start=(0, R, -0.520), edge_end=(0, cy, cz - rad - R))
    return w


NAMES = ["kitchen_knife", "machete", "baseball_bat", "fire_axe", "crowbar"]
BUILDERS = [kitchen_knife, machete, baseball_bat, fire_axe, crowbar]
