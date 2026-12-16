"""A pallet of flour sacks (S107 batch 56), not lootable: `flour_sack_pallet`. 1.20 x 0.84 x 0.80 m.

The pizzeria's dry store: a wooden pallet (three stringers, boards top and bottom) stacked with 25 kg paper sacks, five
full layers and a part layer on top. Each sack is a fat pillow with a stitched, folded top."""
import common as c
from common import kit

W, H, D = 1.20, 0.84, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.14                     # the pallet's top face
SACK_H = 0.115


def pallet(p):
    for z in (-0.355, 0.0, 0.355):          # the stringers run along x
        p.add("body", c.box(-HW, HW, 0.022, 0.116, z - 0.045, z + 0.045, slot="wood", bev=0.002, seg=1))
    for x in (-0.55, 0.0, 0.55):            # the bottom boards run across
        p.add("body", c.box(x - 0.05, x + 0.05, 0.0, 0.022, BACK, FRONT, slot="wood", bev=0.002, seg=1))
    for i in range(7):                      # seven top boards
        x = -0.55 + i * (1.10 / 6)
        p.add("body", c.box(x - 0.05, x + 0.05, 0.116, DECK, BACK, FRONT, slot="wood", bev=0.002, seg=1))


def sack(p, cx, y0, cz, flip):
    """One sack lying flat, long side along x; the stitched fold sits on the short ends."""
    p.add("sacks", c.box(cx - 0.295, cx + 0.295, y0, y0 + SACK_H, cz - 0.195, cz + 0.195, slot="paper", bev=0.026,
                         seg=2))
    s = 1 if flip else -1
    p.add("sacks", c.box(cx + s * 0.255, cx + s * 0.292, y0 + SACK_H - 0.004, y0 + SACK_H + 0.003, cz - 0.17, cz + 0.17,
                         slot="plastic", bev=0.001, seg=1))
    p.add("sacks", c.box(cx + s * 0.255, cx + s * 0.262, y0 + SACK_H + 0.002, y0 + SACK_H + 0.005, cz - 0.17, cz + 0.17,
                         slot="paper", bev=0.0005, seg=1))


def stack(p):
    for layer in range(6):
        y0 = DECK + layer * SACK_H
        rows = (-0.2, 0.2)
        for r, z in enumerate(rows):
            for k, x in enumerate((-0.30, 0.30)):
                if layer == 5 and not (z > 0 and x < 0 or z > 0 and x > 0):
                    continue            # the top layer is part used: one row only
                jitter = 0.004 * (1 if (layer + r) % 2 else -1)
                sack(p, x + jitter, y0, z, (layer + k) % 2 == 0)


def flour_sack_pallet():
    p = c.Prop("flour_sack_pallet", "flour_sack_pallet")
    pallet(p)
    stack(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.5, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"flour_sack_pallet": flour_sack_pallet}
