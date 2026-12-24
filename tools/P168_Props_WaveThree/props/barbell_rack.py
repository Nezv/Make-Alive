"""The squat rack with its loaded barbell (batch 66), not lootable: `barbell_rack`. 2.20 x 2.05 x 1.20 m.

Against the wall: two tall uprights with a row of pin holes, J hooks holding the bar, safety arms, plate pegs with
spare plates at the back and the floor feet. The lifter stands between the arms."""
import common as c
from common import kit
import gym66kit as g

W, H, D = 2.20, 2.05, 1.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
UX, UZ = 0.610, -0.180
BAR_Y, BAR_Z = 1.420, UZ + 0.090


def plate(p, x0, x1, y, z, r):
    """A bumper plate on an x axis: a thick rim, a sunk face and a steel hub."""
    p.add("body", kit.lathe([(x0 + 0.008, 0.028), (x0 + 0.008, r - 0.040), (x0, r - 0.028), (x0, r - 0.006), (x0 + 0.006, r),
                             (x1 - 0.006, r), (x1, r - 0.006), (x1, r - 0.028), (x1 - 0.008, r - 0.040), (x1 - 0.008, 0.028)],
                            (0, y, z), "x", 24, slot="plastic", bev=0, closed=True))
    p.add("body", kit.lathe([(x0 + 0.003, 0.028), (x0 + 0.003, 0.070), (x1 - 0.003, 0.070), (x1 - 0.003, 0.028)],
                            (0, y, z), "x", 14, slot="metal", bev=0, closed=True))


def frame(p):
    for s in (-1, 1):
        x = s * UX
        g.box(p, x - 0.038, x + 0.038, 0.010, H - 0.010, UZ - 0.038, UZ + 0.038, "enamel", 0.008, 2)
        g.box(p, x - 0.041, x + 0.041, H - 0.020, H, UZ - 0.041, UZ + 0.041, "plastic", 0.006)
        g.box(p, x - 0.040, x + 0.040, 0.0, 0.076, BACK, FRONT, "metal", 0.010, 2)
        for z in (BACK + 0.050, FRONT - 0.050):
            g.box(p, x - 0.048, x + 0.048, 0.0, 0.010, z - 0.048, z + 0.048, "plastic", 0.002)
        g.bar(p, [(x, 0.070, BACK + 0.110), (x, 0.520, UZ - 0.030)], 0.032, "metal", 0, 8)
        for i in range(24):
            p.add("body", c.disc((x, 0.350 + 0.070 * i, UZ + 0.0386), "+z", 0.013, 10, slot="plastic"))
        for i in range(6):
            g.box(p, x - 0.012, x + 0.012, 0.490 + 0.280 * i, 0.502 + 0.280 * i, UZ + 0.038, UZ + 0.0395, "paper", 0)
        # the J hook the bar rests in
        hook = [(UZ + 0.038, BAR_Y - 0.130), (UZ + 0.038, BAR_Y - 0.017), (BAR_Z + 0.022, BAR_Y - 0.017),
                (BAR_Z + 0.022, BAR_Y + 0.035), (BAR_Z + 0.048, BAR_Y + 0.035), (BAR_Z + 0.048, BAR_Y - 0.045),
                (UZ + 0.070, BAR_Y - 0.130)]
        p.add("body", kit.prism(hook, x - 0.030, x + 0.030, slot="metal", bev=0.004))
        # the safety arm
        g.box(p, x - 0.026, x + 0.026, 0.720, 0.780, UZ + 0.038, FRONT - 0.040, "metal", 0.008, 2)
        g.box(p, x - 0.030, x + 0.030, 0.778, 0.790, UZ + 0.050, FRONT - 0.050, "plastic", 0.004)
        g.box(p, x - 0.044, x + 0.044, 0.700, 0.800, UZ - 0.046, UZ + 0.046, "metal", 0.006)
        # pegs for the spare plates, at the back of each upright
        for y, r, n in ((0.360, 0.200, 2), (0.860, 0.160, 1), (1.300, 0.115, 1)):
            a, b = sorted((s * (UX + 0.030), s * (UX + 0.250)))
            g.cyl(p, "x", a, b, (y, UZ - 0.115), 0.024, "metal", 14)
            g.box(p, x - 0.030, x + 0.030, y - 0.035, y + 0.035, UZ - 0.140, UZ - 0.030, "metal", 0.006)
            for k in range(n):
                a, b = sorted((s * (UX + 0.050 + 0.062 * k), s * (UX + 0.105 + 0.062 * k)))
                plate(p, a, b, y, UZ - 0.115, r)
    g.box(p, -UX, UX, 1.930, 1.990, UZ - 0.030, UZ + 0.030, "enamel", 0.008)
    g.box(p, -UX, UX, 0.090, 0.150, UZ - 0.030, UZ + 0.030, "enamel", 0.008)
    g.cyl(p, "x", -UX, UX, (1.860, UZ + 0.110), 0.017, "metal", 14)
    for s in (-1, 1):
        g.box(p, s * UX - 0.025, s * UX + 0.025, 1.840, 1.880, UZ + 0.030, UZ + 0.130, "metal", 0.005)


def barbell(p):
    g.cyl(p, "x", -0.740, 0.740, (BAR_Y, BAR_Z), 0.015, "metal", 16, 0)
    for s in (-1, 1):
        def turned(t0, t1, r, slot="metal", n=20):
            a, b = sorted((s * t0, s * t1))
            g.cyl(p, "x", a, b, (BAR_Y, BAR_Z), r, slot, n)
        turned(0.690, 0.722, 0.034)
        turned(0.722, HW, 0.025)
        for t0 in (0.724, 0.782):
            a, b = sorted((s * t0, s * (t0 + 0.054)))
            plate(p, a, b, BAR_Y, BAR_Z, 0.225 if t0 < 0.75 else 0.170)
        turned(0.840, 0.875, 0.040, "enamel", 14)


def barbell_rack():
    p = c.Prop("barbell_rack", "barbell_rack")
    frame(p)
    barbell(p)
    col = []
    for s in (-1, 1):
        a, b = sorted((s * (UX - 0.048), s * (UX + 0.048)))
        col.append((a, b, 0.0, H, BACK, UZ + 0.14))
        col.append((a, b, 0.0, 0.08, UZ + 0.14, FRONT))
        col.append((a, b, 0.70, 0.80, UZ + 0.14, FRONT))
        a, b = sorted((s * (UX + 0.048), s * HW))
        col.append((a, b, 0.16, 1.66, UZ - 0.32, BAR_Z + 0.23))
    col.append((-UX, UX, BAR_Y - 0.02, BAR_Y + 0.02, BAR_Z - 0.02, BAR_Z + 0.02))
    return g.finish(p, W, H, D, BAR_Y, BAR_Z, col=col)


BUILDERS = {"barbell_rack": barbell_rack}
