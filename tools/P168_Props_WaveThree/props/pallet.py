"""A wooden pallet (S107, batch 17). 1.20 x 0.15 x 0.80 m, the long side to the front.

Five deck boards over three cross boards, nine blocks and three bottom boards, so the fork openings show from every
side. pallet_load stands on the same deck."""
import common as c
from common import kit

W, H, D = 1.20, 0.15, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BOARD = 0.022
BLOCK_W, BLOCK_D = 0.145, 0.100
XS = (-HW + BLOCK_W / 2, 0.0, HW - BLOCK_W / 2)
ZS = (BACK + BLOCK_D / 2, 0.0, FRONT - BLOCK_D / 2)


def deck(p, part="body"):
    for i, z in enumerate(ZS):
        p.add(part, c.box(-HW, HW, 0.0, BOARD, z - BLOCK_D / 2, z + BLOCK_D / 2, bev=0.004, seg=1))
        for j, x in enumerate(XS):
            nudge = 0.002 * ((i + 2 * j) % 3 - 1) if x == 0.0 and z == 0.0 else 0.0
            p.add(part, c.box(x - BLOCK_W / 2 + nudge, x + BLOCK_W / 2 + nudge, BOARD, H - 2 * BOARD,
                              z - BLOCK_D / 2, z + BLOCK_D / 2, bev=0.004, seg=1))
    for x in XS:
        p.add(part, c.box(x - BLOCK_W / 2, x + BLOCK_W / 2, H - 2 * BOARD, H - BOARD, BACK, FRONT, bev=0.002, seg=1))
    widths = (0.145, 0.100, 0.145, 0.100, 0.145)
    gap = (D - sum(widths)) / 4
    z = BACK
    for i, w in enumerate(widths):
        # sawn ends are never quite level with each other
        a, b = (0.0, 0.004, 0.0, 0.002, 0.0)[i], (0.0, 0.0, 0.005, 0.0, 0.003)[i]
        p.add(part, c.box(-HW + a, HW - b, H - BOARD, H, z, z + w, bev=0.003, seg=2))
        # two nail heads over each cross board
        for x in XS:
            for dz in (-w / 4, w / 4):
                p.add(part, c.disc((x, H + 0.0004, z + w / 2 + dz), "+y", 0.006, n=6))
        z += w + gap


def pallet():
    p = c.Prop("pallet", "pallet")
    deck(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, H, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pallet": pallet}
