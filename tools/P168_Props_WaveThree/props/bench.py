"""The slatted bench (S107 batch 32), not lootable: `bench`. 1.50 x 0.45 x 0.40 m.

A backless locker-room bench: four wooden seat slats on rails over two steel end frames, with foot bars, side
stretchers and a long stretcher between the frames. Seat height 0.45 m."""
import common as c
from common import kit

W, H, D = 1.50, 0.45, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def seat(p):
    for i, z in enumerate((-0.135, -0.045, 0.045, 0.135)):
        p.add("body", c.box(-0.730, 0.730, 0.418, H, z - 0.036, z + 0.036, slot="wood", bev=0.004, seg=2))
    for x in (-0.610, 0.610):                # rails under the slats, running front to back
        p.add("body", c.box(x - 0.028, x + 0.028, 0.385, 0.420, -0.185, 0.185, slot="wood", bev=0.003, seg=1))
    for s in (-1, 1):                       # bolt heads through the slats at each rail
        for z in (-0.135, -0.045, 0.045, 0.135):
            p.add("body", kit.cyl(0.009, 0.444, 0.450, (s * 0.610, z), "y", 10, slot="metal", bev=0.0006))


def frame(p):
    for s in (-1, 1):
        x = s * 0.640
        # the end frame: two legs, a foot bar and a side stretcher between the legs
        for z in (-0.140, 0.140):
            p.add("body", c.box(x - 0.026, x + 0.026, 0.030, 0.390, z - 0.026, z + 0.026, slot="metal", bev=0.004))
            p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.032, z - 0.045, z + 0.045, slot="plastic", bev=0.005))
        p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.038, -0.190, 0.190, slot="metal", bev=0.005))
        p.add("body", c.box(x - 0.022, x + 0.022, 0.120, 0.160, -0.140, 0.140, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.026, x + 0.026, 0.345, 0.390, -0.175, 0.175, slot="metal", bev=0.004, seg=1))
        for z in (-0.140, 0.140):           # bolt heads on the outer face of each leg
            outer = x + s * 0.026
            xa, xb = sorted((outer, outer + s * 0.004))
            p.add("body", kit.cyl(0.010, xa, xb, (0.200, z), "x", 10, slot="plastic", bev=0))
    # the long stretcher between the end frames, seen under the seat
    p.add("body", c.box(-0.640, 0.640, 0.095, 0.135, -0.165, -0.125, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.640, 0.640, 0.095, 0.135, 0.125, 0.165, slot="metal", bev=0.004, seg=1))


def bench():
    p = c.Prop("bench", "bench")
    seat(p)
    frame(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bench": bench}
