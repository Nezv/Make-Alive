"""The staff rota pin board (S107 batch 59), not lootable: `staff_rota_board`. 0.90 x 0.60 x 0.035 m.

Wall hung in a kitchen: the origin is at its own bottom, flat backed, the room lifts it. A wooden frame round a cork
panel, three paper rota sheets pinned on it each ruled in a grid with blank name cells, a dark pin strip along the top
and a few coloured shift tags."""
import common as c
from common import kit

W, H, D = 0.90, 0.60, 0.035
HW, BACK, FRONT = W / 2, -D / 2, D / 2
F = 0.035


def staff_rota_board():
    p = c.Prop("staff_rota_board", "staff_rota_board")
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, FRONT - 0.006), (0.003, FRONT), (F - 0.006, FRONT),
                                                  (F, FRONT - 0.008), (F, BACK)], slot="wood", bev=0.0008))
    p.add("body", c.box(-HW + F, HW - F, F, H - F, BACK, BACK + 0.012, slot="wood", bev=0.001, seg=1))
    # the cork: a warm mid-grey slab with a darker speckle of pin holes
    p.add("body", c.box(-HW + F, HW - F, F, H - F, BACK + 0.012, FRONT - 0.014, slot="fabric", bev=0.001, seg=1))
    z0 = FRONT - 0.014
    for k, (cx, cy, w, h) in enumerate(((-0.285, 0.345, 0.250, 0.320), (0.0, 0.345, 0.250, 0.320),
                                        (0.285, 0.345, 0.250, 0.320))):
        z1 = z0 + 0.002 + 0.0004 * k
        p.add("body", c.box(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2, z0, z1, slot="paper", bev=0.0006, seg=1))
        # header band, then ruled columns and rows
        p.add("body", c.box(cx - w / 2 + 0.01, cx + w / 2 - 0.01, cy + h / 2 - 0.045, cy + h / 2 - 0.015, z1, z1 + 0.0008,
                            slot="plastic", bev=0, seg=1))
        for i in range(1, 4):
            x = cx - w / 2 + 0.01 + (w - 0.02) * i / 4
            p.add("body", c.box(x - 0.0006, x + 0.0006, cy - h / 2 + 0.012, cy + h / 2 - 0.05, z1, z1 + 0.0006,
                                slot="plastic", bev=0, seg=1))
        for j in range(1, 8):
            y = cy - h / 2 + 0.012 + (h - 0.062) * j / 8
            p.add("body", c.box(cx - w / 2 + 0.01, cx + w / 2 - 0.01, y - 0.0006, y + 0.0006, z1, z1 + 0.0006,
                                slot="plastic", bev=0, seg=1))
        for dx in (-1, 1):
            p.add("body", kit.cyl(0.006, z1, z1 + 0.008, (cx + dx * (w / 2 - 0.012), cy + h / 2 - 0.006), "z", 8,
                                  slot="metal", bev=0))
    # shift tags pinned on the cork between the sheets
    for x, y, slot in ((-0.142, 0.18, "enamel"), (0.142, 0.50, "plastic"), (-0.142, 0.47, "metal")):
        p.add("body", c.box(x - 0.020, x + 0.020, y - 0.012, y + 0.012, z0, z0 + 0.003, slot=slot, bev=0.0006, seg=1))
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"staff_rota_board": staff_rota_board}
