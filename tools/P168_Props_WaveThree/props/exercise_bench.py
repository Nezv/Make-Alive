"""The adjustable exercise bench (S107 batch 47), not lootable: `exercise_bench`. 1.34 x 1.00 x 0.52 m.

A school-gym workout bench standing free on the floor (the layout of `weight_bench` is different: that one has a
rack and a barbell): a flat seat pad at the front end, a back pad hinged up at 38 degrees at the other, both on a
central steel spine carried on two transverse feet, with the back pad's pivot, adjustment cheek plates and a
carrying handle at the seat end."""
import math

import common as c
from common import kit

W, H, D = 1.34, 1.00, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HINGE = (-0.02, 0.50, 0.0)
TILT = math.radians(38)
SEAT_C = (0.30, 0.475, 0.0)
BACK_C = (HINGE[0] - 0.33 * math.cos(TILT), HINGE[1] + 0.33 * math.sin(TILT) + 0.045, 0.0)


def frame(p):
    # two transverse feet with plastic end caps, and trapezoidal leg plates up to the spine
    for x in (-0.48, 0.48):
        p.add("body", c.box(x - 0.035, x + 0.035, 0.018, 0.062, BACK + 0.030, FRONT - 0.030, slot="metal", bev=0.006))
        for s in (-1, 1):
            z0, z1 = sorted((s * (D / 2 - 0.085), s * (D / 2 - 0.005)))
            p.add("body", c.box(x - 0.042, x + 0.042, 0.0, 0.070, z0, z1, slot="plastic", bev=0.008))
        prof = [(-0.115, 0.055), (0.115, 0.055), (0.065, 0.360), (-0.065, 0.360)]
        p.add("body", kit.prism(prof, x - 0.032, x + 0.032, slot="metal", bev=0.004))
    # the central spine and the board the seat pad sits on
    p.add("body", c.box(-0.600, 0.600, 0.350, 0.420, -0.048, 0.048, slot="metal", bev=0.005))
    p.add("body", c.box(-0.020, 0.615, 0.420, 0.440, -0.150, 0.150, slot="wood", bev=0.003, seg=1))
    # a carrying handle at the seat end: two short arms out of the spine's end face and a grip bar across them
    for s in (-1, 1):
        z = s * 0.140
        p.add("body", kit.cyl(0.012, 0.580, 0.640, (0.385, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.013, -0.165, 0.165, (0.640, 0.385), "z", 12, slot="plastic", bev=0.002))
    # bolts through the leg plates just under the spine (the plate's face at that height is at z +-0.072)
    for x in (-0.48, 0.48):
        for z in (-0.072, 0.072):
            p.add("body", kit.cyl(0.011, z - 0.009, z + 0.009, (x, 0.330), "z", 10, slot="plastic", bev=0.001))


def pads(p):
    seat = c.soft_box((0.620, 0.085, 0.320), 0.030, flat=(6, 1, 4), slot="fabric")
    p.add("body", seat.move(*SEAT_C))
    loop = c.top_edge_loop((0.620, 0.085, 0.320), 0.030, 0.001, 1, along=6, corner=4)
    p.add("body", c.tube([(v.x + SEAT_C[0], v.y + SEAT_C[1], v.z + SEAT_C[2]) for v in loop], 0.006, 6,
                         slot="plastic"))
    # the inclined back pad, swung up about the hinge line at the spine's top
    back = c.soft_box((0.660, 0.080, 0.320), 0.030, flat=(6, 1, 4), slot="fabric")
    p.add("body", back.move(*BACK_C).rot("Z", -TILT, BACK_C))
    board = c.box(-0.330, 0.330, -0.058, -0.040, -0.145, 0.145, slot="wood", bev=0.002, seg=1)
    p.add("body", board.move(*BACK_C).rot("Z", -TILT, BACK_C))
    # the pivot barrel on the hinge axis, and the adjustment cheek plates either side of the spine under it
    p.add("body", kit.cyl(0.030, -0.130, 0.130, (HINGE[0], HINGE[1] - 0.010), "z", 14, slot="metal", bev=0.002))
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.085, s * 0.105))
        # sector cheek plates either side of the spine at the pivot, covering the hole row below
        p.add("body", c.box(-0.180, 0.040, 0.380, 0.545, z0, z1, slot="metal", bev=0.002, seg=1))
        # the row of adjustment holes, as dark discs standing proud of the cheek's outer face
        for i in range(4):
            a = math.radians(18 + 9 * i)
            hx = HINGE[0] - 0.140 * math.cos(a)
            hy = HINGE[1] - 0.020 + 0.140 * math.sin(a) * 0.55
            p.add("body", kit.cyl(0.010, z0, z1, (hx, hy), "z", 10, slot="plastic", bev=0.001))
    # the locking pin through the cheeks, with its knob on the right side
    p.add("body", kit.cyl(0.011, -0.130, 0.130, (-0.135, 0.455), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.125, 0.012), (0.145, 0.020), (0.165, 0.022)], (-0.135, 0.455, 0.0), "z", 12,
                            slot="plastic", bev=0))
    # a stitched seam line across the seat pad near its front end
    p.add("body", c.box(0.470, 0.478, 0.516, 0.520, -0.130, 0.130, slot="plastic", bev=0.001, seg=1))


def exercise_bench():
    p = c.Prop("exercise_bench", "exercise_bench")
    frame(p)
    pads(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.30, 0.52, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"exercise_bench": exercise_bench}
