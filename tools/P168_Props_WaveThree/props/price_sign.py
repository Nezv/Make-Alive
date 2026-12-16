"""The shelf price sign (S107 batch 53), not lootable: `price_sign`. 0.48 x 0.36 x 0.040 m.

Hung from the shelf rail over the goods it prices, flat backed, so the origin is at its own bottom and the room
lifts it: a dark-backed pale card in tile rows, clipped along its top edge, carrying two short label bars, one
large price built from block digit bars (2.99, no lettering) over a rule, and corner screws. The `price_tag`
below it on the shelf edge is the small one; this is the sign you read down the aisle."""
import common as c
from common import kit

W, H, D = 0.48, 0.36, 0.040
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.012                       # front of the pale card; digits and bars stand proud of it
SEGS = {"2": "abged", "9": "abcdfg"}


def digit(p, cx, cy, ch):
    """One block digit from seven-seg style bars, 0.074 wide by 0.130 tall."""
    w, h, t = 0.074, 0.130, 0.020
    for k in SEGS[ch]:
        if k == "a":
            x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy + h / 2 - t, cy + h / 2
        elif k == "g":
            x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - t / 2, cy + t / 2
        elif k == "d":
            x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy - h / 2 + t
        elif k == "b":
            x0, x1, y0, y1 = cx + w / 2 - t, cx + w / 2, cy + t / 2, cy + h / 2 - t
        elif k == "c":
            x0, x1, y0, y1 = cx + w / 2 - t, cx + w / 2, cy - h / 2 + t, cy - t / 2
        elif k == "e":
            x0, x1, y0, y1 = cx - w / 2, cx - w / 2 + t, cy - h / 2 + t, cy - t / 2
        else:  # f
            x0, x1, y0, y1 = cx - w / 2, cx - w / 2 + t, cy + t / 2, cy + h / 2 - t
        p.add("body", c.box(x0, x1, y0, y1, FACE, FRONT, slot="plastic", bev=0.0008, seg=1))


def price_sign():
    p = c.Prop("price_sign", "price_sign")
    # dark backing, then the pale card in three columns by two rows of tiles
    p.add("body", c.box(-HW, HW, 0.0, 0.325, BACK, FACE - 0.004, slot="plastic", bev=0.003, seg=1))
    for i in range(3):
        for j in range(2):
            x0 = -HW + 0.018 + i * (W - 0.036) / 3
            y0 = 0.018 + j * (0.325 - 0.036) / 2
            p.add("body", c.box(x0, x0 + (W - 0.042) / 3, y0, y0 + (0.325 - 0.042) / 2, FACE - 0.004, FACE,
                                slot="enamel", bev=0.001, seg=1))
    # the clip rail along the top edge: a metal bar with two clamp blocks over the card's top corners
    p.add("body", c.box(-HW + 0.020, HW - 0.020, 0.325, H, BACK + 0.004, FRONT - 0.008, slot="metal",
                        bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (HW - 0.075), sx * (HW - 0.020)))
        p.add("body", c.box(x0, x1, 0.300, 0.350, FACE, FRONT - 0.004, slot="plastic", bev=0.001, seg=1))
        p.add("body", kit.cyl(0.009, FRONT - 0.004, FRONT, (sx * (HW - 0.048), 0.325), "z", 10,
                              slot="metal", bev=0))
    # two short label bars at the top of the card
    for y, w in ((0.285, 0.240), (0.258, 0.170)):
        p.add("body", c.box(-w / 2, w / 2, y - 0.008, y + 0.008, FACE, FACE + 0.004, slot="plastic",
                            bev=0.0008, seg=1))
    # the price: 2 . 9 9 in block bars, the point a low square between the pairs
    digit(p, -0.150, 0.150, "2")
    digit(p, 0.012, 0.150, "9")
    digit(p, 0.118, 0.150, "9")
    p.add("body", c.box(-0.062, -0.044, 0.085, 0.103, FACE, FRONT, slot="plastic", bev=0.0008, seg=1))
    # a rule under the price and corner screws
    p.add("body", c.box(-0.190, 0.190, 0.038, 0.052, FACE, FACE + 0.004, slot="plastic", bev=0.0008, seg=1))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.008, FACE, FACE + 0.004, (sx * (HW - 0.030), 0.030), "z", 10, slot="metal",
                              bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.17, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"price_sign": price_sign}
