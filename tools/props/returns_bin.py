"""The customer returns bin (S107 batch 54), not lootable: `returns_bin`. 0.74 x 1.06 x 0.52 m.

The drop cabinet by the supermarket service counter: a panelled body on a dark kick plinth, a wide deposit
slot high on the front with a hanging flap over it, a blank instruction plate above the slot (bars, no
words), hand grips in the sides and a lipped top. The slot and flap are the read, not a locker door: the
front below the slot is two plain panels with a moulded frame, and the back is a plain panelled door with a
handle. The front and back panel faces sit 6 mm inside the overall depth, so the mouldings, flap and plate
stand proud inside the stated size."""
import common as c
from common import kit

W, H, D = 0.74, 1.06, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
COLS = (-0.360, -0.120, 0.120, 0.360)    # front panel tile columns
SLOT_Y0, SLOT_Y1 = 0.795, 0.945
FACE_F = FRONT - 0.006                   # the front panels' outer face
FACE_B = BACK + 0.006                    # the back panels' outer face


def side_wells(p, s):
    # a dark hand well high on each side, proud of the panel face, with a grab bar across it
    xa, xb = (0.356, 0.362) if s > 0 else (-0.362, -0.356)
    p.add("body", c.box(xa, xb, 0.875, 0.945, -0.110, 0.110, slot="plastic", bev=0.001, seg=1))
    ba, bb = (0.362, 0.368) if s > 0 else (-0.368, -0.362)
    p.add("body", c.box(ba, bb, 0.902, 0.918, -0.085, 0.085, slot="metal", bev=0.001, seg=1))


def body(p):
    # kick plinth, inset all round
    p.add("body", c.box(-0.330, 0.330, 0.0, 0.085, BACK + 0.030, FRONT - 0.030, slot="plastic", bev=0.004))
    # side panels in tile rows, between the front and back panels
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.338, s * 0.360))
        for y0, y1 in ((0.085, 0.330), (0.330, 0.575), (0.575, 0.820), (0.820, 0.985)):
            p.add("body", c.box(x0, x1, y0, y1, FACE_B + 0.018, FACE_F - 0.018, slot="fabric", bev=0.002,
                                seg=1))
        side_wells(p, s)
    # the back: tile rows like the sides, with a door moulding and handle on its face
    for i in range(3):
        for y0, y1 in ((0.085, 0.330), (0.330, 0.575), (0.575, 0.820), (0.820, 0.985)):
            p.add("body", c.box(COLS[i], COLS[i + 1], y0, y1, FACE_B, FACE_B + 0.018, slot="fabric", bev=0.002,
                                seg=1))
    p.add("body", c.frame_loft(-0.250, 0.250, 0.160, 0.720,
                               [(0.0, FACE_B + 0.002), (0.0, BACK + 0.001), (0.006, BACK + 0.001),
                                (0.006, FACE_B + 0.002)], slot="plastic"))
    p.add("body", kit.cyl(0.011, BACK, BACK + 0.014, (0.210, 0.450), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.016, BACK, BACK + 0.008, (0.210, 0.450), "z", 12, slot="plastic", bev=0.001))
    # the front below the slot, then the slot band: side tiles, a tile over the slot, a sill under it
    for i in range(3):
        for y0, y1 in ((0.085, 0.330), (0.330, 0.575), (0.575, 0.820)):
            p.add("body", c.box(COLS[i], COLS[i + 1], y0, y1, FACE_F - 0.018, FACE_F, slot="fabric", bev=0.002,
                                seg=1))
    for a, b in ((-0.360, -0.245), (0.245, 0.360)):
        p.add("body", c.box(a, b, 0.820, 0.985, FACE_F - 0.018, FACE_F, slot="fabric", bev=0.002, seg=1))
    # the band over the slot, tiled with edges at the instruction plate's edges
    for a, b in ((-0.245, -0.200), (-0.200, 0.200), (0.200, 0.245)):
        for y0, y1 in ((0.945, 0.955), (0.955, 0.985)):
            p.add("body", c.box(a, b, y0, y1, FACE_F - 0.018, FACE_F, slot="fabric", bev=0.002, seg=1))
    p.add("body", c.box(-0.245, 0.245, 0.820, 0.850, FACE_F - 0.018, FACE_F, slot="metal", bev=0.001, seg=1))
    # mouldings round the two lower front panels, standing proud of the panel face
    for ya, yb in ((0.125, 0.290), (0.370, 0.535)):
        p.add("body", c.frame_loft(-0.310, 0.310, ya, yb,
                                   [(0.0, FACE_F - 0.004), (0.004, FRONT - 0.001), (0.014, FRONT - 0.001),
                                    (0.014, FACE_F - 0.004)], slot="fabric"))
    # the dark throat inside the slot
    p.add("body", c.box(-0.245, 0.245, SLOT_Y0, SLOT_Y1, FRONT - 0.070, FRONT - 0.026, slot="plastic", bev=0,
                        seg=1))
    # vent slots low on the front kick rail, split on the tile columns
    for i in range(3):
        p.add("body", c.box(COLS[i] + 0.030, COLS[i + 1] - 0.030, 0.040, 0.058, FRONT - 0.032, FRONT - 0.028,
                            slot="fabric", bev=0, seg=1))


def flap_and_plate(p):
    # the deposit flap: two tiles across, hung from a hinge rod over the slot and tipped a little in
    pivot = (0.0, SLOT_Y1 - 0.004, FACE_F - 0.006)
    p.add("body", kit.cyl(0.007, -0.250, 0.250, (SLOT_Y1 - 0.004, FACE_F - 0.006), "x", 12, slot="metal",
                          bev=0.001))
    for a, b in ((-0.245, 0.0), (0.0, 0.245)):
        flap = c.box(a, b, SLOT_Y0 + 0.004, SLOT_Y1 - 0.010, FACE_F - 0.006, FACE_F, slot="metal", bev=0.001,
                     seg=1)
        p.add("body", flap.rot("X", 0.10, pivot))
    lip = c.box(-0.070, 0.070, SLOT_Y0 - 0.002, SLOT_Y0 + 0.010, FACE_F, FACE_F + 0.005, slot="plastic",
                bev=0.001, seg=1)
    p.add("body", lip.rot("X", 0.10, pivot))
    # the instruction plate over the slot: a pale plate with three dark bars (no words), split on its tile cols
    p.add("body", c.box(-0.200, 0.200, 0.955, 0.985, FACE_F, FRONT - 0.002, slot="enamel", bev=0.0008, seg=1))
    for y0, w in ((0.977, 0.150), (0.968, 0.110), (0.959, 0.130)):
        edges = [-w] + [e for e in (-0.120, 0.120) if -w < e < w] + [w]
        for a, b in zip(edges, edges[1:]):
            p.add("body", c.box(a, b, y0 - 0.0025, y0 + 0.0025, FRONT - 0.002, FRONT, slot="plastic", bev=0,
                                seg=1))
    for x in (-0.185, 0.185):
        for y in (0.959, 0.981):
            p.add("body", kit.cyl(0.004, FRONT - 0.004, FRONT - 0.001, (x, y), "z", 10, slot="metal", bev=0))


def top(p):
    # the lipped top: a cap slab in tiles over the whole body
    for i in range(3):
        for z0, z1 in ((BACK + 0.010, -0.090), (-0.090, 0.090), (0.090, FRONT - 0.010)):
            p.add("body", c.box(COLS[i], COLS[i + 1], 0.985, H, z0, z1, slot="fabric", bev=0.002, seg=1))


def returns_bin():
    p = c.Prop("returns_bin", "returns_bin")
    body(p)
    flap_and_plate(p)
    top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.87, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"returns_bin": returns_bin}
