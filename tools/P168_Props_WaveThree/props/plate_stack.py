"""A stack of dinner plates (P373), not lootable: `plate_stack`. 0.29 x 0.09 x 0.29 m.

Hand sized, on a counter: six china plates with round rolled rims, each a little off the one below, the top one with
a ring line."""
import common as c
from common import kit

N = 6
SIDES = 40
W, H, D = 0.29, 0.081, 0.29


def plate_stack():
    p = c.Prop("plate_stack", "plate_stack")
    off = [(0, 0), (0.003, -0.002), (-0.002, 0.002), (0.002, 0.003), (-0.003, -0.001), (0.002, -0.002)]
    for i, (x, z) in enumerate(off):
        y = 0.012 * i
        prof = [(y, 0.080), (y + 0.008, 0.106), (y + 0.0150, 0.132), (y + 0.0170, 0.1375), (y + 0.0195, 0.1385),
                (y + 0.0210, 0.136), (y + 0.0200, 0.131), (y + 0.0155, 0.108), (y + 0.009, 0.085), (y + 0.008, 0.0)]
        p.add("body", kit.lathe(prof, (x, 0, z), "y", SIDES, slot="enamel", bev=0))
    x, z = off[-1]
    y = 0.012 * (N - 1)
    p.add("body", kit.lathe([(y + 0.0165, 0.112), (y + 0.0185, 0.118), (y + 0.0176, 0.118), (y + 0.0158, 0.112)],
                            (x, 0, z), "y", SIDES, closed=True, slot="fabric", bev=0))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.3)
    p.anchors["interact"] = (0.0, 0.08, D / 2)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"plate_stack": plate_stack}
