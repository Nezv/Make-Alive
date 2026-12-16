"""The low sideboard with two doors (S107), lootable: `sideboard_closed` and `sideboard_open`. 1.20 x 0.85 x 0.45 m.

The cabinet's family, as low as the cupboards of the reference: turned legs on metal feet, a shaped skirt, a moulded
base, a carcass with a boarded back, one shelf on pins, a face frame, two frame-and-panel doors (cabinet.door) on butt
hinges, and a moulded top. Same depth as the cabinet, so the face frame, doors and hinges sit at the same z."""
import math

import cabinet as cab
import common as c
from common import kit

W, H, D = 1.20, 0.85, cab.D
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SIDE_O, SIDE_I = 0.575, 0.553
FACE0, FACE1 = cab.FACE0, cab.FACE1
Y0, Y1 = 0.140, 0.815                 # the carcass between the base and the top
OX, OY0, OY1 = 0.535, 0.188, 0.772    # the door opening
HINGE_X, HINGE_Z = OX - 0.0005, cab.HINGE_Z
HINGE_YS = (0.275, 0.685)
SHELF_Y, SHELF_T = 0.465, cab.SHELF_T


def base(p):
    for sx in (-1, 1):
        for z in (-0.180, 0.165):
            x = sx * 0.545
            p.add("body", kit.lathe([(0.0, 0.0145), (0.016, 0.0165), (0.018, 0.0145)], (x, 0, z), "y", 16,
                                    slot="metal", bev=0.0008))
            p.add("body", kit.lathe([(0.018, 0.0135), (0.052, 0.0215), (0.068, 0.0290), (0.076, 0.0220),
                                     (0.084, 0.0320), (0.094, 0.0320), (0.102, 0.0265), (0.130, 0.0290)],
                                    (x, 0, z), "y", 16, slot="wood", bev=0))
    # the skirt between the legs: a low flat arch in front, straight at the sides
    a = 0.520
    front = [(-a, 0.130), (-a, 0.088), (-a + 0.080, 0.088, 0.012), (-a + 0.140, 0.108, 0.04),
             (a - 0.140, 0.108, 0.04), (a - 0.080, 0.088, 0.012), (a, 0.088), (a, 0.130)]
    p.add("body", kit.section(front, 0.160, 0.178, slot="wood", bev=0.0018, seg=2))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.542, s * 0.560))
        p.add("body", c.box(x0, x1, 0.095, 0.130, -0.155, 0.140))
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.020, 0.128), (0.009, 0.132), (0.008, 0.140), (0.011, 0.146),
                                                (0.018, 0.150), (0.020, 0.154)], bev=0.001))


def carcass(p):
    base(p)
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        prof = [(0.0, 0.0), (0.004, 0.004), (0.014, 0.004), (0.020, 0.0)]
        m = c.frame_loft(-0.13, 0.18, 0.205, 0.755, prof)
        m.transform(kit.Matrix.Rotation(s * math.pi / 2, 4, "Y"))
        m.move(s * SIDE_O, 0, 0)
        p.add("body", m)
    p.add("body", c.box(-SIDE_I, SIDE_I, OY0 - 0.022, OY0, BACK + 0.008, FACE0))
    p.add("body", c.box(-SIDE_I, SIDE_I, Y1 - 0.022, Y1, BACK + 0.008, FACE0))
    n = 9
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
    p.add("body", c.box(-OX, OX, OY1, Y1, FACE0, FACE1))
    p.add("body", c.box(-OX, OX, Y0, OY0, FACE0, FACE1))
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.022, Y1 - 0.002), (0.016, 0.818), (0.012, 0.822), (0.004, 0.826),
                                                (0.0, 0.832), (0.0, 0.845), (0.002, 0.848), (0.006, H)], bev=0.0008))
    # the catch the doors close against
    p.add("body", c.box(-0.035, 0.035, Y1 - 0.040, Y1 - 0.022, 0.135, 0.168, slot="plastic", bev=0.002))
    for x in (-0.018, 0.018):
        p.add("body", c.box(x - 0.008, x + 0.008, Y1 - 0.037, Y1 - 0.025, 0.168, 0.170, slot="metal", bev=0.0006, seg=1))
    for s in (-1, 1):
        for z in (-0.175, 0.120):
            for i in range(9):
                p.add("body", c.disc((s * (SIDE_I - 0.0003), 0.265 + 0.050 * i, z), "-x" if s > 0 else "+x", 0.0032))
    for s in (-1, 1):
        for y in HINGE_YS:
            prof = [(-0.047, 0.0), (-0.043, 0.0035), (-0.038, 0.002), (-0.036, 0.0052), (0.036, 0.0052),
                    (0.038, 0.002), (0.043, 0.0035), (0.047, 0.0)]
            p.add("body", kit.lathe(prof, (s * HINGE_X, y, HINGE_Z), "y", 10, slot="metal", bev=0))
            x0, x1 = sorted((s * (OX - 0.0004), s * (OX + 0.0016)))
            p.add("body", c.box(x0, x1, y - 0.034, y + 0.034, 0.168, 0.1905, slot="metal", bev=0.0005, seg=1))


def shelf(p):
    y = SHELF_Y
    prof = [(BACK + 0.008, y), (0.160, y, 0.009), (0.160, y + SHELF_T, 0.009), (BACK + 0.008, y + SHELF_T)]
    p.add("shelf_1", kit.prism(prof, -SIDE_I + 0.0012, SIDE_I - 0.0012, slot="wood", bev=0.0008, seg=1))
    p.add("shelf_1", c.box(-SIDE_I + 0.002, SIDE_I - 0.002, y + SHELF_T - 0.0004, y + SHELF_T + 0.0004, 0.1405, 0.142,
                           slot="plastic", bev=0))
    for s in (-1, 1):
        for z in (-0.175, 0.120):
            x0, x1 = sorted((s * (SIDE_I - 0.012), s * SIDE_I))
            p.add("shelf_1", kit.cyl(0.0035, x0, x1, (y - 0.0035, z), "x", 8, slot="metal", bev=0))


def sideboard(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"sideboard_{state}", "sideboard", state, f"sideboard_{other}", lootable=True)
    carcass(p)
    shelf(p)
    for name, s, swing in (("door_l", -1, -cab.OPEN[0]), ("door_r", 1, cab.OPEN[1])):
        cab.door(p, name, s, OX, OY0, OY1, HINGE_YS, mid=None, handle=(0.480, 0.590), key=0.435)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.535, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sideboard_closed": lambda: sideboard("closed"), "sideboard_open": lambda: sideboard("open")}
