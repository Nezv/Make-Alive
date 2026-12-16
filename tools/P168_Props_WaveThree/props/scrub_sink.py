"""The surgical scrub sink (S107 batch 38), not lootable: `scrub_sink`. 1.50 x 1.42 x 0.56 m.

Against the wall in the operating and scrub rooms, flat backed at the splashback:
one long stainless trough on a rear pedestal, two gooseneck taps on long elbow
levers over it, an exposed trap to the wall, and a knee plate low on the pedestal.
Open underneath, unlike the cabinet `scrub_station` and the vanity `washbasin`."""
import math

import common as c
from common import kit

W, H, D = 1.50, 1.42, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RIM = 0.95                      # the trough rim's top face
CZ = -0.020                     # the trough's centre in z


def ring(hx, hz, r, y, n=3):
    """A rounded-rectangle ring about the trough centre, at height y."""
    pts = []
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), y, CZ + cz + r * math.sin(a)))
    return pts


def trough(p):
    # one skin: underside, up the outside, over the rim and down into the bowl
    rings = [ring(0.600, 0.150, 0.055, 0.770), ring(0.690, 0.205, 0.060, 0.800),
             ring(0.730, 0.235, 0.065, 0.900), ring(0.750, 0.255, 0.070, RIM - 0.025),
             ring(0.750, 0.255, 0.070, RIM), ring(0.715, 0.230, 0.065, RIM),
             ring(0.685, 0.205, 0.060, 0.885), ring(0.640, 0.165, 0.055, 0.810),
             ring(0.580, 0.135, 0.050, 0.795)]
    p.add("body", c.loft(rings, "metal"))
    # the waste in the bowl's floor and a second strainer basket beside it
    p.add("body", kit.lathe([(0.794, 0.030), (0.797, 0.028), (0.798, 0.014)], (-0.300, 0, CZ), "y", 16,
                            slot="plastic", bev=0))
    p.add("body", kit.lathe([(0.794, 0.030), (0.797, 0.028), (0.798, 0.014)], (0.300, 0, CZ), "y", 16,
                            slot="plastic", bev=0))
    # a front apron bar under the rim, and the rolled front edge of the rim
    p.add("body", c.box(-0.700, 0.700, 0.800, 0.865, 0.190, 0.225, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.012, -0.700, 0.700, (RIM - 0.012, CZ + 0.250), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.012, -0.700, 0.700, (RIM - 0.012, CZ - 0.244), "x", 12, slot="metal", bev=0.001))


def splashback(p):
    # the tall splashback panel flat on the wall, with a rolled top edge; enamel so
    # the metal taps and levers read against it at room distance
    p.add("body", c.box(-HW, HW, RIM - 0.060, 1.340, BACK, BACK + 0.045, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-HW, HW, 1.340, 1.385, BACK, BACK + 0.035, slot="enamel", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.014, -HW, HW, (1.385, BACK + 0.018), "x", 12, slot="metal", bev=0.001))
    # panel seams down the splashback and its fixing screws
    for x in (-0.375, 0.0, 0.375):
        p.add("body", c.box(x - 0.004, x + 0.004, RIM, 1.330, BACK + 0.045, BACK + 0.049, slot="plastic",
                            bev=0, seg=1))
    for x in (-0.650, -0.220, 0.220, 0.650):
        p.add("body", kit.cyl(0.009, BACK + 0.045, BACK + 0.051, (x, 1.290), "z", 12, slot="plastic", bev=0.001))
    # a soap dish of two bars on a ledge at the splashback's left end
    p.add("body", c.box(-0.690, -0.520, RIM + 0.010, RIM + 0.022, BACK + 0.045, -0.150, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.660, -0.600, RIM + 0.022, RIM + 0.040, -0.240, -0.170, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.570, -0.520, RIM + 0.022, RIM + 0.038, -0.235, -0.175, slot="paper", bev=0.005, seg=2))


def pedestal_and_trap(p):
    # a rear pedestal column from the floor to the trough underside, with a foot plate
    p.add("body", c.box(-0.120, 0.120, 0.030, 0.780, BACK + 0.030, -0.120, slot="metal", bev=0.006, seg=2))
    p.add("body", c.box(-0.170, 0.170, 0.0, 0.032, BACK + 0.010, -0.060, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.150, 0.150, 0.700, 0.790, BACK + 0.020, -0.050, slot="metal", bev=0.003, seg=1))
    # the knee plate on the pedestal's front, standing proud of it
    p.add("body", c.box(-0.110, 0.110, 0.180, 0.420, -0.125, -0.105, slot="enamel", bev=0.004, seg=2))
    p.add("body", kit.cyl(0.010, -0.105, -0.085, (0.0, 0.300), "z", 12, slot="plastic", bev=0.001))
    # brackets tying the trough's underside back to the splashback
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.520, sx * 0.580))
        p.add("body", c.box(x0, x1, 0.720, 0.800, BACK + 0.045, -0.080, slot="metal", bev=0.002, seg=1))
    # the exposed trap: down from the waste, a U-bend, and back into the wall
    pts = [(-0.300, 0.790, CZ), (-0.300, 0.520, CZ), (-0.300, 0.465, CZ - 0.040), (-0.300, 0.450, CZ - 0.090),
           (-0.300, 0.465, CZ - 0.140), (-0.300, 0.520, CZ - 0.170), (-0.300, 0.540, BACK + 0.060),
           (-0.300, 0.540, BACK + 0.010)]
    p.add("body", c.tube(pts, 0.021, 10, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.032, BACK + 0.008, BACK + 0.018, (-0.300, 0.540), "z", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.030, 0.500, 0.545, (-0.300, CZ), "y", 12, slot="plastic", bev=0.002))


def taps(p):
    for sx in (-1, 1):
        x = sx * 0.380
        z = BACK + 0.085
        # wall plate and the gooseneck rising from it, arcing forward over the trough
        p.add("body", c.box(x - 0.045, x + 0.045, 1.020, 1.140, BACK + 0.045, BACK + 0.065, slot="metal",
                            bev=0.003, seg=1))
        pts = [(x, 1.060, z), (x, 1.240, z), (x, 1.330, z + 0.040), (x, 1.340, z + 0.140),
               (x, 1.290, z + 0.210), (x, 1.220, z + 0.225)]
        p.add("body", c.tube(pts, 0.016, 10, closed=False, slot="metal"))
        # the aerator nozzle pointing down at the bowl
        p.add("body", kit.lathe([(1.195, 0.020), (1.220, 0.018)], (x, 0, z + 0.225), "y", 14, slot="plastic", bev=0))
        # the long elbow lever angled up from the tap body
        lever = c.box(x - 0.011, x + 0.011, 1.040, 1.240, z + 0.010, z + 0.032, slot="metal", bev=0.003, seg=1)
        p.add("body", lever.rot("Z", -sx * 0.35, (x, 1.060, z + 0.020)))
        p.add("body", kit.cyl(0.013, -0.014, 0.014, (x, 1.080), "z", 12, slot="plastic", bev=0.001))
        # a second, smaller cross handle below the lever on the wall plate
        p.add("body", kit.cyl(0.0055, x - 0.034, x + 0.034, (1.000, BACK + 0.075), "x", 8, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.0055, BACK + 0.060, BACK + 0.082, (x, 1.000), "z", 8, slot="metal", bev=0.001))


def scrub_sink():
    p = c.Prop("scrub_sink", "scrub_sink")
    trough(p)
    splashback(p)
    pedestal_and_trap(p)
    taps(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"scrub_sink": scrub_sink}
