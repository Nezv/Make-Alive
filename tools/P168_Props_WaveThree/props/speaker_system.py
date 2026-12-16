"""The speaker system (S107 batch 48), not lootable: `speaker_system`. 0.82 x 1.88 x 0.82 m.

A PA speaker on a stand in the school assembly hall, facing +z: a deep cabinet with a gridded grille over a
large woofer cone below and a horn tweeter above, corner protectors and side handles, mounted on a pole with a
collar over a three-legged tripod stand with rubber feet, its cable running down the pole to the floor. The
cabinet, grille and tripod set it apart from wall `signal_equipment`."""
import math

import common as c
from common import kit

W, H, D = 0.82, 1.88, 0.82
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CAB_W, CAB_H, CAB_D = 0.58, 0.76, 0.44
CAB_Y0 = 1.040
CAB_Z1 = 0.240                    # cabinet front face
CAB_Z0 = CAB_Z1 - CAB_D
WOOF = (0.0, 1.360)               # woofer centre (x, y)
HORN = (0.0, 1.665)


def cabinet(p):
    y0, y1 = CAB_Y0, CAB_Y0 + CAB_H
    # carcass: back and sides in tiles, top and bottom slabs, the grille recess at the front
    for i in range(2):
        y = y0 + i * CAB_H / 2
        p.add("body", c.box(-CAB_W / 2, CAB_W / 2, y, y + CAB_H / 2 - 0.003, CAB_Z0, CAB_Z0 + 0.018,
                            slot="plastic", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (CAB_W / 2 - 0.018), s * CAB_W / 2))
        for i in range(2):
            y = y0 + i * CAB_H / 2
            p.add("body", c.box(x0, x1, y, y + CAB_H / 2 - 0.003, CAB_Z0, CAB_Z1 - 0.010, slot="plastic",
                                bev=0.003, seg=1))
        # recessed side handle: a dark slot with a grip bar across it, proud of the side
        p.add("body", c.box(min(x0, x0 + s * 0.005), max(x1, x1 + s * 0.005), 1.360, 1.440, -0.070, 0.070,
                            slot="fabric", bev=0.001, seg=1))
        p.add("body", kit.cyl(0.011, -0.060, 0.060, (s * (CAB_W / 2 + 0.010), 1.400), "z", 10, slot="plastic",
                              bev=0.001))
        # corner protectors on the front vertical edges
        for yy in (y0 + 0.030, y1 - 0.090):
            p.add("body", c.box(min(s * (CAB_W / 2 - 0.045), s * (CAB_W / 2 + 0.002)),
                                max(s * (CAB_W / 2 - 0.045), s * (CAB_W / 2 + 0.002)), yy, yy + 0.060,
                                CAB_Z1 - 0.040, CAB_Z1 + 0.002, slot="fabric", bev=0.002, seg=1))
    for ya, yb in ((y0, y0 + 0.018), (y1 - 0.018, y1)):
        p.add("body", c.box(-CAB_W / 2, CAB_W / 2, ya, yb, CAB_Z0, CAB_Z1 - 0.010, slot="plastic", bev=0.003,
                            seg=1))
    # front baffle tiles behind the grille, split round the two drivers
    p.add("body", c.box(-CAB_W / 2 + 0.018, CAB_W / 2 - 0.018, y0 + 0.018, WOOF[1] - 0.210, CAB_Z1 - 0.030,
                        CAB_Z1, slot="fabric", bev=0.002, seg=1))
    # (no baffle tile between woofer and horn: their rims meet there)
    p.add("body", c.box(-CAB_W / 2 + 0.018, CAB_W / 2 - 0.018, HORN[1] + 0.095, y1 - 0.018, CAB_Z1 - 0.030,
                        CAB_Z1, slot="fabric", bev=0.002, seg=1))


def drivers(p):
    # woofer: surround ring, a pressed cone coming forward to the rim, and a dust cap dome at its centre
    cx, cy = WOOF
    ring = [(cx + 0.195 * math.cos(2 * math.pi * i / 28), cy + 0.195 * math.sin(2 * math.pi * i / 28), CAB_Z1 - 0.005)
            for i in range(28)]
    p.add("body", c.tube(ring, 0.020, 8, closed=True, slot="plastic"))
    prof = [(CAB_Z1 - 0.075, 0.045), (CAB_Z1 - 0.030, 0.105), (CAB_Z1 - 0.012, 0.160), (CAB_Z1 - 0.004, 0.188),
            (CAB_Z1 - 0.014, 0.188), (CAB_Z1 - 0.024, 0.150), (CAB_Z1 - 0.045, 0.085)]
    p.add("body", kit.lathe(prof, (cx, cy, 0.0), "z", 32, closed=True, slot="fabric", bev=0))
    p.add("body", kit.lathe([(CAB_Z1 - 0.070, 0.0), (CAB_Z1 - 0.058, 0.038), (CAB_Z1 - 0.040, 0.052),
                             (CAB_Z1 - 0.036, 0.020)], (cx, cy, 0.0), "z", 20, slot="plastic", bev=0))
    # horn tweeter: a flared rectangular mouth frame with a dark throat and a small dome driver in it
    hx, hy = HORN
    hw, hh = 0.170, 0.085
    p.add("body", c.box(hx - hw, hx + hw, hy - hh, hy + hh, CAB_Z1 - 0.055, CAB_Z1 - 0.040, slot="plastic",
                        bev=0.002, seg=1))
    for (xa, xb, ya, yb) in ((-hw, -hw + 0.035, -hh, hh), (hw - 0.035, hw, -hh, hh),
                             (-hw, hw, -hh, -hh + 0.035), (-hw, hw, hh - 0.035, hh)):
        p.add("body", c.box(hx + xa, hx + xb, hy + ya, hy + yb, CAB_Z1 - 0.040, CAB_Z1 + 0.008, slot="metal",
                            bev=0.002, seg=1))
    p.add("body", kit.cyl(0.028, CAB_Z1 - 0.050, CAB_Z1 - 0.010, (hx, hy), "z", 16, slot="enamel", bev=0.001))
    # grille: vertical bars and a horizontal mid bar across the whole front, in a frame standing proud
    gz = CAB_Z1 + 0.016
    for x in (-0.240, -0.160, -0.080, 0.0, 0.080, 0.160, 0.240):
        p.add("body", kit.cyl(0.006, CAB_Y0 + 0.035, CAB_Y0 + CAB_H - 0.035, (x, gz), "y", 8, slot="metal",
                              bev=0))
    for yy in (CAB_Y0 + 0.035, 1.520, CAB_Y0 + CAB_H - 0.035):
        p.add("body", kit.cyl(0.007, -CAB_W / 2 + 0.030, CAB_W / 2 - 0.030, (yy, gz), "x", 8, slot="metal",
                              bev=0))
    # badge plate low on the grille frame, blank
    p.add("body", c.box(-0.045, 0.045, CAB_Y0 + 0.035, CAB_Y0 + 0.075, gz, gz + 0.006, slot="enamel", bev=0.001,
                        seg=1))


def stand(p):
    # pole under the cabinet, its mount bracket, collar and height knob
    pz = 0.0
    p.add("body", kit.cyl(0.024, 0.380, CAB_Y0, (0.0, pz), "y", 14, slot="metal", bev=0.001))
    p.add("body", c.box(-0.090, 0.090, CAB_Y0 - 0.045, CAB_Y0 + 0.002, pz - 0.090, pz + 0.090, slot="metal",
                        bev=0.003, seg=1))
    p.add("body", kit.cyl(0.038, 0.520, 0.600, (0.0, pz), "y", 16, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.010, 0.030, 0.075, (0.560, pz), "x", 10, slot="plastic", bev=0.001))
    p.add("body", kit.lathe([(0.070, 0.016), (0.090, 0.020)], (0.0, 0.560, pz), "x", 12, slot="plastic",
                            bev=0))
    # three tripod legs from the hub to rubber feet, one to the back, two forward
    feet = [(0.300, 0.260), (-0.300, 0.260), (0.0, -0.350)]
    for fx, fz in feet:
        p.add("body", c.tube([(0.0, 0.470, pz), (fx * 0.55, 0.220, fz * 0.55), (fx, 0.045, fz)], 0.016, 10,
                             closed=False, slot="metal"))
        p.add("body", c.box(fx - 0.035, fx + 0.035, 0.0, 0.040, fz - 0.035, fz + 0.035, slot="plastic",
                            bev=0.003, seg=1))
        # leg brace from the lower pole to the leg's middle
        p.add("body", c.tube([(0.0, 0.400, pz), (fx * 0.62, 0.180, fz * 0.62)], 0.008, 8, closed=False,
                             slot="metal"))
    # cable from the cabinet's back down the pole and trailing on the floor to the right
    p.add("body", c.tube([(0.120, CAB_Y0 + 0.060, CAB_Z0 + 0.010), (0.060, 0.800, -0.060),
                          (0.030, 0.400, -0.030), (0.120, 0.060, 0.080), (0.380, 0.030, 0.300),
                          (0.380, 0.030, 0.380)], 0.007, 8, closed=False, slot="plastic"))


def speaker_system():
    p = c.Prop("speaker_system", "speaker_system")
    cabinet(p)
    drivers(p)
    stand(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 1.40, CAB_Z1)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"speaker_system": speaker_system}
