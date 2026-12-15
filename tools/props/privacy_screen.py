"""The privacy screen (S107 batch 37), not lootable: `privacy_screen`. 1.66 x 1.78 x 0.68 m.

Free standing in the ward, the nurse station and the military aid room: three
framed fabric panels hinged in a shallow zigzag on round uprights with ball
finials, a top rail and a lower rail on each panel, hinge knuckles at the
joints, and a flat foot bar under every upright so the screen stands on its own."""
import math

import common as c
from common import kit

W, H, D = 1.66, 1.78, 0.68
HW, BACK, FRONT = W / 2, -D / 2, D / 2
# the hinge line: four uprights in a shallow zigzag, ends forward (+z)
JOINTS = [(-0.720, 0.180), (-0.235, -0.120), (0.235, -0.120), (0.720, 0.180)]


def panel_pieces(seg):
    """One panel centred on its own origin, width along x, built before it is swung into place."""
    fw = seg / 2 - 0.030
    out = [c.box(-fw, fw, 0.220, 1.600, -0.011, 0.011, slot="fabric", bev=0.003, seg=1),
           c.box(-fw, fw, 0.900, 0.920, -0.014, 0.014, slot="plastic", bev=0.001, seg=1),
           c.box(-fw, fw, 0.220, 0.300, -0.014, 0.014, slot="plastic", bev=0.001, seg=1)]
    for y in (1.640, 0.180):
        out.append(kit.cyl(0.013, -seg / 2 + 0.004, seg / 2 - 0.004, (y, 0.0), "x", 12, slot="metal", bev=0.001))
    out.append(kit.cyl(0.010, -fw, fw, (0.910, 0.0), "x", 10, slot="metal", bev=0.001))
    return out


def place(p, pieces, theta, cx, cz):
    for q in pieces:
        q.rot("Y", theta, (0.0, 0.0, 0.0)).move(cx, 0.0, cz)
        p.add("body", q)


def upright(p, x, z, theta):
    p.add("body", kit.cyl(0.016, 0.060, 1.700, (x, z), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(1.700, 0.018), (1.735, 0.020), (1.770, 0.008), (1.780, 0.0)], (x, 0, z), "y", 14,
                            slot="plastic", bev=0))
    p.add("body", kit.cyl(0.021, 0.055, 0.085, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the foot bar across the upright's base, square to its panel, with glide caps
    for q in (c.box(-0.018, 0.018, 0.018, 0.055, -0.140, 0.140, slot="metal", bev=0.003, seg=1),
              c.box(-0.022, 0.022, 0.0, 0.020, -0.150, -0.108, slot="plastic", bev=0.003, seg=1),
              c.box(-0.022, 0.022, 0.0, 0.020, 0.108, 0.150, slot="plastic", bev=0.003, seg=1)):
        q.rot("Y", theta, (0.0, 0.0, 0.0)).move(x, 0.0, z)
        p.add("body", q)


def hinges(p):
    for x, z in JOINTS[1:-1]:
        for y in (0.450, 0.910, 1.380):
            p.add("body", kit.cyl(0.011, x - 0.017, x + 0.017, (y, z), "x", 10, slot="plastic", bev=0.001))


def privacy_screen():
    p = c.Prop("privacy_screen", "privacy_screen")
    thetas = []
    for (x0, z0), (x1, z1) in zip(JOINTS, JOINTS[1:]):
        seg = math.hypot(x1 - x0, z1 - z0)
        theta = math.atan2(-(z1 - z0), x1 - x0)
        thetas.append(theta)
        place(p, panel_pieces(seg), theta, (x0 + x1) / 2, (z0 + z1) / 2)
    for i, (x, z) in enumerate(JOINTS):
        upright(p, x, z, thetas[0] if i == 0 else thetas[-1] if i == len(JOINTS) - 1 else 0.0)
    hinges(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"privacy_screen": privacy_screen}
