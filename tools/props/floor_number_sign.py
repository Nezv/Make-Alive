"""The stair landing floor-number sign (S107 batch 53), not lootable: `floor_number_sign`. 0.42 x 0.42 x 0.032 m.

Hung on the stairwell wall at a landing, flat backed, so the origin is at its own bottom and the room lifts it:
a dark square plate with a pale face tiled in four, one big block digit (3) built from raised bars in the middle,
two short rule bars under it and corner screws. Square and digit-led, unlike the framed poster `wall_sign`."""
import common as c
from common import kit

W, H, D = 0.42, 0.42, 0.032
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.010                       # front of the pale face; the digit bars stand proud of it


def bars(p, cx, cy):
    """The digit 3 from five raised bars: three horizontals and the two right verticals."""
    w, h, t = 0.150, 0.230, 0.034
    for dy in (h / 2, 0.0, -h / 2):
        p.add("body", c.box(cx - w / 2, cx + w / 2, cy + dy - t / 2, cy + dy + t / 2, FACE, FRONT,
                            slot="plastic", bev=0.001, seg=1))
    for ya, yb in ((cy + t / 2, cy + h / 2 - t / 2), (cy - h / 2 + t / 2, cy - t / 2)):
        p.add("body", c.box(cx + w / 2 - t, cx + w / 2, ya, yb, FACE, FRONT,
                            slot="plastic", bev=0.001, seg=1))


def floor_number_sign():
    p = c.Prop("floor_number_sign", "floor_number_sign")
    # the dark plate, then the pale face in four tiles with panel gaps behind the digit
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, FACE - 0.004, slot="plastic", bev=0.003, seg=1))
    for i in range(2):
        for j in range(2):
            x0 = -HW + 0.020 + i * (W - 0.040) / 2
            y0 = 0.020 + j * (H - 0.040) / 2
            p.add("body", c.box(x0, x0 + (W - 0.043) / 2, y0, y0 + (H - 0.043) / 2, FACE - 0.004, FACE,
                                slot="enamel", bev=0.001, seg=1))
    bars(p, 0.0, 0.255)
    # two rule bars under the digit, stand-ins for the word for the floor
    for y, w in ((0.095, 0.190), (0.062, 0.130)):
        p.add("body", c.box(-w / 2, w / 2, y - 0.008, y + 0.008, FACE, FACE + 0.004, slot="plastic",
                            bev=0.0008, seg=1))
    # corner screws on the face
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.add("body", kit.cyl(0.008, FACE, FACE + 0.004, (sx * (HW - 0.032), H / 2 + sy * (H / 2 - 0.032)),
                                  "z", 10, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"floor_number_sign": floor_number_sign}
