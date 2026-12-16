"""The rolling clothes rack (S107 batch 41), not lootable: `clothes_rack`. 1.50 x 1.70 x 0.57 m.

A chrome garment rail on castors: two uprights on wheeled feet with a top bar between them, shirts and a jacket
hanging from hangers along the bar, each with sleeves, so the row of clothes reads across the room. Free standing.

Garment outline (x, y) about x = cx: shoulders at sh, sleeves out to hw, hem at hem."""
import common as c
from common import kit

W, H, D = 1.50, 1.70, 0.57
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BAR_Y = 1.620


def frame(p):
    for sx in (-1, 1):
        x = sx * 0.680
        p.add("body", kit.cyl(0.016, 0.120, BAR_Y, (x, 0.0), "y", 14, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.015, -0.260, 0.260, (x, 0.075), "z", 12, slot="metal", bev=0.001))
        for sz in (-1, 1):              # the castors: a wheel on a stem under each foot end
            z = sz * 0.240
            p.add("body", c.box(x - 0.014, x + 0.014, 0.055, 0.085, z - 0.032, z + 0.032, slot="plastic",
                                bev=0.002, seg=1))
            p.add("body", kit.cyl(0.042, x - 0.016, x + 0.016, (0.042, z), "x", 16, slot="plastic", bev=0.002))
            p.add("body", kit.cyl(0.012, x - 0.020, x + 0.020, (0.042, z), "x", 10, slot="metal", bev=0))
    p.add("body", kit.cyl(0.016, -0.680, 0.680, (BAR_Y, 0.0), "x", 14, slot="metal", bev=0.001))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.021, sx * 0.680 - 0.006, sx * 0.680 + 0.006, (BAR_Y, 0.0), "x", 12,
                              slot="plastic", bev=0.001))


def garment(p, cx, hw, sh, hem, slot, z0):
    o = [(-hw, sh - 0.040), (-0.050, sh), (0.0, sh - 0.035), (0.050, sh), (hw, sh - 0.040),
         (hw, sh - 0.260), (0.145, sh - 0.300), (0.165, hem), (-0.165, hem), (-0.145, sh - 0.300),
         (-hw, sh - 0.260)]
    outline = [(cx + a, b) for a, b in o]
    p.add("body", kit.section(outline, z0 - 0.026, z0 + 0.026, slot=slot, bev=0.004, seg=1))
    # the hanger: a hook over the bar and the triangle hidden under the shoulders
    pts = [(cx - hw * 0.72, sh + 0.005, z0), (cx, sh + 0.055, z0), (cx + hw * 0.72, sh + 0.005, z0)]
    p.add("body", c.tube(pts, 0.005, 6, closed=False, slot="metal"))
    hook = [(cx, sh + 0.050, z0), (cx, BAR_Y + 0.012, z0), (cx + 0.028, BAR_Y + 0.016, z0)]
    p.add("body", c.tube(hook, 0.004, 6, closed=False, slot="metal"))


def clothes(p):
    garment(p, -0.480, 0.210, 1.480, 0.720, "fabric", -0.020)
    garment(p, -0.220, 0.200, 1.500, 0.800, "enamel", 0.025)
    garment(p, 0.040, 0.215, 1.465, 0.660, "fabric", -0.030)
    garment(p, 0.305, 0.200, 1.490, 0.760, "plastic", 0.020)
    garment(p, 0.530, 0.195, 1.505, 0.840, "fabric", -0.015)
    # a pair of shoes under the rail
    for dx in (-0.060, 0.055):
        s = c.soft_box((0.095, 0.075, 0.270), 0.028, flat=(2, 1, 4), round_=2, slot="plastic")
        p.add("body", s.move(-0.270 + dx, 0.048, 0.060))


def clothes_rack():
    p = c.Prop("clothes_rack", "clothes_rack")
    frame(p)
    clothes(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"clothes_rack": clothes_rack}
