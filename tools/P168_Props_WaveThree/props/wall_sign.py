"""The framed wall sign (S107 batch 21), not lootable: `wall_sign`. 0.50 x 0.60 x 0.03 m.

A gym poster on a wall: the origin is at its own bottom, flat backed, and the room lifts it. A wooden frame with a mitred
moulding, a paper mat and a darker inner panel carrying a raised barbell (bar, collars, three plates a side) above a
bar of rules (no lettering)."""
import common as c
from common import kit

W, H, D = 0.50, 0.60, 0.03
HW, BACK, FRONT = W / 2, -D / 2, D / 2
F = 0.040                       # frame width
PAPER = 0.000                   # the poster's face


def wall_sign():
    p = c.Prop("wall_sign", "wall_sign")
    # frame: four bars, mitred as a loft round the panel
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, FRONT - 0.006), (0.004, FRONT), (F - 0.006, FRONT),
                                                  (F, FRONT - 0.008), (F, BACK)], slot="wood", bev=0.0008))
    # the backing board
    p.add("body", c.box(-HW + F, HW - F, F, H - F, BACK, BACK + 0.006, slot="wood", bev=0.001, seg=1))
    # the poster: paper, a plastic inner panel, and the relief on it
    p.add("body", c.box(-HW + F, HW - F, F, H - F, BACK + 0.006, PAPER, slot="paper", bev=0.001, seg=1))
    p.add("body", c.box(-0.185, 0.185, 0.130, 0.510, PAPER, PAPER + 0.003, slot="plastic", bev=0.001, seg=1))
    # the barbell: bar, collars, plates (large to small away from the middle)
    z0, z1 = PAPER + 0.003, PAPER + 0.0075
    cy = 0.330
    p.add("body", c.box(-0.170, 0.170, cy - 0.006, cy + 0.006, z0, z1, slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):
        for x0, x1, hh in ((0.040, 0.064, 0.150), (0.066, 0.086, 0.120), (0.088, 0.104, 0.090)):
            xa, xb = sorted((s * x0, s * x1))
            p.add("body", c.box(xa, xb, cy - hh / 2, cy + hh / 2, z0, z1, slot="enamel" if hh > 0.1 else "paper",
                                bev=0.0014, seg=1))
        xa, xb = sorted((s * 0.106, s * 0.118))
        p.add("body", c.box(xa, xb, cy - 0.016, cy + 0.016, z0, z1, slot="metal", bev=0.001, seg=1))
    # a bar of rules under it (stand-ins for the words)
    for i, (w, y) in enumerate(((0.280, 0.230), (0.220, 0.205), (0.250, 0.180))):
        p.add("body", c.box(-w / 2, w / 2, y - 0.006, y + 0.006, PAPER + 0.003, PAPER + 0.0045, slot="paper", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_sign": wall_sign}
