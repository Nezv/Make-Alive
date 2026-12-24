"""The bottled water cooler (P373), not lootable: `water_cooler`. 0.40 x 1.38 x 0.36 m.

A white floor cabinet with a recessed tap bay, two levered taps, a slotted drip tray, a cup dispenser tube on the
side, and a big ribbed water bottle upside down on the collar."""
import common as c
from common import kit

W, H, D = 0.40, 1.38, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def cabinet(p):
    for x in (-0.130, 0.130):
        for z in (-0.130, 0.110):
            p.add("body", kit.cyl(0.022, 0.0, 0.026, (x, z), "y", 10, slot="plastic", bev=0))
    p.add("body", c.box(-0.165, 0.165, 0.025, 0.680, BACK, 0.150, slot="enamel", bev=0.016, seg=3))
    for s in (-1, 1):
        a, b = sorted((s * 0.125, s * 0.165))
        p.add("body", c.box(a, b, 0.680, 0.900, -0.040, 0.150, slot="enamel", bev=0.010, seg=2))
    p.add("body", c.box(-0.165, 0.165, 0.680, 0.900, BACK, -0.040, slot="enamel", bev=0.008))
    p.add("body", c.box(-0.126, 0.126, 0.690, 0.895, -0.040, -0.036, slot="fabric", bev=0))
    p.add("body", c.box(-0.165, 0.165, 0.895, 0.975, BACK, 0.155, slot="enamel", bev=0.020, seg=3))
    p.add("body", c.frame_loft(-0.130, 0.130, 0.090, 0.600, [(0.0, 0.150), (0.006, 0.156), (0.014, 0.150)], slot="enamel"))
    for i in range(7):
        y = 0.130 + 0.028 * i
        p.add("body", c.box(-0.085, 0.085, y, y + 0.010, 0.149, 0.153, slot="plastic", bev=0))
    # taps
    for x, slot in ((-0.060, "plastic"), (0.060, "metal")):
        p.add("body", kit.cyl(0.020, -0.040, 0.050, (x, 0.855), "z", 14, slot=slot, bev=0.003))
        p.add("body", kit.cyl(0.011, 0.805, 0.855, (x, 0.040), "y", 10, slot=slot, bev=0.001))
        p.add("body", c.box(x - 0.018, x + 0.018, 0.866, 0.880, 0.030, 0.100, slot=slot, bev=0.005))
    # drip tray
    p.add("body", c.box(-0.125, 0.125, 0.680, 0.700, -0.040, 0.180, slot="plastic", bev=0.004))
    for i in range(9):
        x = -0.100 + i * 0.025
        p.add("body", c.box(x - 0.005, x + 0.005, 0.700, 0.706, -0.020, 0.170, slot="metal", bev=0.001, seg=1))
    # cup tube on the right side
    p.add("body", kit.cyl(0.042, 0.560, 0.860, (0.200 - 0.043 + 0.0, 0.0), "y", 18, slot="plastic", bev=0.004).move(0.028, 0, 0))
    p.add("body", kit.lathe([(0.525, 0.028), (0.565, 0.037)], (0.185, 0, 0.0), "y", 18, slot="paper", bev=0))


def bottle(p):
    p.add("body", kit.lathe([(0.970, 0.085), (0.995, 0.070), (1.005, 0.040)], (0, 0, -0.005), "y", 24, slot="plastic", bev=0))
    prof = [(0.975, 0.030), (1.025, 0.032), (1.045, 0.055), (1.070, 0.100), (1.100, 0.130), (1.125, 0.138)]
    for y in (1.175, 1.270):
        prof += [(y - 0.012, 0.138), (y - 0.004, 0.132), (y + 0.004, 0.132), (y + 0.012, 0.138)]
    prof += [(1.345, 0.138), (1.368, 0.128), (1.380, 0.100), (1.372, 0.0)]
    p.add("body", kit.lathe(prof, (0, 0, -0.005), "y", 28, slot="fabric", bev=0))
    p.add("body", kit.lathe([(1.205, 0.1392), (1.245, 0.1392)], (0, 0, -0.005), "y", 28, slot="paper", bev=0))


def water_cooler():
    p = c.Prop("water_cooler", "water_cooler")
    cabinet(p)
    bottle(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-0.230, 0.230, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"water_cooler": water_cooler}
