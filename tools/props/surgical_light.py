"""The surgical light (S107 batch 39), not lootable: `surgical_light`. 0.74 x 1.92 x 0.86 m.

Free standing beside the operating table on a five-spoke mobile base with
castors: a pole carrying a sprung arm forward to a large round lamp head
tilted down at the table, its bright face ringed with individual lenses
around a central sterile handle. The mobile form of the theatre light."""
import math

import common as c
from common import kit

W, H, D = 0.74, 1.92, 0.86
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HEAD_Y, HEAD_Z = 1.520, 0.220
TILT = 0.55
BASE_Z = -0.060


def base(p):
    p.add("body", kit.cyl(0.095, 0.085, 0.175, (0.0, BASE_Z), "y", 20, slot="enamel", bev=0.004, seg=2))
    for k in range(5):
        a = math.radians(72 * k + 18)
        ex, ez = 0.295 * math.sin(a), BASE_Z + 0.295 * math.cos(a)
        spoke = c.box(-0.034, 0.034, 0.065, 0.105, BASE_Z - 0.020, BASE_Z + 0.300, slot="metal", bev=0.005)
        p.add("body", spoke.rot("Y", a, (0.0, 0.0, BASE_Z)))
        wheel = kit.cyl(0.045, ex - 0.015, ex + 0.015, (0.045, ez), "x", 16, slot="plastic", bev=0.001)
        p.add("body", wheel.rot("Y", a, (ex, 0.045, ez)))
        fork = c.box(ex - 0.024, ex + 0.024, 0.070, 0.120, ez - 0.030, ez + 0.030, slot="metal", bev=0.003, seg=1)
        p.add("body", fork.rot("Y", a, (ex, 0.0, ez)))


def pole_and_arm(p):
    p.add("body", kit.cyl(0.034, 0.160, 1.540, (0.0, -0.085), "y", 18, slot="enamel", bev=0.002))
    p.add("body", kit.cyl(0.042, 0.280, 0.340, (0.0, -0.085), "y", 18, slot="plastic", bev=0.002))
    # a control box on the pole front with a knob, and a grip ring behind the pole
    p.add("body", c.box(-0.045, 0.045, 0.980, 1.120, -0.040, -0.005, slot="plastic", bev=0.004))
    p.add("body", kit.cyl(0.016, -0.005, 0.018, (-0.020, 1.050), "z", 12, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.006, -0.005, 0.014, (0.022, 1.050), "z", 10, slot="fabric", bev=0.001))
    p.add("body", c.tube([(0.0, 0.860, -0.160), (0.0, 1.000, -0.175), (0.0, 1.140, -0.160)], 0.011, 8,
                         closed=False, slot="plastic"))
    # sprung arm from the pole top forward to the head's yoke, jointed at both ends
    p.add("body", kit.cyl(0.046, -0.050, 0.050, (1.545, -0.085), "x", 18, slot="metal", bev=0.002))
    arm = c.box(-0.052, 0.052, 1.500, 1.580, -0.085, 0.175, slot="enamel", bev=0.005, seg=1)
    p.add("body", arm.rot("X", -0.13, (0.0, 1.540, -0.085)))
    p.add("body", kit.cyl(0.020, -0.070, 0.070, (1.615, 0.165), "x", 14, slot="metal", bev=0.001))
    # power cable from the control box spiralling down the pole to the base
    p.add("body", c.tube([(0.035, 1.000, -0.070), (0.055, 0.700, -0.100), (0.030, 0.420, -0.115),
                          (0.060, 0.220, -0.090), (0.040, 0.140, BASE_Z)], 0.007, 8, closed=False,
                         slot="plastic"))


def head(p):
    def tilted(piece):
        return piece.rot("X", TILT, (0.0, HEAD_Y, HEAD_Z))

    # the domed back of the head, capped flat at the front as the lamp face
    prof = [(-0.075, 0.0), (-0.068, 0.150), (-0.042, 0.255), (0.0, 0.302), (0.030, 0.310), (0.045, 0.292)]
    p.add("body", tilted(kit.lathe(prof, (0.0, HEAD_Y, HEAD_Z), "z", 28, slot="enamel", bev=0)))
    # a dark rim ring round the lamp face
    pts = [(0.298 * math.cos(2 * math.pi * i / 24), HEAD_Y + 0.298 * math.sin(2 * math.pi * i / 24),
            HEAD_Z + 0.045) for i in range(24)]
    p.add("body", tilted(c.tube(pts, 0.014, 8, closed=True, slot="plastic")))
    # individual bright lenses: one in the middle, six in a ring
    p.add("body", tilted(kit.cyl(0.030, HEAD_Z + 0.045, HEAD_Z + 0.057, (0.0, HEAD_Y), "z", 16, slot="paper",
                                 bev=0.001)))
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        x, y = 0.175 * math.cos(a), HEAD_Y + 0.175 * math.sin(a)
        p.add("body", tilted(kit.cyl(0.034, HEAD_Z + 0.045, HEAD_Z + 0.058, (x, y), "z", 16, slot="enamel",
                                     bev=0.001)))
        p.add("body", tilted(kit.cyl(0.012, HEAD_Z + 0.056, HEAD_Z + 0.060, (x, y), "z", 10, slot="plastic",
                                     bev=0)))
    # the sterile handle hanging from the centre of the face
    p.add("body", tilted(kit.cyl(0.017, HEAD_Z + 0.055, HEAD_Z + 0.125, (0.0, HEAD_Y), "z", 14, slot="plastic",
                                 bev=0.002)))
    p.add("body", tilted(kit.cyl(0.019, -0.062, 0.062, (HEAD_Y, HEAD_Z + 0.125), "x", 14, slot="plastic",
                                 bev=0.002)))
    # yoke pivots at the sides of the head, tying it to the arm
    for s in (-1, 1):
        yoke = kit.cyl(0.024, s * 0.285, s * 0.335, (HEAD_Y, HEAD_Z - 0.010), "x", 14, slot="metal", bev=0.001)
        p.add("body", tilted(yoke))


def surgical_light():
    p = c.Prop("surgical_light", "surgical_light")
    base(p)
    pole_and_arm(p)
    head(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, HEAD_Y, HEAD_Z + 0.100)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"surgical_light": surgical_light}
