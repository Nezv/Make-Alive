"""The window booth seat (S107 batch 59), not lootable: `booth_seat`. 1.20 x 1.02 x 0.58 m.

A padded bench along a wall: a wooden plinth, a seat cushion and a tall back cushion in channelled fabric (vertical
seams as plastic piping and a row of buttons), with a wood back panel and top rail; flat backed against the wall."""
import common as c
from common import kit

W, H, D = 1.20, 1.02, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def booth_seat():
    p = c.Prop("booth_seat", "booth_seat")
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.0, 0.130, BACK + 0.03, FRONT - 0.03, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, 0.130, 0.170, BACK, FRONT, slot="wood", bev=0.004, seg=1))
    # back frame
    p.add("body", c.box(-HW, HW, 0.170, 1.02, BACK, BACK + 0.025, slot="wood", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * HW, s * (HW - 0.04)))
        p.add("body", c.box(x0, x1, 0.170, 1.02, BACK, BACK + 0.150, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, 0.965, 1.02, BACK, BACK + 0.150, slot="wood", bev=0.004, seg=1))
    # seat cushion and back cushion
    seat = c.soft_box((1.12, 0.130, 0.510), 0.035, flat=(10, 2, 8))
    seat.move(0, 0.170 + 0.065, 0.015)
    p.add("body", seat)
    back = c.soft_box((1.12, 0.560, 0.110), 0.035, flat=(10, 6, 2))
    back.move(0, 0.37 + 0.28 + 0.01, BACK + 0.025 + 0.055)
    p.add("body", back)
    zf = BACK + 0.025 + 0.110
    for i in range(1, 5):
        x = -0.56 + 1.12 * i / 5
        p.add("body", c.box(x - 0.003, x + 0.003, 0.405, 0.945, zf - 0.002, zf + 0.0035, slot="plastic", bev=0.0008, seg=1))
        for y in (0.60, 0.78):
            p.add("body", kit.cyl(0.011, zf - 0.002, zf + 0.006, (x - 0.112, y), "z", 10, slot="metal", bev=0.0008))
    p.add("body", c.box(-0.56, 0.56, 0.399, 0.405, zf - 0.003, zf + 0.003, slot="plastic", bev=0.0008, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"booth_seat": booth_seat}
