"""The hospital bed (S107 batch 35), not lootable: `hospital_bed`. 0.98 x 1.18 x 2.10 m.

Head at the back. An enamel bed on castors: a lifting-column base and chassis, deck sections with the backrest
raised part-way and a pillow against it, a mattress in three sections with a folded blanket over the feet,
side rails with spindles and a nurse handset on the right rail, and panelled head and foot boards on corner
posts with bumper caps."""
import math

import common as c
from common import kit

W, H, D = 0.98, 1.18, 2.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.60                       # the flat mattress platform's top
BACK_ANG = 0.55                   # how far the backrest is raised, radians


def castor(p, x, z, swing):
    r, trail = 0.075, 0.022
    wz = z - trail
    parts = [kit.cyl(r, x - 0.021, x + 0.021, (r, wz), "x", 18, slot="plastic", bev=0.002),
             kit.cyl(0.011, x - 0.032, x + 0.032, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.030, x + 0.030, 0.090, 0.150, wz - 0.016, wz - 0.012, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.030, x + 0.030, 0.090, 0.150, wz + 0.012, wz + 0.016, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.018, 0.148, 0.172, (x, z), "y", 12, slot="metal", bev=0.001))


def base(p):
    for x, z, a in ((-0.380, -0.800, 0.35), (0.380, -0.800, -0.20), (-0.380, 0.800, -0.45), (0.380, 0.800, 0.28)):
        castor(p, x, z, a)
    # the low chassis frame and its two lifting columns with their bellows covers
    p.add("body", c.box(-0.340, 0.340, 0.170, 0.210, -0.820, 0.820, slot="metal", bev=0.004))
    for z in (-0.540, 0.540):
        p.add("body", c.box(-0.220, 0.220, 0.210, 0.420, z - 0.140, z + 0.140, slot="enamel", bev=0.008))
        p.add("body", c.box(-0.260, 0.260, 0.420, 0.500, z - 0.170, z + 0.170, slot="plastic", bev=0.006))
        for i in range(3):
            y = 0.255 + i * 0.055
            p.add("body", c.box(-0.225, 0.225, y, y + 0.018, z - 0.145, z + 0.145, slot="fabric", bev=0.001, seg=1))
    # cross stretchers low between the columns, and the deck frame they carry
    p.add("body", kit.cyl(0.016, -0.540, 0.540, (0.260, 0.260), "z", 10, slot="metal", bev=0.001))
    p.add("body", c.box(-0.430, 0.430, 0.500, DECK - 0.020, -0.950, 0.950, slot="metal", bev=0.004))


def boards(p):
    for z, top, foot in ((BACK + 0.035, H, False), (FRONT - 0.035, 0.92, True)):
        # corner posts with rounded bumper caps
        for s in (-1, 1):
            p.add("body", kit.cyl(0.026, 0.420, top - 0.020, (s * 0.440, z), "y", 14, slot="metal", bev=0.002))
            p.add("body", kit.lathe([(top - 0.022, 0.028), (top - 0.006, 0.020), (top, 0.0)], (s * 0.440, 0, z), "y",
                                    14, slot="plastic", bev=0))
        # the panel between them, raised clear of the deck like the domestic bed's boards
        y0 = 0.520
        p.add("body", c.box(-0.440, 0.440, y0, top - 0.060, z - 0.022, z + 0.022, slot="enamel", bev=0.006))
        face = z + 0.024 if not foot else z - 0.024
        sgn = 1 if not foot else -1
        prof = [(0.0, face), (0.004, face + sgn * 0.010), (0.030, face + sgn * 0.010), (0.034, face)]
        p.add("body", c.frame_loft(-0.360, 0.360, y0 + 0.070, top - 0.130, prof, slot="enamel", cap=True))
        # a grab handle across the top rail of the foot board, handholds in the head board
        if foot:
            p.add("body", kit.cyl(0.014, -0.240, 0.240, (top - 0.030, z), "x", 12, slot="plastic", bev=0.001))
        else:
            for s in (-1, 1):
                p.add("body", kit.cyl(0.012, s * 0.300 - 0.055, s * 0.300 + 0.055, (top - 0.030, z), "x", 10,
                                      slot="plastic", bev=0.001))


def mattress(p):
    # seat section, flat
    seat = c.soft_box((0.860, 0.140, 0.560), 0.030, flat=(8, 2, 6), round_=2, slot="fabric")
    p.add("body", seat.move(0.0, DECK + 0.070, -0.020))
    # backrest section, raised about its hinge at the seat's head end
    back = c.soft_box((0.860, 0.140, 0.640), 0.030, flat=(8, 2, 6), round_=2, slot="fabric")
    back.move(0.0, 0.0, -0.320).rot("X", BACK_ANG, (0.0, 0.0, 0.0)).move(0.0, DECK + 0.070, -0.300)
    p.add("body", back)
    p.add("body", kit.cyl(0.020, -0.360, 0.360, (DECK + 0.040, -0.300), "x", 12, slot="metal", bev=0.001))
    # leg section, dropped a touch at the knee hinge
    leg = c.soft_box((0.860, 0.120, 0.660), 0.030, flat=(8, 2, 6), round_=2, slot="fabric")
    leg.move(0.0, 0.0, 0.330).rot("X", -0.10, (0.0, 0.0, 0.0)).move(0.0, DECK + 0.060, 0.260)
    p.add("body", leg)
    p.add("body", kit.cyl(0.018, -0.360, 0.360, (DECK + 0.030, 0.260), "x", 12, slot="metal", bev=0.001))
    # the pillow, lying on the raised backrest against its top end
    along = (0.0, math.sin(BACK_ANG), -math.cos(BACK_ANG))
    normal = (0.0, math.cos(BACK_ANG), math.sin(BACK_ANG))
    pc = [0.0 + along[i] * 0.460 + normal[i] * 0.120 for i in range(3)]
    pillow = c.soft_box((0.580, 0.120, 0.340), 0.040, flat=(8, 2, 5), round_=2, slot="enamel")
    pillow.rot("X", BACK_ANG, (0.0, 0.0, 0.0)).move(pc[0], DECK + 0.070 + pc[1], -0.300 + pc[2])
    p.add("body", pillow)
    # the blanket folded across the feet, hanging a little over the leg section's top
    blanket = c.soft_box((0.880, 0.055, 0.480), 0.020, flat=(8, 1, 5), round_=2, slot="fabric")
    p.add("body", blanket.rot("X", -0.10, (0.0, 0.0, 0.0)).move(0.0, DECK + 0.150, 0.640))
    fold = kit.cyl(0.020, -0.430, 0.430, (DECK + 0.175, 0.420), "x", 12, slot="fabric", bev=0.001)
    p.add("body", fold)


def side_rails(p):
    for s in (-1, 1):
        x = s * 0.468
        # two horizontal rails on spindle uprights, mounted to the deck frame
        for y in (0.820, 0.730):
            p.add("body", kit.cyl(0.017, -0.240, 0.440, (x, y), "z", 12, slot="enamel", bev=0.001))
        for z in (-0.200, 0.020, 0.240, 0.400):
            p.add("body", kit.cyl(0.010, DECK - 0.035, 0.820, (x, z), "y", 10, slot="metal", bev=0.001))
        p.add("body", c.box(min(x - 0.014, x + 0.014), max(x - 0.014, x + 0.014), DECK - 0.060, DECK + 0.010,
                            -0.240, 0.440, slot="plastic", bev=0.002, seg=1))
    # the nurse handset clipped to the right rail, its cord looping down to the deck
    p.add("body", c.box(0.455, 0.485, 0.850, 0.910, 0.300, 0.395, slot="plastic", bev=0.005))
    p.add("body", c.box(0.482, 0.486, 0.865, 0.895, 0.325, 0.370, slot="enamel", bev=0.001, seg=1))
    cord = c.tube([(0.470, 0.850, 0.350), (0.455, 0.740, 0.330), (0.440, 0.660, 0.300)], 0.004, 6,
                  closed=False, slot="plastic")
    p.add("body", cord)


def hospital_bed():
    p = c.Prop("hospital_bed", "hospital_bed")
    base(p)
    boards(p)
    mattress(p)
    side_rails(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (HW, 0.82, 0.10)
    p.col = [(-HW, HW, 0.0, 0.660, BACK, FRONT), (-HW, HW, 0.660, H, BACK, FRONT)]
    return p


BUILDERS = {"hospital_bed": hospital_bed}
