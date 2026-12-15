"""The IV stand (S107 batch 35), not lootable: `iv_stand`. 0.56 x 1.98 x 0.56 m.

Free standing beside a bed: a five-legged base on castors, a telescopic pole with its collar and thumb knob,
four hooks curving up at the top, and one infusion bag hanging from the right-hand hook with its line running
down in a gentle sway."""
import math

import common as c
from common import kit

W, H, D = 0.56, 1.98, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def leg(p, ang):
    dx, dz = math.cos(ang), math.sin(ang)
    ex, ez = dx * 0.245, dz * 0.245
    # the leg itself, a tube running out and dropping to its castor
    p.add("body", c.tube([(dx * 0.035, 0.115, dz * 0.035), (dx * 0.160, 0.075, dz * 0.160),
                          (ex, 0.052, ez)], 0.013, 10, closed=False, slot="metal"))
    # the castor at its foot: wheel on a tangential axle, fork plates above it
    yaw = -ang
    wheel = kit.cyl(0.033, ex - 0.014, ex + 0.014, (0.033, ez), "x", 16, slot="plastic", bev=0.001)
    axle = kit.cyl(0.008, ex - 0.022, ex + 0.022, (0.033, ez), "x", 10, slot="metal", bev=0)
    fork = c.box(ex - 0.026, ex + 0.026, 0.045, 0.058, ez - 0.020, ez + 0.020, slot="metal", bev=0.001, seg=1)
    for q in (wheel, axle, fork):
        q.rot("Y", yaw, (ex, 0.0, ez))
        p.add("body", q)
    p.add("body", kit.cyl(0.011, 0.048, 0.062, (ex, ez), "y", 10, slot="metal", bev=0.001))


def base_and_pole(p):
    for i in range(5):
        leg(p, math.radians(18 + i * 72))
    p.add("body", kit.cyl(0.040, 0.090, 0.170, (0.0, 0.0), "y", 18, slot="metal", bev=0.002))
    # telescopic pole: the fat lower tube, the collar with its thumb knob, the slim upper tube
    p.add("body", kit.cyl(0.017, 0.150, 1.260, (0.0, 0.0), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.024, 1.240, 1.320, (0.0, 0.0), "y", 14, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.009, 0.020, 0.075, (1.285, 0.0), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, 0.075, 0.092, (1.285, 0.0), "x", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.012, 1.260, 1.880, (0.0, 0.0), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.022, 1.860, 1.920, (0.0, 0.0), "y", 14, slot="plastic", bev=0.002))


def hooks(p):
    # four hooks curving up and out from the top hub, each tipped with a knob
    for ang in (0.0, math.pi / 2, math.pi, -math.pi / 2):
        dx, dz = math.cos(ang), math.sin(ang)
        pts = [(dx * 0.015, 1.895, dz * 0.015), (dx * 0.105, 1.905, dz * 0.105),
               (dx * 0.165, 1.945, dz * 0.165), (dx * 0.180, H - 0.012, dz * 0.180)]
        p.add("body", c.tube(pts, 0.007, 8, closed=False, slot="metal"))
        p.add("body", kit.lathe([(H - 0.040, 0.014), (H - 0.020, 0.011), (H, 0.0)],
                                (dx * 0.180, 0, dz * 0.180), "y", 12, slot="plastic", bev=0))


def bag(p):
    # the bag on the +x hook: a soft flat pouch, hanger tab up to the hook, port below and the line down
    p.add("body", c.box(0.168, 0.206, 1.905, 1.945, -0.010, 0.010, slot="plastic", bev=0.002, seg=1))
    pouch = c.soft_box((0.135, 0.205, 0.038), 0.016, flat=(6, 8, 2), round_=2, slot="enamel")
    p.add("body", pouch.move(0.187, 1.795, 0.0))
    p.add("body", c.box(0.140, 0.234, 1.760, 1.830, 0.019, 0.022, slot="paper", bev=0.0005, seg=1))
    p.add("body", kit.cyl(0.009, 1.675, 1.700, (0.187, 0.0), "y", 10, slot="plastic", bev=0.001))
    line = c.tube([(0.187, 1.680, 0.004), (0.200, 1.450, 0.020), (0.165, 1.180, 0.040),
                   (0.185, 0.920, 0.025)], 0.004, 6, closed=False, slot="paper")
    p.add("body", line)


def iv_stand():
    p = c.Prop("iv_stand", "iv_stand")
    base_and_pole(p)
    hooks(p)
    bag(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.187, 1.80, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"iv_stand": iv_stand}
