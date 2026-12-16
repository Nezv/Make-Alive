"""The wall-mounted otoscope (S107 batch 37), not lootable: `otoscope`. 0.24 x 0.38 x 0.18 m.

It hangs on the exam-room wall, flat backed, so the origin is at its own bottom
and the room lifts it. A back plate carries the power handle in two cradle arms:
a barrel head at the top with its viewing lens turret and the tapering speculum
cone pointing out of the wall, a block of spare specula tips beside it, and the
cord looping from the handle's foot to a socket low on the plate."""
import math

import common as c
from common import kit

W, H, D = 0.24, 0.38, 0.18
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HX, HZ = -0.035, -0.010                  # the handle's axis


def plate(p):
    p.add("body", c.box(-0.110, 0.110, 0.0, 0.380, BACK, BACK + 0.018, slot="enamel", bev=0.004))
    # a metal rail across the top and a kick strip at the foot of the plate
    p.add("body", c.box(-0.110, 0.110, 0.362, 0.380, BACK + 0.016, BACK + 0.026, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.110, 0.110, 0.0, 0.020, BACK + 0.016, BACK + 0.026, slot="plastic", bev=0.002, seg=1))
    for x in (-0.095, 0.095):
        for y in (0.045, 0.335):
            p.add("body", kit.cyl(0.006, BACK + 0.017, BACK + 0.022, (x, y), "z", 10, slot="metal", bev=0))
    # a plain label plate (no text) low on the right of the plate
    p.add("body", c.box(0.020, 0.100, 0.060, 0.095, BACK + 0.018, BACK + 0.022, slot="paper", bev=0.001, seg=1))
    # the socket the cord runs to
    p.add("body", kit.cyl(0.011, BACK + 0.018, BACK + 0.032, (0.060, 0.135), "z", 12, slot="plastic", bev=0.001))


def handle_and_head(p):
    # cradle arms out of the plate, gripping the handle at two heights
    for y in (0.105, 0.215):
        p.add("body", c.box(HX - 0.019, HX + 0.019, y - 0.014, y + 0.014, BACK + 0.018, HZ, slot="metal",
                            bev=0.002, seg=1))
    # the handle itself, foot cap and power button, then the neck into the head
    p.add("body", kit.cyl(0.021, 0.070, 0.250, (HX, HZ), "y", 16, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.020, 0.058, 0.075, (HX, HZ), "y", 16, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.008, HZ + 0.018, HZ + 0.026, (HX, 0.165), "z", 12, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.014, 0.245, 0.270, (HX, HZ), "y", 14, slot="metal", bev=0.001))
    # the head: a barrel along z, bulging at its middle, its back turned into the neck
    prof = [(-0.048, 0.013), (-0.040, 0.024), (-0.018, 0.033), (0.004, 0.034), (0.022, 0.027), (0.030, 0.020)]
    p.add("body", kit.lathe(prof, (HX, 0.292, HZ), "z", 18, slot="metal", bev=0))
    # the viewing lens turret standing on top of the barrel
    p.add("body", kit.cyl(0.011, 0.318, 0.340, (HX, HZ - 0.004), "y", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.008, 0.340, 0.345, (HX, HZ - 0.004), "y", 12, slot="enamel", bev=0.001))
    # the speculum: a tapering cone out of the front of the head, dark at its tip
    cone = [(0.018, 0.019), (0.045, 0.014), (0.075, 0.009), (0.090, 0.007)]
    p.add("body", kit.lathe(cone, (HX, 0.292, HZ), "z", 16, slot="enamel", bev=0))
    p.add("body", kit.cyl(0.0055, HZ + 0.088, HZ + 0.093, (HX, 0.292), "z", 12, slot="plastic", bev=0))


def spares(p):
    # the block of spare specula on the right of the plate, three tips pointing out
    p.add("body", c.box(0.025, 0.105, 0.185, 0.265, BACK + 0.018, -0.020, slot="plastic", bev=0.004))
    for x in (0.042, 0.065, 0.088):
        prof = [(-0.020, 0.011), (0.002, 0.008), (0.020, 0.005)]
        p.add("body", kit.lathe(prof, (x, 0.225, 0.0), "z", 12, slot="enamel", bev=0))
    # a retaining lip under the block
    p.add("body", c.box(0.025, 0.105, 0.175, 0.187, BACK + 0.018, -0.008, slot="metal", bev=0.001, seg=1))


def cord(p):
    pts = [(HX, 0.062, HZ), (-0.032, 0.035, 0.008), (-0.012, 0.020, 0.018), (0.015, 0.017, 0.022),
           (0.040, 0.028, 0.005), (0.055, 0.060, -0.015), (0.060, 0.100, -0.038), (0.060, 0.128, BACK + 0.030)]
    p.add("body", c.tube(pts, 0.004, 6, closed=False, slot="plastic"))


def otoscope():
    p = c.Prop("otoscope", "otoscope")
    plate(p)
    handle_and_head(p)
    spares(p)
    cord(p)
    p.anchors["front"] = (0.0, 0.29, FRONT + 0.35)
    p.anchors["interact"] = (HX, 0.29, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"otoscope": otoscope}
