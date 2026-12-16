"""The pallet jack (S107 batch 37), not lootable: `pallet_jack`. 0.52 x 1.34 x 1.78 m.

Free standing in the loading room and the supermarket stockroom, forks pointing
forward (+z). Two low tapered forks on entry rollers at their tips and load
wheels at their heels run out from the hydraulic pump unit, whose big steer
wheels sit either side; the long steering handle stands up and back from the
pump pivot with its loop grip and the release lever under it."""
import math

import common as c
from common import kit

W, H, D = 0.52, 1.34, 1.78
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FORK_X = 0.155


def fork(p, s):
    x0, x1 = sorted((s * FORK_X - 0.085, s * FORK_X + 0.085))
    p.add("body", c.box(x0, x1, 0.045, 0.115, -0.450, 0.680, slot="metal", bev=0.005))
    # the tapered tip, its top sloping down to the nose, tucked 2 mm under the box
    prof = [(0.660, 0.047), (0.890, 0.052), (0.890, 0.068), (0.660, 0.113)]
    p.add("body", kit.prism(prof, x0 + 0.002, x1 - 0.002, slot="metal", bev=0.003, seg=1))
    # a wear strip along the top of the fork
    p.add("body", c.box(x0 + 0.025, x1 - 0.025, 0.115, 0.120, -0.400, 0.600, slot="plastic", bev=0.001, seg=1))
    # entry roller at the tip and load wheel at the heel, both under the fork
    for z, r in ((0.780, 0.035), (-0.350, 0.045)):
        p.add("body", kit.cyl(r, s * FORK_X - 0.035, s * FORK_X + 0.035, (r, z), "x", 16, slot="plastic",
                              bev=0.002))
        p.add("body", kit.cyl(0.009, s * FORK_X - 0.045, s * FORK_X + 0.045, (r, z), "x", 10, slot="metal", bev=0))


def pump(p):
    for s in (-1, 1):
        # steering wheel, hub and fork plates either side of the pump body
        x = s * 0.170
        x0, x1 = sorted((x - 0.025, x + 0.025))
        p.add("body", kit.cyl(0.090, x0, x1, (0.090, -0.580), "x", 22, slot="plastic", bev=0.004))
        xo0, xo1 = sorted((x - 0.025, x + 0.025))
        xo0, xo1 = (xo0 - 0.004, xo0 + 0.004) if s < 0 else (xo1 - 0.004, xo1 + 0.004)
        p.add("body", kit.cyl(0.038, xo0, xo1, (0.090, -0.580), "x", 16, slot="metal", bev=0.001))
        for dx in (-0.033, 0.033):
            p.add("body", c.box(x + dx - 0.004, x + dx + 0.004, 0.085, 0.210, -0.605, -0.555, slot="metal",
                                bev=0.001, seg=1))
        # the link arms from the pump heel out to the backs of the forks
        p.add("body", c.box(min(s * 0.070, s * FORK_X), max(s * 0.070, s * FORK_X), 0.100, 0.170, -0.520, -0.450,
                            slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.110, 0.110, 0.120, 0.420, -0.640, -0.440, slot="enamel", bev=0.010))
    p.add("body", c.box(-0.115, 0.115, 0.130, 0.200, -0.645, -0.435, slot="plastic", bev=0.004, seg=1))
    # the hydraulic ram and the handle pivot bracket on top of the pump
    p.add("body", kit.cyl(0.034, 0.420, 0.580, (0.0, -0.520), "y", 16, slot="metal", bev=0.001))
    p.add("body", c.box(-0.045, 0.045, 0.450, 0.620, -0.640, -0.520, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.020, -0.060, 0.060, (0.580, -0.580), "x", 14, slot="plastic", bev=0.001))
    # the filler cap on the pump's front face
    p.add("body", kit.cyl(0.026, -0.440, -0.415, (0.0, 0.300), "z", 14, slot="plastic", bev=0.002))


def handle(p):
    shaft = [(0.0, 0.580, -0.580), (0.0, 0.950, -0.715), (0.0, 1.180, -0.780), (0.0, 1.280, -0.700),
             (0.0, 1.305, -0.580), (0.0, 1.230, -0.520)]
    p.add("body", c.tube(shaft, 0.021, 12, closed=False, slot="metal"))
    grip = [(0.0, 1.180, -0.780), (0.0, 1.280, -0.700), (0.0, 1.305, -0.580)]
    p.add("body", c.tube(grip, 0.027, 12, closed=False, slot="plastic"))
    # the release lever hanging from the grip's top bend into the loop of the handle
    lever = c.tube([(0.0, 1.278, -0.698), (0.0, 1.245, -0.640), (0.0, 1.215, -0.575), (0.0, 1.205, -0.545)],
                   0.0075, 8, closed=False, slot="plastic")
    p.add("body", lever)


def pallet_jack():
    p = c.Prop("pallet_jack", "pallet_jack")
    for s in (-1, 1):
        fork(p, s)
    pump(p)
    handle(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.80, -0.600)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pallet_jack": pallet_jack}
