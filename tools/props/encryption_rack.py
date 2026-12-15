"""The encryption rack (S107 batch 41), not lootable: `encryption_rack`. 0.62 x 1.90 x 0.62 m.

A floor-standing communications rack in the radio room: corner-post frame on a plinth with a top cap, side
and back panels with vent slots, and a stack of equipment units between the posts, each with a front panel
carrying vent slots, a control knob, a row of indicator lamps and, on some, a numbered dial. Cable looms run
down both front corners."""
import common as c
from common import kit

W, H, D = 0.62, 1.90, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
UNITS = (0.220, 0.130, 0.220, 0.130, 0.250, 0.130, 0.220, 0.175, 0.130, 0.075)


def frame(p):
    p.add("body", c.box(-HW, HW, 0.0, 0.060, BACK, FRONT, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.300, 0.300, 1.840, H, -0.300, 0.300, slot="metal", bev=0.005))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.265, sz * 0.265
            p.add("body", c.box(x - 0.023, x + 0.023, 0.060, 1.840, z - 0.023, z + 0.023, slot="metal", bev=0.003,
                                seg=1))
        # the side panel between the posts, vent slots on its outer face
        xa, xb = sorted((sx * 0.262, sx * 0.288))
        p.add("body", c.box(xa, xb, 0.060, 1.840, -0.240, 0.240, slot="metal", bev=0.002, seg=1))
        xo = sx * 0.288
        for k in range(6):
            y = 0.300 + k * 0.090
            p.add("body", c.box(min(xo, xo + sx * 0.005), max(xo, xo + sx * 0.005), y, y + 0.018, -0.150, 0.150,
                                slot="plastic", bev=0, seg=1))
    p.add("body", c.box(-0.262, 0.262, 0.060, 1.840, -0.288, -0.262, slot="metal", bev=0.002, seg=1))
    # top vent slots across the cap's front edge
    for x in (-0.180, -0.060, 0.060, 0.180):
        p.add("body", c.box(x - 0.040, x + 0.040, 1.850, 1.858, 0.210, 0.290, slot="plastic", bev=0, seg=1))


def unit(p, y0, h, i):
    y1 = y0 + h
    p.add("body", c.box(-0.240, 0.240, y0 + 0.004, y1 - 0.004, -0.240, 0.200, slot="plastic", bev=0.002, seg=1))
    slot = ("metal", "enamel", "plastic")[i % 3]
    p.add("body", c.box(-0.240, 0.240, y0 + 0.006, y1 - 0.006, 0.200, 0.245, slot=slot, bev=0.003, seg=1))
    yc = (y0 + y1) / 2
    # vent slots at the left of the panel
    n = max(2, int(h / 0.050))
    for k in range(n):
        y = y0 + 0.025 + k * (h - 0.050) / max(1, n - 1) if n > 1 else yc
        p.add("body", c.box(-0.205, -0.085, y - 0.006, y + 0.006, 0.245, 0.250, slot="plastic", bev=0, seg=1))
    # the control knob
    p.add("body", kit.lathe([(0.0, 0.021), (0.006, 0.022), (0.020, 0.017), (0.030, 0.0)], (-0.020, yc, 0.245),
                            "z", 14, slot="plastic", bev=0))
    # a row of indicator lamps at the right
    for k in range(4):
        x = 0.085 + k * 0.038
        p.add("body", kit.cyl(0.0075, 0.245, 0.252, (x, yc + 0.018), "z", 12,
                              slot="enamel" if (i + k) % 3 else "plastic", bev=0))
    if i % 3 == 1:
        # a dial with its needle, right of the knob
        p.add("body", kit.cyl(0.029, 0.245, 0.254, (0.150, yc - 0.030), "z", 20, slot="paper", bev=0.001))
        needle = c.box(0.148, 0.152, yc - 0.030, yc - 0.004, 0.254, 0.257, slot="plastic", bev=0)
        p.add("body", needle.rot("Z", 0.6, (0.150, yc - 0.030, 0.254)))
        p.add("body", kit.cyl(0.006, 0.254, 0.260, (0.150, yc - 0.030), "z", 10, slot="plastic", bev=0))


def encryption_rack():
    p = c.Prop("encryption_rack", "encryption_rack")
    frame(p)
    y = 0.070
    for i, h in enumerate(UNITS):
        unit(p, y, h, i)
        y += h + 0.006
    for sx in (-1, 1):                  # the cable looms down the front corners
        p.add("body", c.tube([(sx * 0.255, 0.120, 0.220), (sx * 0.255, 0.950, 0.220),
                              (sx * 0.255, 1.780, 0.220)], 0.013, 10, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"encryption_rack": encryption_rack}
