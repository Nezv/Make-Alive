"""The supermarket's automatic sliding entrance doors (S107 batch 52), not lootable: `automatic_door`.
1.90 x 2.15 x 0.14 m.

A glazed doorway standing on its threshold: fixed sidelights each side, two sliding leaves meeting in the middle
under a deep header with its drive track and a sensor eye underneath, meeting stiles with long pull cheeks, bottom
rails and kick plates. The glass is the pale enamel panel in its metal framing."""
import common as c
from common import kit

W, H, D = 1.90, 2.15, 0.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HEADER0 = 1.88                       # underside of the header housing
LEAF_H = 1.86                        # the sliding leaves hang from just under the header
SIDE_X = 0.625                       # inner edge of each fixed sidelight


def leaf(p, x0, x1, zc):
    """One sliding leaf: glass in a metal frame, a meeting stile with a pull cheek and a kick plate."""
    p.add("body", c.box(x0 + 0.012, x1 - 0.003, 0.030, LEAF_H - 0.012, zc - 0.006, zc + 0.006, slot="enamel",
                        bev=0.002, seg=1))
    for xa, xb in ((x0, x0 + 0.045), (x1 - 0.045, x1)):
        p.add("body", c.box(xa, xb, 0.0, LEAF_H, zc - 0.022, zc + 0.022, slot="metal", bev=0.003, seg=1))
    for ya, yb in ((0.0, 0.190), (LEAF_H - 0.075, LEAF_H)):
        p.add("body", c.box(x0, x1, ya, yb, zc - 0.022, zc + 0.022, slot="metal", bev=0.003, seg=1))
    # the horizontal mid rail the pull cheek mounts on, at the meeting stile
    edge = x0 if x1 > 0 else x1
    p.add("body", c.box(min(edge - 0.030, edge + 0.030), max(edge - 0.030, edge + 0.030), 0.92, 1.04,
                        zc - 0.024, zc + 0.038, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.014, zc + 0.024, zc + 0.042, (edge, 0.98), "z", 10, slot="plastic", bev=0))
    # kick plate at the foot of the glass
    p.add("body", c.box(x0 + 0.012, x1 - 0.003, 0.040, 0.180, zc + 0.006, zc + 0.011, slot="metal", bev=0.001, seg=1))


def automatic_door():
    p = c.Prop("automatic_door", "automatic_door")
    # threshold and the floor track the leaves slide in
    p.add("body", c.box(-HW, HW, 0.0, 0.018, BACK, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-SIDE_X, SIDE_X, 0.018, 0.026, -0.045, 0.045, slot="plastic", bev=0.001, seg=1))
    # side posts and fixed sidelights
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_X, s * HW))
        p.add("body", c.box(x0, x1, 0.018, HEADER0, BACK + 0.020, FRONT - 0.020, slot="enamel", bev=0.003, seg=1))
        p.add("body", c.box(x0 + 0.006, x1 - 0.006, 0.250, HEADER0 - 0.075, FRONT - 0.030, FRONT - 0.018,
                            slot="enamel", bev=0.001, seg=1))
        for xa, xb in ((x0, x0 + 0.040), (x1 - 0.040, x1)):
            p.add("body", c.box(xa, xb, 0.018, HEADER0, BACK + 0.016, FRONT - 0.016, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x0, x1, HEADER0 - 0.075, HEADER0, BACK + 0.016, FRONT - 0.016, slot="metal", bev=0.003,
                            seg=1))
        p.add("body", c.box(x0, x1, 0.018, 0.250, BACK + 0.016, FRONT - 0.016, slot="metal", bev=0.003, seg=1))
        # the post foot and its fixings
        p.add("body", c.box(xa if False else x0, x1, 0.0, 0.018, BACK, FRONT, slot="metal", bev=0.001, seg=1))
    # the header housing with its track, end caps and the sensor eye underneath
    p.add("body", c.box(-HW, HW, HEADER0, H, BACK, FRONT - 0.006, slot="enamel", bev=0.006))
    for xa, xb in ((-HW, -0.55), (0.55, HW)):   # face plates either side of the sign band, flush with it
        p.add("body", c.box(xa, xb, HEADER0, H, FRONT - 0.006, FRONT, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, HEADER0 - 0.045, HEADER0, -0.052, 0.052, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW - 0.0, -HW + 0.020, HEADER0, H, BACK, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(HW - 0.020, HW, HEADER0, H, BACK, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.170, 0.170, HEADER0 - 0.030, HEADER0, 0.020, 0.060, slot="plastic", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.030, HEADER0 - 0.052, HEADER0 - 0.028, (0.0, 0.040), "y", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.018, HEADER0 - 0.056, HEADER0 - 0.050, (0.0, 0.040), "y", 12, slot="metal", bev=0))
    # a blank sign band on the header face, where the store name would go (no lettering)
    p.add("body", c.box(-0.55, 0.55, 1.985, 2.085, FRONT - 0.006, FRONT, slot="plastic", bev=0.001, seg=1))
    # the two leaves, each on its own track plane, overlapping at the meeting stiles
    leaf(p, -0.655, -0.006, -0.018)
    leaf(p, 0.006, 0.655, 0.018)
    # hanger blocks where the leaves meet the track
    for x in (-0.55, -0.15, 0.15, 0.55):
        p.add("body", c.box(x - 0.045, x + 0.045, LEAF_H, LEAF_H + 0.045, -0.030, 0.030, slot="metal", bev=0.002, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"automatic_door": automatic_door}
