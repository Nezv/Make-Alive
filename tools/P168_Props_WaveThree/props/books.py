"""A stack of books and an open book (S107 batch 25), not lootable: `books`. 0.40 x 0.20 x 0.30 m.

For a table, a shelf or the floor. On the left a stack of five books (cloth, board and paper covers; each turned a
little, with a spine, rounded cover edges, a page block and a bookmark ribbon on the top one), on the right a hardback lying
open with two page blocks that dome up to a gutter, a cover under them and a ribbon across."""
import math

import common as c
from common import kit

W, H, D = 0.40, 0.20, 0.30
HW, HD = W / 2, D / 2


def book(p, cx, cz, w, d, t, yaw, y0, cover, spine_slot):
    """One closed book lying flat: w across x (its spine on the left side), d along z, t thick, bottom at y0."""
    boards = 0.0028
    parts = [
        c.box(-w / 2, w / 2, 0.0, boards, -d / 2, d / 2, slot=cover, bev=0.0012, seg=1),                   # lower board
        c.box(-w / 2, w / 2, t - boards, t, -d / 2, d / 2, slot=cover, bev=0.0012, seg=1),                 # upper board
        c.box(-w / 2, -w / 2 + 0.006, 0.0, t, -d / 2, d / 2, slot=spine_slot, bev=0.0025, seg=2),          # the spine
        c.box(-w / 2 + 0.006, w / 2 - 0.004, boards, t - boards, -d / 2 + 0.004, d / 2 - 0.004, slot="paper", bev=0.0006,
              seg=1),                                                                                      # the page block
    ]
    # the covers overhang the pages on three sides: the page block is inset and the covers show
    for q in parts:
        q.rot("Y", yaw)
        q.move(cx, y0, cz)
        p.add("body", q)


def open_book(p, cx, cz):
    """A hardback open flat, the gutter along x at cz, pages running +-z. 0.22 across x, 0.30 along z."""
    w = 0.220
    cover = [c.box(-w / 2, w / 2, 0.0, 0.0030, -0.150, 0.150, slot="fabric", bev=0.0010, seg=1)]
    # page block, a side profile (z, y) pushed across x: the pages dome up beside a gutter dip in the middle
    def top(d):
        if d >= 0.035:
            return 0.012 + 0.010 * (1 - ((d - 0.035) / 0.110) ** 2)
        return 0.0105 + (0.0220 - 0.0105) * math.sin(math.pi / 2 * d / 0.035)

    for s in (-1, 1):
        pts = [(0.0, 0.0030), (s * 0.140, 0.0030), (s * 0.145, 0.0120)]
        pts += [(s * d, top(d)) for d in [0.145 - 0.145 * k / 20 for k in range(1, 21)]]
        if s < 0:
            pts.reverse()
        cover.append(kit.prism(pts, -w / 2 + 0.006, w / 2 - 0.006, slot="paper", bev=0.0006, seg=1))
    # page edges: a few lines on the block's front edges
    for q in cover:
        q.move(cx, 0.0, cz)
        p.add("body", q)
    # a ribbon marker from the gutter
    p.add("body", c.box(cx + 0.010, cx + 0.018, 0.0105, 0.0112, cz - 0.0, cz + 0.140, slot="plastic", bev=0))


def books():
    p = c.Prop("books", "books")
    # the stack, bottom to top: size (w, d, t), yaw offset, cover slot
    y = 0.0
    x0, z0 = -0.108, -0.02
    for i, (w, d, t, yaw, cov, sp, dx, dz) in enumerate((
            (0.150, 0.215, 0.050, 0.00, "fabric", "plastic", 0.000, 0.000),
            (0.140, 0.205, 0.036, 0.10, "plastic", "metal", 0.004, -0.004),
            (0.145, 0.210, 0.044, -0.07, "wood", "plastic", -0.003, 0.003),
            (0.130, 0.195, 0.030, 0.16, "paper", "fabric", 0.006, 0.004),
            (0.135, 0.200, 0.036, -0.12, "enamel", "plastic", -0.002, -0.003))):
        book(p, x0 + dx, z0 + dz, w, d, t, yaw, y, cov, sp)
        y += t
    # the ribbon on the top one hangs over the edge
    p.add("body", c.box(x0 + 0.064, x0 + 0.070, y, y + 0.0012, z0 + 0.100, z0 + 0.150, slot="plastic", bev=0))
    open_book(p, 0.088, 0.0)
    p.anchors["front"] = (0.0, 0.0, HD + 0.40)
    p.anchors["interact"] = (0.0, 0.05, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HD, HD)]
    return p


BUILDERS = {"books": books}
