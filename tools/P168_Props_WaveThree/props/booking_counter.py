"""The booking counter (S107 batch 49), not lootable: `booking_counter`. 2.20 x 1.12 x 0.78 m.

The custody desk in the police booking room, the detainee side to the front (+z): a heavy panelled
counter on a recessed kick under a thick top with a steel nose strip, a documents pass ledge and slot
across its front top, a raised shelf along the staff side of the top, and drawers and a cupboard on the
staff face. Taller and solid with its pass ledge, not the windowed `reception_counter`."""
import math

import common as c
from common import kit

W, H, D = 2.20, 1.12, 0.78
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 1.020                        # the top face of the worktop
FACE_F, FACE_B = 0.320, -0.345     # the public and staff faces of the carcass


def carcass(p):
    for i in range(4):
        x = -1.020 + i * 2.040 / 4
        p.add("body", c.box(x, x + 2.040 / 4 - 0.003, 0.0, 0.090, -0.280, 0.230, slot="plastic", bev=0.003,
                            seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.050), s * HW))
        p.add("body", c.box(x0, x1, 0.090, 0.970, BACK, FRONT - 0.030, slot="wood", bev=0.004, seg=2))
        p.add("body", c.box(x0, x1, 0.250, 0.780, -0.160, 0.180, slot="fabric", bev=0.002, seg=1))
    # the boards tying the ends: the public front and the staff back, tiled across
    for i in range(4):
        x = -(HW - 0.050) + i * (2 * (HW - 0.050)) / 4
        step = 2 * (HW - 0.050) / 4
        p.add("body", c.box(x, x + step - 0.003, 0.090, 0.970, FACE_F - 0.018, FACE_F, slot="wood",
                            bev=0.002, seg=1))
        p.add("body", c.box(x, x + step - 0.003, 0.090, 0.970, FACE_B, FACE_B + 0.018, slot="wood",
                            bev=0.002, seg=1))
    p.add("body", c.box(-(HW - 0.050), HW - 0.050, 0.948, 0.970, FACE_B, FACE_F, slot="wood", bev=0.002,
                        seg=1))
    p.add("body", c.box(-(HW - 0.050), HW - 0.050, 0.090, 0.112, FACE_B, FACE_F, slot="wood", bev=0.002,
                        seg=1))


def public_front(p):
    # three panelled rectangles on the public face, their mouldings as bars proud of the boards
    for cx in (-0.680, 0.0, 0.680):
        x0, x1, y0, y1 = cx - 0.290, cx + 0.290, 0.200, 0.640
        t = 0.032
        for a, b, ya, yb in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x0, x0 + t, y0, y1),
                             (x1 - t, x1, y0, y1)):
            p.add("body", c.box(a, b, ya, yb, FACE_F, FACE_F + 0.014, slot="wood", bev=0.002, seg=1))
        p.add("body", c.box(x0 + t + 0.004, x1 - t - 0.004, y0 + t + 0.004, y1 - t - 0.004, FACE_F + 0.001,
                            FACE_F + 0.007, slot="fabric", bev=0.001, seg=1))
    # the documents pass ledge across the front top with its dark slot above it
    p.add("body", c.box(-0.550, 0.550, 0.900, 0.925, FACE_F - 0.005, FRONT, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.550, 0.550, 0.925, 0.945, FRONT - 0.014, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.420, 0.420, 0.945, 0.970, FACE_F, FACE_F + 0.010, slot="plastic", bev=0.001,
                        seg=1))
    for i in range(3):             # a few forms waiting on the ledge
        form = c.box(-0.380, -0.060, 0.925 + i * 0.0022, 0.9275 + i * 0.0022, 0.335, 0.375, slot="paper",
                     bev=0.0005, seg=1)
        p.add("body", form.rot("Y", 0.05 * (i - 1), (-0.220, 0.926, 0.355)))


def staff_side(p):
    # drawer fronts in the left bay of the staff face, a cupboard door in the right, knee recess between
    zf = FACE_B - 0.016
    for y0, y1 in ((0.150, 0.400), (0.430, 0.680), (0.710, 0.935)):
        for i in range(2):
            x = -1.045 + i * 0.620 / 2
            p.add("body", c.box(x, x + 0.620 / 2 - 0.003, y0, y1, zf, FACE_B, slot="wood", bev=0.003,
                                seg=1))
        hy = y1 - 0.045
        for x in (-0.900, -0.560):
            p.add("body", kit.cyl(0.008, zf - 0.014, zf, (x, hy), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, -0.930, -0.530, (hy, zf - 0.014), "x", 10, slot="metal", bev=0.001))
    p.add("body", c.box(0.430, 1.045, 0.150, 0.935, zf, FACE_B, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(0.490, 0.985, 0.215, 0.870, zf - 0.006, zf, slot="fabric", bev=0.0015, seg=1))
    p.add("body", kit.lathe([(zf - 0.002, 0.018), (zf - 0.020, 0.012), (zf - 0.026, 0.0)], (0.500, 0.540, 0),
                            "z", 14, slot="metal", bev=0))
    # the knee recess's footrest bar, on two mounts into the staff face
    p.add("body", kit.cyl(0.013, -0.360, 0.360, (0.190, FACE_B - 0.025), "x", 12, slot="metal", bev=0.001))
    for x in (-0.360, 0.360):
        p.add("body", kit.cyl(0.009, FACE_B - 0.030, FACE_B + 0.010, (x, 0.190), "z", 10, slot="metal",
                              bev=0.001))


def top(p):
    p.add("body", c.box(-HW, HW, 0.970, TOP - 0.012, BACK, FRONT, slot="wood", bev=0.005, seg=2))
    for i in range(4):
        x = -HW + i * W / 4
        for z0, z1 in ((BACK, 0.0), (0.003, FRONT)):
            p.add("body", c.box(x, x + W / 4 - 0.003, TOP - 0.012, TOP, z0, z1, slot="enamel", bev=0,
                                seg=1))
    p.add("body", kit.cyl(0.015, -HW, HW, (TOP - 0.014, FRONT - 0.016), "x", 12, slot="metal", bev=0.001))
    # the raised shelf along the staff edge, on three brackets, with a tray and papers on it
    p.add("body", c.box(-0.950, 0.950, 1.085, 1.100, BACK + 0.015, -0.170, slot="wood", bev=0.003, seg=1))
    for i in range(3):
        x = -0.800 + i * 0.800
        p.add("body", c.box(x - 0.025, x + 0.025, TOP, 1.085, BACK + 0.030, -0.190, slot="metal", bev=0.002,
                            seg=1))
    p.add("body", c.box(-0.850, -0.540, TOP, TOP + 0.018, BACK + 0.040, -0.200, slot="plastic", bev=0.002,
                        seg=1))
    for i in range(3):
        p.add("body", c.box(-0.820, -0.570, TOP + 0.018 + i * 0.003, TOP + 0.021 + i * 0.003, BACK + 0.060,
                            -0.220, slot="paper", bev=0.0005, seg=1))
    # an ink pad and a folder on the worktop at the staff side
    p.add("body", c.box(0.520, 0.720, TOP, TOP + 0.022, -0.240, -0.070, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(0.550, 0.690, TOP + 0.022, TOP + 0.028, -0.215, -0.095, slot="fabric", bev=0.002,
                        seg=1))
    p.add("body", c.box(-0.200, 0.180, TOP, TOP + 0.008, -0.300, -0.050, slot="paper", bev=0.001, seg=1))


def booking_counter():
    p = c.Prop("booking_counter", "booking_counter")
    carcass(p)
    public_front(p)
    staff_side(p)
    top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.92, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"booking_counter": booking_counter}
