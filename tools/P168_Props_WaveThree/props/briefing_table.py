"""The briefing table (S107 batch 40), not lootable: `briefing_table`. 2.40 x 0.80 x 1.10 m (with the notebook on top).

Free standing in the middle of the military briefing room, its long side to the front: a wide rectangular top with
a dark edge band and cable grommets, slab panel legs at the ends joined by a stretcher modesty panel set back from
the front edge, and adjustable feet. The panel legs and the wide top set it apart from the dining table the room
uses today and from the narrower workbench."""
import common as c
from common import kit

W, H, D = 2.40, 0.777, 1.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.740                       # the underside of the top
TL = TOP + 0.035                  # the top face


def briefing_table():
    p = c.Prop("briefing_table", "briefing_table")
    # slab panel legs at the ends, feet pads, and the modesty panel set back between them
    for s in (-1, 1):
        x0, x1 = sorted((s * 1.120, s * 1.045))
        p.add("body", c.box(x0, x1, 0.035, TOP, -0.470, 0.470, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(x0 - 0.010, x1 + 0.010, 0.0, 0.038, -0.490, 0.490, slot="plastic", bev=0.003, seg=1))
        for z in (-0.420, 0.420):
            p.add("body", kit.cyl(0.020, 0.0, 0.020, (s * 1.082, z), "y", 10, slot="plastic", bev=0.001))
        # a vertical groove strip on the outer face of each leg panel
        gx0, gx1 = sorted((s * 1.120, s * 1.126))
        p.add("body", c.box(gx0, gx1, 0.120, TOP - 0.060, -0.018, 0.018, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-1.045, 1.045, 0.180, TOP - 0.020, -0.470, -0.430, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-1.045, 1.045, 0.120, 0.180, -0.470, -0.430, slot="plastic", bev=0.001, seg=1))
    # a long cable tray under the top, front of the modesty panel
    p.add("body", c.box(-0.900, 0.900, TOP - 0.085, TOP - 0.060, 0.180, 0.320, slot="plastic", bev=0.003, seg=1))
    for x in (-0.800, 0.0, 0.800):
        p.add("body", c.box(x - 0.015, x + 0.015, TOP - 0.060, TOP, 0.240, 0.260, slot="metal", bev=0.001, seg=1))
    # the top: a wood slab with a dark edge band all round and a lighter centre field
    p.add("body", c.box(-HW, HW, TOP, TL, BACK, FRONT, slot="wood", bev=0.004, seg=2))
    p.add("body", c.box(-HW + 0.030, HW - 0.030, TL - 0.004, TL, BACK + 0.030, FRONT - 0.030, slot="enamel",
                        bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.022), s * HW))
        p.add("body", c.box(x0, x1, TOP + 0.004, TL - 0.002, BACK, FRONT, slot="plastic", bev=0.001, seg=1))
    for sz in (-1, 1):
        z0, z1 = (BACK, BACK + 0.022) if sz < 0 else (FRONT - 0.022, FRONT)
        p.add("body", c.box(-HW, HW, TOP + 0.004, TL - 0.002, z0, z1, slot="plastic", bev=0.001, seg=1))
    # cable grommets: dark rings flush in the top near the back edge, power points under them
    for x in (-0.750, 0.0, 0.750):
        p.add("body", kit.cyl(0.042, TL - 0.006, TL + 0.002, (x, -0.380), "y", 18, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.020, TL - 0.007, TL + 0.002, (x, -0.380), "y", 12, slot="metal", bev=0.001))
        p.add("body", c.box(x - 0.055, x + 0.055, TOP - 0.045, TOP - 0.018, -0.410, -0.350, slot="plastic",
                            bev=0.002, seg=1))
    # papers left on the top at one end, a notebook at the other
    for i in range(3):
        p.add("body", c.box(-0.950, -0.660, TL + 0.001 + i * 0.0018, TL + 0.0028 + i * 0.0018, -0.180, 0.100,
                            slot="paper", bev=0.0008, seg=1).rot("Y", 0.06 * (i - 1), (-0.805, 0, -0.04)))
    p.add("body", c.box(0.820, 1.000, TL, TL + 0.016, 0.180, 0.400, slot="fabric", bev=0.002, seg=1))
    p.add("body", c.box(0.830, 0.990, TL + 0.016, TL + 0.018, 0.190, 0.390, slot="paper", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TL, FRONT)
    p.col = [(-HW, HW, 0.0, 0.795, BACK, FRONT)]
    return p


BUILDERS = {"briefing_table": briefing_table}
