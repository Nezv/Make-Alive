"""The dining table (S107), one model: 1.40 x 0.76 x 0.85 m.

A farmhouse table: a top of five boards between two breadboard ends, an apron pegged into square leg heads, and turned
legs."""
import common as c
from common import kit

W, H, D = 1.40, 0.76, 0.85
HW, BACK, FRONT = W / 2, -D / 2, D / 2

TOP_T = 0.034
UNDER = H - TOP_T
END_W = 0.085
LEG_X, LEG_Z, LEG = 0.615, 0.345, 0.037     # leg centres and half the square head
APRON_Y = 0.630


def top(p):
    n = 5
    bw = D / n
    for i in range(n):
        z = BACK + i * bw
        p.add("body", c.box(-HW + END_W, HW - END_W, UNDER, H - (0.0008 if i % 2 else 0.0), z, z + bw,
                            bev=0.0028, seg=2))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - END_W), s * HW))
        p.add("body", c.box(x0, x1, UNDER, H, BACK, FRONT, bev=0.0050, seg=2))


def leg(p, x, z):
    p.add("body", c.box(x - LEG, x + LEG, APRON_Y - 0.012, UNDER, z - LEG, z + LEG, bev=0.004))
    p.add("body", kit.lathe([(0.0, 0.019), (0.008, 0.023), (0.040, 0.025), (0.055, 0.018), (0.068, 0.027),
                             (0.082, 0.022), (0.200, 0.025), (0.360, 0.033), (0.470, 0.037), (0.530, 0.027),
                             (0.550, 0.024), (0.565, 0.034), (0.585, 0.034), (0.596, 0.027), (APRON_Y - 0.010, 0.031)],
                            (x, 0, z), "y", 16, slot="wood", bev=0))


def apron(p):
    for s in (-1, 1):
        # front and back, then the two ends: set a little inside the leg faces
        z0, z1 = sorted((s * (LEG_Z + 0.004), s * (LEG_Z + 0.026)))
        p.add("body", c.box(-LEG_X + LEG, LEG_X - LEG, APRON_Y, UNDER, z0, z1))
        p.add("body", c.box(-LEG_X + LEG, LEG_X - LEG, APRON_Y - 0.006, APRON_Y + 0.006, z0 - 0.002, z1 + 0.002,
                            bev=0.004))
        x0, x1 = sorted((s * (LEG_X + 0.004), s * (LEG_X + 0.026)))
        p.add("body", c.box(x0, x1, APRON_Y, UNDER, -LEG_Z + LEG, LEG_Z - LEG))
        p.add("body", c.box(x0 - 0.002, x1 + 0.002, APRON_Y - 0.006, APRON_Y + 0.006, -LEG_Z + LEG, LEG_Z - LEG,
                            bev=0.004))
    # the peg heads
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.0065, *sorted((sz * (LEG_Z + LEG - 0.002), sz * (LEG_Z + LEG + 0.003))),
                                  (sx * LEG_X, 0.680), "z", 8, slot="wood", bev=0.001))


def dining_table():
    p = c.Prop("dining_table", "dining_table")
    top(p)
    apron(p)
    for sx in (-1, 1):
        for sz in (-1, 1):
            leg(p, sx * LEG_X, sz * LEG_Z)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, H, FRONT)
    p.col = [(-HW, HW, APRON_Y, H, BACK, FRONT)]
    p.col += [(sx * LEG_X - LEG, sx * LEG_X + LEG, 0.0, APRON_Y, sz * LEG_Z - LEG, sz * LEG_Z + LEG)
              for sx in (-1, 1) for sz in (-1, 1)]
    return p


BUILDERS = {"dining_table": dining_table}
