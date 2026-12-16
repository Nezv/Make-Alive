"""The rolling ladder (S107 batch 51), not lootable: `rolling_ladder`. 0.62 x 2.20 x 1.12 m.

Free standing in a police records room, the foot of the stairs to the front (+z): a steep stair of six
treads between two diagonal stringers, large castor wheels under the front and smaller ones under the back
platform, and a handrail up both sides continuing round the top platform as a guard rail across its back.
Wheeled and platform-topped; not the folding `stepladder`."""
import common as c
from common import kit

W, H, D = 0.62, 2.20, 1.12
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RAIL_Y = 2.180                                 # the top platform guard rail


def wheels(p):
    for sx in (-1, 1):
        # the big front castors in their forks under the stringers
        p.add("body", kit.cyl(0.090, sx * 0.250 - 0.030, sx * 0.250 + 0.030, (0.090, 0.420), "x", 24,
                              slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.032, sx * 0.250 - 0.034, sx * 0.250 + 0.034, (0.090, 0.420), "x", 16,
                              slot="metal", bev=0.001))
        for dx in (-0.038, 0.038):
            p.add("body", c.box(sx * 0.250 + dx - 0.004, sx * 0.250 + dx + 0.004, 0.090, 0.240, 0.355, 0.485,
                                slot="metal", bev=0.001, seg=1))
        # the smaller rear castors under the platform
        p.add("body", kit.cyl(0.060, sx * 0.250 - 0.025, sx * 0.250 + 0.025, (0.060, -0.420), "x", 20,
                              slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.022, sx * 0.250 - 0.029, sx * 0.250 + 0.029, (0.060, -0.420), "x", 12,
                              slot="metal", bev=0.001))
        for dx in (-0.033, 0.033):
            p.add("body", c.box(sx * 0.250 + dx - 0.004, sx * 0.250 + dx + 0.004, 0.060, 0.180, -0.480, -0.362,
                                slot="metal", bev=0.001, seg=1))
        # the rear leg carrying the platform down to its castor fork
        p.add("body", c.box(sx * 0.250 - 0.024, sx * 0.250 + 0.024, 0.160, 1.680, -0.444, -0.396, slot="metal",
                            bev=0.002, seg=1))
    # a crossbar between the rear legs, low down
    p.add("body", kit.cyl(0.016, -0.250, 0.250, (0.520, -0.420), "x", 12, slot="metal", bev=0.001))


def stairs(p):
    prof = [(0.500, 0.140), (-0.380, 1.800), (-0.295, 1.625), (0.385, 0.320)]
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.260, sx * 0.300))
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.003, seg=1))
    for i in range(6):
        top = 0.400 + i * 0.240
        zc = 0.340 - i * 0.120
        p.add("body", c.box(-0.260, 0.260, top - 0.035, top, zc - 0.110, zc + 0.110, slot="metal",
                            bev=0.003, seg=1))
        p.add("body", c.box(-0.245, 0.245, top, top + 0.004, zc + 0.082, zc + 0.110, slot="plastic",
                            bev=0.001, seg=1))
    # cross bars tying the stringers under the stairs
    for y, z in ((0.420, 0.300), (0.900, 0.060), (1.380, -0.180)):
        p.add("body", kit.cyl(0.018, -0.260, 0.260, (y, z), "x", 12, slot="metal", bev=0.001))


def platform_and_rails(p):
    p.add("body", c.box(-0.280, 0.280, 1.680, 1.740, -0.540, -0.285, slot="metal", bev=0.003, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.272, sx * 0.300))
        p.add("body", c.box(x0, x1, 1.740, 1.865, -0.540, -0.285, slot="plastic", bev=0.002, seg=1))
        # the front post of each handrail, down to the stair foot
        p.add("body", kit.cyl(0.017, 0.240, 0.850, (sx * 0.290, 0.400), "y", 12, slot="metal", bev=0.001))
        # the platform corner posts
        p.add("body", kit.cyl(0.015, 1.740, RAIL_Y, (sx * 0.285, -0.520), "y", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.015, 1.740, 2.050, (sx * 0.285, -0.300), "y", 12, slot="metal", bev=0.001))
        # handrail up the slope, levelling off to the platform's front post
        rail = [(sx * 0.290, 0.850, 0.400), (sx * 0.290, 1.360, 0.100), (sx * 0.290, 1.850, -0.180),
                (sx * 0.289, 2.030, -0.290), (sx * 0.285, 2.050, -0.300)]
        p.add("body", c.tube(rail, 0.016, 8, closed=False, slot="metal"))
        mid = [(sx * 0.290, 0.650, 0.385), (sx * 0.290, 1.160, 0.085), (sx * 0.290, 1.650, -0.195),
               (sx * 0.285, 1.900, -0.300)]
        p.add("body", c.tube(mid, 0.011, 8, closed=False, slot="metal"))
    # the guard rails across the back of the platform
    p.add("body", kit.cyl(0.016, -0.285, 0.285, (RAIL_Y, -0.520), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, -0.285, 0.285, (1.960, -0.520), "x", 10, slot="metal", bev=0.001))


def rolling_ladder():
    p = c.Prop("rolling_ladder", "rolling_ladder")
    wheels(p)
    stairs(p)
    platform_and_rails(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 1.20, 0.10)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"rolling_ladder": rolling_ladder}
