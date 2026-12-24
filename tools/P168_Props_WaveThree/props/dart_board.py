"""The dart board (P373), not lootable: `dart_board`. 0.62 x 0.62 x 0.19 m.

A wall piece, flat backed, origin at its own bottom (hang with the bull 1.73 m up: the origin 1.42 m up): a round
padded surround, a board of twenty two-tone segments with double and treble rings, wires, number tabs, a bull, and
three darts stuck in it."""
import math

import common as c
from common import kit

W, H, D = 0.62, 0.62, 0.19
BACK, FRONT = -D / 2, D / 2
CY = H / 2
Z = BACK + 0.038          # the playing face


def at(r, a):
    return (r * math.cos(a), CY + r * math.sin(a))


def dart_board():
    p = c.Prop("dart_board", "dart_board")
    p.add("body", kit.lathe([(BACK, 0.300), (BACK + 0.030, 0.310), (BACK + 0.045, 0.295), (BACK + 0.045, 0.238),
                             (BACK, 0.234)], (0, CY, 0), "z", 48, closed=True, slot="fabric", bev=0))
    p.add("body", kit.cyl(0.228, BACK, Z - 0.003, (0, CY), "z", 48, slot="plastic", bev=0))
    step = math.pi / 10
    for i in range(20):
        a0 = math.pi / 2 - step / 2 + i * step
        a1, am = a0 + step, a0 + step / 2
        for r0, r1, pair in ((0.016, 0.099, ("plastic", "paper")), (0.099, 0.112, ("metal", "enamel")),
                             (0.112, 0.162, ("plastic", "paper")), (0.162, 0.175, ("metal", "enamel"))):
            p.add("body", kit.section([at(r0, a0), at(r1, a0), at(r1, am), at(r1, a1), at(r0, a1), at(r0, am)],
                                      Z - 0.004, Z, slot=pair[i % 2], bev=0))
        p.add("body", c.tube([(*at(0.016, a0), Z + 0.001), (*at(0.175, a0), Z + 0.001)], 0.0011, 3, closed=False,
                             slot="metal"))
        # the number, a small one or two bar tab
        for k in range(1 + (i % 3 > 0)):
            x, y = at(0.200, am)
            dx = (k - 0.5 * (i % 3 > 0)) * 0.011
            p.add("body", c.box(x + dx - 0.0032, x + dx + 0.0032, y - 0.012, y + 0.012, Z - 0.004, Z + 0.001,
                                slot="enamel", bev=0))
    for r in (0.099, 0.112, 0.162, 0.175, 0.222):
        p.add("body", kit.lathe([(Z - 0.001, r + 0.0014), (Z + 0.002, r), (Z - 0.001, r - 0.0014)], (0, CY, 0), "z", 60,
                                slot="metal", bev=0))
    p.add("body", kit.cyl(0.017, Z - 0.004, Z + 0.001, (0, CY), "z", 20, slot="metal", bev=0))
    p.add("body", kit.cyl(0.007, Z, Z + 0.002, (0, CY), "z", 14, slot="wood", bev=0))
    for x, y, tilt, slot in ((0.028, CY + 0.103, 0.10, "enamel"), (-0.050, CY + 0.020, -0.08, "paper"), (0.012, CY - 0.060, -0.16, "wood")):
        dart = [kit.cyl(0.0015, Z, Z + 0.025, (x, y), "z", 6, slot="metal", bev=0),
                kit.lathe([(Z + 0.022, 0.003), (Z + 0.030, 0.0055), (Z + 0.068, 0.0055), (Z + 0.075, 0.003),
                           (Z + 0.110, 0.0025)], (x, y, 0), "z", 10, slot="metal", bev=0)]
        for k in range(2):
            fl = kit.section([(x - 0.0007, y), (x - 0.0007, y + 0.022), (x + 0.0007, y + 0.022), (x + 0.0007, y - 0.022),
                              (x - 0.0007, y - 0.022)], Z + 0.105, Z + 0.142, slot=slot, bev=0)
            dart.append(fl.rot("Z", k * math.pi / 2 + 0.4, (x, y, 0)))
        for piece in dart:
            p.add("body", piece.rot_x(tilt, (x, y, Z)))
    p.anchors["front"] = (0.0, 0.0, FRONT + 1.0)
    p.anchors["interact"] = (0.0, CY, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dart_board": dart_board}
