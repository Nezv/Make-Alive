"""The small worktop oven (S107 batch 11), lootable: `oven_closed` and `oven_open`. 0.60 x 0.60 x 0.55 m.

It sits on a worktop, so its origin is at its own bottom. A hollow enamel case on four feet, a dark liner with rack
guides and a wire rack, a control strip with three dials, and a door that folds down: its window has no glass, so the
casserole and the loaf show. Looted: the door down, the rack bare."""
import common as c
from common import kit

W, H, D = 0.60, 0.60, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.220                          # the case's front; the door stands before it
CX, CY0, CY1 = 0.255, 0.085, 0.435    # the cavity
HINGE = (0.0, 0.066, 0.234)
RACK_Y = 0.185


def case(p):
    for x in (-0.250, 0.250):
        for z in (-0.220, 0.170):
            p.add("body", kit.lathe([(0.0, 0.020), (0.022, 0.025), (0.027, 0.025)], (x, 0, z), "y", 12,
                                    slot="plastic", bev=0.001))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.270, s * HW))
        p.add("body", c.box(x0, x1, 0.025, H, BACK, FACE, slot="enamel", bev=0.008))
    p.add("body", c.box(-0.272, 0.272, 0.565, H - 0.001, BACK + 0.001, FACE - 0.001, slot="enamel", bev=0.004))
    p.add("body", c.box(-0.272, 0.272, 0.027, 0.062, BACK + 0.001, FACE - 0.001, slot="enamel", bev=0.004))
    p.add("body", c.box(-0.272, 0.272, 0.062, 0.567, BACK, BACK + 0.012, slot="enamel"))
    # the liner
    for s in (-1, 1):
        x0, x1 = sorted((s * CX, s * 0.271))
        p.add("body", c.box(x0, x1, 0.062, 0.455, BACK + 0.030, FACE - 0.002, slot="plastic"))
        for y in (RACK_Y - 0.016, 0.285):
            x0, x1 = sorted((s * (CX - 0.012), s * CX))
            p.add("body", c.box(x0, x1, y, y + 0.009, -0.215, 0.190, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-CX, CX, 0.061, CY0, BACK + 0.030, FACE - 0.003, slot="plastic"))
    p.add("body", c.box(-CX, CX, CY1, 0.455, BACK + 0.030, FACE - 0.003, slot="plastic"))
    p.add("body", c.box(-CX, CX, CY0, CY1, BACK + 0.012, BACK + 0.032, slot="plastic"))
    p.add("body", kit.lathe([(0.0, 0.062), (0.006, 0.058), (0.008, 0.020), (0.012, 0.016)],
                            (0.0, 0.265, BACK + 0.031), "z", 20, slot="metal", bev=0))
    # the control strip: three dials with their pointers, a clock window between
    p.add("body", c.box(-0.272, 0.272, 0.451, 0.568, FACE - 0.025, FACE + 0.004, slot="metal", bev=0.003))
    for x in (-0.185, -0.085, 0.185):
        p.add("body", kit.lathe([(0.0, 0.034), (0.005, 0.034), (0.006, 0.026), (0.026, 0.022), (0.030, 0.017)],
                                (x, 0.510, FACE + 0.003), "z", 16, slot="plastic", bev=0.001))
        p.add("body", c.box(x - 0.004, x + 0.004, 0.512, 0.531, FACE + 0.032, FACE + 0.037, slot="enamel", bev=0.001))
    p.add("body", c.box(0.000, 0.100, 0.488, 0.532, FACE + 0.003, FACE + 0.008, slot="plastic", bev=0.001))


def rack(p):
    y = RACK_Y
    for z in (-0.205, 0.180):
        p.add("body", c.box(-CX + 0.004, CX - 0.004, y - 0.007, y + 0.003, z, z + 0.010, slot="metal", bev=0.001, seg=1))
    for i in range(11):
        x = -0.240 + i * 0.048
        p.add("body", c.box(x - 0.0045, x + 0.0045, y - 0.001, y + 0.008, -0.205, 0.190, slot="metal", bev=0.001, seg=1))


def door(p):
    z0, z1 = FACE + 0.003, FACE + 0.026
    x, y0, y1 = 0.286, 0.066, 0.447
    wx, wy0, wy1 = 0.215, 0.120, 0.375
    for s in (-1, 1):
        a, b = sorted((s * wx, s * x))
        p.add("door", c.box(a, b, y0, y1, z0, z1, slot="enamel", bev=0.003))
    p.add("door", c.box(-wx, wx, y0, wy0, z0, z1 - 0.0005, slot="enamel", bev=0.002))
    p.add("door", c.box(-wx, wx, wy1, y1, z0, z1 - 0.0005, slot="enamel", bev=0.002))
    p.add("door", c.frame_loft(-wx - 0.014, wx + 0.014, wy0 - 0.014, wy1 + 0.014,
                               [(0.0, z1 - 0.002), (0.006, z1 + 0.006), (0.020, z1 + 0.006), (0.026, z1 - 0.008)],
                               slot="plastic"))
    for hx in (-0.185, 0.185):
        p.add("door", c.box(hx - 0.011, hx + 0.011, 0.401, 0.423, z1 - 0.002, FRONT - 0.008, slot="metal", bev=0.003))
    p.add("door", kit.cyl(0.011, -0.215, 0.215, (0.412, FRONT - 0.011), "x", 14, slot="metal", bev=0.002))


def goods(p):
    top = RACK_Y + 0.008
    # a lidded casserole
    at = (-0.105, top, 0.020)
    p.add("clutter", kit.lathe([(0.0, 0.082), (0.012, 0.098), (0.085, 0.108), (0.092, 0.114), (0.100, 0.112),
                                (0.118, 0.075), (0.128, 0.022), (0.140, 0.018), (0.146, 0.026), (0.154, 0.018)],
                               at, "y", 20, slot="enamel", bev=0.001))
    for s in (-1, 1):
        a, b = sorted((s * 0.100, s * 0.134))
        p.add("clutter", c.box(at[0] + a, at[0] + b, top + 0.068, top + 0.086, -0.012, 0.052, slot="enamel", bev=0.006))
    # a loaf in a tin
    p.add("clutter", c.box(0.030, 0.215, top, top + 0.060, -0.085, 0.120, slot="metal", bev=0.006))
    loaf = c.soft_box((0.165, 0.085, 0.185), 0.036, flat=(3, 1, 3), round_=3, slot="paper")
    loaf.move(0.1225, top + 0.080, 0.0175)
    p.add("clutter", loaf)


def oven(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"oven_{state}", "oven", state, f"oven_{other}", lootable=True)
    case(p)
    rack(p)
    door(p)
    p.hinge("door", HINGE, 1.56 if state == "open" else 0.0, axis="x")
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.41, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"oven_closed": lambda: oven("closed"), "oven_open": lambda: oven("open")}
