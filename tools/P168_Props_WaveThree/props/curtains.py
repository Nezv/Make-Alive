"""The window curtains (S107 batch 46), not lootable: `curtains`. 1.80 x 1.58 x 0.20 m.

Wall-hung at a residential window (and the school assembly hall's stage window), flat backed at the rod
brackets, so the origin is at the hems and the room lifts them to sill height: a curtain rod across the top
on two wall brackets with ball finials, and two pleated drapes drawn to the ends, open in the middle.
Each drape is gathered narrow at its top rings, cinched by a tie band a third of the way down, and flares
to its hem; the pleats are modelled as a wave down the depth. Drawn-back pairs at the sides with the
window open between them, not a single hanging panel."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.58, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ROD_Y = 1.500
HEM_Y, HEAD_Y = 0.0, 1.470


def drape_deform(side):
    """local x runs -w/2..w/2 about the drape centre at x = side*0.620; flare the hem outward and wave the depth."""
    def deform(p):
        x, y, z = p.x, p.y, p.z
        t = (HEAD_Y - (y + (HEAD_Y + HEM_Y) / 2)) / (HEAD_Y - HEM_Y)   # 0 at top, 1 at hem, local coords
        flare = 1.0 + 0.16 * max(0.0, t)
        z += 0.038 * math.sin(x * 42.0) * (0.55 + 0.45 * t)
        # pull in gently at the tie band (about a third down from the top)
        cinch = 1.0 - 0.10 * math.exp(-((t - 0.34) / 0.07) ** 2)
        return (x * flare * cinch, y, z)
    return deform


def drape(p, side):
    cx = side * 0.580
    panel = c.soft_box((0.460, HEAD_Y - HEM_Y, 0.080), 0.030, deform=drape_deform(side), flat=(14, 10, 3),
                       round_=2, slot="fabric")
    p.add("body", panel.move(cx, (HEAD_Y + HEM_Y) / 2, 0.020))
    # heading band at the top where the rings take hold, and the hem band at the foot, same pleats
    head = c.soft_box((0.300, 0.130, 0.086), 0.018, deform=drape_deform(side), flat=(8, 2, 3), round_=2,
                      slot="fabric")
    p.add("body", head.move(cx, HEAD_Y - 0.065, 0.020))
    hem = c.soft_box((0.440, 0.110, 0.086), 0.018, deform=drape_deform(side), flat=(14, 2, 3), round_=2,
                     slot="fabric")
    p.add("body", hem.move(cx, HEM_Y + 0.055, 0.020))
    # the tie band cinching the drape, angled across its front
    band = c.box(cx - 0.150, cx + 0.150, 0.950, 0.990, 0.075, 0.095, slot="plastic", bev=0.004, seg=1)
    p.add("body", band.rot("Z", side * 0.10, (cx, 0.970, 0.085)))
    # rings from the heading up over the rod, across the heading's width
    for i in range(5):
        x = cx - 0.120 + i * 0.060
        pts = [(x, ROD_Y - 0.002 + 0.030 * math.cos(2 * math.pi * k / 10),
                0.020 + 0.030 * math.sin(2 * math.pi * k / 10)) for k in range(10)]
        p.add("body", c.tube(pts, 0.0035, 6, closed=True, slot="metal"))


def rod(p):
    # wall brackets back to the wall plane, then the rod across the front with ball finials at both ends
    for s in (-1, 1):
        x = s * 0.780
        p.add("body", c.box(x - 0.018, x + 0.018, ROD_Y - 0.030, ROD_Y + 0.030, BACK, 0.010, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", c.box(x - 0.030, x + 0.030, ROD_Y - 0.055, ROD_Y + 0.055, BACK, BACK + 0.010,
                            slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.008, BACK, 0.015, (x, ROD_Y), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, -0.845, 0.845, (ROD_Y, 0.020), "x", 12, slot="metal", bev=0.001))
    for s in (-1, 1):
        cap = kit.lathe([(s * 0.845, 0.012), (s * 0.865, 0.024), (s * 0.885, 0.020), (s * 0.900, 0.0)],
                        (0.0, ROD_Y, 0.020), "x", 14, slot="metal", bev=0)
        p.add("body", cap)


def curtains():
    p = c.Prop("curtains", "curtains")
    rod(p)
    drape(p, -1)
    drape(p, 1)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"curtains": curtains}
