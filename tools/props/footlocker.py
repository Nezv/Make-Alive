"""The footlocker (S107 batch 42), lootable: `footlocker_closed` and `footlocker_open`. 0.94 x 0.43 x 0.46 m (the bands and handles set the footprint).

Free standing at the foot of a barracks bed: a low wooden trunk on four feet, plank sides with steel corner
caps and two metal bands carried over the lid, a hinged lid with a skirt all round, latch hasps at the front and
carry handles on the ends. Shut, folded clothes, a rolled blanket and boots are inside (`clutter`); open, the lid
is back and the trunk empty."""
import math

import common as c
from common import kit

W, H, D = 0.94, 0.43, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BF, BB = 0.210, -0.210           # the trunk body's own front and back faces, inside the footprint
RIM = 0.330                       # the top of the base, where the lid sits
LID_T = 0.400                     # the underside of the lid's top panel
HINGE = (0.0, RIM, BB + 0.020)
OPEN = -math.radians(102)         # axis x: the lid's front edge swings up and back
BAND_X = (-0.240, 0.240)


def base(p):
    # four feet and the recessed bottom of the trunk
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.box(sx * 0.350 - 0.045, sx * 0.350 + 0.045, 0.0, 0.045, sz * 0.155 - 0.040,
                                sz * 0.155 + 0.040, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.365, 0.365, 0.030, 0.055, BB + 0.025, BF - 0.025, slot="wood", bev=0.002, seg=1))
    # plank front and back, in vertical boards split at the latch bands' heights
    xs = ((-0.410, -0.140), (-0.140, 0.135), (0.135, 0.410))
    for z0, z1 in ((BF - 0.040, BF), (BB, BB + 0.040)):
        for ya, yb in ((0.055, 0.210), (0.210, 0.280), (0.280, RIM)):
            for xa, xb in xs:
                p.add("body", c.box(xa, xb, ya, yb, z0, z1, slot="wood", bev=0.001, seg=1))
    # plank ends
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.370, s * HW))
        for ya, yb in ((0.055, 0.210), (0.210, RIM)):
            p.add("body", c.box(x0, x1, ya, yb, BB + 0.040, BF - 0.040, slot="wood", bev=0.001, seg=1))
    # steel corner caps up the front and back corners, and the latch plates on the front
    for sx in (-1, 1):
        bx0, bx1 = sorted((sx * 0.370, sx * 0.410))
        for zz in (BF - 0.042, BB + 0.002):
            p.add("body", c.box(bx0, bx1, 0.055, RIM, zz, zz + 0.040, slot="plastic", bev=0.001, seg=1))
    for cx in BAND_X:
        p.add("body", c.box(cx - 0.032, cx + 0.032, 0.235, RIM, BF - 0.001, BF + 0.007, slot="metal",
                            bev=0.001, seg=1))
        p.add("body", kit.cyl(0.008, BF + 0.005, BF + 0.012, (cx, 0.310), "z", 10, slot="plastic", bev=0.001))
    # carry handles on the ends: two mounts and a bar between them, standing off the end panel
    for s in (-1, 1):
        for z in (-0.085, 0.085):
            p.add("body", c.box(s * 0.408, s * 0.430, 0.185, 0.225, z - 0.020, z + 0.020, slot="metal", bev=0.001,
                                seg=1))
        p.add("body", c.tube([(s * 0.428, 0.205, -0.085), (s * 0.452, 0.200, 0.0), (s * 0.428, 0.205, 0.085)],
                             0.011, 8, closed=False, slot="metal"))
    # hinge knuckles on the lid's own axis along the back top edge
    for cx in BAND_X:
        p.add("body", kit.lathe([(cx - 0.042, 0.013), (cx + 0.042, 0.013)], (0.0, RIM, BB + 0.020), "x", 10,
                                slot="plastic", bev=0))


def lid(p):
    d = "lid"
    # the top panel in tiles split at the bands, its skirt front and at the ends and hinge edge
    xs = ((-0.410, -0.263), (-0.263, -0.217), (-0.217, 0.217), (0.217, 0.263), (0.263, 0.410))
    for xa, xb in xs:
        p.add(d, c.box(xa, xb, LID_T, H - 0.004, BB + 0.040, BF - 0.040, slot="wood", bev=0.001, seg=1))
    p.add(d, c.box(-0.410, 0.410, RIM - 0.015, H, BF - 0.040, BF, slot="wood", bev=0.002, seg=1))
    p.add(d, c.box(-0.410, 0.410, RIM - 0.015, H, BB, BB + 0.040, slot="wood", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.370, s * HW))
        p.add(d, c.box(x0, x1, RIM - 0.015, H, BB + 0.040, BF - 0.040, slot="wood", bev=0.002, seg=1))
    # the enamel liner under the top panel, visible when the lid is up
    for xa, xb in xs:
        p.add(d, c.box(xa, xb, LID_T - 0.008, LID_T, BB + 0.045, BF - 0.045, slot="enamel", bev=0, seg=1))
    # the two steel bands over the lid, down its front skirt to meet the latch plates
    for cx in BAND_X:
        p.add(d, c.box(cx - 0.023, cx + 0.023, H - 0.004, H, BB + 0.040, BF - 0.040, slot="metal", bev=0.001,
                       seg=1))
        p.add(d, c.box(cx - 0.023, cx + 0.023, RIM - 0.015, H - 0.004, BF - 0.001, BF + 0.007, slot="metal",
                       bev=0.001, seg=1))
        p.add(d, c.box(cx - 0.032, cx + 0.032, RIM - 0.015, RIM + 0.045, BF - 0.001, BF + 0.009,
                       slot="metal", bev=0.001, seg=1))
    # corner caps on the lid skirt to match the base
    for sx in (-1, 1):
        bx0, bx1 = sorted((sx * 0.370, sx * 0.410))
        p.add(d, c.box(bx0, bx1, RIM - 0.015, H, BF - 0.042, BF - 0.002, slot="plastic", bev=0.001, seg=1))
    # hinge leaves on the back skirt
    for cx in BAND_X:
        p.add(d, c.box(cx - 0.040, cx + 0.040, RIM - 0.010, RIM + 0.040, BB + 0.002, BB + 0.042, slot="metal",
                       bev=0.001, seg=1))


def contents(p):
    # folded clothes to the left, a rolled blanket along the back, boots to the right
    y = 0.060
    for slot, h in (("fabric", 0.055), ("enamel", 0.045), ("fabric", 0.050)):
        p.add("clutter", c.box(-0.340, -0.070, y, y + h, -0.060, 0.140, slot=slot, bev=0.012, seg=2))
        y += h + 0.004
    p.add("clutter", kit.cyl(0.062, -0.310, 0.310, (0.215, -0.115), "x", 16, slot="fabric", bev=0.002))
    p.add("clutter", kit.cyl(0.065, -0.150, -0.110, (0.215, -0.115), "x", 16, slot="plastic", bev=0.001))
    p.add("clutter", kit.cyl(0.065, 0.110, 0.150, (0.215, -0.115), "x", 16, slot="plastic", bev=0.001))
    for cx in (0.130, 0.260):
        p.add("clutter", c.box(cx - 0.032, cx + 0.032, 0.055, 0.085, -0.020, 0.150, slot="plastic", bev=0.006, seg=2))
        p.add("clutter", c.box(cx - 0.032, cx + 0.032, 0.085, 0.290, -0.020, 0.030, slot="fabric", bev=0.008, seg=2))


def footlocker(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"footlocker_{state}", "footlocker", state, f"footlocker_{other}", lootable=True)
    base(p)
    lid(p)
    p.hinge("lid", HINGE, OPEN if state == "open" else 0.0, axis="x")
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, BF + 0.45)
    p.anchors["interact"] = (0.0, RIM, BF)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"footlocker_closed": lambda: footlocker("closed"),
            "footlocker_open": lambda: footlocker("open")}
