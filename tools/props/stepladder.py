"""The three-step stepladder (S107 batch 32), not lootable: `stepladder`. 0.48 x 1.12 x 0.72 m.

Open and standing on the floor: a front section leaning back with three treads and anti-slip strips, a top tool
tray between the handrails, rear legs splayed behind on a hinge at the top, locking spreader bars at the sides and
plastic feet. Front is the climbing side."""
import math

import common as c
from common import kit

W, H, D = 0.48, 1.12, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
# the front rails' face, from the foot (z 0.33 at the floor) to the top (z -0.005 at 1.06)


def front_z(y):
    return 0.33 - 0.335 * y / 1.06


def sections(p):
    # front rails: parallelogram strips in the side view, pushed across their own thickness in x
    prof = [(0.330, 0.020), (-0.005, 1.060), (-0.062, 1.060), (0.273, 0.020)]
    for x0, x1 in ((-HW, -0.200), (0.200, HW)):
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.003, seg=2))
    # rear legs, narrower, hinged at the top and splayed to the back feet
    rprof = [(-0.315, 0.020), (-0.035, 1.020), (-0.075, 1.020), (-0.355, 0.020)]
    for x0, x1 in ((-0.200, -0.162), (0.162, 0.200)):
        p.add("body", kit.prism(rprof, x0, x1, slot="metal", bev=0.003, seg=2))
    # feet: plastic caps under all four legs
    for x0, x1 in ((-HW, -0.200), (0.200, HW)):
        p.add("body", c.box(x0, x1, 0.0, 0.045, 0.255, 0.348, slot="plastic", bev=0.004))
    for x0, x1 in ((-0.200, -0.162), (0.162, 0.200)):
        p.add("body", c.box(x0, x1, 0.0, 0.045, -0.360, -0.297, slot="plastic", bev=0.004))
    # the top hinge bolts, through both sections at each side
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.162, s * HW))
        p.add("body", kit.cyl(0.020, x0, x1, (0.985, -0.050), "x", 14, slot="plastic", bev=0.001))
    # spreader bars locking the two sections open, on each side
    for s in (-1, 1):
        xa, xb = sorted((s * 0.200, s * 0.228))
        p.add("body", c.box(xa, xb, 0.435, 0.462, -0.205, 0.150, slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.011, xa, xb, (0.448, 0.140), "x", 10, slot="plastic", bev=0))
        p.add("body", kit.cyl(0.011, xa, xb, (0.448, -0.195), "x", 10, slot="plastic", bev=0))
    # a crossbar between the rear legs, low at the back
    p.add("body", c.box(-0.181, 0.181, 0.300, 0.335, -0.265, -0.230, slot="metal", bev=0.003, seg=1))


def steps(p):
    for top in (0.240, 0.475, 0.710):
        zf = front_z(top) + 0.012
        p.add("body", c.box(-0.200, 0.200, top - 0.026, top, zf - 0.200, zf, slot="metal", bev=0.004))
        p.add("body", c.box(-0.185, 0.185, top, top + 0.004, zf - 0.170, zf - 0.020, slot="plastic", bev=0.001, seg=1))
        for i in range(3):                  # grip ribs across the tread
            z = zf - 0.150 + 0.045 * i
            p.add("body", c.box(-0.180, 0.180, top + 0.004, top + 0.007, z, z + 0.010, slot="plastic", bev=0.0008,
                                seg=1))
    # the top platform and its tool tray, between the handrails
    p.add("body", c.box(-0.200, 0.200, 0.905, 0.935, -0.150, 0.045, slot="plastic", bev=0.006))
    p.add("body", c.box(-HW, HW, 1.045, 1.095, -0.125, 0.015, slot="plastic", bev=0.008))
    p.add("body", c.box(-0.170, 0.170, 1.060, 1.095, -0.105, -0.005, slot="plastic", bev=0.003, seg=1))
    for x in (-0.115, 0.0, 0.115):          # tool holes in the tray top well
        p.add("body", kit.cyl(0.024, 1.088, 1.097, (x, -0.055), "y", 14, slot="fabric", bev=0))


def stepladder():
    p = c.Prop("stepladder", "stepladder")
    sections(p)
    steps(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"stepladder": stepladder}
