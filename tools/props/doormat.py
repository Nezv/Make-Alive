"""The entrance doormat (S107 batch 33), not lootable: `doormat`. 0.90 x 0.02 x 0.60 m.

Lying flat inside a door: a dark rubber base, a fabric field, ribs running front to back across it and a plain
border all round, so the pattern reads from above at the door.

The base, field, border and ribs are laid out on one shared grid (0.06 m columns at the rib pitch, field rows
front to back), each rib segment centred on its field tile: a large flat face made of one quad shades as two
big triangles, and any detail laid on it (a rib on the field, the field on the base) can be painted over a
whole triangle of it. Tiled to the details, every flat panel shades evenly."""
import common as c
from common import kit  # noqa: F401  (the family imports kit beside common)

W, H, D = 0.90, 0.02, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
COLS = [-HW + 0.06 * i for i in range(16)]             # column edges, -0.45 .. 0.45
ROWS = [BACK, -0.255, -0.085, 0.085, 0.255, FRONT]    # row edges front to back


def mat(p):
    for i in range(15):
        x0, x1 = COLS[i], COLS[i + 1]
        for j in range(5):
            z0, z1 = ROWS[j], ROWS[j + 1]
            # the rubber base under everything
            p.add("body", c.box(x0, x1, 0.0, 0.010, z0, z1, slot="plastic", bev=0, seg=1))
            field = 1 <= i <= 13 and 1 <= j <= 3
            border = (i in (0, 14) and 1 <= j <= 3) or (j in (0, 4) and 1 <= i <= 13)
            if field:
                # a tile of the fabric field, with a rib segment centred on it
                p.add("body", c.box(x0, x1, 0.010, 0.015, z0, z1, slot="fabric", bev=0, seg=1))
                xc = (x0 + x1) / 2
                p.add("body", c.box(xc - 0.016, xc + 0.016, 0.015, H, z0, z1, slot="plastic", bev=0, seg=1))
            elif border:
                # the border band round the field, standing level with the ribs
                p.add("body", c.box(x0, x1, 0.010, H, z0, z1, slot="fabric", bev=0, seg=1))


def doormat():
    p = c.Prop("doormat", "doormat")
    mat(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"doormat": doormat}
