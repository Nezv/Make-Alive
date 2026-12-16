"""The counter sneeze guard (S107 batch 59), not lootable: `sneeze_guard`. 1.20 x 0.55 x 0.34 m.

Stands on the pass of a burger counter: a stainless foot rail, two bent-tube end brackets, a sloped glass roof and a
vertical front pane hanging from it with a polished edge strip, a small steel clamp at each pane corner."""
import common as c
from common import kit

W, H, D = 1.20, 0.55, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZB, ZF = -0.12, 0.14


def sneeze_guard():
    p = c.Prop("sneeze_guard", "sneeze_guard")
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.0, 0.018, BACK + 0.01, ZB + 0.03, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        x = s * (HW - 0.03)
        p.add("body", c.box(x - 0.03, x + 0.03, 0.0, 0.012, BACK + 0.005, FRONT - 0.005, slot="metal", bev=0.003, seg=1))
        p.add("body", kit.sweep([(ZB, 0.012), (ZB, 0.50), (ZF, 0.40), (ZF, 0.18)], 0.022, 0.022, x=x, round_=True,
                                path_r=0.03, n=8, slot="metal", bev=0))
    x0, x1 = -HW + 0.045, HW - 0.045
    # the sloped roof pane and the front pane, thin, with polished edge strips
    p.add("body", kit.prism([(ZB - 0.02, 0.512), (ZF + 0.02, 0.412), (ZF + 0.02, 0.418), (ZB - 0.02, 0.518)], x0, x1,
                            slot="fabric", bev=0.0005, seg=1))
    p.add("body", c.box(x0, x1, 0.18, 0.41, ZF - 0.003, ZF + 0.003, slot="fabric", bev=0.0005, seg=1))
    p.add("body", c.box(x0, x1, 0.176, 0.184, ZF - 0.006, ZF + 0.006, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.prism([(ZF - 0.006, 0.405), (ZF + 0.024, 0.395), (ZF + 0.026, 0.43), (ZF - 0.006, 0.43)], x0, x1,
                            slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):
        p.add("body", c.box(s * (HW - 0.065) - 0.015, s * (HW - 0.065) + 0.015, 0.20, 0.23, ZF - 0.012, ZF + 0.012,
                            slot="metal", bev=0.002, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sneeze_guard": sneeze_guard}
