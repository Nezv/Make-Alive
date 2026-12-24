"""The donation box (P373 batch 62): `donation_box`. 0.40 x 1.20 x 0.36 m.

A free standing oak offertory: a moulded foot, a panelled square post with chamfers, and a locked box under a
pitched lid with a brass coin slot plate, a little window showing coins and notes, a hasp with a padlock, corner
straps with nails and a cross on the front."""
import common as c
from common import kit

W, H, D = 0.40, 1.20, 0.36


def donation_box():
    p = c.Prop("donation_box", "donation_box")
    p.add("body", c.box(-0.190, 0.190, 0.0, 0.055, -0.170, 0.170, bev=0.010))
    p.add("body", c.box(-0.140, 0.140, 0.055, 0.100, -0.125, 0.125, bev=0.014, seg=3))
    p.add("body", c.box(-0.085, 0.085, 0.100, 0.780, -0.075, 0.075, bev=0.018, seg=1))
    p.add("body", c.frame_loft(-0.055, 0.055, 0.170, 0.700, [(0.0, 0.073), (0.0, 0.084), (0.008, 0.087), (0.016, 0.073)]))
    p.add("body", c.box(-0.125, 0.125, 0.780, 0.830, -0.110, 0.110, bev=0.016, seg=3))
    p.add("body", c.box(-0.190, 0.190, 0.830, 0.855, -0.165, 0.165, bev=0.006))
    # the box, hollow at the front window
    front = c.box(-0.170, 0.170, 0.855, 1.110, 0.115, 0.145, bev=0.004)
    front.cut(c.box(-0.095, 0.095, 0.890, 0.985, 0.090, 0.170, bev=0))
    p.add("body", front)
    p.add("body", c.box(-0.170, 0.170, 0.855, 1.110, -0.145, 0.060, bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.140, s * 0.170))
        p.add("body", c.box(x0, x1, 0.855, 1.110, 0.060, 0.115, bev=0.002))
    p.add("body", c.box(-0.140, 0.140, 0.855, 0.890, 0.060, 0.115, bev=0.001))
    p.add("body", c.box(-0.140, 0.140, 0.990, 1.110, 0.060, 0.115, bev=0.001))
    p.add("body", c.frame_loft(-0.108, 0.108, 0.878, 0.997, [(0.0, 0.144), (0.0, 0.152), (0.013, 0.152), (0.013, 0.144)],
                               slot="metal"))
    for i, (x, y, r) in enumerate(((-0.05, 0.897, 0.016), (-0.018, 0.900, 0.018), (0.02, 0.896, 0.015),
                                   (0.055, 0.899, 0.017), (0.0, 0.915, 0.014))):
        p.add("body", kit.cyl(r, 0.100 + i * 0.003, 0.104 + i * 0.003, (x, y), "z", 14, slot="metal", bev=0))
    for x, y in ((-0.045, 0.935), (0.035, 0.928)):
        note = c.box(x - 0.045, x + 0.045, y - 0.018, y + 0.022, 0.085, 0.087, slot="paper", bev=0)
        p.add("body", note.rot("Z", 0.35 if x < 0 else -0.22, (x, y, 0.086)))
    # pitched lid: a prism across, with the slot plate on its front slope
    lid = [(-0.180, 1.110), (0.180, 1.110), (0.180, 1.130), (0.012, H - 0.004), (-0.012, H - 0.004), (-0.180, 1.130)]
    p.add("body", kit.prism(lid, -0.200, 0.200, slot="wood", bev=0.005))
    import math
    a = math.atan2(1.196 - 1.130, 0.168)
    for q in (c.box(-0.080, 0.080, -0.001, 0.006, -0.035, 0.035, slot="metal", bev=0.002),
              c.box(-0.052, 0.052, 0.004, 0.0075, -0.006, 0.006, slot="plastic", bev=0)):
        p.add("body", q.rot("X", a, (0, 0, 0)).move(0.0, 1.163, 0.096))
    # hasp and padlock
    p.add("body", c.box(-0.016, 0.016, 1.055, 1.115, 0.145, 0.153, slot="metal", bev=0.002))
    p.add("body", c.tube([(-0.012, 1.050, 0.158), (-0.012, 1.072, 0.158), (0.0, 1.083, 0.158), (0.012, 1.072, 0.158),
                          (0.012, 1.050, 0.158)], 0.0038, 8, closed=False, slot="metal"))
    p.add("body", c.box(-0.024, 0.024, 1.012, 1.052, 0.146, 0.170, slot="metal", bev=0.006))
    p.add("body", kit.cyl(0.005, 0.170, 0.1715, (0.0, 1.030), "z", 10, slot="plastic", bev=0))
    for s in (-1, 1):
        for y in (0.875, 1.085):
            x0, x1 = sorted((s * 0.105, s * 0.173))
            p.add("body", c.box(x0, x1, y - 0.011, y + 0.011, 0.143, 0.149, slot="metal", bev=0.001, seg=1))
            for x in (0.122, 0.156):
                p.add("body", kit.cyl(0.005, 0.148, 0.153, (s * x, y), "z", 8, slot="metal", bev=0.0015))
    for q in (c.box(-0.008, 0.008, 0.560, 0.660, 0.085, 0.093, slot="metal", bev=0.001),
              c.box(-0.030, 0.030, 0.620, 0.636, 0.085, 0.0935, slot="metal", bev=0.001)):
        p.add("body", q)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 1.05, 0.17)
    p.col = [(-0.190, 0.190, 0.0, 0.100, -0.170, 0.170), (-0.085, 0.085, 0.100, 0.830, -0.085, 0.095),
             (-0.200, 0.200, 0.830, H, -0.180, 0.180)]
    return p


BUILDERS = {"donation_box": donation_box}
