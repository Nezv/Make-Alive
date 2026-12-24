"""The four-slice toaster (P373), not lootable: `toaster`. 0.40 x 0.22 x 0.28 m.

Hand sized, on a counter: a rounded steel shell between dark end caps, four slots, two push-down levers, two dials
and two rows of small buttons on the front, a slice of bread left in one slot, feet and a cord."""
import common as c
from common import kit

W, H, D = 0.40, 0.220, 0.28
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def toaster():
    p = c.Prop("toaster", "toaster")
    shell = kit.section([(-0.180, 0.020, 0.012), (0.180, 0.020, 0.012), (0.180, 0.190, 0.035), (-0.180, 0.190, 0.035)],
                        -0.110, 0.110, slot="metal", bev=0.008, seg=2)
    for x in (-0.085, 0.085):
        for z in (-0.045, 0.045):
            shell.cut(c.box(x - 0.068, x + 0.068, 0.090, 0.230, z - 0.018, z + 0.018, slot="metal", bev=0))
    p.add("body", shell)
    for x in (-0.085, 0.085):
        for z in (-0.045, 0.045):
            p.add("body", c.box(x - 0.066, x + 0.066, 0.092, 0.096, z - 0.016, z + 0.016, slot="plastic", bev=0))
    p.add("body", kit.section([(-0.150, 0.095), (-0.020, 0.095), (-0.020, 0.195, 0.012), (-0.040, 0.214, 0.016),
                               (-0.130, 0.214, 0.016), (-0.150, 0.195, 0.012)], 0.035, 0.055, slot="wood", bev=0.003, seg=1))
    for s in (-1, 1):
        a, b = sorted((s * 0.178, s * HW))
        p.add("body", c.box(a, b, 0.015, 0.180, -0.115, 0.115, slot="plastic", bev=0.009, seg=2))
    for x in (-0.085, 0.085):
        p.add("body", c.box(x - 0.008, x + 0.008, 0.055, 0.160, 0.110, 0.112, slot="plastic", bev=0))
        p.add("body", c.box(x - 0.028, x + 0.028, 0.135, 0.155, 0.110, 0.137, slot="plastic", bev=0.006, seg=2))
        p.add("body", kit.cyl(0.019, 0.110, 0.130, (x - 0.048, 0.063), "z", 14, slot="enamel", bev=0.003))
        p.add("body", c.box(x - 0.050, x - 0.046, 0.063, 0.081, 0.129, 0.132, slot="plastic", bev=0))
        for k in range(3):
            y = 0.045 + 0.026 * k
            p.add("body", kit.cyl(0.008, 0.110, 0.116, (x + 0.048, y), "z", 10, slot="plastic", bev=0.001))
    for x in (-0.150, 0.150):
        for z in (-0.085, 0.085):
            p.add("body", kit.cyl(0.014, 0.0, 0.022, (x, z), "y", 10, slot="plastic", bev=0))
    p.add("body", c.tube([(0.060, 0.040, -0.108), (0.070, 0.020, -0.128), (0.120, 0.006, -0.132), (0.190, 0.006, -0.130)],
                         0.005, 6, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.3)
    p.anchors["interact"] = (0.0, 0.12, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"toaster": toaster}
