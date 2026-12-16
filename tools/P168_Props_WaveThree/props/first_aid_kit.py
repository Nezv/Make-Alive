"""The portable first-aid kit (S107 batch 47), not lootable: `first_aid_kit`. 0.44 x 0.36 x 0.21 m.

A workplace kit standing free where it is put down (on the school nurse's desk, the pizza counter): a shallow
enamel case with a front door panel, a dark cross made of two bars standing proud of the door, a carrying handle
on top, two latch clasps down the front and hinge barrels at the back."""
import common as c
from common import kit

W, H, D = 0.44, 0.36, 0.21
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.082                       # the front face of the case door


def case(p):
    # rubber feet, then the shell: a back box and the deeper front door panel it closes against
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.120, s * 0.195))
        p.add("body", c.box(x0, x1, 0.0, 0.014, -0.060, 0.060, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.210, 0.210, 0.012, 0.315, BACK + 0.006, 0.058, slot="enamel", bev=0.008, seg=2))
    p.add("body", c.box(-0.210, 0.210, 0.012, 0.315, 0.058, FACE, slot="enamel", bev=0.008, seg=2))
    # the door's inset panel: a raised field in matching tiles, so no single wide face spans the cross
    xs = (-0.175, -0.060, 0.060, 0.175)
    ys = (0.045, 0.150, 0.225, 0.285)
    for i in range(3):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], FACE - 0.001, FACE + 0.004, slot="enamel",
                                bev=0, seg=1))
    # the raised border round the door face, standing proud of the tiles
    for a, b, ya, yb in ((-0.185, 0.185, 0.285, 0.300), (-0.185, 0.185, 0.032, 0.047),
                         (-0.185, -0.170, 0.032, 0.300), (0.170, 0.185, 0.032, 0.300)):
        p.add("body", c.box(a, b, ya, yb, FACE + 0.002, FACE + 0.008, slot="enamel", bev=0.002, seg=1))
    # the cross: two dark bars embedded 1 mm into the door so no coplanar faces meet
    p.add("body", c.box(-0.042, 0.042, 0.085, 0.250, FACE + 0.002, FACE + 0.013, slot="plastic", bev=0.002,
                        seg=1))
    p.add("body", c.box(-0.095, 0.095, 0.125, 0.210, FACE + 0.002, FACE + 0.013, slot="plastic", bev=0.002,
                        seg=1))
    # the seam where the door meets the shell, running round the case sides at the door's back face
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.205, s * 0.212))
        p.add("body", c.box(x0, x1, 0.020, 0.307, 0.050, 0.060, slot="plastic", bev=0.001, seg=1))
    # a blank contents label low on the door, and its two screws
    p.add("body", c.box(-0.075, 0.075, 0.048, 0.078, FACE + 0.003, FACE + 0.007, slot="paper", bev=0.001,
                        seg=1))
    for x in (-0.060, 0.060):
        p.add("body", kit.cyl(0.004, FACE + 0.006, FACE + 0.009, (x, 0.063), "z", 10, slot="metal", bev=0))


def hardware(p):
    # the carrying handle: two posts out of the case top and a grip bar between them (the very top of the kit)
    for s in (-1, 1):
        x = s * 0.095
        p.add("body", c.box(x - 0.016, x + 0.016, 0.310, 0.335, -0.028, 0.028, slot="plastic", bev=0.003, seg=1))
        p.add("body", kit.cyl(0.009, -0.034, 0.034, (x, 0.322), "z", 10, slot="metal", bev=0.001))
    # grip bar: straight run with quarter bends down to the posts
    bar = [(-0.095, 0.330, 0.0), (-0.095, 0.342, 0.0), (-0.075, 0.348, 0.0), (0.075, 0.348, 0.0),
           (0.095, 0.342, 0.0), (0.095, 0.330, 0.0)]
    p.add("body", c.tube(bar, 0.0115, 10, closed=False, slot="plastic"))
    # two latch clasps down the front, each a plate and a swinging loop over a catch
    for sx in (-1, 1):
        x = sx * 0.135
        p.add("body", c.box(x - 0.020, x + 0.020, 0.232, 0.285, FACE + 0.003, FACE + 0.011, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", c.box(x - 0.012, x + 0.012, 0.205, 0.240, FACE + 0.006, FACE + 0.0125, slot="metal",
                            bev=0.001, seg=1))
        p.add("body", kit.cyl(0.005, x - 0.014, x + 0.014, (0.278, FACE + 0.012), "x", 8, slot="plastic",
                              bev=0.001))
    # hinge barrels along the back bottom edge, on the case's opening axis
    for x in (-0.120, 0.0, 0.120):
        prof = [(x - 0.030, 0.011), (x + 0.030, 0.011)]
        p.add("body", kit.lathe(prof, (0.0, 0.045, -0.090), "x", 12, slot="metal", bev=0))
    # corner protectors on the front top corners, standing proud of the shell
    for s in (-1, 1):
        for ya, yb, za, zb in ((0.275, 0.315, 0.040, FACE), (0.012, 0.052, 0.040, FACE)):
            x0, x1 = sorted((s * 0.185, s * 0.212))
            p.add("body", c.box(x0, x1, ya, yb, za, zb, slot="plastic", bev=0.003, seg=1))


def first_aid_kit():
    p = c.Prop("first_aid_kit", "first_aid_kit")
    case(p)
    hardware(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.19, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"first_aid_kit": first_aid_kit}
