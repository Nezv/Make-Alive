"""The age check sign (S107 batch 59), not lootable: `age_check_sign`. 0.30 x 0.22 x 0.014 m.

A small counter or wall plate, origin at its own bottom and flat backed: a pale enamel plate with a dark border, a
heavy ring on the left holding two bold bars (an age number without digits), and three ruled lines of small print to
the right, with a small calendar square under them."""
import common as c
from common import kit

W, H, D = 0.30, 0.22, 0.014
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Z0 = BACK + 0.006


def age_check_sign():
    p = c.Prop("age_check_sign", "age_check_sign")
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, FRONT - 0.003), (0.002, FRONT), (0.014, FRONT),
                                                  (0.016, FRONT - 0.003), (0.016, BACK)], slot="plastic", bev=0.0006))
    p.add("body", c.box(-HW + 0.016, HW - 0.016, 0.016, H - 0.016, BACK, Z0, slot="enamel", bev=0.0008, seg=1))
    cx, cy = -0.070, 0.110
    p.add("body", kit.lathe([(Z0, 0.062), (FRONT - 0.002, 0.062), (FRONT - 0.002, 0.047), (Z0, 0.047)], (cx, cy, 0.0), "z",
                            28, closed=True, slot="plastic", bev=0.0006))
    for dx in (-0.020, 0.020):
        p.add("body", c.box(cx + dx - 0.008, cx + dx + 0.008, cy - 0.028, cy + 0.028, Z0, FRONT - 0.003, slot="plastic",
                            bev=0.0008, seg=1))
    p.add("body", c.box(cx - 0.018, cx + 0.018, cy + 0.009, cy + 0.019, Z0, FRONT - 0.003, slot="plastic", bev=0.0006, seg=1))
    for y, w in ((0.150, 0.100), (0.126, 0.080), (0.102, 0.092)):
        p.add("body", c.box(0.010, 0.010 + w, y - 0.007, y + 0.007, Z0, Z0 + 0.0016, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(0.020, 0.100, 0.034, 0.088, Z0, Z0 + 0.0016, slot="metal", bev=0, seg=1))
    for i in range(1, 4):
        p.add("body", c.box(0.020 + 0.080 * i / 4 - 0.0005, 0.020 + 0.080 * i / 4 + 0.0005, 0.034, 0.088, Z0 + 0.0016, Z0 + 0.0024,
                            slot="enamel", bev=0, seg=1))
    p.add("body", c.box(0.020, 0.100, 0.070, 0.088, Z0 + 0.0016, Z0 + 0.0024, slot="plastic", bev=0, seg=1))
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.4)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"age_check_sign": age_check_sign}
