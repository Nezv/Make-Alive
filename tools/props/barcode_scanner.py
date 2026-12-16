"""The hand barcode scanner in its stand (S107 batch 59), not lootable: `barcode_scanner`. 0.12 x 0.21 x 0.16 m.

Stands on a checkout: a heavy plate, a back upright with a grip cradle, and the scanner gun lying in it: a head with a
dark glass window and a bright light slit, a slim grip with a trigger and a rubber boot; a curly cable to the back."""
import common as c
from common import kit

W, H, D = 0.12, 0.21, 0.17
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def barcode_scanner():
    p = c.Prop("barcode_scanner", "barcode_scanner")
    p.add("body", c.box(-HW, HW, 0.0, 0.014, BACK, FRONT, slot="plastic", bev=0.004, seg=2))
    p.add("body", c.box(-0.030, 0.030, 0.014, 0.130, BACK + 0.010, BACK + 0.034, slot="plastic", bev=0.004, seg=2))
    p.add("body", c.box(-0.034, 0.034, 0.014, 0.052, -0.045, -0.002, slot="plastic", bev=0.004, seg=2))
    # the gun: head and grip in one side profile
    gun = [(-0.050, 0.205), (0.075, 0.205), (0.080, 0.198), (0.080, 0.150), (0.040, 0.142), (0.026, 0.060),
           (-0.012, 0.060), (-0.010, 0.142), (-0.050, 0.150)]
    p.add("body", kit.prism(gun, -0.036, 0.036, 0.004, slot="enamel", bev=0.003, seg=2))
    p.add("body", kit.prism([(0.080, 0.190), (0.083, 0.190), (0.083, 0.156), (0.080, 0.156)], -0.028, 0.028,
                            slot="plastic", bev=0.0006, seg=1))
    p.add("body", c.box(-0.026, 0.026, 0.198, 0.206, -0.005, 0.070, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.022, 0.022, 0.160, 0.185, 0.0805, 0.0835, slot="enamel", bev=0.0005, seg=1))
    p.add("body", kit.prism([(0.036, 0.132), (0.052, 0.128), (0.042, 0.108), (0.032, 0.116)], -0.007, 0.007,
                            slot="plastic", bev=0.0015, seg=1))
    p.add("body", c.box(-0.039, 0.039, 0.052, 0.088, -0.014, 0.034, slot="plastic", bev=0.006, seg=2))
    p.add("body", c.tube([(0.0, 0.030, -0.014), (0.0, 0.038, -0.050), (0.0, 0.026, -0.068), (0.0, 0.012, -0.075)],
                         0.003, 6, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.12, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"barcode_scanner": barcode_scanner}
