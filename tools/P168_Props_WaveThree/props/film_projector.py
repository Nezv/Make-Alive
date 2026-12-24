"""The 35 mm film projector (P373 batch 63), not lootable: `film_projector`. 0.70 x 1.95 x 1.20 m.

The booth machine on its pedestal, lens towards +z: a heavy round foot and column, the film head with its gate door,
sprockets and lens barrel, the lamp house behind with vents and chimney, the two big spoked reels on their arms in
front of and behind the head with film run between them, and the motor, knobs and cables."""
import math

import common as c
from common import kit

W, H, D = 0.70, 1.95, 1.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
AXIS = 1.270                    # the light's height
FEED = (1.680, 0.270)           # reel centres (y, z)
TAKE = (0.700, 0.320)
R = 0.250
RX = 0.075                      # the reels' plane, on the operator's side


def pedestal(p):
    p.add("body", kit.lathe([(0.0, 0.300), (0.030, 0.300), (0.060, 0.240), (0.090, 0.110), (0.130, 0.095)],
                            (-0.040, 0, -0.130), "y", 28, slot="metal", bev=0.006))
    for k in range(4):
        a = math.pi * (k + 0.5) / 2
        p.add("body", kit.cyl(0.020, 0.030, 0.062, (-0.040 + 0.250 * math.cos(a), -0.130 + 0.250 * math.sin(a)), "y",
                              8, slot="plastic", bev=0.003))
    p.add("body", kit.lathe([(0.120, 0.085), (0.860, 0.065), (0.940, 0.090), (0.990, 0.090)], (-0.040, 0, -0.130),
                            "y", 24, slot="enamel", bev=0.004))
    p.add("body", c.box(-0.180, 0.050, 0.990, 1.040, -0.480, 0.200, slot="metal", bev=0.014))


def lamp_house(p):
    p.add("body", c.box(-0.260, 0.090, 1.040, 1.470, -0.520, -0.120, slot="enamel", bev=0.040, seg=2))
    for i in range(8):
        y = 1.120 + 0.035 * i
        p.add("body", c.box(0.090, 0.096, y, y + 0.014, -0.470, -0.200, slot="plastic", bev=0.002, seg=1))
        p.add("body", c.box(-0.266, -0.260, y, y + 0.014, -0.470, -0.200, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.lathe([(1.470, 0.085), (1.500, 0.070), (1.660, 0.062)], (-0.085, 0, -0.370), "y", 20,
                            slot="metal", bev=0.004))
    p.add("body", kit.lathe([(1.660, 0.100), (1.690, 0.096), (1.720, 0.030)], (-0.085, 0, -0.370), "y", 20,
                            slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.100, -0.560, -0.520, (-0.085, AXIS), "z", 24, slot="metal", bev=0.008))
    p.add("body", kit.cyl(0.030, -0.600, -0.560, (-0.085, AXIS), "z", 14, slot="plastic", bev=0.006))
    p.add("body", kit.cyl(0.070, -0.120, -0.070, (-0.085, AXIS), "z", 24, slot="metal", bev=0.004))


def head(p):
    p.add("body", c.box(-0.230, 0.000, 1.040, 1.500, -0.070, 0.150, slot="enamel", bev=0.030, seg=2))
    # the film side: plate, sprockets, rollers and the gate
    p.add("body", c.box(0.000, 0.014, 1.070, 1.470, -0.055, 0.140, slot="metal", bev=0.004, seg=1))
    for y, z, r in ((1.420, 0.085, 0.036), (1.125, 0.085, 0.036), (1.405, -0.010, 0.018), (1.140, -0.010, 0.018)):
        p.add("body", kit.cyl(r, 0.014, 0.060, (y, z), "x", 16, slot="metal", bev=0.003))
        p.add("body", kit.cyl(r + 0.006, 0.060, 0.068, (y, z), "x", 16, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.008, 0.068, 0.082, (y, z), "x", 8, slot="plastic", bev=0.001))
    p.add("body", c.box(0.014, 0.060, 1.215, 1.330, 0.060, 0.135, slot="plastic", bev=0.010))
    p.add("body", kit.cyl(0.010, 0.060, 0.085, (1.272, 0.118), "x", 10, slot="metal", bev=0.002))
    # the lens barrel
    p.add("body", kit.lathe([(0.150, 0.070), (0.175, 0.070), (0.175, 0.050), (0.300, 0.050), (0.300, 0.060),
                             (0.370, 0.064), (0.370, 0.046), (0.340, 0.040)], (-0.085, AXIS, 0), "z", 28,
                            slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.042, 0.338, 0.344, (-0.085, AXIS), "z", 24, slot="plastic", bev=0))
    for z in (0.205, 0.235):
        p.add("body", kit.ring_band(0.050, z, z + 0.015, (-0.085, AXIS), 0.006, slot="plastic"))
    # the operator's knobs
    for y, z, r in ((1.100, -0.030, 0.030), (1.200, -0.035, 0.022)):
        p.add("body", kit.cyl(r, 0.014, 0.045, (y, z), "x", 14, slot="plastic", bev=0.005))
    # motor under the head and its belt pulley
    p.add("body", kit.cyl(0.075, -0.250, -0.080, (0.960, 0.110), "x", 20, slot="metal", bev=0.012))
    p.add("body", kit.cyl(0.040, -0.080, -0.060, (0.960, 0.110), "x", 16, slot="plastic", bev=0.004))


def reel(p, y, z, film):
    for x in (RX - 0.028, RX + 0.022):
        p.add("body", kit.lathe([(x, R - 0.025), (x, R), (x + 0.006, R), (x + 0.006, R - 0.025)], (0, y, z), "x", 28,
                                closed=True, slot="metal", bev=0))
        for k in range(6):
            spoke = c.box(x, x + 0.005, y - 0.018, y + 0.018, z + 0.040, z + R - 0.020, slot="metal", bev=0)
            p.add("body", spoke.rot_x(math.pi * k / 3 + 0.3, (0, y, z)))
        p.add("body", kit.cyl(0.058, x, x + 0.006, (y, z), "x", 20, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(RX - 0.022, 0.050), (RX - 0.022, film), (RX + 0.022, film), (RX + 0.022, 0.050)],
                            (0, y, z), "x", 28, closed=True, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.022, RX + 0.028, RX + 0.055, (y, z), "x", 12, slot="plastic", bev=0.004))
    p.add("body", kit.cyl(0.016, -0.060, RX + 0.030, (y, z), "x", 10, slot="metal", bev=0.001))


def arms(p):
    for (y, z), foot in ((FEED, (1.470, 0.040)), (TAKE, (1.040, 0.100))):
        arm = [(foot[1], foot[0]), (z, y)]
        p.add("body", kit.sweep(arm, 0.040, 0.050, x=-0.060, slot="enamel", bev=0.006, seg=1))
        p.add("body", kit.cyl(0.045, -0.085, -0.035, (y, z), "x", 16, slot="metal", bev=0.006))
    reel(p, FEED[0], FEED[1], 0.205)
    reel(p, TAKE[0], TAKE[1], 0.120)


def film_path(p):
    def strip(pts):
        for a, b in zip(pts, pts[1:]):
            dy, dz = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dy, dz)
            oy, oz = -dz / n * 0.0012, dy / n * 0.0012
            ring = lambda x: [(x, a[0] + oy, a[1] + oz), (x, b[0] + oy, b[1] + oz), (x, b[0] - oy, b[1] - oz),
                              (x, a[0] - oy, a[1] - oz)]
            p.add("body", c.loft([ring(RX - 0.018), ring(RX + 0.017)], "plastic"))

    strip([(1.750, 0.077), (1.600, 0.050), (1.420, 0.123), (1.330, 0.125), (1.215, 0.125), (1.125, 0.123),
           (0.930, 0.190), (0.750, 0.210)])
    p.add("body", c.tube([(-0.150, 0.960, 0.060), (-0.250, 0.800, 0.000), (-0.170, 0.450, -0.080),
                          (-0.110, 0.200, -0.130)], 0.012, 8, closed=False, slot="plastic"))
    p.add("body", c.tube([(-0.180, 1.060, -0.470), (-0.190, 0.800, -0.520), (-0.150, 0.250, -0.400),
                          (-0.160, 0.012, -0.520)], 0.014, 8, closed=False, slot="plastic"))


def film_projector():
    p = c.Prop("film_projector", "film_projector")
    pedestal(p)
    lamp_house(p)
    head(p)
    arms(p)
    film_path(p)
    p.anchors["front"] = (HW + 0.45, 0.0, 0.0)
    p.anchors["interact"] = (RX, AXIS, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"film_projector": film_projector}
