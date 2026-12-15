"""The pole-mounted infusion pump (S107 batch 35), not lootable: `infusion_pump`. 0.58 x 1.65 x 0.58 m.

Free standing in the ICU on the pump's own weighted pole base (it clamps to an IV pole in life, so the pole is
part of the prop): a volumetric pump clamped to the front of the pole, its door channel carrying the line down
in a loop, a display and controls above the door, a carry handle on top, and a drip chamber hanging on a side
arm with its line running into the pump."""
import math

import common as c
from common import kit

W, H, D = 0.58, 1.65, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
POLE_Z = -0.070


def pole(p):
    # weighted round base in two steps, then the pole up to a crossbar with end knobs
    p.add("body", kit.cyl(0.280, 0.0, 0.038, (0.0, 0.0), "y", 28, slot="plastic", bev=0.004))
    p.add("body", kit.cyl(0.190, 0.038, 0.065, (0.0, 0.0), "y", 24, slot="plastic", bev=0.003))
    p.add("body", kit.cyl(0.055, 0.065, 0.110, (0.0, POLE_Z), "y", 16, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.017, 0.100, 1.560, (0.0, POLE_Z), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.024, 1.250, 1.330, (0.0, POLE_Z), "y", 14, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.011, -0.190, 0.190, (1.590, POLE_Z), "x", 10, slot="metal", bev=0.001))
    for s in (-1, 1):
        p.add("body", kit.lathe([(1.570, 0.020), (1.590, 0.010), (1.610, 0.0)], (s * 0.190, 0, POLE_Z), "y", 12,
                                slot="plastic", bev=0))
    p.add("body", kit.cyl(0.020, 1.560, 1.650, (0.0, POLE_Z), "y", 12, slot="plastic", bev=0.001))


def pump(p):
    # the clamp reaching from the pole to the back of the case, its thumbscrew standing out at the side
    p.add("body", c.box(-0.050, 0.050, 1.040, 1.210, POLE_Z - 0.010, -0.045, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.012, 0.050, 0.130, (1.120, -0.070), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.026, 0.130, 0.150, (1.120, -0.070), "x", 12, slot="plastic", bev=0.001))
    # the case and its front door, seam-framed, the pumping channel down its middle
    p.add("body", c.box(-0.140, 0.140, 0.950, 1.280, -0.045, 0.155, slot="enamel", bev=0.010, seg=2))
    p.add("body", c.box(-0.125, 0.125, 0.975, 1.185, 0.155, 0.178, slot="enamel", bev=0.005))
    p.add("body", c.frame_loft(-0.105, 0.105, 0.995, 1.165,
                               [(0.0, 0.177), (0.004, 0.181), (0.010, 0.181), (0.014, 0.177)], slot="plastic"))
    p.add("body", c.box(-0.030, 0.030, 1.005, 1.155, 0.176, 0.186, slot="plastic", bev=0.002, seg=1))
    # the line in the channel and out the bottom of the case, looping down beside the pole
    p.add("body", kit.cyl(0.006, 1.005, 1.155, (0.0, 0.188), "y", 8, slot="paper", bev=0))
    p.add("body", c.tube([(0.0, 1.015, 0.188), (0.015, 0.900, 0.195), (0.055, 0.680, 0.165),
                          (0.045, 0.470, 0.110)], 0.005, 8, closed=False, slot="paper"))
    # the door latch on the right of the channel
    p.add("body", c.box(0.085, 0.115, 1.045, 1.125, 0.178, 0.195, slot="metal", bev=0.003))
    # display and controls above the door
    p.add("body", c.box(-0.115, 0.020, 1.215, 1.265, 0.152, 0.160, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.105, 0.010, 1.225, 1.255, 0.160, 0.163, slot="metal", bev=0, seg=1))
    for i, x in enumerate((0.045, 0.085, 0.120)):
        p.add("body", kit.cyl(0.011, 0.155, 0.168, (x, 1.240), "z", 12,
                              slot="fabric" if i == 1 else "enamel", bev=0.001))
    p.add("body", kit.lathe([(0.150, 0.026), (0.165, 0.024), (0.175, 0.016)], (0.085, 1.195, 0), "z", 14,
                            slot="plastic", bev=0.001))
    # status lamp and alarm window at the top front corners
    p.add("body", kit.cyl(0.009, 0.155, 0.162, (-0.125, 1.255), "z", 10, slot="fabric", bev=0))
    # the carry handle over the top
    handle = c.tube([(-0.090, 1.278, 0.055), (-0.090, 1.375, 0.055), (0.090, 1.375, 0.055),
                     (0.090, 1.278, 0.055)], 0.012, 10, closed=False, slot="plastic")
    p.add("body", handle)
    p.add("body", kit.cyl(0.014, -0.055, 0.055, (1.375, 0.055), "x", 12, slot="fabric", bev=0.001))


def drip_chamber(p):
    # a side arm off the pole carries the drip chamber; its line runs down into the top of the pump
    p.add("body", kit.cyl(0.010, 0.165, 0.230, (1.470, POLE_Z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, 1.190, 1.330, (0.215, POLE_Z), "y", 14, slot="paper", bev=0.001))
    p.add("body", kit.cyl(0.019, 1.325, 1.345, (0.215, POLE_Z), "y", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.008, 1.160, 1.195, (0.215, POLE_Z), "y", 10, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.006, 1.260, 1.285, (0.215, POLE_Z), "y", 8, slot="fabric", bev=0))
    line = c.tube([(0.215, 1.165, POLE_Z), (0.200, 1.330, -0.020), (0.150, 1.345, 0.040),
                   (0.090, 1.300, 0.075)], 0.004, 6, closed=False, slot="paper")
    p.add("body", line)


def infusion_pump():
    p = c.Prop("infusion_pump", "infusion_pump")
    pole(p)
    pump(p)
    drip_chamber(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.12, 0.19)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"infusion_pump": infusion_pump}
