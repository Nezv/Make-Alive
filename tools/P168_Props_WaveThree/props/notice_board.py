"""The framed notice board (S107), not lootable: `notice_board`. 1.20 x 0.90 x 0.06 m.

It hangs on a wall: the origin is at its own bottom, flat backed, and the room lifts it. A wooden frame round a
cork panel, notices pinned to it in paper, enamel and fabric, a long heading strip across the top and a pin in
the corner of every sheet."""

import common as c
from common import kit

W, H, D = 1.20, 0.90, 0.06
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.018                       # the front of the cork


def tile_band(p, x0, x1, y0, y1, rects):
    """Cork and backing tiles filling a band, with one tile exactly under each rect (a notice): vertical
    strips at the rects' edges, each strip split above and below its rect. A tile sharing the notice's
    footprint and centre cannot paint a triangle across it; a plain field tile can."""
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
            p.add("body", c.box(a, b, ya, yb, BACK, BACK + 0.010, slot="wood", bev=0, seg=1))
            p.add("body", c.box(a, b, ya, yb, BACK + 0.010, FACE, slot="fabric", bev=0, seg=1))


def frame(p):
    tile_band(p, -0.530, 0.530, 0.070, 0.290,
              [(-0.465, -0.195, 0.085, 0.285), (-0.145, 0.095, 0.095, 0.285), (0.180, 0.460, 0.075, 0.285)])
    tile_band(p, -0.530, 0.530, 0.290, 0.700,
              [(-0.515, -0.205, 0.290, 0.690), (-0.135, 0.125, 0.340, 0.680), (0.185, 0.485, 0.290, 0.680)])
    tile_band(p, -0.530, 0.530, 0.700, 0.830, [(-0.340, 0.340, 0.735, 0.800)])
    p.add("body", c.box(-HW, HW, 0.0, 0.070, BACK, FRONT, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.070, H, BACK, FRONT, slot="wood", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.530, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT, slot="wood", bev=0.004, seg=1))


def notice(p, x, y, w, h, yaw, slot):
    got = [c.box(x - w / 2, x + w / 2, y - h / 2, y + h / 2, FACE, FACE + 0.005, slot=slot, bev=0.0008, seg=1)]
    # ruled lines (no words, no logos): thin strips across most sheets
    for i in range(4):
        ly = y - h * 0.28 + i * h * 0.16
        got.append(c.box(x - w * 0.38, x + w * 0.30, ly, ly + 0.004, FACE + 0.005, FACE + 0.0065, slot="fabric"
                         if slot != "fabric" else "paper", bev=0))
    for q in got:
        q.rot("Y", yaw, (x, y, FACE))
    pin = kit.cyl(0.006, FACE + 0.004, FRONT - 0.007, (x - w * 0.40, y + h * 0.42), "z", 10, slot="plastic", bev=0.001)
    pin.rot("Y", yaw, (x, y, FACE))
    got.append(pin)
    p.add("body", *got)


def notice_board():
    p = c.Prop("notice_board", "notice_board")
    frame(p)
    # the heading strip and a spread of notices, two turned a little
    head = c.box(-0.340, 0.340, 0.735, 0.800, FACE, FACE + 0.006, slot="enamel", bev=0.0008, seg=1)
    head.rot("Y", 0.012, (0.0, 0.768, FACE))
    p.add("body", head)
    for i in range(5):
        x = -0.280 + i * 0.140
        p.add("body", c.box(x - 0.040, x + 0.040, 0.752, 0.758, FACE + 0.004, FACE + 0.006, slot="plastic", bev=0))
    notice(p, -0.360, 0.490, 0.310, 0.400, 0.030, "paper")
    notice(p, -0.005, 0.510, 0.260, 0.340, -0.020, "enamel")
    notice(p, 0.335, 0.485, 0.300, 0.390, 0.045, "paper")
    notice(p, -0.330, 0.185, 0.270, 0.200, -0.035, "fabric")
    notice(p, -0.025, 0.190, 0.240, 0.190, 0.025, "paper")
    notice(p, 0.320, 0.180, 0.280, 0.210, -0.015, "paper")
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"notice_board": notice_board}
