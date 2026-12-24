"""The gas water heater of a home or a hotel's service room (P373), not lootable: `water_heater`. 0.62 x 1.75 x 0.66 m.

A round insulated tank on three legs: domed top with the flue and its draught hood, cold and hot water pipes with a
shut-off valve, the relief valve with its drain pipe down the side, the burner's access door, the gas control with its
dial and gas pipe, rating labels and the drain cock."""
import common as c
from common import kit

W, H, D = 0.62, 1.75, 0.66
BACK, FRONT = -D / 2, D / 2
R = 0.255


def water_heater():
    p = c.Prop("water_heater", "water_heater")
    for x, z in ((0.0, -0.19), (-0.165, 0.095), (0.165, 0.095)):
        p.add("body", kit.lathe([(0.0, 0.035), (0.012, 0.035), (0.020, 0.018), (0.105, 0.022)], (x, 0.0, z), "y", 10, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.095, 0.0), (0.100, R - 0.02), (0.120, R), (0.150, R), (0.156, R - 0.006), (0.162, R),
                             (1.345, R), (1.351, R - 0.006), (1.357, R), (1.385, R), (1.425, R - 0.035),
                             (1.450, 0.130), (1.458, 0.0)], (0, 0, 0), "y", 40, slot="enamel", bev=0))
    # flue and draught hood
    p.add("body", kit.cyl(0.040, 1.445, 1.560, (0.0, 0.0), "y", 16, slot="metal", bev=0.002))
    for a in (-0.055, 0.055):
        p.add("body", c.box(a - 0.008, a + 0.008, 1.450, 1.600, -0.006, 0.006, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.lathe([(1.580, 0.115), (1.610, 0.072), (1.640, 0.062), (1.750, 0.062), (1.750, 0.054),
                             (1.632, 0.054), (1.572, 0.108)], (0, 0, 0), "y", 24, closed=True, slot="metal", bev=0.001))
    # water pipes up to the wall, unions and the valve on the cold one
    for x, slot in ((-0.150, "metal"), (0.150, "metal")):
        p.add("body", c.tube([(x, 1.420, 0.0), (x, 1.620, 0.0), (x, 1.670, -0.040), (x, 1.670, BACK + 0.004)], 0.016, 10, closed=False, slot=slot))
        p.add("body", kit.cyl(0.024, 1.430, 1.475, (x, 0.0), "y", 8, slot="metal", bev=0.002))
        p.add("body", kit.cyl(0.034, BACK, BACK + 0.012, (x, 1.670), "z", 14, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.028, 1.520, 1.590, (-0.150, 0.0), "y", 12, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.008, 0.0, 0.055, (-0.150, 1.555), "z", 8, slot="metal", bev=0))
    p.add("body", c.box(-0.205, -0.095, 1.546, 1.564, 0.050, 0.064, slot="plastic", bev=0.004))
    # relief valve and its discharge pipe
    p.add("body", kit.cyl(0.022, R - 0.012, R + 0.035, (1.290, 0.0), "x", 8, slot="metal", bev=0.003))
    p.add("body", c.box(R + 0.015, R + 0.045, 1.310, 1.322, -0.035, 0.010, slot="metal", bev=0.002, seg=1))
    p.add("body", c.tube([(R + 0.030, 1.290, 0.0), (R + 0.042, 1.270, 0.0), (R + 0.042, 0.130, 0.0)], 0.012, 8, closed=False, slot="metal"))
    # gas control: box, dial, igniter button, the yellow-tag gas pipe with its cock
    p.add("body", c.box(-0.075, 0.075, 0.300, 0.420, R - 0.015, R + 0.050, slot="plastic", bev=0.012))
    p.add("body", kit.cyl(0.036, R + 0.048, R + 0.068, (-0.022, 0.362), "z", 18, slot="metal", bev=0.004))
    p.add("body", c.box(-0.027, -0.017, 0.362, 0.396, R + 0.066, R + 0.072, slot="paper", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.013, R + 0.048, R + 0.062, (0.045, 0.385), "z", 10, slot="paper", bev=0.003))
    p.add("body", c.tube([(-0.075, 0.325, R + 0.015), (-0.190, 0.325, R - 0.010), (-0.285, 0.325, 0.110), (-0.290, 0.325, BACK + 0.004)],
                         0.012, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.022, 0.305, 0.350, (-0.285, 0.050), "y", 8, slot="metal", bev=0.003))
    p.add("body", c.box(-0.300, -0.270, 0.350, 0.362, 0.015, 0.085, slot="paper", bev=0.003))
    for x in (-0.028, 0.0, 0.028):   # burner tubes going down
        p.add("body", c.tube([(x, 0.300, R + 0.015), (x, 0.245, R + 0.012), (x * 1.3, 0.215, R - 0.004)], 0.005, 6, closed=False, slot="metal"))
    p.add("body", c.box(-0.085, 0.085, 0.135, 0.230, R - 0.030, R + 0.008, slot="metal", bev=0.008))
    p.add("body", c.box(-0.035, 0.035, 0.175, 0.200, R + 0.006, R + 0.012, slot="plastic", bev=0.002, seg=1))
    # labels
    p.add("body", c.box(-0.095, 0.095, 0.780, 1.060, R - 0.028, R + 0.003, slot="paper", bev=0.001, seg=1))
    for i, w in enumerate((0.070, 0.055, 0.072, 0.040, 0.066, 0.050)):
        y = 1.020 - 0.035 * i
        p.add("body", c.box(-0.080, -0.080 + 2 * w, y, y + (0.018 if i == 0 else 0.008), R + 0.002, R + 0.005, slot="plastic", bev=0))
    p.add("body", c.box(-0.060, 0.060, 0.580, 0.660, R - 0.015, R + 0.003, slot="wood", bev=0.001, seg=1))
    # drain cock
    p.add("body", kit.cyl(0.014, R - 0.010, R + 0.050, (0.0, 0.185), "z", 8, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.022, 0.195, 0.215, (0.0, R + 0.030), "y", 8, slot="plastic", bev=0.003))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.36, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"water_heater": water_heater}
