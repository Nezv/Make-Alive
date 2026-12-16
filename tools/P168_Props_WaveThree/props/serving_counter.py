"""The serving counter (S107 batch 44), not lootable: `serving_counter`. 2.40 x 1.37 x 0.78 m (tray rail included).

Free standing as the serving line of the military mess hall and the school
canteen, customers at the front (+z): a panelled cabinet base under a
stainless top with three inset bain-marie pans, a raised rear shelf with
plate stacks and heat lamps under it, an angled sneeze screen along the
front of the top, and a tubular tray slide on brackets along the front edge.
The hot wells, screen and shelf set it apart from the plain
`reception_counter` and the till of the `checkout_counter`."""
import math

import common as c
from common import kit

W, H, D = 2.40, 1.37, 0.78
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.900                       # the worktop's top face
WELLS = ((-0.780, -0.340), (-0.220, 0.220), (0.340, 0.780))   # bain-marie pans along x
SCREEN_Z = 0.180                  # the sneeze screen's foot line on the top


def base(p):
    p.add("body", c.box(-HW + 0.080, HW - 0.080, 0.0, 0.090, BACK + 0.060, FRONT - 0.140,
                        slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-HW + 0.030, HW - 0.030, 0.090, 0.850, BACK + 0.020, FRONT - 0.090,
                        slot="metal", bev=0.005, seg=1))
    # three panelled doors on the front, handles at their tops
    for cx in (-0.760, 0.0, 0.760):
        x0, x1 = cx - 0.340, cx + 0.340
        p.add("body", c.box(x0, x1, 0.170, 0.800, FRONT - 0.090, FRONT - 0.072,
                            slot="fabric", bev=0.002, seg=1))
        p.add("body", c.frame_loft(x0 + 0.055, x1 - 0.055, 0.230, 0.740,
                                   [(0.0, FRONT - 0.074), (0.006, FRONT - 0.060),
                                    (0.028, FRONT - 0.060), (0.034, FRONT - 0.074)],
                                   slot="fabric", cap=True, bev=0.001))
        p.add("body", kit.cyl(0.009, cx - 0.070, cx + 0.070, (0.745, FRONT - 0.055), "x", 10,
                              slot="metal", bev=0.001))
        for dx in (-0.055, 0.055):
            p.add("body", kit.cyl(0.008, FRONT - 0.072, FRONT - 0.052, (cx + dx, 0.745), "z", 10,
                                  slot="metal", bev=0.001))
    # vent slots low on the front between the doors, and end panels
    for cx in (-0.380, 0.380):
        for i in range(3):
            y = 0.200 + i * 0.045
            p.add("body", c.box(cx - 0.060, cx + 0.060, y, y + 0.016, FRONT - 0.091, FRONT - 0.086,
                                slot="plastic", bev=0, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.030), s * (HW - 0.012)))
        p.add("body", c.box(x0, x1, 0.220, 0.760, BACK + 0.120, FRONT - 0.180, slot="fabric",
                            bev=0.002, seg=1))


def top(p):
    y0, y1 = TOP - 0.050, TOP
    # the stainless deck in strips round the three wells, tiled where the screen feet stand
    p.add("body", c.box(-HW, HW, y0, y1, BACK, -0.300, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, y0, y1, 0.300, FRONT - 0.030, slot="metal", bev=0.004, seg=1))
    edges = [-HW] + [v for w0, w1 in WELLS for v in (w0, w1)] + [HW]
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a < 0.010:
            continue
        p.add("body", c.box(a, b, y0, y1, -0.300, 0.300, slot="metal", bev=0.003, seg=1))
    # the wells: dark rims with enamel pans inside, two lidded, one open with a ladle
    for k, (wx0, wx1) in enumerate(WELLS):
        wz0, wz1 = -0.240, 0.240
        p.add("body", c.box(wx0 - 0.018, wx1 + 0.018, y0 + 0.010, y1 + 0.002, wz0 - 0.018, wz1 + 0.018,
                            slot="plastic", bev=0.001, seg=1))
        p.add("body", c.box(wx0, wx1, y0 - 0.060, y1 - 0.014, wz0, wz1, slot="enamel",
                            bev=0.002, seg=1))
        if k == 1:
            p.add("body", c.box(wx0 + 0.030, wx1 - 0.030, y0 - 0.030, y1 - 0.008, wz0 + 0.030, wz1 - 0.030,
                                slot="fabric", bev=0.002, seg=1))
            ladle = kit.cyl(0.007, y1 - 0.030, y1 + 0.170, (wx0 + 0.120, -0.040), "y", 10,
                            slot="metal", bev=0.001)
            p.add("body", ladle.rot("Z", -0.38, (wx0 + 0.120, y1 - 0.030, -0.040)))
            p.add("body", kit.lathe([(y1 - 0.045, 0.038), (y1 - 0.030, 0.042), (y1 - 0.018, 0.030)],
                                    (wx0 + 0.120, 0, -0.040), "y", 14, slot="metal", bev=0))
        else:
            p.add("body", c.box(wx0 + 0.015, wx1 - 0.015, y1 - 0.006, y1 + 0.004, wz0 + 0.015, wz1 - 0.015,
                                slot="metal", bev=0.002, seg=1))
            p.add("body", kit.cyl(0.009, y1 + 0.002, y1 + 0.030, ((wx0 + wx1) / 2, 0.0), "y", 10,
                                  slot="plastic", bev=0.001))
    # the tray slide: a tube along the front edge on four brackets
    for x in (-1.000, -0.350, 0.350, 1.000):
        p.add("body", kit.cyl(0.010, FRONT - 0.110, FRONT - 0.030, (x, TOP - 0.040), "z", 10,
                              slot="metal", bev=0.001))
        p.add("body", c.box(x - 0.013, x + 0.013, TOP - 0.085, TOP - 0.020, FRONT - 0.045, FRONT - 0.028,
                            slot="metal", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.014, -HW + 0.060, HW - 0.060, (TOP - 0.028, FRONT - 0.022), "x", 12,
                          slot="metal", bev=0.001))


def shelf_and_screen(p):
    # the raised rear shelf on end posts, its underside carrying three heat lamps
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.075), s * (HW - 0.030)))
        p.add("body", c.box(x0, x1, TOP, 1.210, BACK + 0.030, BACK + 0.250, slot="metal",
                            bev=0.002, seg=1))
    for i in range(4):
        x = -HW + 0.060 + i * (W - 0.120) / 4
        p.add("body", c.box(x, x + (W - 0.120) / 4, 1.210, 1.245, BACK + 0.020, BACK + 0.260,
                            slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 1.245, 1.270, BACK + 0.020, -0.310,
                        slot="enamel", bev=0.001, seg=1))
    for cx in (-0.560, 0.0, 0.560):
        p.add("body", kit.cyl(0.012, 1.150, 1.212, (cx, -0.205), "y", 10, slot="metal", bev=0.001))
        p.add("body", kit.lathe([(1.085, 0.085), (1.120, 0.070), (1.150, 0.030)], (cx, 0, -0.205), "y",
                                18, slot="enamel", bev=0))
        p.add("body", kit.cyl(0.042, 1.082, 1.095, (cx, -0.205), "y", 16, slot="enamel", bev=0.001))
    # plate stacks and a tray stack on the shelf
    for cx, n in ((-0.820, 5), (0.820, 4)):
        for i in range(n):
            p.add("body", kit.lathe([(1.270 + i * 0.018, 0.115), (1.282 + i * 0.018, 0.128),
                                     (1.288 + i * 0.018, 0.130)], (cx, 0, -0.250), "y", 20,
                                    slot="enamel", bev=0))
    for i in range(4):
        p.add("body", c.box(-0.160, 0.160, 1.270 + i * 0.022, 1.284 + i * 0.022, -0.330, -0.170,
                            slot="fabric", bev=0.002, seg=1))
    # the sneeze screen: an angled glazed panel along the front of the top, metal-framed
    tilt = math.radians(18)
    panel = c.box(-HW + 0.060, HW - 0.060, TOP + 0.020, TOP + 0.330, SCREEN_Z - 0.006, SCREEN_Z + 0.006,
                  slot="enamel", bev=0.001, seg=1)
    p.add("body", panel.rot("X", tilt, (0.0, TOP + 0.020, SCREEN_Z)))
    for x in (-HW + 0.060, -0.400, 0.400, HW - 0.075):
        post = c.box(x, x + 0.028, TOP, TOP + 0.320, SCREEN_Z - 0.012, SCREEN_Z + 0.010,
                     slot="metal", bev=0.001, seg=1)
        p.add("body", post.rot("X", tilt, (x + 0.014, TOP, SCREEN_Z)))
    rail_y, rail_z = TOP + 0.020 + 0.310 * math.cos(tilt), SCREEN_Z + 0.310 * math.sin(tilt)
    p.add("body", kit.cyl(0.013, -HW + 0.060, HW - 0.048, (rail_y, rail_z), "x", 12, slot="metal",
                          bev=0.001))
    # serving tongs and a stack of cutlery pots on the deck in front of the screen
    for i, x in enumerate((-0.980, 0.980)):
        p.add("body", kit.cyl(0.045, TOP, TOP + 0.110, (x, 0.090), "y", 16, slot="metal", bev=0.001))
        for k in range(3):
            stem = kit.cyl(0.005, TOP + 0.050, TOP + 0.190, (x - 0.018 + k * 0.018, 0.090 + (k % 2) * 0.012),
                           "y", 8, slot="enamel", bev=0)
            p.add("body", stem.rot("Z", (k - 1) * 0.10, (x - 0.018 + k * 0.018, TOP + 0.050,
                                                        0.090 + (k % 2) * 0.012)))


def serving_counter():
    p = c.Prop("serving_counter", "serving_counter")
    base(p)
    top(p)
    shelf_and_screen(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"serving_counter": serving_counter}
