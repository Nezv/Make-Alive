"""The armor stand (S107 batch 40), not lootable: `armor_stand`. 0.66 x 1.60 x 0.46 m.

Free standing in the military armory and issue counter: a cross-footed steel post carrying a shoulder bar, with a
body-armor vest hung on it - a headless torso form in fabric, a darker front plate, horizontal webbing straps with
pouches across the belly, shoulder straps over the bar and a collar band at the neck. The vest on its stand, not a
person and not a coat rail: the flat plate front and the strap rows are what read at distance."""
import math

import common as c
from common import kit

W, H, D = 0.66, 1.60, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
POST_Z = -0.060                   # the post, a little behind the vest's middle
VEST_Y0, VEST_Y1 = 0.930, 1.480   # the vest form


def armor_stand():
    p = c.Prop("armor_stand", "armor_stand")
    # cross feet with end caps, and a low round hub the post rises from
    for along_x in (True, False):
        if along_x:
            p.add("body", c.box(-0.300, 0.300, 0.020, 0.055, POST_Z - 0.024, POST_Z + 0.024, slot="metal",
                                bev=0.003, seg=1))
            for x in (-0.300, 0.300):
                p.add("body", c.box(x - 0.020, x + 0.020, 0.0, 0.022, POST_Z - 0.030, POST_Z + 0.030,
                                    slot="plastic", bev=0.002, seg=1))
        else:
            p.add("body", c.box(-0.024, 0.024, 0.020, 0.055, -0.210, 0.090, slot="metal", bev=0.003, seg=1))
            for z in (-0.210, 0.090):
                p.add("body", c.box(-0.030, 0.030, 0.0, 0.022, z - 0.020, z + 0.020, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.075, 0.045, 0.115, (0.0, POST_Z), "y", 18, slot="metal", bev=0.002))
    # the post up to the shoulder bar, a height collar halfway, and the neck stub the vest hangs from
    p.add("body", kit.cyl(0.021, 0.100, 1.560, (0.0, POST_Z), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.030, 0.700, 0.760, (0.0, POST_Z), "y", 14, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.011, 0.730, 0.800, (0.0, POST_Z), "y", 8, slot="metal", bev=0.001))
    knob = kit.cyl(0.016, 0.028, 0.082, (0.730, POST_Z), "x", 10, slot="plastic", bev=0.001)
    p.add("body", knob)
    p.add("body", kit.cyl(0.024, 1.470, 1.600, (0.0, POST_Z), "y", 14, slot="metal", bev=0.001))   # neck stub
    # the shoulder bar with end caps, its ends just inside the vest's shoulders
    p.add("body", kit.cyl(0.017, -0.238, 0.238, (1.505, POST_Z), "x", 12, slot="metal", bev=0.001))
    for x in (-0.238, 0.238):
        p.add("body", kit.cyl(0.026, x - 0.012, x + 0.012, (1.505, POST_Z), "x", 12, slot="plastic", bev=0.001))
    # the vest form: a flattened torso block, tapered at the waist by a prism profile, on the post
    form = kit.prism([(0.115, VEST_Y0), (0.145, VEST_Y0 + 0.060), (0.150, VEST_Y1 - 0.120), (0.120, VEST_Y1),
                      (-0.115, VEST_Y1), (-0.145, VEST_Y1 - 0.120), (-0.145, VEST_Y0 + 0.060), (-0.115, VEST_Y0)],
                     -0.230, 0.230, slot="fabric", bev=0.006, seg=2)
    p.add("body", form)
    # the front plate, standing proud of the chest and belly, with its lower flap
    p.add("body", c.box(-0.185, 0.185, 1.080, 1.430, 0.138, 0.168, slot="plastic", bev=0.006, seg=2))
    p.add("body", c.box(-0.170, 0.170, 0.980, 1.085, 0.132, 0.158, slot="plastic", bev=0.004, seg=1))
    # a back plate, so the vest reads from behind too
    p.add("body", c.box(-0.180, 0.180, 1.050, 1.420, -0.168, -0.140, slot="plastic", bev=0.006, seg=2))
    # webbing rows across the front plate: straps with pouch blocks between them
    for y in (1.160, 1.270, 1.380):
        p.add("body", c.box(-0.190, 0.190, y, y + 0.028, 0.168, 0.176, slot="fabric", bev=0.001, seg=1))
    for i, x in enumerate((-0.120, 0.0, 0.120)):
        p.add("body", c.box(x - 0.048, x + 0.048, 1.205, 1.335, 0.172, 0.200, slot="fabric" if i == 1 else "metal",
                            bev=0.003, seg=1))
        p.add("body", c.box(x - 0.048, x + 0.048, 1.335, 1.352, 0.172, 0.200, slot="plastic", bev=0.001, seg=1))
    # the side release straps, buckles at the waist, shoulder straps over the bar and the collar band
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.205, s * 0.238))
        p.add("body", c.box(x0, x1, 1.100, 1.180, -0.060, 0.060, slot="fabric", bev=0.002, seg=1))
        p.add("body", c.box(x0, x1, 1.118, 1.162, 0.100, 0.140, slot="metal", bev=0.002, seg=1))
        sx = s * 0.130
        p.add("body", c.box(sx - 0.030, sx + 0.030, VEST_Y1 - 0.020, 1.540, POST_Z - 0.018, POST_Z + 0.018,
                            slot="fabric", bev=0.002, seg=1))
        p.add("body", c.box(sx - 0.034, sx + 0.034, 1.430, 1.462, 0.120, 0.150, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.150, 0.150, VEST_Y1 - 0.045, VEST_Y1, -0.125, 0.125, slot="fabric", bev=0.004, seg=1))
    # a helmet resting on the neck stub would crowd the collar; instead a tag card hangs at the waist front
    p.add("body", c.box(0.150, 0.200, 0.950, 1.020, 0.150, 0.153, slot="paper", bev=0.001, seg=1))
    p.add("body", c.tube([(0.175, 1.020, 0.152), (0.175, 0.985, 0.130)], 0.0035, 6, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.25, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"armor_stand": armor_stand}
