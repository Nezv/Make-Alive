"""The lead-apron rack (S107 batch 36), not lootable: `lead_apron_rack`. 1.00 x 1.72 x 0.57 m.

Free standing in the imaging room: a mobile stand on castors, two uprights joined by a top bar, and two
lead aprons hanging from shoulder hangers on that bar. Each apron is a flat panel with a dipped neck,
widening to the shoulders then hanging straight, a waist strap across its front and a skirt pocket."""
import math

import common as c
from common import kit

W, H, D = 1.00, 1.72, 0.57
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP_BAR = 1.60


def castor(p, x, z, swing):
    r, trail = 0.048, 0.016
    wz = z - trail
    parts = [kit.cyl(r, x - 0.016, x + 0.016, (r, wz), "x", 14, slot="plastic", bev=0.002),
             kit.cyl(0.009, x - 0.026, x + 0.026, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.026, x + 0.026, 0.058, 0.102, wz - 0.013, wz - 0.009, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.026, x + 0.026, 0.058, 0.102, wz + 0.009, wz + 0.013, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.014, 0.100, 0.122, (x, z), "y", 10, slot="metal", bev=0.001))


def stand(p):
    # two feet running front-to-back, each on a castor at both ends, joined by a low cross bar
    for sx in (-1, 1):
        x = sx * 0.430
        p.add("body", c.box(x - 0.035, x + 0.035, 0.115, 0.155, -0.250, 0.250, slot="metal", bev=0.006))
        for sz in (-1, 1):
            castor(p, x, sz * 0.215, sz * 0.18 + sx * 0.12)
        # the upright, screwed to the foot, with a cap on top of the top bar's end
        p.add("body", kit.cyl(0.021, 0.150, TOP_BAR, (x, 0.0), "y", 14, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.024, 0.150, 0.210, (x, 0.0), "y", 14, slot="plastic", bev=0.001))
        p.add("body", kit.lathe([(TOP_BAR - 0.004, 0.026), (TOP_BAR + 0.008, 0.020), (TOP_BAR + 0.016, 0.0)],
                                (x, 0, 0.0), "y", 14, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.015, -0.430, 0.430, (0.240, 0.0), "x", 12, slot="metal", bev=0.001))
    # the top hanging bar, with a stop collar at each end
    p.add("body", kit.cyl(0.017, -0.455, 0.455, (TOP_BAR, 0.0), "x", 14, slot="metal", bev=0.001))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.024, sx * 0.440, sx * 0.455, (TOP_BAR, 0.0), "x", 14, slot="plastic", bev=0.001))


def hanger(p, cx):
    # a shoulder hanger: a hook over the top bar, a stem, and two sloping arms to a cross bar under the apron's shoulders
    p.add("body", kit.cyl(0.008, -0.045, 0.045, (cx, TOP_BAR + 0.035), "z", 8, slot="metal", bev=0))
    p.add("body", c.tube([(cx, TOP_BAR + 0.035, -0.040), (cx, TOP_BAR + 0.010, -0.018),
                          (cx, TOP_BAR - 0.045, 0.018)], 0.007, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.009, TOP_BAR - 0.120, TOP_BAR - 0.035, (cx, 0.018), "y", 10, slot="metal", bev=0.001))
    for s in (-1, 1):
        p.add("body", c.tube([(cx, TOP_BAR - 0.115, 0.018), (cx + s * 0.185, TOP_BAR - 0.165, 0.018)],
                             0.008, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.009, cx - 0.190, cx + 0.190, (TOP_BAR - 0.165, 0.018), "x", 10, slot="metal", bev=0.001))


def apron(p, cx, slot="fabric"):
    # the panel: dipped neck between the shoulders, widening out, then straight down to a square hem
    pts = [(cx - 0.075, 1.475), (cx, 1.430), (cx + 0.075, 1.475),
           (cx + 0.185, 1.420), (cx + 0.225, 1.150), (cx + 0.225, 0.520),
           (cx - 0.225, 0.520), (cx - 0.225, 1.150), (cx - 0.185, 1.420)]
    # the panel hangs 35 mm in front of the uprights' plane, clear of their cylinders at its outer edges
    body = kit.section(pts, 0.039, 0.069, slot=slot, bev=0.004, seg=2)
    p.add("body", body)
    # the thyroid collar: a smaller panel across the neck, standing a touch proud of the front face
    collar = [(cx - 0.115, 1.470), (cx + 0.115, 1.470), (cx + 0.135, 1.345), (cx - 0.135, 1.345)]
    p.add("body", kit.section(collar, 0.069, 0.081, slot="plastic", bev=0.003, seg=1))
    # a horizontal seam across the chest and the waist strap with its buckle on the right
    p.add("body", c.box(cx - 0.205, cx + 0.205, 1.205, 1.225, 0.069, 0.075, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(cx - 0.200, cx + 0.200, 0.955, 0.995, 0.069, 0.083, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(cx + 0.120, cx + 0.190, 0.960, 0.990, 0.083, 0.093, slot="metal", bev=0.002, seg=1))
    # the strap's free tail hanging from the buckle down the front
    p.add("body", c.box(cx + 0.145, cx + 0.175, 0.780, 0.965, 0.075, 0.087, slot="plastic", bev=0.002, seg=1))
    # the skirt pocket, low on the front, open at the top
    p.add("body", c.box(cx - 0.110, cx + 0.110, 0.625, 0.635, 0.069, 0.107, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(cx - 0.110, cx + 0.110, 0.635, 0.795, 0.097, 0.107, slot=slot, bev=0.003, seg=1))
    for sx0, sx1 in ((cx - 0.120, cx - 0.100), (cx + 0.100, cx + 0.120)):
        p.add("body", c.box(sx0, sx1, 0.625, 0.795, 0.069, 0.107, slot=slot, bev=0.002, seg=1))
    hanger(p, cx)


def lead_apron_rack():
    p = c.Prop("lead_apron_rack", "lead_apron_rack")
    stand(p)
    apron(p, -0.235, slot="fabric")
    apron(p, 0.235, slot="fabric")
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.235, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"lead_apron_rack": lead_apron_rack}
