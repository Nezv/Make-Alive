"""The duty roster board (S107 batch 41), not lootable: `duty_roster_board`. 1.40 x 1.00 x 0.06 m.

It hangs on the guard-room wall: the origin is at its own bottom, flat backed, and the room lifts it. A framed
board whose dark panel is tiled in a grid under every duty card, a heading strip across the top, horizontal
slot rails between the rows and pinned name cards in paper and enamel, a few slots left empty."""
import common as c
from common import kit

W, H, D = 1.40, 1.00, 0.06
HW, BACK, FRONT = W / 2, -D / 2, D / 2
IX = 0.640                       # the panel's half width, inside the frame
FACE = -0.018                    # the front of the panel tiles
HEAD0 = 0.860                    # the heading strip's bottom inside the frame
COLS = [-IX + i * 0.32 for i in range(5)]
ROWS = [0.060 + i * (HEAD0 - 0.060) / 6 for i in range(7)]
EMPTY = {(1, 3), (3, 1), (4, 2)}


def board(p):
    # the panel, one tile exactly under each card (and under each empty slot)
    for i in range(4):
        for j in range(6):
            p.add("body", c.box(COLS[i], COLS[i + 1], ROWS[j], ROWS[j + 1], BACK, FACE, slot="fabric", bev=0,
                                seg=1))
    # the frame: rails top and bottom, stiles at the ends
    p.add("body", c.box(-HW, HW, 0.0, 0.060, BACK, FRONT, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, HEAD0 + 0.080, H, BACK, FRONT, slot="wood", bev=0.004, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * IX, sx * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT, slot="wood", bev=0.004, seg=1))
    # the heading strip and the slot rails between the rows
    p.add("body", c.box(-IX, IX, HEAD0, HEAD0 + 0.080, FACE, FACE + 0.006, slot="enamel", bev=0.001, seg=1))
    for i in range(4):
        x = COLS[i + 1]
        p.add("body", kit.cyl(0.006, FACE + 0.005, FACE + 0.010, (x - 0.160, HEAD0 + 0.040), "z", 10,
                              slot="plastic", bev=0))
    for y in ROWS[1:-1]:
        p.add("body", c.box(-IX, IX, y - 0.004, y + 0.004, FACE, FACE + 0.004, slot="metal", bev=0, seg=1))


def card(p, x0, x1, y0, y1, slot):
    p.add("body", c.box(x0 + 0.012, x1 - 0.012, y0 + 0.012, y1 - 0.012, FACE, FACE + 0.005, slot=slot, bev=0.001,
                        seg=1))
    for ly in (y1 - 0.038, y0 + 0.034):
        p.add("body", c.box(x0 + 0.034, x1 - 0.060, ly, ly + 0.005, FACE + 0.005, FACE + 0.0065, slot="fabric",
                            bev=0))
    p.add("body", kit.cyl(0.0055, FACE + 0.004, FRONT - 0.004, (x0 + 0.028, y1 - 0.028), "z", 10,
                          slot="plastic", bev=0))


def duty_roster_board():
    p = c.Prop("duty_roster_board", "duty_roster_board")
    board(p)
    for i in range(4):
        for j in range(6):
            if (j, i) in EMPTY:
                continue
            slot = "enamel" if (i + j) % 4 == 2 else "paper"
            card(p, COLS[i], COLS[i + 1], ROWS[j], ROWS[j + 1], slot)
    p.anchors["front"] = (0.0, 0.50, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.50, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"duty_roster_board": duty_roster_board}
