"""The diner booth bench (P373 batch 64): `booth_bench`. 1.30 x 1.15 x 0.68 m.

One side of a booth: a recessed wooden plinth, a thick seat cushion with a piped front edge, a tall back of
upholstered channels leaning a little, a wooden cap rail and panelled end boards."""
import math

import common as c
from common import kit

W, H, D = 1.30, 1.15, 0.68
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def booth_bench():
    p = c.Prop("booth_bench", "booth_bench")
    p.add("body", c.box(-0.610, 0.610, 0.0, 0.080, BACK + 0.04, FRONT - 0.09, slot="plastic", bev=0.003))
    p.add("body", c.box(-0.610, 0.610, 0.080, 0.350, BACK + 0.02, FRONT - 0.045, slot="wood", bev=0.006))
    for x0 in (-0.575, 0.025):
        p.add("body", c.frame_loft(x0, x0 + 0.550, 0.115, 0.315, [(0.0, FRONT - 0.045), (0.0, FRONT - 0.035),
                                                               (0.022, FRONT - 0.035), (0.034, FRONT - 0.044)],
                                   slot="wood", closed=False))
    # the seat cushion with its piping
    size = (1.215, 0.130, 0.500)
    mid = c.Vector((0.0, 0.412, 0.080))
    p.add("body", c.soft_box(size, 0.040, lambda q: q + mid + c.Vector((0.0, 0.010 * max(0.0, q.y) / 0.065 *
                             (1 - (q.x / 0.62) ** 2) * (1 - (q.z / 0.26) ** 2), 0.0)), flat=(14, 1, 8), round_=3))
    p.add("body", c.tube(c.top_edge_loop(size, 0.040, 0.001, 1, lambda q: q + mid), 0.006, 6, slot="plastic"))
    # the back: a board and seven rolls, leaning away as they rise
    lean = -math.radians(7)
    pivot = (0.0, 0.45, -0.155)
    board = c.box(-0.610, 0.610, 0.420, 1.100, -0.260, -0.190, slot="wood", bev=0.004)
    p.add("body", board.rot_x(lean, pivot))
    n = 7
    step = 1.215 / n
    for i in range(n):
        x = -0.6075 + step * (i + 0.5)
        roll = c.soft_box((step - 0.004, 0.520, 0.110), 0.045,
                          lambda q, x=x: q + c.Vector((x, 0.730, -0.155)), flat=(2, 6, 1), round_=3)
        p.add("body", roll.rot_x(lean, pivot))
    top = c.soft_box((1.215, 0.110, 0.115), 0.050, lambda q: q + c.Vector((0.0, 1.050, -0.153)), flat=(14, 1, 1), round_=3)
    p.add("body", top.rot_x(lean, pivot))
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.350, 1.110, BACK + 0.005, BACK + 0.035, slot="wood", bev=0.004))
    cap = c.box(-HW, HW, 1.100, H, BACK, BACK + 0.130, slot="wood", bev=0.014, seg=3)
    p.add("body", cap)
    # the end boards, rounded at the top, running down to the floor
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.610, s * HW))
        p.add("body", kit.prism([(BACK, 0.0), (FRONT - 0.04, 0.0), (FRONT - 0.04, 0.520, 0.09), (-0.105, 0.580, 0.06),
                                 (-0.165, 1.100), (BACK, 1.100)], x0, x1, slot="wood", bev=0.008, seg=2))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.48, FRONT - 0.05)
    p.col = [(-HW, HW, 0.0, 0.48, BACK, FRONT), (-HW, HW, 0.48, H, BACK, -0.10)]
    return p


BUILDERS = {"booth_bench": booth_bench}
