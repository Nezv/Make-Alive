"""The laboratory bench (S107 batch 47), not lootable: `lab_bench`. 1.80 x 1.06 x 0.80 m.

The school science lab's work bench, against the wall and flat backed: a thick dark worktop overhanging a
cabinet front of two cupboards and a bank of three drawers between them, on a recessed kick, with a rear
upstand carrying a service trunking strip and its outlets along the back of the top. Heavier and taller than
a `desk`, and its top is bare - the sink is the separate `lab_sink`."""
import common as c
from common import kit

W, H, D = 1.80, 1.06, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.920                        # the worktop's top face
FACE = 0.335                       # the carcass front; the cupboard and drawer fronts stand proud of it


def carcass(p):
    # recessed kick and end panels full depth, so the bench's ends read solid from the side
    p.add("body", c.box(-0.820, 0.820, 0.0, 0.100, BACK + 0.050, FRONT - 0.140, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.045), s * HW))
        p.add("body", c.box(x0, x1, 0.100, 0.880, BACK, FRONT - 0.020, slot="enamel", bev=0.004, seg=2))
        p.add("body", c.box(x0, x1, 0.300, 0.680, BACK + 0.120, FRONT - 0.120, slot="fabric", bev=0.002,
                            seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.100, 0.880, BACK, BACK + 0.018, slot="enamel", bev=0.002,
                        seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.100, 0.880, FACE - 0.020, FACE, slot="fabric", bev=0.001,
                        seg=1))
    # dividers between the three front units
    for x in (-0.285, 0.285):
        p.add("body", c.box(x - 0.012, x + 0.012, 0.100, 0.880, BACK + 0.018, FACE, slot="enamel", bev=0.001,
                            seg=1))


def fronts(p):
    # the two cupboards: a door each (the right one over a drawer), inset fields and bar pulls
    for cx, drawer in ((-0.575, False), (0.575, True)):
        dy1 = 0.610 if drawer else 0.815
        p.add("body", c.box(cx - 0.265, cx + 0.265, 0.135, dy1, FACE - 0.002, FACE + 0.022, slot="enamel",
                            bev=0.004, seg=2))
        p.add("body", c.box(cx - 0.215, cx + 0.215, 0.190, dy1 - 0.055, FACE + 0.021, FACE + 0.026,
                            slot="fabric", bev=0.001, seg=1))
        x = cx + (0.215 if cx < 0 else -0.215)
        p.add("body", kit.cyl(0.009, FACE + 0.020, FACE + 0.048, (x, dy1 - 0.075), "z", 10, slot="metal",
                              bev=0.001))
        p.add("body", kit.cyl(0.011, dy1 - 0.155, dy1 - 0.030, (x, FACE + 0.050), "y", 12, slot="metal",
                              bev=0.001))
        if drawer:
            p.add("body", c.box(cx - 0.265, cx + 0.265, 0.640, 0.815, FACE - 0.002, FACE + 0.022,
                                slot="enamel", bev=0.004, seg=2))
            p.add("body", kit.cyl(0.011, cx - 0.150, cx + 0.150, (0.730, FACE + 0.046), "x", 12,
                                  slot="metal", bev=0.001))
            for x in (cx - 0.150, cx + 0.150):
                p.add("body", kit.cyl(0.008, FACE + 0.020, FACE + 0.047, (x, 0.730), "z", 10, slot="metal",
                                      bev=0.001))
    # the centre bank: three drawers with the same bar pulls, the gaps between them shadow lines
    for i, (y0, y1) in enumerate(((0.135, 0.350), (0.365, 0.575), (0.590, 0.815))):
        p.add("body", c.box(-0.260, 0.260, y0, y1, FACE - 0.002, FACE + 0.022, slot="enamel", bev=0.004,
                            seg=2))
        p.add("body", kit.cyl(0.011, -0.150, 0.150, ((y0 + y1) / 2, FACE + 0.046), "x", 12, slot="metal",
                              bev=0.001))
        for x in (-0.150, 0.150):
            p.add("body", kit.cyl(0.008, FACE + 0.020, FACE + 0.047, (x, (y0 + y1) / 2), "z", 10,
                                  slot="metal", bev=0.001))
    # hinge knuckles down the cupboard doors' outer edges
    for s in (-1, 1):
        for y in (0.240, 0.500):
            p.add("body", kit.lathe([(-0.034, 0.011), (0.034, 0.011)], (s * 0.842, y, FACE + 0.010), "y",
                                    10, slot="metal", bev=0))


def top(p):
    # the thick dark worktop, overhanging front and ends, with a shadow strip under its front edge
    p.add("body", c.box(-HW, HW, TOP - 0.045, TOP, BACK, FRONT, slot="plastic", bev=0.006, seg=2))
    p.add("body", c.box(-0.860, 0.860, TOP - 0.075, TOP - 0.045, FRONT - 0.060, FRONT - 0.015,
                        slot="fabric", bev=0.002, seg=1))
    # the rear upstand the length of the bench, flat backed, and the service trunking on its front face
    p.add("body", c.box(-HW, HW, TOP, H, BACK, BACK + 0.045, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-0.800, 0.800, TOP + 0.012, TOP + 0.048, BACK + 0.043, BACK + 0.068, slot="metal",
                        bev=0.002, seg=1))
    for x in (-0.650, -0.450, -0.250, 0.250, 0.450, 0.650):
        p.add("body", kit.cyl(0.013, BACK + 0.066, BACK + 0.082, (x, TOP + 0.030), "z", 12, slot="plastic",
                              bev=0.001))
    # two small bench taps on the trunking's top face at the centre, their spouts over the back of the top
    for sx in (-1, 1):
        x = sx * 0.090
        p.add("body", kit.cyl(0.012, TOP + 0.045, TOP + 0.085, (x, BACK + 0.055), "y", 10, slot="metal",
                              bev=0.001))
        p.add("body", c.tube([(x, TOP + 0.082, BACK + 0.055), (x, TOP + 0.130, BACK + 0.070),
                              (x, TOP + 0.125, BACK + 0.120)], 0.009, 8, closed=False, slot="metal"))
        p.add("body", kit.cyl(0.007, x - 0.028, x + 0.028, (TOP + 0.085, BACK + 0.055), "x", 8, slot="metal",
                              bev=0.001))


def lab_bench():
    p = c.Prop("lab_bench", "lab_bench")
    carcass(p)
    fronts(p)
    top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"lab_bench": lab_bench}
