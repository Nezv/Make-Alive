"""The rocking chair (S107 batch 23), not lootable: `rocking_chair`. 0.65 x 0.95 x 0.90 m.

Two curved wooden runners, four turned legs standing on them, a seat frame with a loose fabric cushion, a back leaning
over the seat with a headrail, a curved top rail and seven spindles, and two arms on turned posts.
Front is where the seat faces (+z)."""
import math

import common as c
from common import kit

W, H, D = 0.65, 0.95, 0.90
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RX = 0.268                      # runner centre across
RR = 1.60                       # runner radius of curve
SEAT0, SEAT1 = 0.405, 0.440
FZ, BZ = 0.200, -0.170          # front and back leg centres


def run_y(z):
    return 0.016 + z * z / (2 * RR)


def runners(p):
    for s in (-1, 1):
        spine = [(z, run_y(z)) for z in [-0.440 + 0.88 * i / 22 for i in range(23)]]
        outline = kit.band(spine, 0.016)
        # the runner's section is a plank: a band outline pushed across x
        p.add("body", kit.prism(outline, s * RX - 0.016, s * RX + 0.016, slot="wood", bev=0.003, seg=2))


def legs(p):
    for s in (-1, 1):
        for z, top, r0 in ((FZ, SEAT0, 0.020), (BZ, SEAT0, 0.020)):
            x = s * RX
            y0 = run_y(z) + 0.010
            p.add("body", kit.lathe([(y0, 0.0185), (y0 + 0.020, r0), (y0 + 0.140, 0.0235), (y0 + 0.165, 0.0185),
                                     (y0 + 0.180, 0.0240), (top - 0.01, 0.0235)],
                                    (x, 0, z), "y", 14, slot="wood", bev=0))
        # a stretcher between front and back legs, low
        p.add("body", kit.cyl(0.0115, BZ, FZ, (s * RX, 0.175 + 0.004), "z", 10, slot="wood", bev=0))
    # a front and a back stretcher across
    for z in (FZ, BZ):
        p.add("body", kit.cyl(0.0115, -RX, RX, (0.190, z), "x", 10, slot="wood", bev=0))


def seat(p):
    outline = [(-0.285, BZ - 0.040), (0.285, BZ - 0.040), (0.300, FZ + 0.050), (-0.300, FZ + 0.050)]
    p.add("body", kit.plan(outline, SEAT0 - 0.012, SEAT0 + 0.030, r=0.030, slot="wood", bev=0.003, seg=1))
    # the cushion: loose, soft, slightly dished
    size = (0.470, 0.064, 0.440)

    def dish(q):
        u, w = 2 * q.x / size[0], 2 * q.z / size[2]
        q = q.copy()
        q.y -= 0.010 * max(0.0, 1 - u * u) * max(0.0, 1 - w * w)
        return q + c.Vector((0.0, SEAT0 + 0.030 + 0.034, 0.015))

    p.add("body", c.soft_box(size, 0.018, dish, flat=(8, 2, 8), round_=2))
    p.add("body", c.tube([(x, SEAT0 + 0.062, 0.015 + 0.206) for x in (-0.20, -0.10, 0.0, 0.10, 0.20)], 0.0045, 5,
                         closed=False))


def back_z(y):
    """The back's lean: from the seat up to the top rail."""
    return BZ - 0.020 - 0.150 * (y - SEAT0) / (0.930 - SEAT0)


def back(p):
    top = 0.930
    for s in (-1, 1):
        path = [(BZ, SEAT0 - 0.010), (BZ - 0.005, SEAT0 + 0.020, 0.10), (back_z(0.60), 0.60), (back_z(top), top)]
        p.add("body", kit.sweep(path, 0.034, 0.036, x=s * 0.235, slot="wood", bev=0.002, seg=1))
    # rails: a lower one, a curved top one (a lofted bar that bows back in the middle)
    def rail(y0, y1, bow, thick=0.026):
        rings = []
        n = 12
        for i in range(n + 1):
            x = -0.235 + 0.470 * i / n
            u = 2 * i / n - 1
            zc = back_z((y0 + y1) / 2) - bow * (1 - u * u)
            rings.append([(x, y0 + 0.0, zc - thick / 2), (x, y1, zc - thick / 2), (x, y1, zc + thick / 2),
                          (x, y0, zc + thick / 2)])
        # rings run along x: skin them in order
        return c.loft(rings, "wood", 0.002, 1)

    p.add("body", rail(0.52, 0.575, 0.0))
    p.add("body", rail(0.86, 0.945, 0.020, 0.030))
    # spindles between the lower rail and the top rail
    for i in range(7):
        x = -0.180 + 0.060 * i
        p.add("body", c.tube([(x, 0.575, back_z(0.575)), (x, 0.860, back_z(0.860))], 0.0085, 8, closed=False,
                             slot="wood"))


def arms(p):
    for s in (-1, 1):
        x = s * 0.300
        path = [(back_z(0.640), 0.640), (-0.050, 0.652, 0.10), (0.100, 0.662), (0.252, 0.656)]
        p.add("body", kit.sweep(path, 0.048, 0.030, x=x, slot="wood", bev=0.003, seg=1))
        # the front post, turned
        p.add("body", kit.lathe([(SEAT0 + 0.025, 0.0215), (SEAT0 + 0.060, 0.0185), (0.520, 0.0240), (0.560, 0.0165),
                                 (0.598, 0.0210), (0.620, 0.0230)], (x, 0, 0.235), "y", 14, slot="wood", bev=0))
        # a rear post up to the arm
        p.add("body", c.tube([(x, SEAT0 + 0.030, BZ - 0.030), (x, 0.640, back_z(0.640) + 0.020)], 0.0160, 8,
                             closed=False, slot="wood"))


def rocking_chair():
    p = c.Prop("rocking_chair", "rocking_chair")
    runners(p)
    legs(p)
    seat(p)
    back(p)
    arms(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, SEAT1, 0.1)
    p.col = [(-HW, HW, 0.0, 0.18, BACK, FRONT), (-0.31, 0.31, 0.18, SEAT1 + 0.04, -0.20, 0.30),
             (-0.30, 0.30, SEAT1, H, BACK + 0.12, -0.17)]
    return p


BUILDERS = {"rocking_chair": rocking_chair}
