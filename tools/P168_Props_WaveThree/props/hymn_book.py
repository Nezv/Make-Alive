"""The hymn book (P373 batch 62): `hymn_book`. 0.155 x 0.052 x 0.215 m.

A thick closed hymnal lying flat, spine to the left: cloth boards, a rounded spine with raised bands, the page
block set in with leaf lines, a brass cross on the front, a number label and a ribbon marker. Lies on a pew
ledge or a table, origin at its underside."""
import common as c
from common import kit

W, H, D = 0.155, 0.052, 0.215


def hymn_book():
    p = c.Prop("hymn_book", "hymn_book")
    for y in (0.0, 0.043):
        p.add("body", c.box(-0.070, 0.075, y, y + 0.007, -0.105, 0.105, slot="fabric", bev=0.0025))
    # the round spine
    spine = [(-0.062, 0.0), (-0.072, 0.0), (-0.0765, 0.012), (-0.077, 0.025), (-0.0765, 0.038), (-0.072, 0.050),
             (-0.062, 0.050)]
    p.add("body", c.kit.section(spine, -0.105, 0.105, slot="fabric", bev=0.0008, seg=1))
    for z in (-0.070, -0.030, 0.045, 0.080):
        p.add("body", c.box(-0.0775, -0.071, 0.006, 0.044, z, z + 0.006, slot="metal", bev=0.0015, seg=1))
    p.add("body", c.box(-0.062, 0.068, 0.007, 0.043, -0.099, 0.099, slot="paper", bev=0.002, seg=1))
    for y in (0.014, 0.020, 0.026, 0.032, 0.038):
        p.add("body", c.box(0.0679, 0.0684, y, y + 0.0012, -0.097, 0.097, slot="wood", bev=0))
        p.add("body", c.box(-0.060, 0.066, y, y + 0.0012, 0.0989, 0.0994, slot="wood", bev=0))
    p.add("body", c.box(-0.004, 0.006, 0.050, H - 0.0008, -0.060, 0.030, slot="metal", bev=0.0006, seg=1))
    p.add("body", c.box(-0.026, 0.028, 0.050, H - 0.0009, -0.038, -0.028, slot="metal", bev=0.0006, seg=1))
    p.add("body", c.box(-0.030, 0.032, 0.050, H - 0.0012, 0.052, 0.076, slot="paper", bev=0.0004, seg=1))
    p.add("body", c.box(0.010, 0.019, 0.024, 0.0255, 0.095, 0.1075, slot="enamel", bev=0))
    p.add("body", c.box(0.010, 0.019, 0.0, 0.0255, 0.106, 0.1075, slot="enamel", bev=0))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.3)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-0.0775, 0.0775, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"hymn_book": hymn_book}
