"""The staff schedule board (S107 batch 60), not lootable: `schedule_board`. 1.20 x 0.80 x 0.045 m.

Wall hung behind a shop counter: the origin is at its own bottom, flat backed, the room lifts it. A steel-framed
magnetic whiteboard ruled in seven day columns and six staff rows with a dark header and a name column, coloured
magnet tags set in the cells (plain greys), a marker tray along the foot with two markers and an eraser."""
import common as c
from common import kit

W, H, D = 1.20, 0.80, 0.045
HW, BACK, FRONT = W / 2, -D / 2, D / 2
F = 0.020
Z0 = BACK + 0.018       # the writing face


def schedule_board():
    p = c.Prop("schedule_board", "schedule_board")
    p.add("body", c.frame_loft(-HW, HW, 0.050, H, [(0.0, BACK), (0.0, Z0 + 0.012), (0.003, Z0 + 0.016), (F - 0.004, Z0 + 0.016),
                                                    (F, Z0 + 0.012), (F, BACK)], slot="metal", bev=0.0008))
    p.add("body", c.box(-HW + F, HW - F, 0.050 + F, H - F, BACK, Z0, slot="enamel", bev=0.001, seg=1))
    x0, x1, y0, y1 = -HW + 0.045, HW - 0.045, 0.050 + 0.045, H - 0.045
    cols = [x0, x0 + 0.20] + [x0 + 0.20 + (x1 - x0 - 0.20) * i / 7 for i in range(1, 8)]
    rows = [y1 - 0.075] + [y1 - 0.075 - (y1 - 0.075 - y0) * j / 6 for j in range(1, 7)]
    p.add("body", c.box(x0, x1, y1 - 0.075, y1, Z0, Z0 + 0.0012, slot="plastic", bev=0, seg=1))
    for xv in cols:
        p.add("body", c.box(xv - 0.0012, xv + 0.0012, y0, y1, Z0 + 0.0012, Z0 + 0.0020, slot="plastic", bev=0, seg=1))
    for yv in rows:
        p.add("body", c.box(x0, x1, yv - 0.0012, yv + 0.0012, Z0 + 0.0012, Z0 + 0.0020, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(x0, x1, y0 - 0.0012, y0 + 0.0012, Z0 + 0.0012, Z0 + 0.0020, slot="plastic", bev=0, seg=1))
    # name plates in the first column, coloured magnet tags in the day cells
    for j in range(6):
        yc = (rows[j] + rows[j + 1]) / 2
        p.add("body", c.box(x0 + 0.015, x0 + 0.185, yc - 0.013, yc + 0.013, Z0 + 0.0020, Z0 + 0.0042, slot="paper", bev=0.0008, seg=1))
        for i in range(7):
            if (i * 3 + j * 5) % 7 in (0, 2, 4):
                xc = (cols[i + 1] + cols[i + 2]) / 2 if i + 2 < len(cols) else (cols[-1] + x1) / 2
                slot = ("fabric", "plastic", "metal", "paper")[(i + 2 * j) % 4]
                p.add("body", c.box(xc - 0.032, xc + 0.032, yc - 0.015, yc + 0.015, Z0 + 0.0020, Z0 + 0.0055, slot=slot,
                                    bev=0.0010, seg=1))
    # marker tray with markers and eraser
    p.add("body", kit.prism([(BACK, 0.050), (FRONT, 0.050), (FRONT, 0.058), (Z0 + 0.010, 0.060), (Z0 + 0.010, 0.050 + 0.020 - 0.012),
                             (BACK, 0.070)], -HW + 0.10, HW - 0.10, slot="metal", bev=0.001, seg=1))
    for x, slot in ((-0.12, "plastic"), (-0.08, "fabric")):
        p.add("body", kit.cyl(0.006, x - 0.065, x + 0.065, (0.071, Z0 + 0.012), "x", 8, slot=slot, bev=0))
    p.add("body", c.box(0.20, 0.27, 0.061, 0.085, Z0 + 0.0, Z0 + 0.034, slot="fabric", bev=0.003, seg=1))
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.6)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"schedule_board": schedule_board}
