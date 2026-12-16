"""The little book rack on a desk (S107), lootable: `book_rack_closed` (full) and `book_rack_open` (bare).
0.60 x 0.25 x 0.20 m.

The reference's rack: two tall rounded ends, a floor board between them and a rail behind. Books stand in runs of
different heights, one run lies in a small stack and the last book leans. Its origin is at its own bottom."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.25, 0.20
HW, BACK, FRONT = W / 2 - 0.003, -D / 2, D / 2     # the screw caps take the last 3 mm
END = 0.022
SHELF0, SHELF1 = 0.016, 0.034


def rack(p):
    end = [(BACK, 0.0), (FRONT, 0.0, 0.006), (FRONT, 0.150, 0.030), (0.045, H, 0.040), (BACK, H, 0.012)]
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - END), s * HW))
        p.add("body", kit.prism(end, x0, x1, slot="wood", bev=0.0025, seg=2))
    p.add("body", c.box(-HW + END, HW - END, SHELF0, SHELF1, BACK + 0.004, FRONT - 0.006, bev=0.003))
    p.add("body", c.box(-HW + END, HW - END, 0.105, 0.140, BACK, BACK + 0.012, bev=0.003))
    for s in (-1, 1):
        for y, z in ((0.025, -0.050), (0.025, 0.050)):
            p.add("body", kit.lathe([(0.0, 0.007), (0.002, 0.006), (0.003, 0.0)], (s * HW, y, z), "x", 10,
                                    slot="metal", bev=0) if s > 0 else
                  kit.lathe([(-0.003, 0.0), (-0.002, 0.006), (0.0, 0.007)], (-HW, y, z), "x", 10, slot="metal", bev=0))


def book(x, w, h, d, slot, band=True, y=SHELF1, front=0.078):
    """A standing book, spine forward: a U of cover round a block of pages, with a title band."""
    x1, zb, t = x + w, front - d, 0.0035
    cover = kit.plan([(x, zb), (x, front, 0.005), (x1, front, 0.005), (x1, zb), (x1 - t, zb), (x1 - t, front - 0.006),
                      (x + t, front - 0.006), (x + t, zb)], y, y + h, slot=slot, bev=0.0006, seg=1)
    out = [cover, c.box(x + t, x1 - t, y, y + h - 0.004, zb + 0.004, front - 0.006, slot="paper", bev=0)]
    if band:
        other = "paper" if slot != "enamel" else "plastic"
        out.append(c.box(x + 0.003, x1 - 0.003, y + h * 0.66, y + h * 0.82, front - 0.001, front + 0.0012, slot=other,
                         bev=0))
    return out


def books(p):
    x = -HW + END + 0.001
    for w, h, d, slot, band in ((0.022, 0.176, 0.135, "fabric", True), (0.019, 0.164, 0.128, "enamel", True),
                                (0.034, 0.192, 0.150, "plastic", True), (0.020, 0.150, 0.120, "wood", False),
                                (0.026, 0.158, 0.130, "fabric", True)):
        p.add("books", *book(x, w, h, d, slot, band))
        x += w + 0.0008
    # a few lying flat
    y = SHELF1
    left = x + 0.010
    for i, (thick, long, d, slot) in enumerate(((0.026, 0.118, 0.145, "plastic"), (0.020, 0.110, 0.134, "enamel"),
                                                (0.022, 0.098, 0.128, "fabric"), (0.018, 0.088, 0.118, "wood"))):
        off = (0.0, 0.006, 0.010, 0.020)[i]
        for q in book(0.0, thick, long, d, slot, y=0.0, front=0.074 - 0.004 * i):
            q.rot("Z", -math.pi / 2)                       # up becomes +x, thickness goes down from 0
            q.move(left + off, y + thick, 0.0)
            p.add("books", q)
        y += thick
    x = left + 0.132
    for w, h, d, slot, band in ((0.030, 0.196, 0.152, "enamel", True), (0.024, 0.204, 0.140, "plastic", True),
                                (0.021, 0.182, 0.132, "fabric", False), (0.036, 0.170, 0.146, "wood", True),
                                (0.019, 0.188, 0.126, "plastic", True)):
        p.add("books", *book(x, w, h, d, slot, band))
        x += w + 0.0008
    # the last leans on the right end
    w, h, lean = 0.024, 0.168, math.radians(11)
    x1 = HW - END - h * math.sin(lean) - 0.0005            # its lower right corner; the top touches the end board
    for q in book(x1 - w, w, h, 0.132, "fabric"):
        q.rot("Z", -lean, (x1, SHELF1, 0.0))
        p.add("books", q)


def book_rack(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"book_rack_{state}", "book_rack", state, f"book_rack_{other}", lootable=True)
    rack(p)
    if state == "closed":
        books(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.14, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"book_rack_closed": lambda: book_rack("closed"), "book_rack_open": lambda: book_rack("open")}
