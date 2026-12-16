"""The store directory totem (S107 batch 54), not lootable: `store_directory`. 0.62 x 1.82 x 0.40 m.

A free-standing directory pillar near the supermarket entrance: two feet bars on the floor, a panelled core
with metal edge strips, a heading band at the top on both faces, a map panel (street blocks and bars, no
words) in the upper half and rows of directory listings (dark bars of differing lengths, no text) below it.
The back face carries its own map and listings, so the totem reads from both sides of the entrance."""
import common as c
from common import kit

W, H, D = 0.62, 1.82, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BODY_Z = 0.065                    # half the core's depth; the feet bars make up the full depth
FACE_F = BODY_Z + 0.006           # front face tiles sit on this plane, proud of the core's front
FACE_B = -BODY_Z - 0.006
COLS = (-0.250, -0.083, 0.083, 0.250)   # panel tile columns on both faces
MAP_Y = (1.060, 1.490)            # map panel (y0, y1) on the front
LIST_Y = (0.240, 1.010)           # listings panel on the front


def feet_and_core(p):
    # two feet bars front to back, a cross bar under the core and the core itself in bands
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.250, s * 0.170))
        p.add("body", c.box(x0, x1, 0.0, 0.055, BACK, FRONT, slot="plastic", bev=0.004))
        p.add("body", c.box(x0, x1, 0.055, 0.075, -0.085, 0.085, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 0.075, 0.140, -BODY_Z, BODY_Z, slot="plastic", bev=0.003))
    for y0, y1 in ((0.140, 0.240), (0.240, 1.010), (1.010, 1.060), (1.060, 1.490), (1.490, 1.820)):
        p.add("body", c.box(-0.260, 0.260, y0, y1, -BODY_Z, BODY_Z, slot="fabric", bev=0.001, seg=1))
    # metal edge strips up both sides of the core, over the band joins
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.252, s * 0.268))
        p.add("body", c.box(x0, x1, 0.140, 1.820, -BODY_Z, BODY_Z, slot="metal", bev=0.001, seg=1))
    # a plinth strip round the core's foot
    p.add("body", c.box(-0.268, 0.268, 0.140, 0.165, -BODY_Z - 0.004, BODY_Z + 0.004, slot="plastic", bev=0.001,
                        seg=1))


def heading(p, s):
    # the heading band near the top, on one face (s +1 front): a pale strip with a dark title bar (no words)
    if s > 0:
        z0, z1 = BODY_Z, FACE_F
    else:
        z0, z1 = FACE_B, -BODY_Z
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 1.640, 1.760, z0, z1, slot="enamel", bev=0.0008, seg=1))
    za, zb = (z1, z1 + 0.002) if s > 0 else (z0 - 0.002, z0)
    for a, b in ((-0.160, -0.083), (-0.083, 0.083), (0.083, 0.160)):
        p.add("body", c.box(a, b, 1.688, 1.712, za, zb, slot="plastic", bev=0, seg=1))
    # a thin rule under the heading
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 1.620, 1.632, z0, z1, slot="plastic", bev=0, seg=1))


def map_panel(p, s, y0, y1):
    # the map: a pale field in tiles, dark street strips on the tile grid, a few block tiles in mid grey
    if s > 0:
        z0, z1 = BODY_Z, FACE_F
    else:
        z0, z1 = FACE_B, -BODY_Z
    rows = [y0 + (y1 - y0) * i / 4 for i in range(5)]
    block = {(0, 2), (1, 0), (2, 3), (3, 1)}
    for i in range(3):
        for j in range(4):
            slot = "fabric" if (i, j) in block else "enamel"
            p.add("body", c.box(COLS[i], COLS[i + 1], rows[j], rows[j + 1], z0, z1, slot=slot, bev=0.0008,
                                seg=1))
    # streets: a horizontal and a vertical dark strip, split on the tile edges they cross
    za, zb = (z1, z1 + 0.002) if s > 0 else (z0 - 0.002, z0)
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], rows[2] - 0.010, rows[2] + 0.010, za, zb, slot="plastic",
                            bev=0, seg=1))
    for j in range(4):
        p.add("body", c.box(-0.020, 0.020, rows[j], rows[j + 1], za, zb, slot="plastic", bev=0, seg=1))
    # a dark marker block in one street crossing (no pin, no text)
    p.add("body", c.box(0.030, 0.075, rows[2] - 0.030, rows[2] + 0.030, za, zb, slot="fabric", bev=0, seg=1))


def listings(p, s, y0, y1):
    # directory rows: pale row tiles, each with a short dark number block and a listing bar of its own length
    if s > 0:
        z0, z1 = BODY_Z, FACE_F
    else:
        z0, z1 = FACE_B, -BODY_Z
    za, zb = (z1, z1 + 0.002) if s > 0 else (z0 - 0.002, z0)
    rows = 9
    rh = (y1 - y0) / rows
    widths = (0.150, 0.110, 0.170, 0.090, 0.140, 0.120, 0.160, 0.100, 0.130)
    for r in range(rows):
        ya = y0 + rh * r
        yb = ya + rh - 0.006
        for i in range(3):
            p.add("body", c.box(COLS[i], COLS[i + 1], ya, yb, z0, z1, slot="paper" if r % 2 else "enamel",
                                bev=0.0008, seg=1))
        # the number block at the row's left, split on the first tile edge
        for a, b in ((-0.230, -0.083), (-0.083, -0.185)):
            p.add("body", c.box(a, b, ya + 0.018, ya + 0.042, za, zb, slot="plastic", bev=0, seg=1))
        # the listing bar, centred in the row's remaining width, split on tile edges
        a0, b0 = -0.160, -0.160 + widths[r]
        edges = [a0] + [e for e in (-0.083, 0.083) if a0 < e < b0] + [b0]
        for a, b in zip(edges, edges[1:]):
            p.add("body", c.box(a, b, ya + 0.020, ya + 0.040, za, zb, slot="fabric", bev=0, seg=1))
        # a small floor marker at the row's right end
        p.add("body", c.box(0.205, 0.235, ya + 0.018, ya + 0.042, za, zb, slot="plastic", bev=0, seg=1))


def store_directory():
    p = c.Prop("store_directory", "store_directory")
    feet_and_core(p)
    heading(p, 1)
    map_panel(p, 1, MAP_Y[0], MAP_Y[1])
    listings(p, 1, LIST_Y[0], LIST_Y[1])
    heading(p, -1)
    # the back face swaps map and listings, so neither side is blank from the entrance
    map_panel(p, -1, 0.240, 0.670)
    listings(p, -1, 1.060, 1.490)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"store_directory": store_directory}
