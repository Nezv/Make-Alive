"""The rifle rack (S107 batch 43), not lootable: `rifle_rack`. 1.80 x 1.85 x 0.48 m.

Against a wall in the military weapons vault: an open steel rack with two uprights on long feet, a butt
shelf along the floor with a front lip, a top rail carrying divider plates between the slots, and a mid
rail the barrels rest against. Six rifles stand butt-down in the slots, barrels up between the dividers,
stocks to the front; a blank plate sits on the top rail. Open all through, unlike the glass rifle cabinet."""
import common as c
from common import kit

W, H, D = 1.80, 1.85, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLOTS = (-0.750, -0.450, -0.150, 0.150, 0.450, 0.750)
BUTT_Y = 0.340


def frame(p):
    for sx in (-1, 1):
        x = sx * 0.840
        p.add("body", c.box(x - 0.035, x + 0.035, 0.060, H, -0.060, 0.020, slot="metal", bev=0.003, seg=1))
        # the long foot running front to back, with glide shoes
        p.add("body", c.box(x - 0.050, x + 0.050, 0.020, 0.065, -0.230, 0.230, slot="metal", bev=0.003, seg=1))
        for z in (-0.190, 0.190):
            p.add("body", c.box(x - 0.055, x + 0.055, 0.0, 0.022, z - 0.035, z + 0.035, slot="plastic", bev=0.002,
                                seg=1))
        # gussets from the upright down to the foot, front and back
        for sz in (-1, 1):
            prof = [(sz * 0.020, 0.065), (sz * 0.020, 0.420), (sz * 0.170, 0.065)]
            p.add("body", kit.prism(prof, x - 0.008, x + 0.008, slot="metal", bev=0.001, seg=1))
        # wall brackets reaching back from the uprights
        for y in (0.600, 1.700):
            p.add("body", c.box(x - 0.030, x + 0.030, y - 0.035, y + 0.035, BACK, -0.050, slot="metal", bev=0.002,
                                seg=1))
    # the butt shelf along the floor and its front lip, slotted into six bays by low dividers
    p.add("body", c.box(-0.840, 0.840, 0.270, BUTT_Y, -0.180, 0.170, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.840, 0.840, BUTT_Y, BUTT_Y + 0.075, 0.150, 0.170, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.840, 0.840, 0.200, 0.270, -0.180, -0.160, slot="metal", bev=0.002, seg=1))
    for x in (-0.600, -0.300, 0.0, 0.300, 0.600):
        p.add("body", c.box(x - 0.012, x + 0.012, BUTT_Y, BUTT_Y + 0.110, -0.120, 0.150, slot="plastic", bev=0.001,
                            seg=1))
    # the top rail with divider plates hanging between the slots, and the mid rail
    p.add("body", c.box(-0.840, 0.840, 1.760, 1.810, -0.070, 0.030, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.840, 0.840, 1.810, H, -0.070, 0.030, slot="metal", bev=0.003, seg=1))
    for x in (-0.900 + 0.025, -0.600, -0.300, 0.0, 0.300, 0.600, 0.875):
        p.add("body", c.box(x - 0.011, x + 0.011, 1.540, 1.765, -0.060, 0.020, slot="metal", bev=0.001, seg=1))
        p.add("body", kit.cyl(0.010, 1.540, 1.560, (x, -0.020), "y", 10, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.840, 0.840, 1.030, 1.075, -0.050, 0.010, slot="metal", bev=0.002, seg=1))
    # a blank plate on the top rail's front, and a low back rail tying the uprights
    p.add("body", c.box(-0.200, 0.200, 1.770, 1.835, 0.028, 0.036, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.840, 0.840, 0.120, 0.190, BACK + 0.010, -0.050, slot="metal", bev=0.002, seg=1))


def rifle(p, cx, top):
    """One rifle butt-down: the stock's side profile (z, y) pushed across x, so from the front it is a
    narrow stick with the butt, magazine and receiver showing, and from the side the familiar stock shape."""
    b = BUTT_Y
    prof = [(-0.045, b), (0.000, b), (0.028, b + 0.300), (0.038, b + 0.450), (0.040, b + 0.620),
            (0.040, top - 0.280), (0.005, top - 0.240), (0.005, b + 0.680), (-0.048, b + 0.420),
            (-0.045, b + 0.160)]
    stock = kit.prism(prof, cx - 0.021, cx + 0.021, slot="wood", bev=0.002, seg=1)
    p.add("body", stock)
    p.add("body", kit.cyl(0.009, b + 0.640, top, (cx, 0.006), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(cx - 0.023, cx + 0.023, b + 0.600, b + 0.780, -0.015, 0.032, slot="metal", bev=0.002,
                        seg=1))
    p.add("body", c.box(cx - 0.016, cx + 0.016, b + 0.400, b + 0.600, 0.018, 0.050, slot="metal", bev=0.002,
                        seg=1))
    p.add("body", c.box(cx - 0.018, cx + 0.018, b + 0.150, b + 0.220, -0.048, -0.020, slot="plastic", bev=0.002,
                        seg=1))
    p.add("body", kit.cyl(0.008, cx - 0.045, cx - 0.018, (b + 0.700, 0.010), "x", 8, slot="metal", bev=0.0008))
    p.add("body", c.box(cx - 0.010, cx + 0.010, top - 0.340, top - 0.300, -0.006, 0.018, slot="plastic", bev=0.001,
                        seg=1))


def rifle_rack():
    p = c.Prop("rifle_rack", "rifle_rack")
    frame(p)
    for i, cx in enumerate(SLOTS):
        rifle(p, cx, 1.740 - 0.040 * (i % 3))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"rifle_rack": rifle_rack}
