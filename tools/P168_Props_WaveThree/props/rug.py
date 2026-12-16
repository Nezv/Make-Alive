"""The area rug (S107 batch 44), not lootable: `rug`. 1.60 x 0.018 x 2.34 m (fringe included).

Free on the floor of a residential living room or bedroom and of the military
sergeant's room: a woven rug one tile to a cell, a dark outer border, a mid
stripe, a paler field with nested diamond motifs, and a short fringe at each
short end. Every cell is its own box on one shared grid, so no wide flat face
spans a pattern change and the top shades evenly in tiles."""
import common as c
from common import kit  # noqa: F401  (the family imports kit beside common)

W, H, D = 1.60, 0.018, 2.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BODY_D = 2.20                       # the woven field, fringe makes up the rest
COLS = [-HW + i * 0.10 for i in range(17)]          # 16 columns of 0.10 m
ROWS = [-(BODY_D / 2) + i * 0.11 for i in range(21)]  # 20 rows of 0.11 m


def slot_for(i, j):
    """Pattern by grid position: border rings, field diamonds and corner motifs."""
    ring = min(i, 15 - i, j, 19 - j)
    if ring == 0:
        return "plastic"
    if ring == 1:
        return "wood"
    if ring == 2:
        return "plastic"
    # one nested diamond in the middle: tall in the long direction, rings of wood round a dark core
    nd = abs(i - 7.5) / 2.4 + abs(j - 9.5) / 4.6
    if nd < 0.30:
        return "plastic"
    if nd < 0.48:
        return "wood"
    if nd < 0.66:
        return "plastic"
    if nd < 0.84:
        return "wood"
    # a small diamond near each field corner, clear of the centre motif
    for ci, cj in ((4, 5), (11, 5), (4, 14), (11, 14)):
        if abs(i - ci) + abs(j - cj) <= 1.5:
            return "wood"
    return "fabric"


def rug():
    p = c.Prop("rug", "rug")
    for i in range(16):
        for j in range(20):
            slot = slot_for(i, j)
            top = H if slot == "fabric" else H - 0.003
            p.add("body", c.box(COLS[i], COLS[i + 1], 0.0, top, ROWS[j], ROWS[j + 1],
                                slot=slot, bev=0, seg=1))
    # fringe: short flat threads spaced along each short end
    for sz in (-1, 1):
        z_edge = sz * BODY_D / 2
        z_tip = sz * D / 2
        z0, z1 = sorted((z_edge, z_tip))
        for i in range(16):
            xc = (COLS[i] + COLS[i + 1]) / 2
            p.add("body", c.box(xc - 0.014, xc + 0.014, 0.001, 0.009, z0, z1,
                                slot="fabric", bev=0, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"rug": rug}
