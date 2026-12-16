"""The scrub station (S107 batch 38), not lootable: `scrub_station`. 1.60 x 1.38 x 0.62 m.

Against the wall in the scrub room, flat backed: a cabinet unit with two inset
basins in its worktop, a raised back panel carrying two gooseneck taps, a soap
dispenser between them, a rail of scrub brushes and a round timer. A solid
cabinet underneath, unlike the open trough of `scrub_sink`."""
import math

import common as c
from common import kit

W, H, D = 1.60, 1.38, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.885                     # the worktop's top face
BASIN_X = (-0.390, 0.390)       # the two basin centres


def ring(cx, cz, hx, hz, r, y, n=3):
    """A rounded-rectangle ring about a basin centre, at height y."""
    pts = []
    for dx, dz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + dx + r * math.cos(a), y, cz + dz + r * math.sin(a)))
    return pts


def cabinet(p):
    # recessed kick, side panels, and a carcass front between the two doors
    p.add("body", c.box(-0.750, 0.750, 0.0, 0.085, BACK + 0.050, FRONT - 0.110, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.770, s * HW))
        p.add("body", c.box(x0, x1, 0.085, TOP - 0.030, BACK, FRONT - 0.040, slot="enamel", bev=0.005, seg=2))
        p.add("body", c.box(x0, x1, 0.085, TOP - 0.030, BACK, BACK + 0.040, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-0.770, 0.770, 0.085, TOP - 0.030, BACK + 0.040, 0.235, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-0.770, 0.770, 0.085, 0.120, BACK + 0.040, FRONT - 0.110, slot="enamel", bev=0.002, seg=1))
    # two framed cupboard doors on the front, handles at their meeting stiles
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.018, s * 0.740))
        p.add("body", c.box(x0, x1, 0.145, 0.790, 0.235, 0.258, slot="enamel", bev=0.004, seg=1))
        p.add("body", c.frame_loft(x0 + 0.055, x1 - 0.055, 0.215, 0.720,
                                   [(0.0, 0.256), (0.005, 0.264), (0.028, 0.264), (0.033, 0.256)], slot="enamel",
                                   cap=True, bev=0.001))
        hx = s * 0.075
        p.add("body", kit.cyl(0.009, 0.182, 0.235, (hx, 0.680), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.011, 0.600, 0.760, (hx, 0.182), "y", 12, slot="metal", bev=0.001))
    # a drawer front above each door, with a recessed pull
    for cx in BASIN_X:
        p.add("body", c.box(cx - 0.300, cx + 0.300, 0.800, TOP - 0.030, 0.235, 0.256, slot="enamel",
                            bev=0.003, seg=1))
        p.add("body", c.box(cx - 0.090, cx + 0.090, 0.822, 0.838, 0.256, 0.266, slot="metal", bev=0.002, seg=1))


def worktop_and_basins(p):
    # the worktop slab is built round the two basin openings, no boolean cut
    y0, y1 = TOP - 0.028, TOP
    hz0, hz1 = -0.190, 0.230
    # front and back strips, the middle instep and the end strips
    p.add("body", c.box(-HW, HW, y0, y1, 0.230, FRONT, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, y0, y1, BACK, -0.190, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.070, 0.070, y0, y1, hz0, hz1, slot="metal", bev=0.004, seg=1))
    for x0, x1 in ((-HW, -0.710), (0.710, HW)):
        p.add("body", c.box(x0, x1, y0, y1, hz0, hz1, slot="metal", bev=0.004, seg=1))
    # each basin: one skin from its floor up over a rim flange and down outside
    for cx in BASIN_X:
        cz = 0.020
        rings = [ring(cx, cz, 0.250, 0.150, 0.050, 0.700), ring(cx, cz, 0.300, 0.185, 0.055, 0.720),
                 ring(cx, cz, 0.315, 0.198, 0.058, 0.845), ring(cx, cz, 0.340, 0.218, 0.062, TOP - 0.010),
                 ring(cx, cz, 0.345, 0.222, 0.062, TOP), ring(cx, cz, 0.320, 0.200, 0.058, TOP),
                 ring(cx, cz, 0.305, 0.190, 0.055, 0.830), ring(cx, cz, 0.270, 0.165, 0.052, 0.735)]
        p.add("body", c.loft(rings, "metal"))
        p.add("body", kit.lathe([(0.735, 0.032), (0.738, 0.030), (0.739, 0.015)], (cx, 0, cz), "y", 16,
                                slot="plastic", bev=0))
        # a trap bottle visible under the basin through the knee gap at the front
        p.add("body", kit.cyl(0.030, 0.610, 0.710, (cx, cz), "y", 12, slot="plastic", bev=0.002))


def back_panel(p):
    # the raised back panel the taps and fittings mount on, flat backed
    p.add("body", c.box(-HW, HW, TOP - 0.020, 1.300, BACK, BACK + 0.040, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-HW, HW, 1.300, 1.340, BACK, BACK + 0.028, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.012, -HW, HW, (1.340, BACK + 0.016), "x", 12, slot="metal", bev=0.001))
    for x in (-0.400, 0.0, 0.400):
        p.add("body", c.box(x - 0.004, x + 0.004, TOP, 1.285, BACK + 0.040, BACK + 0.044, slot="plastic",
                            bev=0, seg=1))


def taps(p):
    for cx in BASIN_X:
        z = BACK + 0.075
        p.add("body", c.box(cx - 0.055, cx + 0.055, 1.000, 1.160, BACK + 0.040, BACK + 0.062, slot="metal",
                            bev=0.003, seg=1))
        pts = [(cx, 1.060, z), (cx, 1.220, z), (cx, 1.320, z + 0.045), (cx, 1.330, z + 0.150),
               (cx, 1.270, z + 0.225), (cx, 1.210, z + 0.240)]
        p.add("body", c.tube(pts, 0.015, 10, closed=False, slot="metal"))
        p.add("body", kit.lathe([(1.185, 0.019), (1.210, 0.017)], (cx, 0, z + 0.240), "y", 14, slot="plastic", bev=0))
        # elbow lever and a thumb lever below it
        lever = c.box(cx - 0.010, cx + 0.010, 1.020, 1.260, z + 0.008, z + 0.028, slot="metal", bev=0.003, seg=1)
        p.add("body", lever.rot("Z", -0.30 if cx > 0 else 0.30, (cx, 1.050, z + 0.018)))
        p.add("body", c.box(cx - 0.009, cx + 0.009, 0.990, 1.050, z + 0.020, z + 0.048, slot="plastic",
                            bev=0.002, seg=1))


def fittings(p):
    # the soap dispenser between the taps, with its pump nozzle over the instep
    p.add("body", c.box(-0.070, 0.070, 1.020, 1.210, BACK + 0.040, -0.130, slot="enamel", bev=0.005, seg=2))
    p.add("body", c.box(-0.075, 0.075, 1.210, 1.235, BACK + 0.040, -0.130, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.010, 1.235, 1.270, (0.0, -0.165), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.tube([(0.0, 1.265, -0.165), (0.0, 1.275, -0.110), (0.0, 1.240, -0.070)], 0.007, 8,
                         closed=False, slot="metal"))
    p.add("body", c.box(-0.008, 0.008, 1.205, 1.240, -0.075, -0.060, slot="plastic", bev=0.001, seg=1))
    # a rail under the back panel's left end holding three scrub brushes
    p.add("body", kit.cyl(0.009, -0.720, -0.180, (0.960, -0.150), "x", 10, slot="metal", bev=0.001))
    for x in (-0.650, -0.480, -0.310):
        p.add("body", c.box(x - 0.045, x + 0.045, 0.895, 0.915, -0.165, -0.135, slot="wood", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.040, x + 0.040, 0.850, 0.895, -0.160, -0.140, slot="fabric", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.006, -0.150, -0.135, (x, 0.940), "z", 8, slot="metal", bev=0.001))
    # the round scrub timer on the back panel's right end, hands at about twelve minutes
    cx, cy = 0.560, 1.150
    p.add("body", kit.cyl(0.085, BACK + 0.040, BACK + 0.062, (cx, cy), "z", 28, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.072, BACK + 0.062, BACK + 0.066, (cx, cy), "z", 28, slot="enamel", bev=0.001))
    for a_deg in (0, 60, 120, 180, 240, 300):
        a = math.radians(a_deg)
        mx, my = cx + 0.058 * math.cos(a), cy + 0.058 * math.sin(a)
        p.add("body", c.box(mx - 0.004, mx + 0.004, my - 0.008, my + 0.008, BACK + 0.066, BACK + 0.069,
                            slot="plastic", bev=0, seg=1).rot("Z", a, (mx, my, BACK + 0.067)))
    p.add("body", c.box(cx - 0.004, cx + 0.004, cy, cy + 0.052, BACK + 0.066, BACK + 0.070, slot="plastic",
                        bev=0, seg=1))
    hand = c.box(cx - 0.004, cx + 0.004, cy, cy + 0.038, BACK + 0.066, BACK + 0.070, slot="plastic", bev=0, seg=1)
    p.add("body", hand.rot("Z", -2.1, (cx, cy, BACK + 0.068)))
    p.add("body", kit.cyl(0.010, BACK + 0.066, BACK + 0.073, (cx, cy), "z", 12, slot="metal", bev=0.001))
    # a folded sterile towel draped over the right end of the worktop
    towel = c.soft_box((0.280, 0.025, 0.200), 0.010, flat=(5, 1, 4), round_=1, slot="enamel")
    p.add("body", towel.move(0.640, TOP + 0.013, 0.170))


def scrub_station():
    p = c.Prop("scrub_station", "scrub_station")
    cabinet(p)
    worktop_and_basins(p)
    back_panel(p)
    taps(p)
    fittings(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"scrub_station": scrub_station}
