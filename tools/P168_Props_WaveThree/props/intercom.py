"""The cell intercom (S107 batch 51), not lootable: `intercom`. 0.24 x 0.34 x 0.10 m.

It hangs on the wall by a cell door in the holding corridor: the origin is at its own bottom, flat backed.
A steel face plate on a shallow enamel case, a speaker grille of slot rows under a blank label strip, one
large round talk button with its lamp, a key slot low down and screw heads in the corners."""
import common as c
from common import kit

W, H, D = 0.24, 0.34, 0.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.020                                    # the case front; the face plate stands on it


def case(p):
    p.add("body", c.box(-0.108, 0.108, 0.018, 0.322, BACK, FACE, slot="enamel", bev=0.006, seg=1))
    p.add("body", c.box(-0.108, 0.108, 0.0, 0.020, BACK, FACE + 0.004, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.095, 0.095, 0.032, 0.308, FACE, FACE + 0.006, slot="metal", bev=0.003, seg=1))
    # vent slots down the right flank of the case
    for i in range(3):
        y = 0.090 + i * 0.060
        p.add("body", c.box(0.108, 0.112, y, y + 0.012, -0.018, 0.010, slot="fabric", bev=0, seg=1))


def face_details(p):
    z0 = FACE + 0.006
    # the label strip at the top and the speaker grille under it
    p.add("body", c.box(-0.070, 0.070, 0.282, 0.304, z0, z0 + 0.004, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.072, 0.072, 0.185, 0.272, z0, z0 + 0.005, slot="plastic", bev=0.002, seg=1))
    for i in range(4):
        y = 0.200 + i * 0.018
        p.add("body", c.box(-0.058, 0.058, y, y + 0.007, z0 + 0.005, z0 + 0.007, slot="fabric", bev=0, seg=1))
    # the talk button and its lamp
    p.add("body", kit.cyl(0.029, z0, z0 + 0.013, (-0.032, 0.125), "z", 24, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.019, z0 + 0.013, z0 + 0.017, (-0.032, 0.125), "z", 20, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.008, z0, z0 + 0.006, (0.052, 0.150), "z", 12, slot="enamel", bev=0.001))
    p.add("body", c.box(0.020, 0.072, 0.108, 0.124, z0, z0 + 0.004, slot="enamel", bev=0.001, seg=1))
    # the key slot, low in the middle
    p.add("body", c.box(-0.020, 0.020, 0.045, 0.085, z0, z0 + 0.004, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.003, 0.003, 0.052, 0.078, z0 + 0.004, z0 + 0.006, slot="metal", bev=0, seg=1))
    for sx in (-1, 1):
        for sy in (0.048, 0.292):
            p.add("body", kit.cyl(0.006, z0, z0 + 0.004, (sx * 0.083, sy), "z", 10, slot="plastic", bev=0))


def intercom():
    p = c.Prop("intercom", "intercom")
    case(p)
    face_details(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (-0.032, 0.125, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"intercom": intercom}
