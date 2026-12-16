"""The bedside lamp (S107 batch 40), not lootable: `bedside_lamp`. 0.26 x 0.47 x 0.26 m.

For the military dormitory and sergeant's room, standing on the nightstand (its base is the origin, as with the
other table lamps): a squat metal base with a felt foot, a short stem, a ball joint so the head can tilt, a small
task shade tipped forward on its yoke, a bulb inside and the flex out of the back of the base. Smaller, lower and
with the tilted spot head - not the tall drum-shaded table lamp."""
import math

import common as c
from common import kit

W, H, D = 0.26, 0.47, 0.26
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SHADE_Y = 0.335                   # the shade's centre; it tips forward about this point
TILT = 0.55                       # radians, shade mouth turned down and towards +z


def bedside_lamp():
    p = c.Prop("bedside_lamp", "bedside_lamp")
    # the base: a turned metal dome on a felt foot, a stem and the ball joint
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.082), (0.004, 0.086), (0.014, 0.078), (0.026, 0.058),
                             (0.034, 0.030), (0.040, 0.020)], (0, 0, 0), "y", 28, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.0, 0.084), (0.003, 0.086)], (0, 0, 0), "y", 28, slot="fabric", bev=0))
    p.add("body", kit.cyl(0.010, 0.036, 0.210, (0.0, 0.0), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.205, 0.0), (0.210, 0.020), (0.228, 0.027), (0.246, 0.020), (0.252, 0.0)],
                            (0, 0, 0), "y", 18, slot="plastic", bev=0.001))
    # a switch knob on the stem
    p.add("body", kit.cyl(0.007, 0.012, 0.038, (0.150, 0.0), "x", 8, slot="plastic", bev=0.001))
    # the yoke arms up from the ball to the shade's pivot
    for s in (-1, 1):
        arm = c.box(s * 0.040 - 0.005, s * 0.040 + 0.005, 0.230, SHADE_Y, -0.006, 0.006, slot="metal",
                    bev=0.001, seg=1)
        arm = arm.rot("X", -0.18, (s * 0.040, 0.230, 0.0))
        p.add("body", arm)
    p.add("body", kit.cyl(0.011, -0.052, 0.052, (SHADE_Y, 0.0), "x", 12, slot="plastic", bev=0.001))
    # the shade: a hollow cone (lathe loop), tipped forward, with a rim ring and a vent cap
    shade = kit.lathe([(0.0, 0.098), (0.115, 0.052), (0.115, 0.047), (0.0, 0.093)], (0, 0, 0), "y", 28,
                      closed=True, slot="metal", bev=0.001)
    shade = shade.rot("X", TILT, (0.0, 0.0, 0.0)).move(0.0, SHADE_Y, 0.010)
    p.add("body", shade)
    rim_pts = [(0.098 * math.cos(2 * math.pi * i / 20), 0.0, 0.098 * math.sin(2 * math.pi * i / 20))
               for i in range(20)]
    rim = c.tube(rim_pts, 0.004, 6, closed=True, slot="plastic")
    rim = rim.rot("X", TILT, (0.0, 0.0, 0.0)).move(0.0, SHADE_Y, 0.010)
    p.add("body", rim)
    cap = kit.lathe([(0.108, 0.0), (0.115, 0.030), (0.122, 0.034), (0.130, 0.0)], (0, 0, 0), "y", 16,
                    slot="plastic", bev=0.001)
    cap = cap.rot("X", TILT, (0.0, 0.0, 0.0)).move(0.0, SHADE_Y, 0.010)
    p.add("body", cap)
    # the bulb inside the shade, on the shade's axis
    bulb = kit.lathe([(-0.020, 0.0), (-0.012, 0.016), (0.020, 0.026), (0.045, 0.018), (0.052, 0.0)], (0, 0, 0), "y",
                     16, slot="enamel", bev=0)
    bulb = bulb.rot("X", TILT, (0.0, 0.0, 0.0)).move(0.0, SHADE_Y - 0.005, 0.010)
    p.add("body", bulb)
    p.add("body", kit.cyl(0.009, SHADE_Y + 0.030, SHADE_Y + 0.060, (0.0, 0.0), "y", 10, slot="metal", bev=0.001))
    # the flex out of the back of the base, trailing to the edge of the footprint
    p.add("body", c.tube([(0.0, 0.020, -0.070), (0.010, 0.006, -0.105), (0.030, 0.005, -0.122)], 0.0035, 6,
                         closed=False, slot="plastic"))
    p.anchors["light"] = (0.0, SHADE_Y, 0.030)
    p.anchors["front"] = (0.0, 0.0, HW + 0.35)
    p.anchors["interact"] = (0.030, 0.150, 0.0)
    p.col = [(-0.095, 0.095, 0.0, 0.270, -0.098, 0.098), (-HW, HW, 0.270, H, -HW, HW)]
    return p


BUILDERS = {"bedside_lamp": bedside_lamp}
