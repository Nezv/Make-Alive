"""The floor deep fryer (S107 batch 41), not lootable: `deep_fryer`. 0.52 x 1.07 x 0.76 m.

A commercial twin-tank fryer against the kitchen wall: a stainless body on legs with a tall backguard, a
control panel with two knobs and indicator lamps over a door with a drain valve, and two wire baskets resting
in the tanks, their handles leaning back on the backguard. The oil sits dark in each tank under its rim."""
import common as c
from common import kit

W, H, D = 0.52, 1.07, 0.76
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.800


def body(p):
    p.add("body", c.box(-0.250, 0.250, 0.100, 0.780, -0.320, 0.300, slot="enamel", bev=0.006))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.200, sz * 0.250
            p.add("body", kit.cyl(0.020, 0.012, 0.105, (x, z), "y", 12, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.034, 0.0, 0.014, (x, z), "y", 14, slot="plastic", bev=0.002))
    # the backguard, with a rolled top edge
    p.add("body", c.box(-0.250, 0.250, 0.780, 0.935, BACK, -0.280, slot="metal", bev=0.005))
    p.add("body", kit.cyl(0.015, -0.250, 0.250, (0.942, -0.325), "x", 12, slot="metal", bev=0.001))
    # the deck plate the tanks sit in
    p.add("body", c.box(-HW, HW, 0.775, DECK, BACK, 0.320, slot="metal", bev=0.004))
    # the control panel, proud of the front face
    p.add("body", c.box(-0.240, 0.240, 0.520, 0.775, 0.300, 0.335, slot="metal", bev=0.005))
    for sx in (-1, 1):
        x = sx * 0.115
        knob = kit.lathe([(0.0, 0.030), (0.006, 0.032), (0.020, 0.026), (0.032, 0.020), (0.038, 0.0)],
                         (x, 0.640, 0.335), "z", 16, slot="plastic", bev=0)
        p.add("body", knob)
        p.add("body", kit.cyl(0.011, 0.335, 0.342, (x, 0.720), "z", 12, slot="enamel", bev=0.001))
        p.add("body", c.box(x - 0.003, x + 0.003, 0.714, 0.726, 0.342, 0.345, slot="plastic", bev=0))
    # the door below the panel, its handle and the drain valve under it
    p.add("body", c.box(-0.220, 0.220, 0.170, 0.500, 0.300, 0.320, slot="enamel", bev=0.005))
    p.add("body", kit.cyl(0.013, -0.160, 0.160, (0.460, 0.345), "x", 12, slot="metal", bev=0.001))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.009, 0.320, 0.345, (sx * 0.160, 0.460), "z", 10, slot="metal", bev=0))
    p.add("body", kit.cyl(0.020, 0.310, 0.360, (0.0, 0.210), "z", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-0.065, 0.065, 0.198, 0.212, 0.352, 0.366, slot="plastic", bev=0.003, seg=1))


def tank(p, cx):
    # rim strips round the well, the dark oil below their top inside them
    p.add("body", c.box(cx - 0.088, cx + 0.088, DECK, DECK + 0.012, -0.170, 0.190, slot="plastic", bev=0.001,
                        seg=1))
    for a, b in ((cx - 0.110, cx - 0.088), (cx + 0.088, cx + 0.110)):
        p.add("body", c.box(a, b, DECK, 0.832, -0.190, 0.210, slot="metal", bev=0.002, seg=1))
    for a, b in ((-0.190, -0.170), (0.190, 0.210)):
        p.add("body", c.box(cx - 0.110, cx + 0.110, DECK, 0.832, a, b, slot="metal", bev=0.002, seg=1))


def basket(p, cx):
    y0, y1, z0, z1 = 0.836, 0.930, -0.120, 0.145
    for dx in (-0.070, 0.070):          # bottom rails front to back, and the bars across them
        p.add("body", kit.cyl(0.004, z0, z1, (cx + dx, y0), "z", 8, slot="metal", bev=0))
    for i in range(6):
        z = z0 + 0.045 + i * 0.045
        p.add("body", kit.cyl(0.0035, cx - 0.070, cx + 0.070, (y0, z), "x", 8, slot="metal", bev=0))
    for z in (z0, z1):                  # the front and back wire faces
        for i in range(5):
            x = cx - 0.064 + i * 0.032
            p.add("body", kit.cyl(0.0032, y0, y1, (x, z), "y", 8, slot="metal", bev=0))
        p.add("body", kit.cyl(0.0045, cx - 0.070, cx + 0.070, (y1, z), "x", 8, slot="metal", bev=0))
    for dx in (-0.070, 0.070):          # the end faces
        p.add("body", kit.cyl(0.0045, z0, z1, (cx + dx, y1), "z", 8, slot="metal", bev=0))
        for z in (z0 + 0.066, z0 + 0.132, z0 + 0.198):
            p.add("body", kit.cyl(0.0032, y0, y1, (cx + dx, z), "y", 8, slot="metal", bev=0))
    # the handle: two wires rising back from the basket's rear corners to a grip leaning on the backguard
    for dx in (-0.055, 0.055):
        pts = [(cx + dx, y1, z0), (cx + dx * 0.7, 1.000, -0.185), (cx + dx * 0.45, 1.048, -0.235)]
        p.add("body", c.tube(pts, 0.005, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.013, cx - 0.042, cx + 0.042, (1.048, -0.235), "x", 12, slot="plastic", bev=0.002))


def deep_fryer():
    p = c.Prop("deep_fryer", "deep_fryer")
    body(p)
    for cx in (-0.125, 0.125):
        tank(p, cx)
        basket(p, cx)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.64, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"deep_fryer": deep_fryer}
