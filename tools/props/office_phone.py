"""The office desk phone (S107 batch 37), not lootable: `office_phone`. 0.25 x 0.145 x 0.26 m.

Its origin is at its own bottom: the room lifts it onto a desk (hospital office).
A wedge base on feet, low at the front and rising to the back: a sloped keypad of
twelve keys on the right, a display with soft keys on the flatter back segment, a
speaker grille at the front left, and the handset resting front-to-back in its
cradle on the left with its cord drooping down the side into the base."""
import math

import common as c
from common import kit

W, H, D = 0.25, 0.145, 0.26
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FOOT = 0.008
TILT = math.atan2(0.045, 0.180)                 # the keypad slope, front edge down


def surf(z):
    """Height of the wedge's sloped top at z."""
    return 0.075 - 0.25 * z


def key(p, x, z, tilt=TILT, slot="enamel", w=0.028, d=0.022):
    y = surf(z) + 0.002
    k = c.box(x - w / 2, x + w / 2, y - 0.003, y + 0.003, z - d / 2, z + d / 2, slot=slot, bev=0.0015, seg=1)
    p.add("body", k.rot("X", tilt, (x, y, z)))


def base(p):
    for x in (-0.090, 0.090):
        for z in (-0.095, 0.095):
            p.add("body", kit.cyl(0.013, 0.0, FOOT + 0.003, (x, z), "y", 10, slot="plastic", bev=0.0008))
    prof = [(BACK + 0.004, FOOT), (FRONT - 0.006, FOOT), (FRONT - 0.030, 0.048), (-0.080, 0.095),
            (BACK + 0.004, 0.080)]
    p.add("body", kit.prism(prof, -0.110, 0.110, slot="plastic", bev=0.004, seg=2))
    # a paper label strip along the front of the slope
    key(p, 0.020, 0.088, slot="paper", w=0.170, d=0.018)
    # the display on the back of the slope, bezel proud with the screen in it
    dz = -0.058
    dy = surf(dz)
    bez = c.box(-0.005, 0.105, dy - 0.002, dy + 0.005, dz - 0.019, dz + 0.019, slot="metal", bev=0.001, seg=1)
    p.add("body", bez.rot("X", TILT, (0.050, dy, dz)))
    scr = c.box(0.002, 0.098, dy + 0.001, dy + 0.008, dz - 0.015, dz + 0.015, slot="enamel", bev=0.001, seg=1)
    p.add("body", scr.rot("X", TILT, (0.050, dy, dz)))
    # soft keys in front of the display, and the keypad: four rows of three on the right
    for x in (0.008, 0.050, 0.092):
        key(p, x, -0.028, slot="fabric", w=0.034, d=0.014)
    for z in (0.058, 0.024, -0.010):
        for x in (0.012, 0.050, 0.088):
            key(p, x, z)
    # the speaker grille: dark holes in two rows on the front-left of the slope
    for z in (0.062, 0.030):
        for x in (-0.088, -0.064, -0.040):
            y = surf(z)
            hole = kit.cyl(0.0055, y - 0.004, y + 0.004, (x, z), "y", 8, slot="fabric", bev=0)
            p.add("body", hole.rot("X", TILT, (x, y, z)))


def handset(p):
    # cradle prongs either side of the grip, and the hookswitch plungers between them
    for z in (-0.062, 0.062):
        y0 = surf(z) - 0.018
        for x0, x1 in ((-0.098, -0.086), (-0.054, -0.042)):
            p.add("body", c.box(x0, x1, y0, 0.118, z - 0.013, z + 0.013, slot="plastic", bev=0.003, seg=1))
    for z in (-0.062, 0.062):
        p.add("body", kit.cyl(0.007, 0.100, 0.112, (-0.070, z), "y", 10, slot="enamel", bev=0.001))
    # the grip and its two heavier ends, lying front-to-back over the left half
    p.add("body", kit.cyl(0.0155, -0.055, 0.055, (-0.070, 0.125), "z", 14, slot="plastic", bev=0.001))
    for s in (-1, 1):
        z = s * 0.082
        p.add("body", c.soft_box((0.058, 0.036, 0.068), 0.014, slot="plastic").move(-0.070, 0.125, z))
        p.add("body", kit.cyl(0.020, 0.104, 0.109, (-0.070, z), "y", 16, slot="fabric", bev=0.001))
    # the cord: out of the front end, down the left side and into the back of the base
    cord = [(-0.070, 0.118, 0.118), (-0.102, 0.082, 0.126), (-0.112, 0.040, 0.090), (-0.110, 0.030, 0.010),
            (-0.104, 0.045, -0.070), (-0.100, 0.062, -0.118)]
    p.add("body", c.tube(cord, 0.0038, 6, closed=False, slot="plastic"))


def office_phone():
    p = c.Prop("office_phone", "office_phone")
    base(p)
    handset(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.07, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"office_phone": office_phone}
