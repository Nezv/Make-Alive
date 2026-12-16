"""The shelf-edge price rail (S107 batch 60), not lootable: `shelf_price_rail`. 1.20 x 0.060 x 0.036 m.

A shelf-edge rail of a shop gondola, origin at its own bottom, flat backed, the room lifts it: a plastic extrusion with
a lip at both edges and a clear label channel, ten shelf tickets clipped in at even spacing (blank white cards, a dark
band at the top, a bold price block at the left, a bar of small print), and two end stops."""
import common as c
from common import kit

W, H, D = 1.20, 0.060, 0.036
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def shelf_price_rail():
    p = c.Prop("shelf_price_rail", "shelf_price_rail")
    prof = [(BACK, 0.0), (-0.002, 0.0), (0.004, 0.003), (0.012, 0.003), (0.014, 0.006), (0.014, 0.052), (0.011, 0.055),
            (0.003, 0.055), (-0.002, 0.058), (BACK, 0.058)]
    p.add("body", kit.prism(prof, -HW, HW, slot="plastic", bev=0.0008, seg=1))
    zt = 0.0145
    for i in range(10):
        x = -0.54 + 0.12 * i
        p.add("body", c.box(x - 0.052, x + 0.052, 0.006, 0.050, zt - 0.001, zt + 0.0012, slot="paper", bev=0.0006, seg=1))
        p.add("body", c.box(x - 0.052, x + 0.052, 0.040, 0.050, zt + 0.0012, zt + 0.0018, slot="plastic" if i % 3 else "fabric",
                            bev=0, seg=1))
        p.add("body", c.box(x - 0.046, x - 0.006, 0.012, 0.034, zt + 0.0012, zt + 0.0020, slot="plastic", bev=0, seg=1))
        p.add("body", c.box(x + 0.004, x + 0.046, 0.026, 0.030, zt + 0.0012, zt + 0.0018, slot="fabric", bev=0, seg=1))
        p.add("body", c.box(x + 0.004, x + 0.032, 0.016, 0.019, zt + 0.0012, zt + 0.0018, slot="fabric", bev=0, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.006), s * HW))
        p.add("body", c.box(x0, x1, 0.0, 0.058, BACK, FRONT, slot="plastic", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.03, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.03, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shelf_price_rail": shelf_price_rail}
