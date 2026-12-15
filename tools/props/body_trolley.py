"""The mortuary body trolley (S107 batch 34), not lootable: `body_trolley`. 2.00 x 0.90 x 0.65 m.

Free standing in the morgue: a shallow stainless tray with a rolled rim on a tubular underframe, a slatted lower
shelf, a push handle at the head end, and four swivel castors. It is the trolley the cold-storage rack's trays ride on."""

import common as c
from common import kit

W, H, D = 2.00, 0.90, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TRAY_Y = 0.80                       # the tray floor
RIM_Y = 0.90                        # the top of the tray rim
SHELF_Y = 0.28


def castor(p, x, z, swing):
    """A swivel castor: wheel on a stem, in fork plates, under a top plate; turned by `swing` about the stem."""
    r, trail = 0.062, 0.020
    wz = z - trail
    parts = [kit.lathe([(-0.014, 0.0), (-0.014, 0.028), (-0.008, r), (0.008, r), (0.014, 0.028), (0.014, 0.0)],
                       (x, r, wz), "z", 18, slot="plastic", bev=0.001),
             kit.cyl(0.010, wz - 0.026, wz + 0.026, (x, r), "z", 10, slot="metal", bev=0),
             c.box(x - 0.032, x + 0.032, 0.082, 0.150, wz - 0.015, wz - 0.011, slot="metal", bev=0.002, seg=1),
             c.box(x - 0.032, x + 0.032, 0.082, 0.150, wz + 0.011, wz + 0.015, slot="metal", bev=0.002, seg=1),
             c.box(x - 0.034, x + 0.034, 0.150, 0.160, wz - 0.024, wz + 0.024, slot="metal", bev=0.003, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.017, 0.158, 0.178, (x, z), "y", 12, slot="metal", bev=0.001))


def frame(p):
    for x, z, a in ((-0.84, -0.24, 0.35), (0.84, -0.24, -0.20), (-0.84, 0.24, -0.45), (0.84, 0.24, 0.28)):
        castor(p, x, z, a)
    # end frames: two legs under each end of the tray, joined by a cross bar at shelf height
    for s in (-1, 1):
        x = s * 0.84
        for z in (-0.24, 0.24):
            p.add("body", kit.cyl(0.019, 0.17, TRAY_Y - 0.02, (x, z), "y", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.016, -0.24, 0.24, (x, 0.17), "z", 12, slot="metal", bev=0.001))
        # the leg sockets where the end frame meets the tray
        p.add("body", c.box(x - 0.030, x + 0.030, TRAY_Y - 0.055, TRAY_Y, -0.275, -0.205, slot="metal", bev=0.003))
        p.add("body", c.box(x - 0.030, x + 0.030, TRAY_Y - 0.055, TRAY_Y, 0.205, 0.275, slot="metal", bev=0.003))
    # the long stretchers between the castor plates, at shelf height
    for z in (-0.24, 0.24):
        p.add("body", kit.cyl(0.015, -0.84, 0.84, (0.17, z), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.84, 0.84, (0.62, -0.24), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.84, 0.84, (0.62, 0.24), "x", 10, slot="metal", bev=0.001))


def shelf(p):
    # the lower shelf: a frame with slats running across, so a second tray can ride under the first
    p.add("body", c.box(-0.92, 0.92, SHELF_Y - 0.012, SHELF_Y, BACK + 0.060, BACK + 0.085, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.92, 0.92, SHELF_Y - 0.012, SHELF_Y, FRONT - 0.085, FRONT - 0.060, slot="metal", bev=0.002, seg=1))
    for i in range(9):
        x = -0.80 + 0.20 * i
        p.add("body", c.box(x - 0.045, x + 0.045, SHELF_Y - 0.010, SHELF_Y, BACK + 0.075, FRONT - 0.075,
                            slot="metal", bev=0.002, seg=1))


def tray(p):
    # the tray floor, its dished well and the drain
    p.add("body", c.box(-0.980, 0.980, TRAY_Y - 0.018, TRAY_Y, BACK + 0.010, FRONT - 0.010, slot="metal", bev=0.006))
    p.add("body", c.box(-0.900, 0.900, TRAY_Y, TRAY_Y + 0.008, -0.235, 0.235, slot="enamel", bev=0.004, seg=1))
    p.add("body", kit.lathe([(0.0, 0.030), (0.0015, 0.030), (0.0015, 0.0)], (0.0, TRAY_Y + 0.0075, 0.0), "y", 16,
                            slot="plastic", bev=0))
    # the rolled rim: low walls all round with a lip standing proud at the top
    for z0, z1 in ((BACK + 0.010, BACK + 0.030), (FRONT - 0.030, FRONT - 0.010)):
        p.add("body", c.box(-0.980, 0.980, TRAY_Y, RIM_Y - 0.018, z0, z1, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(-0.990, 0.990, RIM_Y - 0.020, RIM_Y, z0 - 0.004, z1 + 0.004, slot="metal", bev=0.005, seg=2))
    for x0, x1 in ((-0.980, -0.960), (0.960, 0.980)):
        p.add("body", c.box(x0, x1, TRAY_Y, RIM_Y - 0.018, BACK + 0.010, FRONT - 0.010, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(x0 - 0.010, x1 + 0.010, RIM_Y - 0.020, RIM_Y, BACK + 0.006, FRONT - 0.006,
                            slot="metal", bev=0.005, seg=2))
    # the push handle across the head end, on two arms out of the tray's end wall
    for z in (-0.24, 0.24):
        p.add("body", kit.cyl(0.014, -0.960, -0.980, (0.855, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.240, 0.240, (-0.980, 0.855), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, -0.150, 0.150, (-0.980, 0.855), "z", 12, slot="plastic", bev=0.001))


def body_trolley():
    p = c.Prop("body_trolley", "body_trolley")
    frame(p)
    shelf(p)
    tray(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.80, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"body_trolley": body_trolley}
