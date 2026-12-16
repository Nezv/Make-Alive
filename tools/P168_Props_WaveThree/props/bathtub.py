"""The roll-top bathtub on four ball feet (S107), single: `bathtub`. 1.70 x 0.60 x 0.75 m, long side to the front.

One china shell with a rolled rim and a sloping back at the left end; at the right end a swan spout between two cross
taps on the rim, the overflow plate, the plug hole and the waste going into the floor."""
import common as c
from common import kit
from toilet import oval

W, H, D = 1.70, 0.60, 0.75
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def shell(p):
    # y, squareness, half length, half depth, centre (the inside drifts to the taps: the left end slopes)
    rows = ((0.112, 3.0, 0.620, 0.220, 0.0), (0.135, 3.0, 0.705, 0.276, 0.0), (0.200, 3.2, 0.766, 0.319, 0.0),
            (0.350, 3.4, 0.806, 0.341, 0.0), (0.500, 3.4, 0.822, 0.350, 0.0), (0.513, 3.4, 0.839, 0.365, 0.0),
            (0.531, 3.4, 0.850, 0.375, 0.0), (0.548, 3.4, 0.842, 0.368, 0.0), (0.556, 3.4, 0.820, 0.348, 0.0),
            (0.549, 3.4, 0.795, 0.323, 0.0), (0.528, 3.4, 0.784, 0.312, 0.0), (0.350, 3.2, 0.735, 0.290, 0.020),
            (0.230, 3.0, 0.660, 0.260, 0.060), (0.178, 3.0, 0.590, 0.215, 0.085), (0.165, 3.0, 0.500, 0.160, 0.100))
    p.add("body", c.loft([oval(y, hw, -hd, hd, e, 56, cx) for y, e, hw, hd, cx in rows], "enamel"))


def feet(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x = sx * 0.590
            p.add("body", kit.lathe([(0.0, 0.020), (0.012, 0.035), (0.034, 0.040), (0.056, 0.031), (0.068, 0.017)],
                                    (x, 0, sz * 0.285), "y", 14, slot="metal", bev=0))
            path = [(sz * 0.287, 0.050), (sz * 0.262, 0.090), (sz * 0.278, 0.148), (sz * 0.205, 0.215)]
            p.add("body", kit.sweep(path, 0.062, 0.040, x=x, round_=True, n=10, path_r=0.030, slot="metal", bev=0))


def fittings(p):
    x, y = 0.815, 0.553
    p.add("body", kit.lathe([(y - 0.003, 0.022), (y + 0.006, 0.020), (y + 0.012, 0.013)], (x, 0, 0), "y", 14,
                            slot="metal", bev=0))
    p.add("body", c.tube([(x, y, 0), (x, 0.573, 0), (x - 0.012, 0.586, 0), (x - 0.045, 0.588, 0),
                          (x - 0.072, 0.580, 0), (x - 0.082, 0.560, 0)], 0.0115, n=10, closed=False, slot="metal"))
    for s in (-1, 1):
        z = s * 0.105
        p.add("body", kit.lathe([(y - 0.003, 0.021), (y + 0.006, 0.019), (y + 0.010, 0.011), (y + 0.027, 0.011),
                                 (y + 0.031, 0.015), (y + 0.043, 0.012), (y + 0.047, 0.006)], (x, 0, z), "y", 14,
                                slot="metal", bev=0))
        p.add("body", kit.cyl(0.0055, x - 0.028, x + 0.028, (y + 0.037, z), "x", 8, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.0055, z - 0.028, z + 0.028, (x, y + 0.037), "z", 8, slot="metal", bev=0.001))
    # overflow, plug hole, waste
    p.add("body", kit.lathe([(0.752, 0.026), (0.757, 0.032), (0.775, 0.032)], (0, 0.430, 0), "x", 18,
                            slot="metal", bev=0))
    p.add("body", kit.lathe([(0.163, 0.034), (0.168, 0.031), (0.169, 0.020)], (0.470, 0, 0), "y", 18,
                            slot="metal", bev=0))
    p.add("body", kit.cyl(0.011, 0.168, 0.172, (0.470, 0.0), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.022, 0.0, 0.120, (0.470, 0.0), "y", 12, slot="metal", bev=0))
    p.add("body", kit.cyl(0.040, 0.0, 0.008, (0.470, 0.0), "y", 16, slot="metal", bev=0.002))


def bathtub():
    p = c.Prop("bathtub", "bathtub")
    shell(p)
    feet(p)
    fittings(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.555, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bathtub": bathtub}
