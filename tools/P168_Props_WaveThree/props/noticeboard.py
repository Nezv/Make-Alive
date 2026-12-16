"""The school noticeboard (S107 batch 47), not lootable: `noticeboard`. 1.50 x 1.00 x 0.05 m.

A large corridor display board hanging on the school wall, flat backed so the origin is at its own bottom and
the room lifts it: a brushed-metal (the metal slot) frame round a dark felt panel, a blank enamel header strip
across the top, and pinned notices in two rows below it - larger sheets in the top row, smaller cards in the
bottom - each notice a tile of the felt itself, with ruled lines (no words) and a pin in its corner. Bigger
than the cork `notice_board` and metal-framed where that one is wood, so the two cannot be mistaken."""
import math

import common as c
from common import kit

W, H, D = 1.50, 1.00, 0.05
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BOARD_F = 0.000                    # the front face of the felt (and of every notice tile in it)


def tile_band(p, x0, x1, y0, y1, rects):
    """Felt and backing tiles filling a band, one tile exactly under each notice rect (with its own slot):
    vertical strips at the rects' edges, each strip split above and below its rect."""
    strips = [(x0, x1, None)]
    for rx0, rx1, ry0, ry1, slot in rects:
        cut = []
        for a, b, r in strips:
            if r is not None or rx1 <= a or rx0 >= b:
                cut.append((a, b, r))
            else:
                cut.append((a, rx0, None))
                cut.append((rx0, rx1, (ry0, ry1, slot)))
                cut.append((rx1, b, None))
        strips = cut
    for a, b, r in strips:
        rows = [(y0, y1, "fabric")] if r is None else [(y0, r[0], "fabric"), (r[0], r[1], r[2]),
                                                       (r[1], y1, "fabric")]
        for ya, yb, slot in rows:
            if yb - ya < 0.004:
                continue
            p.add("body", c.box(a, b, ya, yb, BACK + 0.004, -0.012, slot="wood", bev=0, seg=1))
            p.add("body", c.box(a, b, ya, yb, -0.012, BOARD_F, slot=slot, bev=0, seg=1))


def lines_and_pin(p, x0, x1, y0, y1, n=4, pin_slot="plastic"):
    for i in range(n):
        y = y0 + (y1 - y0) * (0.18 + 0.16 * i)
        p.add("body", c.box(x0 + 0.018, x1 - 0.024 - 0.012 * (i % 3), y, y + 0.004, BOARD_F - 0.001,
                            BOARD_F + 0.0025, slot="fabric", bev=0, seg=1))
    p.add("body", kit.lathe([(BOARD_F - 0.001, 0.0075), (BOARD_F + 0.002, 0.006),
                             (BOARD_F + 0.006, 0.0)], (x0 + 0.020, y1 - 0.020, 0.0), "z", 10, slot=pin_slot,
                            bev=0))


def board(p):
    # the felt in two bands, the notices as tiles of it: three large sheets above, three cards below
    top_rects = [(-0.640, -0.300, 0.520, 0.800, "paper"), (-0.200, 0.150, 0.530, 0.790, "enamel"),
                 (0.260, 0.620, 0.520, 0.800, "paper")]
    tile_band(p, -0.700, 0.700, 0.470, 0.840, top_rects)
    bot_rects = [(-0.600, -0.340, 0.120, 0.400, "paper"), (-0.150, 0.120, 0.110, 0.410, "enamel"),
                 (0.300, 0.580, 0.120, 0.400, "paper")]
    tile_band(p, -0.700, 0.700, 0.060, 0.470, bot_rects)
    # the blank header strip across the top of the felt, enamel tiles with three pin dots
    for i in range(3):
        xa = -0.700 + i * (1.400 / 3)
        p.add("body", c.box(xa, xa + 1.400 / 3, 0.840, 0.940, -0.012, BOARD_F, slot="enamel", bev=0, seg=1))
        p.add("body", c.box(xa, xa + 1.400 / 3, 0.840, 0.940, BACK + 0.004, -0.012, slot="wood", bev=0,
                            seg=1))
    for x in (-0.450, 0.0, 0.450):
        p.add("body", kit.cyl(0.010, BOARD_F - 0.001, BOARD_F + 0.004, (x, 0.890), "z", 12, slot="plastic",
                              bev=0.001))
    # ruled lines and a corner pin on every notice
    for rx0, rx1, ry0, ry1, slot in top_rects + bot_rects:
        lines_and_pin(p, rx0, rx1, ry0, ry1, 4 if ry1 - ry0 > 0.24 else 3,
                      "plastic" if slot == "paper" else "metal")
    # the metal frame: two stiles and two rails from the board's back to its front face
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.700, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    for ya, yb in ((0.0, 0.060), (0.940, H)):
        p.add("body", c.box(-0.700, 0.700, ya, yb, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    # the lock cylinder low in the bottom rail's centre and the two hinge barrels on its left edge
    p.add("body", kit.cyl(0.016, FRONT - 0.004, FRONT + 0.001, (0.0, 0.030), "z", 14, slot="plastic",
                          bev=0.001))
    p.add("body", c.box(-0.0016, 0.0016, 0.022, 0.034, FRONT - 0.001, FRONT + 0.0008, slot="metal", bev=0,
                        seg=1))
    for y in (0.250, 0.750):
        p.add("body", kit.lathe([(-0.040, 0.011), (0.040, 0.011)], (-HW + 0.014, y, 0.0), "y", 10,
                                slot="metal", bev=0))


def noticeboard():
    p = c.Prop("noticeboard", "noticeboard")
    board(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.50, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"noticeboard": noticeboard}
