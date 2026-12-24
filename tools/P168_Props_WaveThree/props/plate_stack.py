"""A stack of dinner plates (P373), not lootable: `plate_stack`. 0.29 x 0.09 x 0.29 m.

Hand sized, on a counter: six china plates with their rims showing, each a little off the one below, the top one
with a ring line."""
import common as c
from common import kit

N = 6
W, H, D = 0.29, 0.081, 0.29


def plate_stack():
    p = c.Prop("plate_stack", "plate_stack")
    off = [(0, 0), (0.004, -0.002), (-0.003, 0.003), (0.002, 0.004), (-0.005, -0.001), (0.003, -0.002)]
    for i, (x, z) in enumerate(off):
        y = 0.012 * i
        prof = [(y, 0.080), (y + 0.009, 0.110), (y + 0.017, 0.136), (y + 0.021, 0.136), (y + 0.0155, 0.108),
                (y + 0.009, 0.085), (y + 0.008, 0.0)]
        p.add("body", kit.lathe(prof, (x, 0, z), "y", 18 if i < N - 1 else 24, slot="enamel", bev=0))
    x, z = off[-1]
    y = 0.012 * (N - 1)
    p.add("body", kit.lathe([(y + 0.0165, 0.112), (y + 0.0185, 0.118), (y + 0.0176, 0.118), (y + 0.0158, 0.112)],
                            (x, 0, z), "y", 24, closed=True, slot="fabric", bev=0))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.3)
    p.anchors["interact"] = (0.0, 0.08, D / 2)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"plate_stack": plate_stack}
