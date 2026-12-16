"""The desk telephone (S107 batch 32), not lootable: `telephone`. 0.23 x 0.13 x 0.27 m.

Its origin is at its own bottom: the room lifts it onto a desk. A wedge base with a sloped keypad (three rows on
the slope, a fourth on the flat at the back under the display), the handset resting front-to-back in forked cradle
prongs on the left, and the handset cord drooping down the side."""
import math

import common as c
from common import kit

W, H, D = 0.23, 0.13, 0.27
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FOOT = 0.008
TILT = math.atan2(0.040, 0.110)               # the keypad slope, front edge down


def surf(z):
    """Height of the wedge's top face at z: the main slope, then the near-flat back segment."""
    if z >= -0.010:
        return 0.088 - (z + 0.010) * 0.040 / 0.110
    return 0.088 + (z + 0.010) * 0.006 / 0.085


def key(p, x, z, tilt, slot="enamel"):
    y = surf(z) + 0.001
    # a prism piece like the wedge, so the key's top face triangulates with the slope behind it
    k = kit.prism([(z - 0.010, y - 0.002), (z + 0.010, y - 0.002), (z + 0.010, y + 0.005),
                   (z - 0.010, y + 0.005)], x - 0.013, x + 0.013, slot=slot, bev=0.002, seg=1)
    p.add("body", k.rot("X", tilt, (x, y, z)))


def base(p):
    for x in (-0.085, 0.085):
        for z in (-0.100, 0.100):
            p.add("body", kit.cyl(0.013, 0.0, FOOT + 0.003, (x, z), "y", 10, slot="plastic", bev=0.0008))
    # a wedge: low at the front, rising to the cradle at the back, in bands along the profile (one
    # centred on each key row and on the display) and strips across (one centred on each key column):
    # one wide wedge paints its slope triangles across the keys laid on it
    bands = [
        [(0.100, FOOT), (0.129, FOOT), (0.100, 0.048)],
        [(0.073, FOOT), (0.100, FOOT), (0.100, 0.048), (0.073, surf(0.073))],
        [(0.043, FOOT), (0.073, FOOT), (0.073, surf(0.073)), (0.043, surf(0.043))],
        [(0.013, FOOT), (0.043, FOOT), (0.043, surf(0.043)), (0.013, surf(0.013))],
        [(-0.010, FOOT), (0.013, FOOT), (0.013, surf(0.013)), (-0.010, 0.088)],
        [(-0.032, FOOT), (-0.010, FOOT), (-0.010, 0.088), (-0.032, surf(-0.032))],
        [(-0.095, FOOT), (-0.032, FOOT), (-0.032, surf(-0.032)), (-0.095, 0.082)],
        [(-0.131, FOOT), (-0.095, FOOT), (-0.095, 0.082), (-0.131, 0.058)],
    ]
    for prof in bands:
        for x0, x1 in ((-0.105, -0.005), (-0.005, 0.029), (0.029, 0.063), (0.063, 0.105)):
            p.add("body", kit.prism(prof, x0, x1, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.105, 0.105, FOOT, 0.020, BACK + 0.004, FRONT - 0.006, slot="plastic", bev=0.002, seg=1))
    # the display on the flat back segment, and the soft keys in front of it
    dz = -0.068
    disp = c.box(0.010, 0.082, surf(dz) - 0.001, surf(dz) + 0.004, dz - 0.014, dz + 0.014, slot="metal", bev=0.001,
                 seg=1)
    p.add("body", disp.rot("X", -0.07, (0.046, surf(dz), dz)))
    for x in (0.012, 0.046, 0.080):
        key(p, x, -0.042, -0.07, "fabric")
    # the keypad: three rows up the slope, a fourth on the flat, right of where the handset lies
    for z in (0.058, 0.028, -0.002):
        for x in (0.012, 0.046, 0.080):
            key(p, x, z, TILT)
    for x in (0.012, 0.046, 0.080):
        key(p, x, -0.024, -0.07)


def handset(p):
    # forked cradle prongs either side of the grip, rising from the wedge surface
    for z in (-0.062, 0.062):
        y0 = surf(z) - 0.020
        for x0, x1 in ((-0.096, -0.084), (-0.052, -0.040)):
            p.add("body", c.box(x0, x1, y0, 0.100, z - 0.013, z + 0.013, slot="plastic", bev=0.003, seg=1))
    # the grip and its two heavier ends, lying front-to-back over the left half
    p.add("body", kit.cyl(0.0155, -0.055, 0.055, (-0.068, 0.104), "z", 14, slot="plastic", bev=0.001))
    for s in (-1, 1):
        z = s * 0.082
        p.add("body", c.soft_box((0.058, 0.034, 0.068), 0.014, slot="plastic").move(-0.068, 0.104, z))
        p.add("body", kit.cyl(0.021, 0.090, 0.094, (-0.068, z), "y", 16, slot="fabric", bev=0.001))
    # the cord: out of the front end of the handset, down the left side and into the base
    cord = [(-0.068, 0.100, 0.118), (-0.100, 0.070, 0.126), (-0.108, 0.038, 0.095), (-0.104, 0.030, 0.020),
            (-0.100, 0.045, -0.060), (-0.096, 0.058, -0.108)]
    p.add("body", c.tube(cord, 0.0038, 6, closed=False, slot="plastic"))


def telephone():
    p = c.Prop("telephone", "telephone")
    base(p)
    handset(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.07, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"telephone": telephone}
