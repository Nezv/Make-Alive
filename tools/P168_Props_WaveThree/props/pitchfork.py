"""A four tined pitchfork leaning on the wall (P373, batch 71), not lootable: `pitchfork`. 0.30 x 1.42 x 0.36 m.

A turned wooden shaft with a D grip, a steel ferrule and rivets, a forged head with four curved, pointed tines. The
tine points stand on the floor, the grip rests against the wall behind."""
import math

import common as c
from common import kit

W, H, D = 0.30, 1.42, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEAN = 0.19                     # radians from upright, the top towards the wall


def pitchfork():
    p = c.Prop("pitchfork", "pitchfork")
    got = []

    def rod(pts, r, slot, n=10):
        got.append(c.tube(pts, r, n, closed=False, slot=slot))

    # built upright in the x-y plane, the tine points at y = 0, then leaned
    for x in (-0.115, -0.040, 0.040, 0.115):
        path = [(x * 0.92, 0.000, 0.055), (x, 0.055, 0.035), (x, 0.140, 0.008), (x, 0.240, 0.0), (x * 0.85, 0.300, 0.0)]
        got.append(c.loft([[(px + r * math.cos(2 * math.pi * k / 8), py, pz + r * math.sin(2 * math.pi * k / 8))
                            for k in range(8)] for (px, py, pz), r in zip(path, (0.0012, 0.0045, 0.0065, 0.0070, 0.0075))],
                          "metal"))
    rod([(-0.100, 0.295, 0), (-0.070, 0.325, 0), (0.0, 0.335, 0), (0.070, 0.325, 0), (0.100, 0.295, 0)], 0.009, "metal")
    rod([(0, 0.330, 0), (0, 0.420, 0)], 0.012, "metal")
    got.append(kit.lathe([(0.39, 0.012), (0.41, 0.021), (0.55, 0.019), (0.555, 0.016)], (0, 0, 0), "y", 12,
                         slot="metal", bev=0))
    for y in (0.45, 0.51):
        got.append(c.disc((0, y, 0.0215), "+z", 0.006, n=8))
    got.append(kit.lathe([(0.54, 0.0165), (0.90, 0.0170), (1.20, 0.0155), (1.29, 0.0165)], (0, 0, 0), "y", 12,
                         slot="wood", bev=0))
    # the D grip
    for s in (-1, 1):
        rod([(0, 1.27, 0), (s * 0.040, 1.32, 0), (s * 0.058, 1.40, 0)], 0.0105, "metal", 8)
    rod([(-0.062, 1.405, 0), (0.062, 1.405, 0)], 0.017, "wood", 12)
    for q in got:
        q.rot("X", -LEAN)
    pts = [v.co for q in got for v in q.bm.verts]
    low, back = min(v.y for v in pts), min(v.z for v in pts)
    for q in got:
        q.move(0.0, -low, BACK - back)
    p.add("body", *got)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.95, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pitchfork": pitchfork}
