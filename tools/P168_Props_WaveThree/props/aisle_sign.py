"""The hanging aisle sign (S107 batch 52), not lootable: `aisle_sign`. 1.20 x 0.92 x 0.09 m.

Hung over the end of a supermarket aisle on two ceiling rods, double sided: a thin panel with a dark edge band and a
pale face each side, the aisle number built up from raised bars (no lettering), a rule above and below it, and two
rods with ceiling plates. The origin is the underside of the panel; the room hangs it."""
import common as c
from common import kit

W, H, D = 1.20, 0.92, 0.09
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL_H = 0.45                      # the sign panel, underside at the origin
ROD_X = 0.45


def digit(p, cx, y, z0, z1, s):
    """A blocky aisle number built from bars on one face: seven-seg style strokes. `s` the digit."""
    w, h, t = 0.085, 0.125, 0.034
    segs = {
        "a": (0.0, h, True), "b": (w / 2, h / 2, False), "c": (w / 2, -h / 2, False),
        "d": (0.0, -h, True), "e": (-w / 2, -h / 2, False), "f": (-w / 2, h / 2, False),
        "g": (0.0, 0.0, True),
    }
    lit = {1: "bc", 2: "abged", 4: "fgbc", 6: "abcdeg", 8: "abcdefg", 9: "abcefg"}[s]
    for k in lit:
        dx, dy, wide = segs[k]
        x, yy = cx + dx, y + dy
        if wide:
            p.add("body", c.box(x - w, x + w, yy - t / 2, yy + t / 2, z0, z1, slot="plastic", bev=0.001, seg=1))
        else:
            p.add("body", c.box(x - t / 2, x + t / 2, yy - h / 2, yy + h / 2, z0, z1, slot="plastic", bev=0.001, seg=1))


def face(p, s):
    """One face of the sign (s +1 front, -1 back): pale panel, number, rules and a category bar."""
    if s > 0:
        zf0, zf1 = 0.029, 0.033                    # the pale face panel
        zd0, zd1 = 0.033, FRONT                    # the raised bars, flush with the outer bound
    else:
        zf0, zf1 = -0.033, -0.029
        zd0, zd1 = BACK, -0.033
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.035, PANEL_H - 0.035, zf0, zf1, slot="enamel", bev=0.001, seg=1))
    for i, dgt in enumerate((1, 2)):
        cx = -0.13 + 0.26 * i
        digit(p, cx if s > 0 else -cx, 0.225, zd0, zd1, dgt)
    for y in (0.395, 0.065):
        p.add("body", c.box(-0.42, 0.42, y - 0.010, y + 0.010, zd0, zd1, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.30, 0.30, 0.105, 0.125, zd0, zd1, slot="metal", bev=0.001, seg=1))


def aisle_sign():
    p = c.Prop("aisle_sign", "aisle_sign")
    # the panel core with its dark edge band showing as a frame round both faces
    p.add("body", c.box(-HW, HW, 0.0, PANEL_H, -0.028, 0.028, slot="plastic", bev=0.004))
    face(p, 1)
    face(p, -1)
    # the two suspension rods with eyes on the panel top and ceiling plates at the top
    for sx in (-1, 1):
        x = sx * ROD_X
        p.add("body", kit.cyl(0.008, PANEL_H, H - 0.018, (x, 0.0), "y", 10, slot="metal", bev=0))
        p.add("body", kit.cyl(0.016, PANEL_H - 0.004, PANEL_H + 0.030, (x, 0.0), "y", 12, slot="metal", bev=0.001))
        p.add("body", c.box(x - 0.055, x + 0.055, H - 0.018, H, -0.045, 0.045, slot="metal", bev=0.003, seg=1))
        for dx in (-0.038, 0.038):
            p.add("body", kit.cyl(0.006, H - 0.026, H - 0.016, (x + dx, 0.0), "y", 8, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, PANEL_H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"aisle_sign": aisle_sign}
