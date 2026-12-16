"""The examination couch (S107 batch 46), not lootable: `examination_couch`. 1.90 x 1.02 x 0.72 m.

Free standing in the school nurse's room, its long side to the front: a treatment couch on locking castors
with scissor X-frames at both ends and a wire lower shelf, its thick vinyl pads in three seamed sections
(the head section at the left raised on its hinge, with a face hole through it and a support strut under),
and a push handle at the foot end. Castors, scissor ends and the face hole say physio/examination couch;
no paper roll, drawer or step plate (`exam_table`), no head-end paper sheet (`exam_bed`)."""
import math

import common as c
from common import kit

W, H, D = 1.90, 1.02, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.640                      # underside of the pad base boards
PAD = 0.725                      # top face of the flat pads
HINGE_X = -0.240                 # hinge line of the raised head section (along z)
HEAD_ANG = -0.44                 # head end raised: rotation about z lifts -x up
HEAD_LEN = 0.640


def castors(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.780, sz * 0.270
            p.add("body", kit.cyl(0.052, x - 0.016, x + 0.016, (0.052, z), "x", 16, slot="plastic", bev=0.002))
            p.add("body", kit.cyl(0.011, x - 0.024, x + 0.024, (0.052, z), "x", 10, slot="metal", bev=0.001))
            for s in (-1, 1):
                xa, xb = sorted((x + s * 0.019, x + s * 0.027))
                p.add("body", c.box(xa, xb, 0.055, 0.135, z - 0.015, z + 0.015, slot="metal", bev=0.001, seg=1))
            p.add("body", c.box(x - 0.028, x + 0.028, 0.135, 0.158, z - 0.028, z + 0.028, slot="metal",
                                bev=0.002, seg=1))
            p.add("body", kit.cyl(0.014, 0.155, 0.185, (x, z), "y", 10, slot="metal", bev=0.001))


def frame(p):
    castors(p)
    # scissor X frames at both ends, square tube crossing between the castor plates and the deck rails
    for sx in (-1, 1):
        x = sx * 0.780
        for sz in (-1, 1):
            z0, z1 = sorted((sz * 0.250, sz * 0.290))
            bar1 = c.box(x - 0.020, x + 0.020, 0.120, 0.630, z0, z1, slot="metal", bev=0.002, seg=1)
            p.add("body", bar1.rot("Z", sx * 0.32, (x, 0.375, sz * 0.270)))
            bar2 = c.box(x - 0.020, x + 0.020, 0.120, 0.630, z0, z1, slot="metal", bev=0.002, seg=1)
            p.add("body", bar2.rot("Z", -sx * 0.32, (x, 0.375, sz * 0.270)))
            pivot = kit.cyl(0.022, x - 0.030, x + 0.030, (0.375, sz * 0.270), "x", 12, slot="plastic", bev=0.001)
            p.add("body", pivot)
        # a cross shaft along z joining the front and back pivots of this end's scissor pair
        p.add("body", kit.cyl(0.014, -0.270, 0.270, (x, 0.375), "z", 12, slot="metal", bev=0.001))
    # long deck rails front and back tying the ends (the scissor tops land on them), base rails low
    # between the castor plates (the scissor feet land on those), and the lower wire shelf between them
    for sz in (-1, 1):
        z = sz * 0.270
        p.add("body", c.box(-0.860, 0.860, TOP - 0.095, TOP - 0.020, z - 0.025, z + 0.025, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", c.box(-0.860, 0.860, 0.130, 0.172, z - 0.025, z + 0.025, slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.013, -0.780, 0.780, (0.190, z), "x", 10, slot="metal", bev=0.001))
    for i in range(9):
        z = -0.236 + i * 0.059
        p.add("body", kit.cyl(0.005, -0.760, 0.760, (0.190, z), "x", 8, slot="metal", bev=0))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.006, -0.270, 0.270, (sx * 0.760, 0.190), "z", 8, slot="metal", bev=0))
    # hinge knuckles between the sections, the support strut under the raised head, and its locking pins
    for z in (-0.220, 0.0, 0.220):
        p.add("body", kit.cyl(0.018, z - 0.032, z + 0.032, (HINGE_X, TOP + 0.010), "z", 12, slot="metal",
                              bev=0.001))
    p.add("body", c.tube([(-0.340, TOP - 0.070, 0.0), (-0.470, TOP + 0.060, 0.0), (-0.585, TOP + 0.140, 0.0)],
                         0.016, 10, closed=False, slot="metal"))
    # push handle at the foot (right) end, out of the deck rail
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.012, 0.800, 0.880, (TOP - 0.060, sz * 0.180), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.180, 0.180, (0.880, TOP - 0.060), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.018, -0.130, 0.130, (0.880, TOP - 0.060), "z", 12, slot="plastic", bev=0.002))


def pads(p):
    # flat sections: seat and leg pads as soft boxes with seamed gaps, in tiles along the length
    p.add("body", c.box(HINGE_X + 0.018, 0.910, TOP, TOP + 0.022, -0.330, 0.330, slot="plastic", bev=0.003,
                        seg=1))
    for x0, x1 in ((-0.205, 0.130), (0.145, 0.480), (0.495, 0.830)):
        pad = c.soft_box((x1 - x0, PAD - TOP - 0.022, 0.630), 0.028, flat=(4, 1, 6), round_=2, slot="fabric")
        p.add("body", pad.move((x0 + x1) / 2, (TOP + 0.022 + PAD) / 2, 0.0))
    # the raised head section: base board and pad, drawn flat then swung up about the hinge line
    base = c.box(HINGE_X - HEAD_LEN - 0.020, HINGE_X - 0.020, TOP, TOP + 0.022, -0.330, 0.330, slot="plastic",
                 bev=0.003, seg=1)
    p.add("body", base.rot("Z", HEAD_ANG, (HINGE_X, TOP, 0.0)))
    for x0, x1 in ((-0.860, -0.655), (-0.640, -0.435), (-0.420, -0.265)):
        pad = c.soft_box((x1 - x0, PAD - TOP - 0.022, 0.630), 0.028, flat=(3, 1, 6), round_=2, slot="fabric")
        pad.move((x0 + x1) / 2, (TOP + 0.022 + PAD) / 2, 0.0)
        p.add("body", pad.rot("Z", HEAD_ANG, (HINGE_X, TOP, 0.0)))
    # the face hole through the head pad: a dark disc inset flush on its top face, swung with the pad
    hole = kit.cyl(0.052, PAD - 0.004, PAD + 0.001, (-0.770, 0.0), "y", 20, slot="plastic", bev=0)
    p.add("body", hole.rot("Z", HEAD_ANG, (HINGE_X, TOP, 0.0)))
    rim = [( -0.770 + 0.056 * math.cos(2 * math.pi * i / 20), PAD + 0.001,
             0.056 * math.sin(2 * math.pi * i / 20)) for i in range(20)]
    rim_rot = [q for q in rim]
    # (the rim ring is built by rotating its points about the hinge line, same turn as the pad)
    ca, sa = math.cos(HEAD_ANG), math.sin(HEAD_ANG)
    ring_pts = []
    for (x, y, z) in rim_rot:
        dx, dy = x - HINGE_X, y - TOP
        ring_pts.append((HINGE_X + dx * ca - dy * sa, TOP + dx * sa + dy * ca, z))
    p.add("body", c.tube(ring_pts, 0.006, 8, closed=True, slot="fabric"))


def examination_couch():
    p = c.Prop("examination_couch", "examination_couch")
    frame(p)
    pads(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.20, PAD, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"examination_couch": examination_couch}
