"""The linen chute hopper (S107 batch 36), not lootable: `linen_chute`. 0.70 x 1.15 x 0.48 m.

Flat backed against the linen-room wall: a hopper whose mouth slopes up from the front, side cheeks
closing its flanks, and a self-closing flap door hinged along the top edge of the slope with a pull lip
at its lower edge. Below the mouth the housing tapers to the duct collar at the foot, on front feet."""
import math

import common as c
from common import kit

W, H, D = 0.70, 1.15, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
MOUTH_Y0, MOUTH_Y1 = 0.640, 1.120      # where the sloped mouth meets the housing, and its top
MOUTH_Z0 = 0.185                       # the slope's foot, front of the housing
SLOPE = math.atan2(BACK - MOUTH_Z0, MOUTH_Y1 - MOUTH_Y0)   # local +y runs up the slope, towards the back


def housing(p):
    # front feet and the recessed kick under the housing
    for sx in (-1, 1):
        x = sx * 0.280
        p.add("body", c.box(x - 0.045, x + 0.045, 0.0, 0.065, 0.090, 0.210, slot="metal", bev=0.004))
        p.add("body", c.box(x - 0.055, x + 0.055, 0.0, 0.020, 0.080, 0.220, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.270, 0.270, 0.020, 0.110, BACK + 0.030, 0.100, slot="plastic", bev=0.004))
    # the lower housing, a little narrower than the mouth above it, flat backed
    p.add("body", c.box(-0.310, 0.310, 0.065, 0.660, BACK, 0.150, slot="metal", bev=0.006, seg=2))
    # a horizontal seam and a stiffening rib across its front
    p.add("body", c.box(-0.310, 0.310, 0.335, 0.350, 0.150, 0.160, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.310, 0.310, 0.455, 0.480, 0.150, 0.166, slot="metal", bev=0.002, seg=1))
    # the duct collar at the foot, where the chute leaves for the floor below
    p.add("body", c.box(-0.200, 0.200, 0.065, 0.150, BACK + 0.040, 0.060, slot="plastic", bev=0.003))
    for x in (-0.160, 0.160):
        p.add("body", kit.lathe([(0.0, 0.012), (0.004, 0.010)], (x, 0.108, 0.0), "z", 10, slot="metal", bev=0))
    # the access panel low on the front, with two quarter-turn fasteners
    p.add("body", c.box(-0.190, 0.190, 0.180, 0.320, 0.150, 0.164, slot="enamel", bev=0.003, seg=1))
    for x in (-0.150, 0.150):
        p.add("body", kit.lathe([(0.164, 0.013), (0.169, 0.010)], (x, 0.250, 0), "z", 12, slot="metal", bev=0))


def mouth(p):
    # side cheeks: trapezoid plates in the side plane, from the housing top up the slope to the back wall
    prof = [(BACK, MOUTH_Y0), (MOUTH_Z0, MOUTH_Y0), (BACK, MOUTH_Y1)]
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (HW - 0.025), sx * HW))
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.003, seg=1))
    # the back of the mouth, flat on the wall picture plane, and the top rim bar joining the cheeks
    p.add("body", c.box(-HW, HW, MOUTH_Y0, MOUTH_Y1, BACK, BACK + 0.025, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.018, -HW, HW, (MOUTH_Y1, BACK + 0.055), "x", 12, slot="metal", bev=0.001))
    # the dark throat just inside the slope, seen round the flap's edges: a panel parallel to the slope, behind the flap
    throat = c.box(-0.310, 0.310, -0.290, 0.290, -0.008, 0.008, slot="plastic", bev=0.001, seg=1)
    throat.rot("X", SLOPE, (0.0, 0.0, 0.0)).move(0.0, 0.862, -0.038)
    p.add("body", throat)


def flap(p):
    # the self-closing flap: a metal panel lying on the slope, hinged at the top on a barrel bar,
    # a pull lip standing off its lower edge and a blank instruction plate (no text) in its middle
    cy, cz = (MOUTH_Y0 + MOUTH_Y1) / 2 + 0.013, (MOUTH_Z0 + BACK) / 2 + 0.015
    # lay the panel along the slope: its long (y) axis runs up the slope towards the back
    panel = c.box(-0.295, 0.295, 0.0, 0.540, -0.013, 0.013, slot="enamel", bev=0.005, seg=2)
    panel.move(0.0, -0.270, 0.0).rot("X", SLOPE, (0.0, 0.0, 0.0)).move(0.0, cy, cz)
    p.add("body", panel)
    # hinge barrel along the flap's top edge
    p.add("body", kit.cyl(0.020, -0.295, 0.295, (MOUTH_Y1 - 0.010, BACK + 0.075), "x", 14, slot="metal", bev=0.001))
    for x in (-0.200, 0.0, 0.200):
        p.add("body", kit.cyl(0.026, x - 0.035, x + 0.035, (MOUTH_Y1 - 0.010, BACK + 0.075), "x", 14, slot="plastic", bev=0.001))
    # the pull lip at the flap's lower edge, bent out towards whoever pushes the linen in
    lip = c.box(-0.180, 0.180, 0.0, 0.055, 0.0, 0.016, slot="metal", bev=0.003, seg=1)
    lip.move(0.0, -0.270, 0.013).rot("X", SLOPE, (0.0, 0.0, 0.0)).move(0.0, cy, cz)
    p.add("body", lip)
    lip2 = c.box(-0.180, 0.180, 0.0, 0.050, 0.016, 0.034, slot="metal", bev=0.003, seg=1)
    lip2.move(0.0, -0.270, 0.013).rot("X", SLOPE, (0.0, 0.0, 0.0)).move(0.0, cy, cz)
    p.add("body", lip2)
    # a stiffening rib across the flap and the blank plate above it, both lying on the sloped face
    for yy, hh, ww, zz0 in ((0.030, 0.028, 0.560, 0.013), (0.200, 0.150, 0.260, 0.013)):
        rib = c.box(-ww / 2, ww / 2, yy, yy + hh, zz0, zz0 + 0.006, slot="plastic" if hh > 0.05 else "metal", bev=0.001, seg=1)
        rib.move(0.0, -0.270, 0.0).rot("X", SLOPE, (0.0, 0.0, 0.0)).move(0.0, cy, cz)
        p.add("body", rib)
    # side bumpers where the flap meets the cheeks, in the same slope-local space as the panel
    for sx in (-1, 1):
        b = c.box(-0.018, 0.018, -0.270, 0.270, -0.004, 0.010, slot="plastic", bev=0.001, seg=1)
        b.move(sx * 0.302, 0.0, 0.0).rot("X", SLOPE, (0.0, 0.0, 0.0)).move(0.0, cy, cz)
        p.add("body", b)


def linen_chute():
    p = c.Prop("linen_chute", "linen_chute")
    housing(p)
    mouth(p)
    flap(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.72, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"linen_chute": linen_chute}
