"""The upright arcade machine (P373 batch 63), not lootable: `arcade_cabinet`. 0.73 x 1.84 x 0.87 m.

A classic stand-up cabinet against a wall: shaped side boards with edge moulding, a lit marquee, a leaning screen in
its bezel showing an invented blocky runner game, a sloped control deck with a ball-top stick and six buttons, start buttons, the
coin door with two slots and a lock, a kick plate, speaker slots, levelling feet and the mains cable."""
import math

import common as c
from common import kit

W, H, D = 0.73, 1.82, 0.87
HW, BACK, FRONT = W / 2, -D / 2, D / 2
IN = 0.320                      # the side boards' inner faces
# the side boards' outline (z, y)
SIDE = [(-0.420, 0.030), (0.270, 0.030), (0.270, 0.830), (0.420, 0.900, 0.02), (0.420, 0.980, 0.02),
        (0.150, 1.075), (0.020, 1.540), (0.215, 1.600, 0.02), (0.215, 1.790, 0.03), (0.150, 1.820),
        (-0.420, 1.820, 0.04)]


def sides(p):
    for s in (-1, 1):
        xa, xb = sorted((s * IN, s * (HW - 0.012)))
        p.add("body", kit.prism(SIDE, xa, xb, slot="enamel", bev=0.004, seg=1))
        edge = [(s * (HW - 0.015), y, z) for z, y in (q[:2] for q in SIDE)]
        p.add("body", c.tube(edge, 0.011, 6, slot="plastic"))
        # side art: a lightning bolt and two stripes
        xa, xb = sorted((s * (HW - 0.012), s * (HW - 0.009)))
        bolt = [(-0.150, 1.480), (0.000, 1.480), (-0.110, 1.150), (0.010, 1.150), (-0.250, 0.650), (-0.180, 1.020),
                (-0.280, 1.020)]
        p.add("body", kit.prism(bolt, xa, xb, slot="fabric", bev=0))
        for k in (0, 1):
            stripe = [(-0.400, 0.200 + 0.120 * k), (0.250, 0.520 + 0.120 * k), (0.250, 0.580 + 0.120 * k),
                      (-0.400, 0.260 + 0.120 * k)]
            p.add("body", kit.prism(stripe, xa, xb, slot="metal" if k else "plastic", bev=0))
        for z in (-0.370, 0.220):
            p.add("body", kit.cyl(0.026, 0.0, 0.032, (s * 0.335, z), "y", 12, slot="metal", bev=0.003))


def shell(p):
    p.add("body", c.box(-IN, IN, 0.050, 1.800, -0.420, -0.390, slot="wood", bev=0.002, seg=1))       # back
    p.add("body", c.box(-IN, IN, 1.770, 1.815, -0.390, 0.150, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-IN, IN, 0.050, 0.850, 0.200, 0.250, slot="plastic", bev=0.004, seg=1))     # front lower
    p.add("body", c.box(-IN, IN, 0.050, 0.170, 0.250, 0.262, slot="metal", bev=0.003, seg=1))       # kick plate
    for i in range(10):     # back vents
        p.add("body", c.box(-0.200, 0.200, 0.300 + 0.030 * i, 0.312 + 0.030 * i, -0.430, -0.420, slot="plastic",
                            bev=0))
    p.add("body", c.tube([(0.200, 0.200, -0.424), (0.200, 0.030, -0.424), (0.150, 0.010, -0.420),
                          (-0.100, 0.010, -0.422)], 0.008, 8, closed=False, slot="plastic"))


def coin_door(p):
    p.add("body", c.box(-0.170, 0.170, 0.300, 0.660, 0.250, 0.270, slot="metal", bev=0.008))
    for x in (-0.070, 0.070):
        p.add("body", c.box(x - 0.038, x + 0.038, 0.520, 0.620, 0.270, 0.284, slot="plastic", bev=0.006, seg=1))
        p.add("body", c.box(x - 0.004, x + 0.004, 0.545, 0.600, 0.284, 0.288, slot="metal", bev=0))
        p.add("body", c.box(x - 0.024, x + 0.024, 0.440, 0.485, 0.270, 0.281, slot="enamel", bev=0.004, seg=1))
    p.add("body", kit.cyl(0.016, 0.270, 0.282, (0.0, 0.360), "z", 14, slot="enamel", bev=0.002))
    p.add("body", c.box(-0.002, 0.002, 0.350, 0.370, 0.282, 0.284, slot="plastic", bev=0))


def deck(p):
    # the control deck: from the screen's foot (z .15, y 1.035) down to the front lip
    prof = [(0.150, 0.860), (0.400, 0.900), (0.400, 0.945, 0.01), (0.140, 1.040)]
    p.add("body", kit.prism(prof, -IN, IN, slot="metal", bev=0.006, seg=1))
    ang = math.atan2(1.040 - 0.945, 0.260)

    def on(z):
        return 1.040 - (z - 0.140) * (0.095 / 0.260)

    def stand(pieces, z):
        for q in pieces:
            q.rot_x(ang, (0, on(z), z))
        p.add("body", *pieces)

    z, x = 0.290, -0.175
    y = on(z)
    stand([kit.cyl(0.045, y, y + 0.008, (x, z), "y", 20, slot="plastic", bev=0.002),
           kit.cyl(0.009, y, y + 0.075, (x, z), "y", 10, slot="metal", bev=0),
           kit.lathe([(y + 0.060, 0.012), (y + 0.070, 0.027), (y + 0.085, 0.031), (y + 0.102, 0.022),
                      (y + 0.108, 0.0)], (x, 0, z), "y", 16, slot="enamel", bev=0)], z)
    for i in range(3):
        for j, slot in ((0, "enamel"), (1, "paper")):
            x, z = 0.035 + 0.080 * i + 0.022 * j, 0.255 + 0.075 * j - (0.010 if i == 1 else 0.0)
            y = on(z)
            stand([kit.cyl(0.028, y, y + 0.007, (x, z), "y", 16, slot="plastic", bev=0.001),
                   kit.cyl(0.021, y, y + 0.018, (x, z), "y", 16, slot=slot, bev=0.003)], z)
    for x in (-0.045, 0.005):
        z = 0.180
        y = on(z)
        stand([kit.cyl(0.016, y, y + 0.012, (x, z), "y", 12, slot="paper", bev=0.002)], z)


def screen(p):
    pivot = (0.0, 1.040, 0.140)
    lean = -math.atan2(0.130, 0.480)

    def tip(q):
        p.add("body", q.rot_x(lean, pivot))

    z = 0.130
    tip(c.box(-IN, IN, 1.030, 1.540, z - 0.040, z - 0.015, slot="plastic", bev=0.002, seg=1))
    tip(c.frame_loft(-IN, IN, 1.030, 1.540, [(0.0, z - 0.015), (0.0, z + 0.010), (0.045, z + 0.010),
                                             (0.065, z - 0.012), (0.065, z - 0.015)], slot="plastic"))
    tip(c.box(-0.240, 0.240, 1.105, 1.470, z - 0.015, z - 0.008, slot="metal", bev=0.001, seg=1))

    def pixel(x, y, w, h, slot):
        tip(c.box(x, x + w, y, y + h, z - 0.008, z - 0.005, slot=slot, bev=0))

    # an invented side-on runner: ground, ledges, coins, a little figure, a moon and the score
    for k in range(14):
        pixel(-0.224 + 0.032 * k, 1.130, 0.030, 0.022 if k % 5 != 3 else 0.008, "fabric")
    for x, y, n in ((-0.190, 1.230, 4), (0.010, 1.290, 3), (0.110, 1.205, 3)):
        for k in range(n):
            pixel(x + 0.026 * k, y, 0.023, 0.016, "fabric")
    for x, y in ((-0.170, 1.265), (-0.130, 1.265), (0.035, 1.325), (0.140, 1.240)):
        pixel(x, y + 0.007, 0.014, 0.007, "paper")
        pixel(x + 0.0035, y, 0.007, 0.021, "paper")
    for x, y, w, h in ((0.000, 0.000, 0.008, 0.022), (0.022, 0.006, 0.008, 0.022), (0.006, 0.022, 0.022, 0.030),
                       (0.008, 0.054, 0.020, 0.018), (-0.008, 0.036, 0.014, 0.008), (0.028, 0.030, 0.014, 0.008)):
        pixel(-0.075 + x, 1.152 + y, w, h, "enamel")
    for x, y, w in ((0.150, 1.390, 0.024), (0.142, 1.402, 0.040), (0.150, 1.414, 0.024)):
        pixel(x, y, w, 0.012, "paper")
    for k in range(7):
        pixel(-0.215 + 0.030 * k, 1.440, 0.018, 0.016, "paper")


def marquee(p):
    z = 0.195
    p.add("body", c.box(-IN, IN, 1.600, 1.775, z - 0.060, z, slot="enamel", bev=0.004, seg=1))
    for y in (1.592, 1.768):
        p.add("body", c.box(-IN, IN, y, y + 0.022, z - 0.010, z + 0.018, slot="metal", bev=0.004, seg=1))
    for i, w in enumerate((0.070, 0.070, 0.028, 0.070, 0.070, 0.070)):
        x = -0.235 + 0.094 * i
        p.add("body", c.box(x - w / 2, x + w / 2, 1.640, 1.735, z, z + 0.006, slot="plastic", bev=0.002, seg=1))
        p.add("body", c.box(x - w / 6, x + w / 6, 1.665, 1.712, z + 0.006, z + 0.008, slot="paper", bev=0))
    # the speaker board under the marquee, facing down at the player
    p.add("body", kit.prism([(0.020, 1.535), (0.200, 1.592), (0.200, 1.602), (0.000, 1.560)], -IN, IN, slot="wood",
                            bev=0.002, seg=1))
    for x in (-0.170, 0.170):
        for k in range(5):
            zz = 0.060 + 0.026 * k
            slot_ = c.box(x - 0.055, x + 0.055, 1.535 + (zz - 0.020) * 0.317 - 0.004,
                          1.535 + (zz - 0.020) * 0.317 + 0.001, zz, zz + 0.012, slot="plastic", bev=0)
            p.add("body", slot_)


def arcade_cabinet():
    p = c.Prop("arcade_cabinet", "arcade_cabinet")
    sides(p)
    shell(p)
    coin_door(p)
    deck(p)
    screen(p)
    marquee(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.05, 0.30)
    p.col = [(-HW, HW, 0.0, H + 0.015, BACK, FRONT)]
    return p


BUILDERS = {"arcade_cabinet": arcade_cabinet}
