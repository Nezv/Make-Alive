"""The wooden stock crate (S107 batch 54), not lootable: `stock_crate`. 0.64 x 0.40 x 0.44 m.

A back-room stock crate in the burger store and the supermarket storage room: solid horizontal boards with
narrow gaps, square corner posts and rim battens in a paler grey, metal corner brackets, handhold slots in
the end boards with a grip bar across each, and a blank stencil plate on the front middle board (bars, no
writing). Closed boards and square corners set it apart from the open, ribbed plastic `produce_crate`."""
import common as c
from common import kit

W, H, D = 0.64, 0.40, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
T = 0.018
BOARDS = ((0.055, 0.145), (0.162, 0.252), (0.269, 0.359))   # (bottom, top) of each wide board
COLS = (-HW + 0.030, -0.107, 0.107, HW - 0.030)


def posts(p):
    for s in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((s * (HW - 0.034), s * (HW - 0.004)))
            z0, z1 = sorted((sz * (FRONT - 0.034), sz * (FRONT - 0.004)))
            p.add("body", c.box(x0, x1, 0.005, H - 0.030, z0, z1, slot="fabric", bev=0.002, seg=1))
            # a metal strap down each corner: one plate on the long face, one on the end face, both proud
            xa, xb = sorted((s * (HW - 0.046), s * (HW - 0.004)))
            za, zb = (FRONT - 0.038, FRONT) if sz > 0 else (BACK, BACK + 0.038)
            p.add("body", c.box(xa, xb, H - 0.110, H - 0.030, za, zb, slot="metal", bev=0.001, seg=1))
            xa, xb = sorted((s * (HW - 0.004), s * HW))
            za, zb = sorted((sz * (FRONT - 0.046), sz * (FRONT - 0.004)))
            p.add("body", c.box(xa, xb, H - 0.110, H - 0.030, za, zb, slot="metal", bev=0, seg=1))


def long_sides(p):
    for sz in (-1, 1):
        z0, z1 = (FRONT - T - 0.002, FRONT - 0.004) if sz > 0 else (BACK + 0.004, BACK + T + 0.002)
        for y0, y1 in BOARDS:
            for i in range(3):
                p.add("body", c.box(COLS[i], COLS[i + 1], y0, y1, z0, z1, slot="wood", bev=0.001, seg=1))
        # vertical battens at the front board joins, standing proud of the boards
        if sz > 0:
            for x in (-0.107, 0.107):
                p.add("body", c.box(x - 0.013, x + 0.013, 0.055, 0.359, FRONT - 0.008, FRONT - 0.001,
                                    slot="fabric", bev=0.001, seg=1))
    # the blank stencil plate on the front middle board, between its battens, with two dark bars (no writing)
    zp = FRONT - 0.004                     # the boards' outer face
    for a, b in ((-0.080, -0.027), (-0.027, 0.027), (0.027, 0.080)):
        p.add("body", c.box(a, b, 0.185, 0.229, zp, zp + 0.002, slot="enamel", bev=0, seg=1))
    for y0, w in ((0.216, 0.055), (0.202, 0.040)):
        edges = [-w] + [e for e in (-0.027, 0.027) if -w < e < w] + [w]
        for a, b in zip(edges, edges[1:]):
            p.add("body", c.box(a, b, y0 - 0.004, y0 + 0.004, zp + 0.002, FRONT - 0.0005, slot="plastic",
                                bev=0, seg=1))


def ends(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - T - 0.002), s * (HW - 0.004)))
        for y0, y1 in BOARDS[:2]:
            for z0, z1 in ((BACK + 0.034, -0.073), (-0.073, 0.073), (0.073, FRONT - 0.034)):
                p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot="wood", bev=0.001, seg=1))
        # the top board is split by the handhold slot, with a grip bar across the slot
        for z0, z1 in ((BACK + 0.034, -0.090), (0.090, FRONT - 0.034)):
            p.add("body", c.box(x0, x1, 0.269, 0.359, z0, z1, slot="wood", bev=0.001, seg=1))
        p.add("body", c.box(x0, x1, 0.302, 0.318, -0.090, 0.090, slot="wood", bev=0.001, seg=1))
        # vertical battens on the end boards, standing proud of the outer face
        xa, xb = sorted((s * (HW - 0.004), s * HW))
        for z in (-0.150, 0.150):
            p.add("body", c.box(xa, xb, 0.055, 0.359, z - 0.013, z + 0.013, slot="fabric", bev=0, seg=1))


def rim_and_floor(p):
    # top rim battens round the opening, and a matching foot batten band at the bottom
    for sz in (-1, 1):
        z0, z1 = (FRONT - 0.032, FRONT) if sz > 0 else (BACK, BACK + 0.032)
        for i in range(3):
            p.add("body", c.box(COLS[i], COLS[i + 1], H - 0.030, H, z0, z1, slot="fabric", bev=0.002, seg=1))
            p.add("body", c.box(COLS[i], COLS[i + 1], 0.005, 0.050, z0, z1, slot="fabric", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.032), s * HW))
        for z0, z1 in ((BACK + 0.032, -0.073), (-0.073, 0.073), (0.073, FRONT - 0.032)):
            p.add("body", c.box(x0, x1, H - 0.030, H, z0, z1, slot="fabric", bev=0.002, seg=1))
            p.add("body", c.box(x0, x1, 0.005, 0.050, z0, z1, slot="fabric", bev=0.002, seg=1))
    # skid battens under the floor, front to back
    for x in (-0.200, 0.0, 0.200):
        p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.020, BACK + 0.034, FRONT - 0.034, slot="wood",
                            bev=0.002, seg=1))
    # the floor inside, in tiles
    for i in range(3):
        for z0, z1 in ((BACK + 0.034, -0.073), (-0.073, 0.073), (0.073, FRONT - 0.034)):
            p.add("body", c.box(COLS[i], COLS[i + 1], 0.045, 0.062, z0, z1, slot="wood", bev=0.001, seg=1))


def stock_crate():
    p = c.Prop("stock_crate", "stock_crate")
    posts(p)
    long_sides(p)
    ends(p)
    rim_and_floor(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.24, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"stock_crate": stock_crate}
