"""The produce origin placard (S107 batch 53), not lootable: `origin_sign`. 0.62 x 0.40 x 0.035 m.

Hung on the wall or the produce-case rail over the bins it describes, flat backed, so the origin is at its own
bottom and the room lifts it: a dark-backed pale card in tile rows, a raised map-pin badge on the left (disc over
a point, with a pale centre), three text bars beside it and a dark band along the foot with two pale bars on it.
The pin says "where from" with no flag and no lettering; the numeral-led `price_sign` is its shelf neighbour."""
import common as c
from common import kit

W, H, D = 0.62, 0.40, 0.035
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.012                       # front of the pale card; badge and bars stand proud of it
PIN_X, PIN_Y = -0.185, 0.245


def origin_sign():
    p = c.Prop("origin_sign", "origin_sign")
    # dark backing, then the pale card in three columns by two rows of tiles
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, FACE - 0.004, slot="plastic", bev=0.003, seg=1))
    for i in range(3):
        for j in range(2):
            x0 = -HW + 0.018 + i * (W - 0.036) / 3
            y0 = 0.018 + j * (H - 0.036) / 2
            p.add("body", c.box(x0, x0 + (W - 0.042) / 3, y0, y0 + (H - 0.042) / 2, FACE - 0.004, FACE,
                                slot="enamel", bev=0.001, seg=1))
    # the map pin: a dark disc, its point below, and a pale centre disc on the face
    p.add("body", kit.cyl(0.082, FACE, FRONT - 0.004, (PIN_X, PIN_Y), "z", 24, slot="plastic", bev=0))
    pin = kit.section([(PIN_X - 0.048, PIN_Y - 0.062), (PIN_X + 0.048, PIN_Y - 0.062), (PIN_X, PIN_Y - 0.145)],
                      FACE, FRONT - 0.004, slot="plastic", bev=0, seg=1)
    p.add("body", pin)
    p.add("body", kit.cyl(0.047, FRONT - 0.004, FRONT - 0.002, (PIN_X, PIN_Y), "z", 20, slot="enamel", bev=0))
    p.add("body", kit.cyl(0.016, FRONT - 0.002, FRONT, (PIN_X, PIN_Y), "z", 12, slot="plastic", bev=0))
    # three text bars beside the pin, the middle one shorter
    for y, x1 in ((0.310, 0.265), (0.245, 0.185), (0.180, 0.240)):
        p.add("body", c.box(-0.045, x1, y - 0.011, y + 0.011, FACE, FACE + 0.004, slot="plastic",
                            bev=0.0008, seg=1))
    # the dark foot band, tiled in three, with two pale bars on it
    for i in range(3):
        x0 = -HW + 0.018 + i * (W - 0.036) / 3
        p.add("body", c.box(x0, x0 + (W - 0.042) / 3, 0.018, 0.088, FACE, FACE + 0.003, slot="plastic",
                            bev=0.001, seg=1))
    for x, w in ((-0.150, 0.180), (0.160, 0.140)):
        p.add("body", c.box(x - w / 2, x + w / 2, 0.043, 0.063, FACE + 0.003, FRONT - 0.0015, slot="enamel",
                            bev=0, seg=1))
    # corner screws
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.add("body", kit.cyl(0.008, FACE, FACE + 0.004, (sx * (HW - 0.030), H / 2 + sy * (H / 2 - 0.030)),
                                  "z", 10, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"origin_sign": origin_sign}
