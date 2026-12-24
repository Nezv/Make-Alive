"""A stack of folded bath and hand towels (P373), not lootable: `towel_stack`. 0.40 x 0.30 x 0.30 m.

Stands on a shelf or a table, origin at its own bottom: three bath towels folded in three, their rounded fold to the
front with the layers showing at the sides and a woven band, two hand towels and a washcloth on top."""
import common as c
from common import kit

W, H, D = 0.40, 0.30, 0.30


def towel(p, x, y, z, w, d, h, slot, band="paper", turn=0.0):
    hw, hd = w / 2, d / 2
    # two leaves joined by the rounded fold at the front
    prof = [(-hd, y, 0.008), (hd, y, h * 0.48), (hd, y + h, h * 0.48), (-hd, y + h, 0.008), (-hd, y + h * 0.58, 0.004),
            (hd * 0.45, y + h * 0.52), (hd * 0.45, y + h * 0.48), (-hd, y + h * 0.42, 0.004)]
    pieces = [kit.prism(prof, -hw, hw, slot=slot, bev=0.005, seg=1)]
    for t in (-0.62, 0.55):
        pieces.append(c.box(t * hw, t * hw + 0.022, y + h * 0.80, y + h + 0.0012, -hd + 0.001, hd - h * 0.45, slot=band, bev=0, seg=1))
    for pc in pieces:
        p.add("body", pc.rot("Y", turn, (0, 0, 0)).move(x, 0.0, z))


def towel_stack():
    p = c.Prop("towel_stack", "towel_stack")
    y = 0.0
    for i, (slot, band, dx, turn) in enumerate((("paper", "fabric", 0.000, 0.0), ("fabric", "paper", 0.006, 0.035),
                                                ("paper", "fabric", -0.005, -0.025))):
        towel(p, dx, y, -0.004, 0.370, 0.270, 0.058, slot, band, turn)
        y += 0.0585
    for slot, band, dx, turn in (("enamel", "fabric", -0.020, 0.07), ("fabric", "paper", -0.014, -0.04)):
        towel(p, dx, y, -0.008, 0.260, 0.200, 0.040, slot, band, turn)
        y += 0.0405
    towel(p, -0.020, y, -0.010, 0.140, 0.130, 0.028, "paper", "enamel", 0.14)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.40)
    p.anchors["interact"] = (0.0, 0.14, D / 2)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"towel_stack": towel_stack}
