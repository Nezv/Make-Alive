"""The ventilated produce crate (S107 batch 54), not lootable: `produce_crate`. 0.60 x 0.33 x 0.40 m.

A stackable harvest crate for the supermarket produce room: a thick rim round the open top, corner posts,
three horizontal slats each long side with five upright ribs between the gaps, slatted ends with an open
handhold under the rim, a solid foot band and a floor inside. The wide ventilation gaps are the read; the
wooden `stock_crate` is a closed-board box by contrast. Empty, ready to be filled."""
import common as c
from common import kit

W, H, D = 0.60, 0.33, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
T = 0.016                       # wall thickness
RIM0 = 0.290                    # underside of the top rim
SLATS = ((0.072, 0.118), (0.152, 0.198), (0.232, 0.278))   # (bottom, top) of each long-side slat
RIB_X = (-0.240, -0.120, 0.0, 0.120, 0.240)


def posts_and_rim(p):
    for s in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((s * (HW - 0.038), s * (HW - 0.002)))
            z0, z1 = sorted((sz * (FRONT - 0.038), sz * (FRONT - 0.002)))
            p.add("body", c.box(x0, x1, 0.030, RIM0 + 0.010, z0, z1, slot="fabric", bev=0.003, seg=1))
    # the rim: front and back rails full width, ends between them, its top face in three tiles a side
    for sz in (-1, 1):
        z0, z1 = (FRONT - 0.034, FRONT) if sz > 0 else (BACK, BACK + 0.034)
        for x0, x1 in ((-HW, -0.100), (-0.100, 0.100), (0.100, HW)):
            p.add("body", c.box(x0, x1, RIM0, H, z0, z1, slot="fabric", bev=0.002, seg=1))
        # a thin dark line under the rim's outer face
        za, zb = (z1 - 0.004, z1) if sz > 0 else (z0, z0 + 0.004)
        p.add("body", c.box(-HW + 0.04, HW - 0.04, RIM0, RIM0 + 0.008, za, zb, slot="plastic", bev=0, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.034), s * HW))
        for z0, z1 in ((BACK + 0.034, -0.067), (-0.067, 0.067), (0.067, FRONT - 0.034)):
            p.add("body", c.box(x0, x1, RIM0, H, z0, z1, slot="fabric", bev=0.002, seg=1))


def long_sides(p):
    for sz in (-1, 1):
        z0, z1 = (FRONT - T, FRONT - 0.004) if sz > 0 else (BACK + 0.004, BACK + T)
        # foot band at the bottom, in three tiles
        for x0, x1 in ((-HW + 0.038, -0.100), (-0.100, 0.100), (0.100, HW - 0.038)):
            p.add("body", c.box(x0, x1, 0.030, 0.068, z0, z1, slot="fabric", bev=0.002, seg=1))
        # the three slats, each in three tiles on the same columns as the foot band
        for y0, y1 in SLATS:
            for x0, x1 in ((-HW + 0.038, -0.100), (-0.100, 0.100), (0.100, HW - 0.038)):
                p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot="fabric", bev=0.002, seg=1))
        # upright ribs tying the slats together, proud of the gaps
        for x in RIB_X:
            za, zb = (FRONT - 0.020, FRONT - 0.002) if sz > 0 else (BACK + 0.002, BACK + 0.020)
            p.add("body", c.box(x - 0.014, x + 0.014, 0.068, RIM0, za, zb, slot="fabric", bev=0.002, seg=1))
    # a label holder on the front middle slat, its card inside the frame
    f = FRONT - 0.004
    p.add("body", c.frame_loft(-0.062, 0.062, 0.158, 0.192, [(0.0, f), (0.0, FRONT), (0.008, FRONT),
                                                             (0.008, f)], slot="plastic"))
    p.add("body", c.box(-0.054, 0.054, 0.163, 0.187, f, f + 0.0015, slot="paper", bev=0, seg=1))


def ends(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - T), s * (HW - 0.004)))
        # foot band and two full-width boards, leaving gaps between
        for y0, y1 in ((0.030, 0.068), (0.118, 0.164), (0.198, 0.244)):
            p.add("body", c.box(x0, x1, y0, y1, BACK + 0.038, FRONT - 0.038, slot="fabric", bev=0.002, seg=1))
        # the handhold board under the rim: two stubs with an open slot between them and a grip bar across it
        for z0, z1 in ((BACK + 0.038, -0.085), (0.085, FRONT - 0.038)):
            p.add("body", c.box(x0, x1, 0.252, RIM0, z0, z1, slot="fabric", bev=0.002, seg=1))
        p.add("body", c.box(x0, x1, 0.262, 0.276, -0.085, 0.085, slot="fabric", bev=0.002, seg=1))
        # upright ribs on the end, between the boards
        for z in (-0.090, 0.090):
            p.add("body", c.box(x0, x1, 0.068, RIM0, z - 0.013, z + 0.013, slot="fabric", bev=0.002, seg=1))


def floor(p):
    # feet pads under the corners, a base frame and the floor the crate holds in
    for s in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((s * (HW - 0.070), s * (HW - 0.020)))
            z0, z1 = sorted((sz * (FRONT - 0.070), sz * (FRONT - 0.020)))
            p.add("body", c.box(x0, x1, 0.0, 0.032, z0, z1, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-HW + 0.038, HW - 0.038, 0.030, 0.052, BACK + 0.038, FRONT - 0.038, slot="plastic",
                        bev=0.001, seg=1))
    for x0, x1 in ((-HW + 0.038, -0.100), (-0.100, 0.100), (0.100, HW - 0.038)):
        for z0, z1 in ((BACK + 0.038, -0.067), (-0.067, 0.067), (0.067, FRONT - 0.038)):
            p.add("body", c.box(x0, x1, 0.052, 0.062, z0, z1, slot="fabric", bev=0.001, seg=1))
    # drainage slots in the floor: dark strips flush with its top, on the tile grid
    for x in (-0.200, 0.0, 0.200):
        p.add("body", c.box(x - 0.030, x + 0.030, 0.060, 0.063, -0.120, 0.120, slot="plastic", bev=0, seg=1))


def produce_crate():
    p = c.Prop("produce_crate", "produce_crate")
    posts_and_rim(p)
    long_sides(p)
    ends(p)
    floor(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"produce_crate": produce_crate}
