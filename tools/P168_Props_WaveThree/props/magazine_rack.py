"""The waiting-room magazine rack (S107), not lootable: `magazine_rack`. 0.72 x 1.08 x 0.38 m.

Flat backed against a wall: two shaped cheeks, a back board and a head rail, three slanted pockets, each holding
magazines whose tops stand proud of the pocket, leaning back against the board behind."""

import math

import common as c
from common import kit

W, H, D = 0.72, 1.08, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TIERS = (0.070, 0.410, 0.750)          # the floor of each pocket
TILT = -0.30                          # the pockets lean back going up (rotation about x)
MAGAZINES = (
    (("paper", -0.245, 0.310, 0.020), ("fabric", -0.085, 0.330, -0.012), ("enamel", 0.075, 0.300, 0.030),
     ("plastic", 0.235, 0.320, -0.022)),
    (("enamel", -0.235, 0.320, -0.018), ("paper", -0.070, 0.335, 0.014), ("fabric", 0.090, 0.305, -0.028),
     ("paper", 0.240, 0.315, 0.022)),
    (("fabric", -0.240, 0.315, 0.026), ("paper", -0.078, 0.330, -0.014), ("plastic", 0.082, 0.308, 0.018),
     ("enamel", 0.238, 0.322, -0.020)),
)


def cheeks(p):
    prof = [(-0.170, 0.0), (0.175, 0.0), (0.150, 0.180), (0.075, 0.560), (0.005, 0.980), (-0.045, 1.050),
            (-0.170, 1.050)]
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.325, s * HW))
        p.add("body", kit.prism(prof, x0, x1, slot="wood", bev=0.004, seg=2))
    p.add("body", c.box(-0.325, 0.325, 0.040, 1.050, BACK, BACK + 0.018, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 1.005, H, BACK, -0.055, slot="wood", bev=0.004))
    p.add("body", c.box(-0.325, 0.325, 0.0, 0.045, BACK + 0.018, 0.150, slot="wood", bev=0.003, seg=1))


def pocket(p, y, centres):
    # the slanted front board of the pocket, low: the magazines stand well proud of it. Board and lip in
    # segments centred on the magazines behind them (single wide boards there paint triangles across
    # the magazines' covers)
    edges = [-0.325] + [(a + b) / 2 for a, b in zip(centres, centres[1:])] + [0.325]
    for x0, x1 in zip(edges, edges[1:]):
        board = c.box(x0, x1, y + 0.015, y + 0.175, 0.118, 0.134, slot="fabric", bev=0.001, seg=1)
        p.add("body", board.rot("X", TILT, (0.0, y + 0.015, 0.126)))
        lip = c.box(x0, x1, y + 0.168, y + 0.190, 0.112, 0.140, slot="wood", bev=0.001, seg=1)
        p.add("body", lip.rot("X", TILT, (0.0, y + 0.168, 0.126)))
    p.add("body", c.box(-0.325, 0.325, y, y + 0.018, BACK + 0.018, 0.132, slot="wood", bev=0.002, seg=1))


def magazine(p, slot, x, h, yaw, y, lift=0.05):
    w, t = 0.215, 0.010
    # the foot is hidden by the pocket board; the top stands proud of it. The magazine is a grid of
    # tiles in one layer, the cover panel one tile of it proud of the rest
    centre_y = y + h / 2 + lift
    xs = (x - w / 2, x - w * 0.34, x + w * 0.34, x + w / 2)
    ys = (centre_y - h / 2, centre_y + h * 0.10, centre_y + h * 0.38, centre_y + h / 2)
    got = []
    for i in range(3):
        for j in range(3):
            panel = i == 1 and j == 1
            got.append(c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], 0.070, 0.070 + t + (0.0018 if panel else 0.0),
                             slot=("paper" if slot != "paper" else "fabric") if panel else slot, bev=0, seg=1))
    for q in got:
        q.rot("Y", yaw, (x, centre_y, 0.075))
        q.rot("X", TILT, (x, y, 0.075))
    p.add("body", *got)
    return got


def magazine_rack():
    p = c.Prop("magazine_rack", "magazine_rack")
    cheeks(p)
    for ti, y in enumerate(TIERS):
        pocket(p, y, [m[1] for m in MAGAZINES[ti]])
        for slot, x, h, yaw in MAGAZINES[ti]:
            magazine(p, slot, x, h, yaw, y, lift=(0.060, 0.050, 0.005)[ti])
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.55, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"magazine_rack": magazine_rack}
