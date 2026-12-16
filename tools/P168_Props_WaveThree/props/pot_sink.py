"""The three-compartment pot sink (S107 batch 57), not lootable: `pot_sink`. 2.10 x 1.24 x 0.72 m.

The dishwash room's stainless sink: three deep tubs between two drainboards on a frame of tube legs with a crossbar
shelf, a tall splashback, a swing gooseneck tap on a pillar between tubs and a lever drain handle in front of each tub;
the water-dark floor of each tub sits well below the rim."""
import common as c
from common import kit

W, H, D = 2.10, 1.24, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.90
RIM = 0.045


def frame(p):
    for x in (-1.0, -0.35, 0.35, 1.0):
        for z in (BACK + 0.06, FRONT - 0.06):
            p.add("body", kit.cyl(0.026, 0.0, TOP - 0.06, (x, z), "y", 10, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.036, 0.0, 0.012, (x, z), "y", 10, slot="plastic", bev=0.001))
    for z in (BACK + 0.06, FRONT - 0.06):                       # long rails and the lower shelf's tubes
        p.add("body", kit.cyl(0.014, -1.0, 1.0, (0.22, z), "x", 8, slot="metal", bev=0))
        p.add("body", kit.cyl(0.014, -1.0, 1.0, (TOP - 0.10, z), "x", 8, slot="metal", bev=0))
    p.add("body", c.box(-0.98, 0.98, 0.230, 0.245, BACK + 0.08, FRONT - 0.08, slot="metal", bev=0.003))


def top(p):
    # the deck round three tubs, then each tub's walls and its dark floor
    p.add("body", c.box(-HW, HW, TOP - 0.05, TOP, FRONT - 0.20, FRONT, slot="metal", bev=0.006))
    p.add("body", c.box(-HW, HW, TOP - 0.05, TOP, BACK, BACK + 0.14, slot="metal", bev=0.006))
    # drainboards at the ends (x -1.05..-0.62 and 0.62..1.05), tubs between
    for a, b in ((-1.05, -0.62), (0.62, 1.05)):
        p.add("body", c.box(a, b, TOP - 0.05, TOP, BACK + 0.14, FRONT - 0.20, slot="metal", bev=0.004))
        for i in range(5):                                              # the drainboard's ribs
            x = a + 0.05 + i * 0.08
            p.add("body", c.box(x - 0.012, x + 0.012, TOP, TOP + 0.003, BACK + 0.16, FRONT - 0.22, slot="metal",
                                bev=0, seg=1))
    xs = [-0.62, -0.207, 0.207, 0.62]
    for i in range(3):
        a, b = xs[i], xs[i + 1]
        w = b - a
        for x0, x1 in ((a, a + 0.006), (b - 0.006, b)):
            p.add("body", c.box(x0, x1, TOP - 0.34, TOP, BACK + 0.14, FRONT - 0.20, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(a, b, TOP - 0.34, TOP - 0.31, BACK + 0.14, FRONT - 0.20, slot="plastic", bev=0.001, seg=1))
        p.add("body", c.box(a + 0.006, b - 0.006, TOP - 0.34, TOP, BACK + 0.14, BACK + 0.146, slot="metal", bev=0.001,
                            seg=1))
        p.add("body", c.box(a + 0.006, b - 0.006, TOP - 0.34, TOP, FRONT - 0.206, FRONT - 0.20, slot="metal", bev=0.001,
                            seg=1))
        p.add("body", kit.cyl(0.030, TOP - 0.312, TOP - 0.308, ((a + b) / 2, (BACK + FRONT) / 2 - 0.03), "y", 14,
                              slot="metal", bev=0))


def splash(p):
    p.add("body", c.box(-HW, HW, TOP, 1.06, BACK, BACK + 0.024, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.018, -HW + 0.01, HW - 0.01, (1.06, BACK + 0.020), "x", 12, slot="metal", bev=0.001))
    # the pillar, the high gooseneck and the two lever handles
    for x in (-0.207, 0.207):
        p.add("body", kit.cyl(0.020, TOP, TOP + 0.34, (x, BACK + 0.06), "y", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.020, TOP + 0.06, 1.12, (0.0, BACK + 0.06), "y", 10, slot="metal", bev=0.001))
    p.add("body", c.tube([(0.0, 1.12, BACK + 0.06), (0.0, 1.17, BACK + 0.07), (0.0, 1.19, BACK + 0.12),
                          (0.0, 1.17, BACK + 0.19), (0.0, 1.10, BACK + 0.22)], 0.014, 8, closed=False, slot="metal"))
    for x in (-0.207, 0.207):
        p.add("body", kit.cyl(0.012, FRONT - 0.20 + 0.03, FRONT - 0.14, (x, TOP - 0.03), "z", 8, slot="metal", bev=0))
        p.add("body", kit.cyl(0.020, FRONT - 0.14, FRONT - 0.12, (x, TOP - 0.03), "z", 12, slot="plastic", bev=0))


def pot_sink():
    p = c.Prop("pot_sink", "pot_sink")
    frame(p)
    top(p)
    splash(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pot_sink": pot_sink}
