"""The commercial fryer (S107 batch 46), not lootable: `commercial_fryer`. 0.84 x 1.10 x 0.78 m.

Against the wall in the burger kitchen and the school canteen kitchen: a wide floor fryer bank, broader
than the narrow `deep_fryer`, with a high splatter backguard, a flat deck holding two wells, two wire
baskets resting in the wells with their long handles reaching forward over the front, a control strip with
knobs and pilot lamps over two cabinet doors, drain valves under them, and castor feet. Wide twin wells with
forward handles under a backguard say commercial fryer at a glance."""
import math

import common as c
from common import kit

W, H, D = 0.84, 1.10, 0.78
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.820


def body(p):
    # cabinet body on castors, its front face tiled door by door (matching tiles, no diagonal paint)
    p.add("body", c.box(-0.390, 0.390, 0.110, 0.800, -0.340, 0.330, slot="enamel", bev=0.006))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.330, sz * 0.270
            p.add("body", kit.cyl(0.042, x - 0.018, x + 0.018, (0.042, z), "x", 16, slot="plastic", bev=0.002))
            p.add("body", kit.cyl(0.010, x - 0.026, x + 0.026, (0.042, z), "x", 10, slot="metal", bev=0.001))
            p.add("body", c.box(x - 0.030, x + 0.030, 0.080, 0.125, z - 0.030, z + 0.030, slot="metal",
                                bev=0.002, seg=1))
    # the high backguard with its rolled top edge, flat back against the wall
    p.add("body", c.box(-0.400, 0.400, DECK, 1.045, BACK, -0.300, slot="metal", bev=0.005))
    p.add("body", kit.cyl(0.016, -0.400, 0.400, (1.052, -0.345), "x", 12, slot="metal", bev=0.001))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.365, s * 0.400))
        p.add("body", c.box(x0, x1, DECK, 1.085, BACK + 0.004, -0.310, slot="metal", bev=0.004, seg=1))
    # the deck plate the wells sit in
    p.add("body", c.box(-HW, HW, 0.795, DECK, BACK, 0.355, slot="metal", bev=0.004))
    # two cabinet doors below, each a tiled field with a recessed pull at its top edge
    for cx in (-0.198, 0.198):
        xs = (cx - 0.180, cx - 0.060, cx + 0.060, cx + 0.180)
        ys = (0.155, 0.290, 0.425, 0.560)
        for i in range(3):
            for j in range(3):
                p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], 0.330, 0.344, slot="enamel",
                                    bev=0.0015, seg=1))
        p.add("body", c.box(cx - 0.120, cx + 0.120, 0.575, 0.600, 0.338, 0.356, slot="metal", bev=0.003, seg=1))
        # drain valve low under each door
        p.add("body", kit.cyl(0.018, 0.332, 0.370, (cx, 0.115), "z", 12, slot="metal", bev=0.001))
        p.add("body", c.box(cx - 0.055, cx + 0.055, 0.104, 0.126, 0.362, 0.376, slot="plastic", bev=0.003, seg=1))
    # the control strip along the front top edge: knobs, thermostat dials and pilot lamps
    p.add("body", c.box(-0.400, 0.400, 0.650, 0.800, 0.330, 0.362, slot="metal", bev=0.004))
    for cx in (-0.198, 0.198):
        knob = kit.lathe([(0.0, 0.032), (0.008, 0.034), (0.024, 0.027), (0.036, 0.020), (0.042, 0.0)],
                         (cx - 0.070, 0.725, 0.338), "z", 16, slot="plastic", bev=0)
        p.add("body", knob)
        p.add("body", kit.cyl(0.021, 0.362, 0.372, (cx + 0.020, 0.725), "z", 14, slot="enamel", bev=0.001))
        p.add("body", kit.cyl(0.010, 0.362, 0.372, (cx + 0.085, 0.725), "z", 10, slot="fabric", bev=0.001))
        p.add("body", c.box(cx - 0.120, cx + 0.120, 0.778, 0.788, 0.362, 0.366, slot="plastic", bev=0.0005, seg=1))


def well(p, cx):
    # rim strips round the well mouth, dark oil below them inside
    p.add("body", c.box(cx - 0.150, cx + 0.150, DECK, DECK + 0.010, -0.210, 0.250, slot="plastic", bev=0.001,
                        seg=1))
    for a, b in ((cx - 0.172, cx - 0.150), (cx + 0.150, cx + 0.172)):
        p.add("body", c.box(a, b, DECK, 0.845, -0.230, 0.270, slot="metal", bev=0.002, seg=1))
    for a, b in ((-0.230, -0.210), (0.250, 0.270)):
        p.add("body", c.box(cx - 0.150, cx + 0.150, DECK, 0.845, a, b, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(cx - 0.135, cx + 0.135, DECK - 0.012, DECK + 0.004, -0.190, 0.230, slot="fabric",
                        bev=0.001, seg=1))


def basket(p, cx):
    # wire basket resting in the well: the long handle reaching forward over the deck edge
    y0, y1, z0, z1 = 0.845, 0.925, -0.150, 0.170
    for dx in (-0.105, 0.105):           # bottom rails front to back, bars across them
        p.add("body", kit.cyl(0.0045, z0, z1, (cx + dx, y0), "z", 8, slot="metal", bev=0))
    for i in range(7):
        z = z0 + 0.040 + i * 0.040
        p.add("body", kit.cyl(0.0035, cx - 0.105, cx + 0.105, (y0, z), "x", 8, slot="metal", bev=0))
    for z in (z0, z1):                   # front and back wire faces
        for i in range(6):
            x = cx - 0.095 + i * 0.038
            p.add("body", kit.cyl(0.0032, y0, y1, (x, z), "y", 8, slot="metal", bev=0))
        p.add("body", kit.cyl(0.005, cx - 0.105, cx + 0.105, (y1, z), "x", 8, slot="metal", bev=0))
    for dx in (-0.105, 0.105):           # end faces
        p.add("body", kit.cyl(0.005, z0, z1, (cx + dx, y1), "z", 8, slot="metal", bev=0))
        for z in (z0 + 0.055, z0 + 0.110, z0 + 0.165, z0 + 0.220):
            p.add("body", kit.cyl(0.0032, y0, y1, (cx + dx, z), "y", 8, slot="metal", bev=0))
    # handle: two wires from the basket's front corners out over the deck to a black grip
    for dx in (-0.080, 0.080):
        pts = [(cx + dx, y1 - 0.010, z1), (cx + dx * 0.85, 0.900, 0.300), (cx + dx * 0.80, 0.905, 0.365)]
        p.add("body", c.tube(pts, 0.005, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.014, cx - 0.068, cx + 0.068, (0.905, 0.365), "x", 12, slot="plastic", bev=0.002))


def commercial_fryer():
    p = c.Prop("commercial_fryer", "commercial_fryer")
    body(p)
    for cx in (-0.198, 0.198):
        well(p, cx)
        basket(p, cx)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.72, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"commercial_fryer": commercial_fryer}
