"""The industrial shredder (S107 batch 44), not lootable: `shredder`. 0.66 x 1.07 x 0.56 m (feet included).

Free standing against the wall in military offices and records rooms: a
heavy floor cabinet on levelling feet, its front door seamed and pulled by a
recessed handle, a dark viewing window low on the door with shredded strips
inside, a sloped control strip across the top front carrying the mushroom
stop and buttons, and the feed throat on the cabinet's top face behind a
row of safety teeth. Cabinet-built and castorless, it stands apart from the
wheeled-bin `document_shredder` whose head carries the slot."""
import math

import common as c
from common import kit

W, H, D = 0.66, 1.07, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HEAD_Y = 0.920                      # where the cabinet ends and the head begins


def feet(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.028, 0.0, 0.020, (sx * 0.260, sz * 0.200), "y", 14,
                                  slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.011, 0.018, 0.055, (sx * 0.260, sz * 0.200), "y", 10,
                                  slot="metal", bev=0))
    p.add("body", c.box(-0.290, 0.290, 0.040, 0.075, -0.225, 0.225, slot="plastic", bev=0.003, seg=1))


def cabinet(p):
    feet(p)
    # the cabinet body in bands, its front door seamed round a tiled face
    ys = (0.075, 0.340, 0.360, 0.620, 0.850, HEAD_Y)
    xs = (-0.300, -0.100, 0.100, 0.300)
    band_slot = ("metal", "metal", "plastic", "metal", "metal")
    for j in range(len(ys) - 1):
        for i in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], BACK + 0.025, FRONT - 0.030,
                                slot=band_slot[j], bev=0.0015, seg=1))
    # the door face tiles, split under the window and handle below
    for ya, yb in ((0.090, 0.340), (0.360, 0.620), (0.620, 0.850)):
        for xa, xb in ((-0.275, -0.090), (-0.090, 0.090), (0.090, 0.275)):
            p.add("body", c.box(xa, xb, ya, yb, FRONT - 0.030, FRONT - 0.014,
                                slot="enamel" if ya > 0.400 else "metal", bev=0.001, seg=1))
    # the door seam shadow line and its recessed pull at the top right
    p.add("body", c.box(-0.278, 0.278, 0.842, 0.852, FRONT - 0.016, FRONT - 0.010, slot="plastic",
                        bev=0, seg=1))
    p.add("body", c.box(0.150, 0.260, 0.765, 0.815, FRONT - 0.024, FRONT - 0.010, slot="plastic",
                        bev=0.002, seg=1))
    p.add("body", c.box(0.165, 0.245, 0.782, 0.798, FRONT - 0.012, FRONT - 0.002, slot="metal",
                        bev=0.001, seg=1))
    # door hinges down the left edge
    for y in (0.220, 0.520, 0.760):
        p.add("body", c.box(-0.300, -0.272, y - 0.035, y + 0.035, FRONT - 0.030, FRONT - 0.012,
                            slot="metal", bev=0.001, seg=1))
    # the viewing window low on the door: dark frame, pale strips heaped inside its foot
    p.add("body", c.box(-0.150, 0.150, 0.155, 0.320, FRONT - 0.016, FRONT - 0.006, slot="plastic",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.128, 0.128, 0.165, 0.228, FRONT - 0.007, FRONT - 0.003, slot="paper",
                        bev=0, seg=1))
    p.add("body", c.box(-0.070, 0.090, 0.228, 0.252, FRONT - 0.007, FRONT - 0.003, slot="paper",
                        bev=0, seg=1))
    # vent slots down the right flank
    for i in range(5):
        y = 0.250 + i * 0.110
        p.add("body", c.box(0.298, 0.303, y, y + 0.018, -0.160, 0.160, slot="plastic", bev=0,
                            seg=1))
    # a blank maker's plate high on the front, clear of the door tiles' edges
    p.add("body", c.box(-0.070, 0.070, 0.660, 0.700, FRONT - 0.014, FRONT - 0.009, slot="enamel",
                        bev=0.0008, seg=1))


def head(p):
    # the head: a heavier unit overhanging the cabinet, its top sloping down to the front
    prof = [(BACK + 0.010, HEAD_Y - 0.008), (FRONT - 0.010, HEAD_Y - 0.008), (FRONT - 0.035, 0.985),
            (0.060, 1.040), (-0.180, 1.060), (BACK + 0.010, 1.030)]
    p.add("body", kit.prism(prof, -0.310, 0.310, slot="plastic", bev=0.006, seg=2))
    # the feed throat across the top face: dark slot, safety teeth along its front edge
    p.add("body", c.box(-0.210, 0.210, 1.052, 1.062, -0.150, -0.095, slot="fabric", bev=0.001, seg=1))
    for i in range(9):
        x = -0.190 + i * 0.0475
        p.add("body", c.box(x - 0.013, x + 0.013, 1.052, 1.064, -0.092, -0.068, slot="metal",
                            bev=0.001, seg=1))
    # the control strip across the head's front face: stop, buttons, key switch
    p.add("body", kit.cyl(0.034, 0.238, 0.258, (-0.215, 0.962), "z", 16, slot="plastic", bev=0.001))
    p.add("body", kit.lathe([(0.0, 0.028), (0.012, 0.033), (0.022, 0.020)], (-0.215, 0.962, 0.256), "z",
                            16, slot="enamel", bev=0))
    for i, x in enumerate((0.160, 0.210)):
        p.add("body", kit.cyl(0.016, 0.240, 0.262, (x, 0.962), "z", 14,
                              slot="enamel" if i == 0 else "fabric", bev=0.001))
    p.add("body", kit.cyl(0.013, 0.240, 0.260, (0.262, 0.962), "z", 12, slot="metal", bev=0.001))
    # a small stack of sheets waiting on the head's left top corner
    for i, turn in enumerate((0.08, -0.05, 0.14)):
        sheet = c.box(-0.290, -0.100, 1.042 + i * 0.0022, 1.0442 + i * 0.0022, -0.215, -0.040,
                      slot="paper", bev=0.0004, seg=1)
        # (the stack rises from the head's sloping top at its back-left corner)
        p.add("body", sheet.rot("X", -0.06, (-0.195, 1.042, -0.130)).rot("Y", turn, (-0.195, 1.042, -0.130)))
    # side vents on the head and its seam where it lifts off the cabinet
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.308, s * 0.313))
        for i in range(4):
            y = 0.950 + i * 0.020
            p.add("body", c.box(x0, x1, y, y + 0.009, -0.120, 0.120, slot="fabric", bev=0))
    p.add("body", c.box(-0.313, 0.313, HEAD_Y - 0.012, HEAD_Y + 0.004, BACK + 0.008, FRONT - 0.008,
                        slot="fabric", bev=0.002, seg=1))
    # carry handles inset in both flanks of the head
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.310, s * 0.330))
        p.add("body", c.box(x0, x1, 0.972, 1.008, -0.070, 0.070, slot="plastic", bev=0.002, seg=1))


def shredder():
    p = c.Prop("shredder", "shredder")
    cabinet(p)
    head(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.205, 0.79, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shredder": shredder}
