"""The window bar counter (S107 batch 61), not lootable: `window_bar`. 1.60 x 1.06 x 0.42 m.

A bar-height ledge along a shop window: a thick wooden top with a rounded front edge and a steel edge trim, a deep
apron under it, three square steel legs on levelling feet at the front and wall brackets behind, and a round steel foot
rail between two end posts at about 25 cm; flat backed against the window wall."""
import common as c
from common import kit

W, H, D = 1.60, 1.06, 0.42
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP0, TOP1 = 1.020, 1.060


def window_bar():
    p = c.Prop("window_bar", "window_bar")
    p.add("body", c.box(-HW, HW, TOP0, TOP1, BACK, FRONT, slot="wood", bev=0.010, seg=3))
    p.add("body", c.box(-HW + 0.020, HW - 0.020, 0.930, TOP0, BACK + 0.005, FRONT - 0.050, slot="wood", bev=0.004, seg=1))
    for x in (-0.700, 0.0, 0.700):
        p.add("body", c.box(x - 0.020, x + 0.020, 0.025, 0.930, FRONT - 0.075, FRONT - 0.035, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.025, FRONT - 0.085, FRONT - 0.025, slot="plastic", bev=0.003, seg=1))
        # a wall bracket behind each leg, and a clip holding the foot rail
        p.add("body", kit.prism([(BACK, 0.560), (BACK + 0.016, 0.560), (BACK + 0.016, 0.700), (BACK + 0.220, 0.930), (BACK, 0.930)],
                                x - 0.012, x + 0.012, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(x - 0.016, x + 0.016, 0.228, 0.272, FRONT - 0.040, FRONT - 0.026, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.0225, -0.740, 0.740, (0.25, FRONT - 0.0265), "x", 14, slot="metal", bev=0.001))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, TOP1, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"window_bar": window_bar}
