"""The staff noticeboard (S107 batch 32), not lootable: `staff_noticeboard`. 0.90 x 0.60 x 0.04 m.

It hangs on a wall, flat backed, so the origin is at its own bottom. A wooden frame round a cork panel, with notes,
a rota sheet and a card pinned to it. The writing is only ruled lines: no words."""
import math

import common as c
from common import kit

W, H, D = 0.90, 0.60, 0.04
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def note(p, cx, cy, w, h, turn, slot="paper", pin="plastic", lines=3):
    pieces = [c.box(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2, 0.009, 0.018, slot=slot, bev=0.0004, seg=1)]
    for i in range(lines):
        y = cy - h / 2 + 0.035 + i * (h - 0.055) / max(1, lines)
        pieces.append(c.box(cx - w / 2 + 0.014, cx + w / 2 - 0.020 - 0.016 * (i % 2), y, y + 0.003,
                            0.018, 0.0188, slot="plastic", bev=0, seg=1))
    for q in pieces:
        p.add("body", q.rot("Z", turn, (cx, cy, 0.0)))
    pin_p = kit.lathe([(0.015, 0.0075), (0.017, 0.006), (0.0195, 0.0)], (cx, cy + h / 2 - 0.018, 0.0), "z", 10,
                      slot=pin, bev=0)
    p.add("body", pin_p.rot("Z", turn, (cx, cy, 0.0)))


def tile_band(p, x0, x1, y0, y1, rects):
    """Cork and backing tiles filling a band, with one tile exactly under each rect (a note): vertical
    strips at the rects' edges, each strip split above and below its rect."""
    strips = [(x0, x1, None)]
    for rx0, rx1, ry0, ry1 in rects:
        cut = []
        for a, b, r in strips:
            if r is not None or rx1 <= a or rx0 >= b:
                cut.append((a, b, r))
            else:
                cut.append((a, rx0, None))
                cut.append((rx0, rx1, (ry0, ry1)))
                cut.append((rx1, b, None))
        strips = cut
    for a, b, r in strips:
        rows = [(y0, y1)] if r is None else [(y0, r[0]), r, (r[1], y1)]
        for ya, yb in rows:
            if yb - ya < 0.004:
                continue
            p.add("body", c.box(a, b, ya, yb, BACK, -0.002, slot="wood", bev=0, seg=1))
            p.add("body", c.box(a, b, ya, yb, -0.002, 0.009, slot="fabric", bev=0, seg=1))


def board(p):
    # the cork and the board behind it in matching tiles, one tile exactly under each note and filler
    # tiles between them: single panels there paint a whole triangle across the pinned notes
    tile_band(p, -0.415, 0.415, 0.040, 0.255,
              [(-0.3375, -0.1725, 0.045, 0.245), (-0.095, 0.115, 0.060, 0.250), (0.190, 0.340, 0.0575, 0.2425)])
    tile_band(p, -0.415, 0.415, 0.255, 0.560,
              [(-0.380, -0.190, 0.2575, 0.5125), (-0.1475, 0.0275, 0.2875, 0.5225), (0.1025, 0.2675, 0.285, 0.505)])
    # the frame: two stiles and two rails standing proud of the cork, running back to the board's back
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.415, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT, slot="wood", bev=0.003))
    for ya, yb in ((0.0, 0.040), (0.560, H)):
        p.add("body", c.box(-0.415, 0.415, ya, yb, BACK, FRONT, slot="wood", bev=0.003))
    # the pinned notes
    note(p, -0.285, 0.385, 0.190, 0.255, math.radians(-3))
    note(p, -0.060, 0.405, 0.175, 0.235, math.radians(2.5))
    note(p, 0.185, 0.395, 0.165, 0.220, math.radians(-2), "enamel", "metal")
    note(p, -0.255, 0.145, 0.165, 0.200, math.radians(4))
    note(p, 0.010, 0.155, 0.210, 0.190, math.radians(-1.5), "paper", "fabric", 4)
    note(p, 0.265, 0.150, 0.150, 0.185, math.radians(5), "fabric", "plastic", 2)


def staff_noticeboard():
    p = c.Prop("staff_noticeboard", "staff_noticeboard")
    board(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"staff_noticeboard": staff_noticeboard}
