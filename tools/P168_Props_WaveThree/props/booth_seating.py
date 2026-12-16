"""The back-to-back booth seating (S107 batch 57), not lootable: `booth_seating`. 1.80 x 1.12 x 0.92 m.

A freestanding double banquette for the burger bar's dining floor: a wooden plinth, a shared tall wooden spine with a
cap rail, and on each side a seat cushion and a channelled back cushion (five padded panels with piping between them),
so people sit facing away from each other. Both long sides are open, the ends are plain wood."""
import common as c
from common import kit

W, H, D = 1.80, 1.12, 0.92
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SPINE = 0.045                    # half thickness of the spine
SEAT = 0.46                      # top of the seat cushion
N = 5


def body(p):
    p.add("body", c.box(-HW, HW, 0.0, 0.17, BACK, FRONT, slot="wood", bev=0.004))
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.0, 0.03, BACK + 0.012, FRONT - 0.012, slot="plastic", bev=0.002, seg=1))
    # the spine and the cap rail
    p.add("body", c.box(-HW, HW, 0.17, 1.06, -SPINE, SPINE, slot="wood", bev=0.004))
    p.add("body", c.box(-HW, HW, 1.06, H, -SPINE - 0.012, SPINE + 0.012, slot="wood", bev=0.006))
    # the wooden end panels: low walls at each end of both seats
    for x0, x1 in ((-HW, -HW + 0.04), (HW - 0.04, HW)):
        for s in (-1, 1):
            za, zb = sorted((s * (SPINE), s * (D / 2)))
            p.add("body", c.box(x0, x1, 0.17, 0.82, za, zb, slot="wood", bev=0.004))


def cushions(p):
    pw = (W - 0.10) / N
    for s in (-1, 1):
        zin = s * SPINE
        # the seat, one long cushion in three pieces
        za, zb = sorted((zin + s * 0.075, s * (D / 2 - 0.020)))
        for i in range(3):
            xa = -HW + 0.045 + i * (W - 0.09) / 3 + 0.004
            xb = -HW + 0.045 + (i + 1) * (W - 0.09) / 3 - 0.004
            p.add("body", c.box(xa, xb, 0.17, SEAT, za, zb, slot="fabric", bev=0.020, seg=3))
        # the channelled back: N panels
        ba, bb = sorted((zin, zin + s * 0.075))
        for i in range(N):
            xa = -HW + 0.05 + i * pw + 0.006
            xb = -HW + 0.05 + (i + 1) * pw - 0.006
            p.add("body", c.box(xa, xb, SEAT + 0.04, 1.02, ba, bb, slot="fabric", bev=0.022, seg=3))
        # piping between the panels
        for i in range(N + 1):
            x = -HW + 0.05 + i * pw
            pa, pb = sorted((zin + s * 0.060, zin + s * 0.078))
            p.add("body", c.box(x - 0.005, x + 0.005, SEAT + 0.06, 1.0, pa, pb, slot="plastic", bev=0.002, seg=1))


def booth_seating():
    p = c.Prop("booth_seating", "booth_seating")
    body(p)
    cushions(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.5, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"booth_seating": booth_seating}
