"""The manual wheelchair (S107 batch 39), not lootable: `wheelchair`. 0.72 x 0.98 x 1.10 m.

Its front (the footrests) faces +z, standing on its wheels about the origin:
two large spoked rear wheels with handrims outside them, small front castors
on raked forks, a fabric seat and backrest leaning back on the rear uprights,
armrests, push handles behind the back top, an X-brace under the seat, wheel
brakes, and footplates hanging forward at the front."""
import math

import common as c
from common import kit

W, H, D = 0.72, 0.98, 1.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
WHEEL_Y, WHEEL_Z, WHEEL_R = 0.305, -0.080, 0.285


def ring_points(x, cy, cz, r, n=18):
    return [(x, cy + r * math.sin(2 * math.pi * i / n), cz + r * math.cos(2 * math.pi * i / n))
            for i in range(n)]


def rear_wheels(p):
    for s in (-1, 1):
        x = s * 0.315
        # tyre and the handrim outside it
        p.add("body", c.tube(ring_points(x, WHEEL_Y, WHEEL_Z, WHEEL_R), 0.020, 8, closed=True, slot="plastic"))
        p.add("body", c.tube(ring_points(s * 0.348, WHEEL_Y, WHEEL_Z, 0.238), 0.010, 8, closed=True,
                             slot="metal"))
        # four diameter spokes through the hub, each turned in the wheel plane
        for k in range(4):
            spoke = kit.cyl(0.006, WHEEL_Y - 0.272, WHEEL_Y + 0.272, (x, WHEEL_Z), "y", 6, slot="metal", bev=0)
            p.add("body", spoke.rot("X", k * math.pi / 4, (x, WHEEL_Y, WHEEL_Z)))
        p.add("body", kit.cyl(0.034, x - 0.028, x + 0.028, (WHEEL_Y, WHEEL_Z), "x", 16, slot="metal", bev=0.002))
        xa, xb = sorted((x - s * 0.040, x + s * 0.040))
        p.add("body", kit.cyl(0.014, xa, xb, (WHEEL_Y, WHEEL_Z), "x", 12, slot="plastic", bev=0.001))
        # handrim standoffs linking handrim to tyre at four points
        for k in range(4):
            a = k * math.pi / 2 + 0.4
            y, z = WHEEL_Y + 0.262 * math.sin(a), WHEEL_Z + 0.262 * math.cos(a)
            p.add("body", kit.cyl(0.007, min(x, s * 0.348), max(x, s * 0.348), (y, z), "x", 8, slot="metal",
                                  bev=0))


def frame_and_seat(p):
    for s in (-1, 1):
        x = s * 0.258
        # seat rails, rear uprights leaning back, and the armrest supports
        p.add("body", c.box(x - 0.017, x + 0.017, 0.440, 0.478, -0.280, 0.275, slot="metal", bev=0.004))
        up = c.box(x - 0.017, x + 0.017, 0.460, 0.920, -0.278, -0.242, slot="metal", bev=0.004)
        p.add("body", up.rot("X", -0.10, (x, 0.460, -0.260)))
        p.add("body", c.box(x - 0.014, x + 0.014, 0.480, 0.660, 0.095, 0.125, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.014, x + 0.014, 0.480, 0.660, -0.225, -0.195, slot="metal", bev=0.003, seg=1))
        # armrest pad, wheel brake lever, and the raked castor fork stem
        p.add("body", c.box(s * 0.268 - 0.028, s * 0.268 + 0.028, 0.652, 0.685, -0.195, 0.165, slot="plastic",
                            bev=0.006, seg=1))
        p.add("body", c.box(s * 0.285 - 0.014, s * 0.285 + 0.014, 0.410, 0.450, 0.020, 0.110, slot="plastic",
                            bev=0.003, seg=1))
        p.add("body", c.tube([(x, 0.460, 0.240), (x, 0.300, 0.310), (x, 0.160, 0.360)], 0.013, 8,
                             closed=False, slot="metal"))
        # push handle behind the top of the rear upright
        p.add("body", kit.cyl(0.015, -0.435, -0.285, (s * 0.258, 0.905), "z", 12, slot="plastic", bev=0.001))
    # the X-brace under the seat, seen from the front
    for turn in (0.62, -0.62):
        bar = c.box(-0.270, 0.270, 0.298, 0.323, -0.016, 0.016, slot="metal", bev=0.003, seg=1)
        p.add("body", bar.rot("Z", turn, (0.0, 0.3105, 0.0)))
    p.add("body", kit.cyl(0.020, -0.022, 0.022, (0.0, 0.3105), "z", 12, slot="plastic", bev=0.001))
    # fabric seat (a shallow sag) and the backrest leaning back on the uprights
    seat = c.soft_box((0.480, 0.045, 0.440), 0.020, flat=(6, 1, 6), round_=2, slot="fabric")
    p.add("body", seat.move(0.0, 0.500, -0.005))
    back = c.soft_box((0.460, 0.400, 0.045), 0.020, flat=(6, 6, 1), round_=2, slot="fabric")
    back.move(0.0, 0.720, -0.255)
    p.add("body", back.rot("X", -0.10, (0.0, 0.500, -0.260)))
    # the backrest's rear strap panel
    strap = c.box(-0.200, 0.200, 0.640, 0.800, -0.290, -0.278, slot="plastic", bev=0.003, seg=1)
    p.add("body", strap.rot("X", -0.10, (0.0, 0.500, -0.260)))


def front_end(p):
    for s in (-1, 1):
        x = s * 0.240
        # small front castor on its fork under the raked stem
        p.add("body", kit.cyl(0.050, x - 0.016, x + 0.016, (0.050, 0.365), "x", 16, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.014, x - 0.020, x + 0.020, (0.050, 0.365), "x", 10, slot="metal", bev=0.001))
        p.add("body", c.box(x - 0.012, x + 0.012, 0.065, 0.165, 0.335, 0.395, slot="metal", bev=0.003, seg=1))
        # footrest hanger swinging down-forward from the seat front, plate at its foot
        hx = s * 0.180
        p.add("body", c.tube([(hx, 0.460, 0.265), (hx, 0.300, 0.360), (hx, 0.155, 0.430)], 0.012, 8,
                             closed=False, slot="metal"))
        plate = c.box(hx - 0.080, hx + 0.080, 0.105, 0.128, 0.400, 0.540, slot="plastic", bev=0.004, seg=1)
        p.add("body", plate.rot("X", 0.12, (hx, 0.116, 0.470)))
        for i in range(3):
            z = 0.435 + i * 0.045
            rib = c.box(hx - 0.065, hx + 0.065, 0.128, 0.133, z - 0.006, z + 0.006, slot="fabric", bev=0, seg=1)
            p.add("body", rib.rot("X", 0.12, (hx, 0.116, 0.470)))


def wheelchair():
    p = c.Prop("wheelchair", "wheelchair")
    rear_wheels(p)
    frame_and_seat(p)
    front_end(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.520, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wheelchair": wheelchair}
