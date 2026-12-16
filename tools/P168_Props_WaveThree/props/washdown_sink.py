"""The washdown sink (S107 batch 39), not lootable: `washdown_sink`. 1.20 x 1.42 x 0.62 m.

Against the wall in the sterile-supply and decontamination rooms, flat backed
at the splashback: a deep stainless basin set in a metal deck over a cabinet
with two doors, a tall pre-rinse riser over the back of the basin whose hose
loops down to a spray gun in its holster at the right end. Deeper and cabinet
based, unlike the open trough `scrub_sink`."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.42, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RIM = 0.880
CZ = 0.0


def ring(hx, hz, r, y, n=3):
    """A rounded-rectangle ring about the basin centre, at height y."""
    pts = []
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), y, CZ + cz + r * math.sin(a)))
    return pts


def basin(p):
    # one skin: underside, up the outside, over the rim and down into the deep bowl
    rings = [ring(0.400, 0.165, 0.050, 0.600), ring(0.475, 0.205, 0.055, 0.690),
             ring(0.520, 0.240, 0.060, 0.820), ring(0.535, 0.255, 0.065, RIM - 0.020),
             ring(0.535, 0.255, 0.065, RIM), ring(0.490, 0.225, 0.060, RIM),
             ring(0.450, 0.195, 0.055, 0.770), ring(0.405, 0.170, 0.050, 0.680)]
    p.add("body", c.loft(rings, "metal"))
    p.add("body", kit.lathe([(0.678, 0.035), (0.681, 0.032), (0.682, 0.016)], (0.0, 0, CZ), "y", 18,
                            slot="plastic", bev=0))
    # the deck: strips round the basin opening, a rolled front edge
    p.add("body", c.box(-0.600, 0.600, 0.838, 0.882, 0.250, 0.310, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.600, 0.600, 0.838, 0.882, -0.285, -0.250, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.530, s * 0.600))
        p.add("body", c.box(x0, x1, 0.838, 0.882, -0.250, 0.250, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.013, -0.580, 0.580, (0.869, 0.297), "x", 12, slot="metal", bev=0.001))


def cabinet(p):
    p.add("body", c.box(-0.550, 0.550, 0.080, 0.840, -0.260, 0.230, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.520, 0.520, 0.0, 0.080, -0.240, 0.195, slot="plastic", bev=0.004, seg=1))
    # two cabinet doors on the front, with a centre gap, mouldings and pulls
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.012, s * 0.515))
        p.add("body", c.box(x0, x1, 0.140, 0.765, 0.230, 0.250, slot="enamel", bev=0.004, seg=1))
        p.add("body", c.frame_loft(x0 + 0.045, x1 - 0.045, 0.210, 0.695,
                                   [(0.0, 0.249), (0.005, 0.254), (0.016, 0.254), (0.020, 0.249)], slot="metal"))
        hx = s * 0.045
        p.add("body", kit.cyl(0.010, 0.250, 0.268, (hx, 0.660), "z", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, 0.250, 0.268, (hx, 0.460), "z", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.011, 0.455, 0.665, (hx, 0.268), "y", 12, slot="metal", bev=0.001))
    # a hinged flap under the worktop at the front centre
    p.add("body", c.box(-0.120, 0.120, 0.765, 0.838, 0.228, 0.250, slot="metal", bev=0.002, seg=1))


def splashback(p):
    p.add("body", c.box(-HW, HW, 0.840, 1.360, BACK, BACK + 0.042, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-HW, HW, 1.360, 1.400, BACK, BACK + 0.032, slot="enamel", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.015, -HW, HW, (1.400, BACK + 0.018), "x", 12, slot="metal", bev=0.001))
    for x in (-0.300, 0.300):
        p.add("body", c.box(x - 0.004, x + 0.004, 0.890, 1.330, BACK + 0.042, BACK + 0.047, slot="plastic",
                            bev=0, seg=1))
    for x in (-0.520, -0.170, 0.170, 0.520):
        p.add("body", kit.cyl(0.009, BACK + 0.042, BACK + 0.049, (x, 1.300), "z", 12, slot="plastic", bev=0.001))
    # return cheeks bringing the splashback down to the deck ends
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.552, s * 0.600))
        p.add("body", c.box(x0, x1, 0.882, 1.180, BACK + 0.042, -0.050, slot="enamel", bev=0.003, seg=1))


def prerise(p):
    z = -0.205
    # deck-mounted riser pipe up the middle of the splashback, arming forward over the basin
    p.add("body", kit.cyl(0.038, RIM, 0.940, (0.0, z), "y", 16, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.017, 0.920, 1.300, (0.0, z), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, z, 0.030, (0.0, 1.280), "z", 12, slot="metal", bev=0.001))
    # the fixed nozzle pointing down at the bowl end of the arm
    p.add("body", kit.lathe([(1.195, 0.023), (1.280, 0.019)], (0.0, 0, 0.030), "y", 14, slot="plastic", bev=0))
    # lever tap on the riser base, angled up
    lever = c.box(-0.011, 0.011, 0.930, 1.120, z + 0.012, z + 0.034, slot="metal", bev=0.003, seg=1)
    p.add("body", lever.rot("Z", -0.30, (0.0, 0.945, z + 0.022)))
    p.add("body", kit.cyl(0.013, -0.014, 0.014, (0.0, 0.965), "z", 12, slot="plastic", bev=0.001))
    # the pre-rinse hose: from the riser's side outlet looping down to the spray gun
    pts = [(0.030, 1.150, z + 0.010), (0.220, 1.120, -0.120), (0.360, 0.980, -0.020),
           (0.380, 0.800, 0.080), (0.330, 0.940, 0.150)]
    p.add("body", c.tube(pts, 0.011, 8, closed=False, slot="fabric"))
    # spray gun: grip hanging in its holster bracket, nozzle forward, trigger below
    gx, gy, gz = 0.335, 0.975, 0.155
    grip = c.box(gx - 0.016, gx + 0.016, gy - 0.110, gy + 0.010, gz - 0.020, gz + 0.020, slot="plastic", bev=0.005)
    p.add("body", grip.rot("X", 0.18, (gx, gy, gz)))
    p.add("body", kit.cyl(0.013, gz - 0.010, gz + 0.110, (gx, gy + 0.015), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(gz + 0.105, 0.020), (gz + 0.135, 0.013)], (gx, gy + 0.015, 0), "z", 12,
                            slot="metal", bev=0))
    trig = c.box(gx - 0.004, gx + 0.004, gy - 0.055, gy - 0.005, gz + 0.028, gz + 0.052, slot="metal", bev=0.001,
                 seg=1)
    p.add("body", trig.rot("X", 0.30, (gx, gy - 0.010, gz + 0.030)))
    # holster bracket on the splashback holding the gun, and a soap bottle on the deck's left end
    p.add("body", c.box(gx - 0.045, gx + 0.045, gy + 0.030, gy + 0.075, BACK + 0.042, gz - 0.010, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.545, -0.460, RIM + 0.002, RIM + 0.016, -0.240, -0.185, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.026, RIM + 0.016, RIM + 0.130, (-0.502, -0.212), "y", 14, slot="enamel", bev=0.002))
    p.add("body", kit.cyl(0.012, RIM + 0.130, RIM + 0.162, (-0.502, -0.212), "y", 10, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.514, -0.490, RIM + 0.150, RIM + 0.160, -0.212, -0.160, slot="plastic", bev=0.002, seg=1))


def washdown_sink():
    p = c.Prop("washdown_sink", "washdown_sink")
    basin(p)
    cabinet(p)
    splashback(p)
    prerise(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"washdown_sink": washdown_sink}
