"""The privacy curtain (S107 batch 37), not lootable: `privacy_curtain`. 2.20 x 2.34 x 0.30 m.

It hangs from a ceiling track round a bed bay, so the origin is at the curtain's
hem and the room lifts it until the track's drop rods meet the ceiling. A wide
pleated fabric panel (the pleats modelled as a wave down its depth, a stitch
line along the front hem) hangs from runner rings under the track rail; the
rods rise from the rail to ceiling flanges, and the draw cord hangs at the
right-hand end."""
import math

import common as c
from common import kit

W, H, D = 2.20, 2.34, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CURT_W, CURT_H = 2.08, 1.86
TRACK_Y = 1.965


def pleat(p):
    """A point of the curtain pulled into its pleats: depth waved along x, hem wavy."""
    x, y, z = p.x, p.y, p.z
    z += 0.042 * math.sin(x * 33.0)
    low = max(0.0, min(1.0, (-y - 0.72) / 0.21))
    y += 0.018 * math.sin(x * 33.0 + 1.0) * low
    return (x, y, z)


def curtain(p):
    panel = c.soft_box((CURT_W, CURT_H, 0.090), 0.035, deform=pleat, flat=(30, 8, 3), round_=2, slot="fabric")
    p.add("body", panel.move(0.0, 0.9485, 0.0))
    # the weighted hem: a darker band following the pleats along the foot
    hem = c.soft_box((CURT_W, 0.120, 0.096), 0.020, deform=pleat, flat=(30, 2, 3), round_=2, slot="plastic")
    p.add("body", hem.move(0.0, 0.110, 0.0))
    # the heading band at the top, where the runner rings take hold
    head = c.soft_box((CURT_W, 0.150, 0.096), 0.020, deform=pleat, flat=(30, 2, 3), round_=2, slot="plastic")
    p.add("body", head.move(0.0, 1.795, 0.0))


def track(p):
    p.add("body", c.box(-1.080, 1.080, TRACK_Y - 0.025, TRACK_Y + 0.025, -0.035, 0.035, slot="metal", bev=0.004))
    p.add("body", c.box(-1.020, 1.020, TRACK_Y - 0.032, TRACK_Y - 0.024, -0.015, 0.015, slot="plastic", bev=0.001,
                        seg=1))
    for s in (-1, 1):
        p.add("body", c.box(min(s * 1.080, s * 1.100), max(s * 1.080, s * 1.100), TRACK_Y - 0.030, TRACK_Y + 0.030,
                            -0.045, 0.045, slot="plastic", bev=0.003, seg=1))
    # drop rods up to ceiling flanges
    for x in (-0.950, 0.0, 0.950):
        p.add("body", kit.cyl(0.011, TRACK_Y + 0.020, 2.320, (x, 0.0), "y", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.055, 2.320, 2.332, (x, 0.0), "y", 16, slot="enamel", bev=0.001))
        p.add("body", c.box(x - 0.030, x + 0.030, TRACK_Y + 0.010, TRACK_Y + 0.050, -0.020, 0.020, slot="metal",
                            bev=0.002, seg=1))


def rings_and_cord(p):
    for i in range(13):
        x = -0.960 + i * 0.160
        pts = [(x, 1.900 + 0.028 * math.cos(2 * math.pi * k / 10), 0.028 * math.sin(2 * math.pi * k / 10))
               for k in range(10)]
        p.add("body", c.tube(pts, 0.004, 6, closed=True, slot="metal"))
    cord = [(1.020, 1.930, 0.055), (1.065, 1.600, 0.085), (1.045, 1.300, 0.070), (1.035, 1.210, 0.065)]
    p.add("body", c.tube(cord, 0.005, 6, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.013, 1.140, 1.215, (1.035, 0.065), "y", 12, slot="plastic", bev=0.002))


def privacy_curtain():
    p = c.Prop("privacy_curtain", "privacy_curtain")
    curtain(p)
    track(p)
    rings_and_cord(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"privacy_curtain": privacy_curtain}
