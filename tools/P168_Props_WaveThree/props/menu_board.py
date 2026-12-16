"""The wall menu board (S107 batch 56), not lootable: `menu_board`. 1.60 x 0.78 x 0.075 m.

A lit menu above the counter: the origin is at its own bottom, flat backed, the room lifts it. A dark housing with a
light-grey header strip, three menu panels with rows of item/price bars (no lettering) and a picture window with a
round food photo, a rail along the foot."""
import common as c
from common import kit

W, H, D = 1.60, 0.78, 0.075
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.022                     # the panels' face


def housing(p):
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, FACE, slot="plastic", bev=0.006))
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, FACE), (0.0, FRONT - 0.006), (0.006, FRONT), (0.030, FRONT),
                                                  (0.036, FACE + 0.006), (0.036, FACE)], slot="metal", bev=0.001))
    # the header strip
    p.add("body", c.box(-HW + 0.045, HW - 0.045, H - 0.145, H - 0.045, FACE, FACE + 0.012, slot="enamel", bev=0.002,
                        seg=1))
    p.add("body", kit.cyl(0.036, FACE + 0.011, FACE + 0.016, (-0.22, H - 0.095), "z", 18, slot="plastic", bev=0))
    for x0, x1 in ((-0.14, 0.16), (0.20, 0.50)):
        p.add("body", c.box(x0 + 0.1, x1 + 0.1, H - 0.108, H - 0.082, FACE + 0.011, FACE + 0.014, slot="plastic",
                            bev=0, seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.045, 0.075, FACE, FACE + 0.015, slot="metal", bev=0.003, seg=1))


def panels(p):
    top = H - 0.165
    for k, cx in enumerate((-0.535, 0.0, 0.535)):
        x0, x1 = cx - 0.245, cx + 0.245
        p.add("body", c.box(x0, x1, 0.095, top, FACE, FACE + 0.008, slot="paper", bev=0.001, seg=1))
        # a title bar and the item rows
        p.add("body", c.box(x0 + 0.02, x1 - 0.02, top - 0.07, top - 0.025, FACE + 0.008, FACE + 0.013, slot="enamel",
                            bev=0.001, seg=1))
        for i in range(6 if k != 1 else 4):
            y = top - 0.15 - i * 0.068
            p.add("body", c.box(x0 + 0.03, x1 - 0.14, y - 0.011, y + 0.011, FACE + 0.008, FACE + 0.012,
                                slot="plastic", bev=0, seg=1))
            p.add("body", c.box(x1 - 0.105, x1 - 0.03, y - 0.011, y + 0.011, FACE + 0.008, FACE + 0.012,
                                slot="metal", bev=0, seg=1))
    # the picture window in the middle panel, a round photo of a pie on a dark mat
    p.add("body", c.box(-0.215, 0.215, 0.095, 0.280, FACE + 0.008, FACE + 0.012, slot="plastic", bev=0.001, seg=1))
    p.add("body", kit.lathe([(FACE + 0.012, 0.0), (FACE + 0.012, 0.075), (FACE + 0.0135, 0.078), (FACE + 0.0145, 0.06),
                             (FACE + 0.015, 0.0)], (0.0, 0.1875, 0.0), "z", 24, slot="enamel", bev=0))


def menu_board():
    p = c.Prop("menu_board", "menu_board")
    housing(p)
    panels(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 1.5)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"menu_board": menu_board}
