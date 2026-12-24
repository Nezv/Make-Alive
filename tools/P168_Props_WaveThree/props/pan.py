"""The frying pan (P373), not lootable: `pan`. 0.50 x 0.09 x 0.29 m.

Hand sized, lying on a counter or a burner: a flared steel bowl with a rolled rim, a riveted neck and a long dark
grip with a hanging loop, pointing to +x."""
import common as c
from common import kit

W, H, D = 0.50, 0.090, 0.29
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CX = -0.105


def pan():
    p = c.Prop("pan", "pan")
    p.add("body", kit.lathe([(0.0, 0.105), (0.004, 0.113), (0.052, 0.142), (0.056, 0.145), (0.058, 0.139),
                             (0.052, 0.135), (0.012, 0.106), (0.008, 0.0)], (CX, 0, 0), "y", 32, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.0085, 0.098), (0.0095, 0.0)], (CX, 0, 0), "y", 32, slot="plastic", bev=0))
    x0 = CX + 0.138
    p.add("body", c.tube([(x0 - 0.008, 0.044, 0.0), (x0 + 0.030, 0.060, 0.0), (x0 + 0.075, 0.066, 0.0)], 0.0095, 8,
                         closed=False, slot="metal"))
    p.add("body", c.box(x0 - 0.010, x0 + 0.006, 0.030, 0.056, -0.030, 0.030, slot="metal", bev=0.004, seg=1))
    for z in (-0.018, 0.018):
        p.add("body", kit.cyl(0.005, x0 - 0.016, x0 - 0.008, (0.044, z), "x", 8, slot="metal", bev=0))
    a = x0 + 0.070
    p.add("body", kit.plan([(a, -0.013), (a + 0.090, -0.020), (HW - 0.012, -0.018), (HW, -0.006), (HW, 0.006),
                            (HW - 0.012, 0.018), (a + 0.090, 0.020), (a, 0.013)], 0.056, 0.078, slot="plastic",
                           bev=0.008, seg=2).cut(kit.cyl(0.007, 0.040, 0.100, (HW - 0.020, 0.0), "y", 10, slot="plastic", bev=0)))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.3)
    p.anchors["interact"] = (0.0, 0.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pan": pan}
