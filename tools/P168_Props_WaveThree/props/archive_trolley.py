"""The archive box trolley pair (S107 batch 61), lootable: `archive_trolley_closed` and `archive_trolley_open`. 0.64 x 1.12 x 0.50 m.

An office records trolley: a steel deck on four swivel casters, a back frame of two uprights and a push bar, a low
side rail. Shut, six lidded cardboard archive boxes (two across, three high, each with a hand hole and a blank label)
are stacked and strapped on it (`clutter`); open, only the bottom row stands there, lids off and empty, the rest gone."""
import common as c
from common import kit

W, H, D = 0.64, 1.12, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK0, DECK1 = 0.100, 0.130
BW, BH, BD = 0.285, 0.255, 0.385    # an archive box


def frame(p):
    p.add("body", c.box(-HW, HW, DECK0, DECK1, BACK + 0.010, FRONT, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        for z in (BACK + 0.060, FRONT - 0.060):
            x = s * (HW - 0.060)
            p.add("body", c.box(x - 0.025, x + 0.025, 0.060, DECK0, z - 0.025, z + 0.025, slot="metal", bev=0.002, seg=1))
            p.add("body", kit.cyl(0.0325, -0.016, 0.016, (0.0325, z), "x", 14, slot="plastic", bev=0.001).move(x, 0, 0))
    # back uprights, push bar, mid rail, side rails
    for s in (-1, 1):
        x = s * (HW - 0.020)
        p.add("body", c.box(x - 0.012, x + 0.012, DECK1, 1.080, BACK + 0.010, BACK + 0.034, slot="metal", bev=0.002, seg=1))
        x0, x1 = sorted((s * (HW - 0.008), s * HW))
        p.add("body", c.box(x0, x1, DECK1, DECK1 + 0.080, BACK + 0.034, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.0175, -(HW - 0.008), HW - 0.008, (1.085, BACK + 0.040), "x", 12, slot="plastic", bev=0.001))
    p.add("body", c.box(-HW + 0.030, HW - 0.030, 0.640, 0.656, BACK + 0.010, BACK + 0.034, slot="metal", bev=0.002, seg=1))


def box(p, name, x, y, lid, filled):
    x0, x1 = x - BW / 2, x + BW / 2
    z0, z1 = BACK + 0.040, BACK + 0.040 + BD
    if filled:
        p.add(name, c.box(x0, x1, y, y + BH, z0, z1, slot="paper", bev=0.003, seg=1))
    else:
        t = 0.006
        p.add(name, c.box(x0, x1, y, y + t, z0, z1, slot="paper", bev=0.002, seg=1))
        p.add(name, c.box(x0, x0 + t, y + t, y + BH, z0, z1, slot="paper", bev=0.002, seg=1))
        p.add(name, c.box(x1 - t, x1, y + t, y + BH, z0, z1, slot="paper", bev=0.002, seg=1))
        p.add(name, c.box(x0 + t, x1 - t, y + t, y + BH, z0, z0 + t, slot="paper", bev=0.002, seg=1))
        p.add(name, c.box(x0 + t, x1 - t, y + t, y + BH, z1 - t, z1, slot="paper", bev=0.002, seg=1))
    # hand hole and label on the front
    p.add(name, c.box(x - 0.050, x + 0.050, y + BH - 0.085, y + BH - 0.060, z1 - 0.001 if filled else z1 - 0.0005,
                      z1 + 0.0015, slot="plastic", bev=0.001, seg=1))
    p.add(name, c.box(x - 0.060, x + 0.060, y + 0.040, y + 0.105, z1, z1 + 0.0015, slot="enamel", bev=0.0008, seg=1))
    if lid:
        p.add(name, c.box(x0 - 0.004, x1 + 0.004, y + BH, y + BH + 0.034, z0 - 0.004, z1 + 0.004, slot="paper", bev=0.003, seg=1))


def trolley(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"archive_trolley_{state}", "archive_trolley", state, f"archive_trolley_{other}", lootable=True)
    frame(p)
    if state == "closed":
        for row in range(3):
            y = DECK1 + row * (BH + 0.034)
            for x in (-0.150, 0.150):
                box(p, "clutter", x, y, True, True)
    else:
        for x in (-0.150, 0.150):
            box(p, "clutter", x, DECK1, False, False)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.55, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"archive_trolley_closed": lambda: trolley("closed"), "archive_trolley_open": lambda: trolley("open")}
