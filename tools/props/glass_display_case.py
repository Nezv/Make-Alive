"""The glass display case (S107 batch 53), not lootable: `glass_display_case`. 1.40 x 1.14 x 0.62 m.

A free-standing showcase counter in the supermarket's deli area, flat backed: a deep base with two drawers
and a vented kick, then a rectangular glass box - metal corner posts, framed glazed ends, two framed front
doors with pull handles and a mid rail (frame only, as on `display_fridge`, so the goods show), a lamp strip
under the top and a trimmed flat top. Inside, two shelves and the deck carry rows of jars, tins and small
boxes. Straight-sided and counter-height, unlike the long curved `deli_counter` and the timber
`trophy_case`."""
import common as c
from common import kit

W, H, D = 1.40, 1.14, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BASE_TOP = 0.480
CASE_TOP = 1.060
SHELVES = (0.720, 0.940)             # top faces; the base top is the bottom shelf


def jar(p, x, y, z, r, h, slot):
    p.add("body", kit.cyl(r, y, y + h * 0.78, (x, z), "y", 14, slot=slot, bev=0.001))
    p.add("body", kit.cyl(r * 1.02, y + h * 0.78, y + h, (x, z), "y", 14, slot="plastic", bev=0.001))


def tin(p, x, y, z, r, h, slot):
    p.add("body", kit.cyl(r, y, y + h, (x, z), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(r + 0.0015, y + h * 0.30, y + h * 0.65, (x, z), "y", 14, slot=slot, bev=0))


def base(p):
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.0, 0.090, BACK + 0.03, FRONT - 0.05, slot="plastic",
                        bev=0.003, seg=1))
    for i in range(7):
        x = -0.540 + i * 0.180
        p.add("body", c.box(x - 0.055, x + 0.055, 0.028, 0.042, FRONT - 0.052, FRONT - 0.048, slot="metal",
                            bev=0.0008, seg=1))
    p.add("body", c.box(-HW, HW, 0.090, BASE_TOP, BACK, FRONT - 0.035, slot="metal", bev=0.004, seg=1))
    for i in range(2):
        x0 = -HW + 0.045 + i * (W - 0.090) / 2
        x1 = x0 + (W - 0.090) / 2 - 0.008
        p.add("body", c.box(x0, x1, 0.140, BASE_TOP - 0.045, FRONT - 0.038, FRONT - 0.018, slot="enamel",
                            bev=0.003, seg=1))
        cx = (x0 + x1) / 2
        p.add("body", kit.cyl(0.011, FRONT - 0.030, FRONT - 0.012, (cx, BASE_TOP - 0.100), "z", 10,
                              slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, cx - 0.080, cx + 0.080, (BASE_TOP - 0.100, FRONT - 0.014), "x", 10,
                              slot="metal", bev=0.001))
    # the deck surface inside the case, tiled in three along its length
    for i in range(3):
        x0 = -HW + 0.060 + i * (W - 0.120) / 3
        p.add("body", c.box(x0, x0 + (W - 0.120) / 3 - 0.005, BASE_TOP - 0.015, BASE_TOP, BACK + 0.045,
                            FRONT - 0.045, slot="enamel", bev=0.001, seg=1))


def case(p):
    # boarded back in vertical tiles behind the shelves
    for i in range(5):
        x0 = -HW + 0.055 + i * (W - 0.110) / 5
        p.add("body", c.box(x0, x0 + (W - 0.110) / 5 - 0.005, BASE_TOP, CASE_TOP, BACK, BACK + 0.035,
                            slot="enamel", bev=0.001, seg=1))
    # glazed ends: metal frames with a pale inset panel, corner posts front and back
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.038), s * HW))
        p.add("body", c.box(x0, x1, BASE_TOP + 0.030, CASE_TOP - 0.030, BACK + 0.055, FRONT - 0.055,
                            slot="enamel", bev=0.001, seg=1))
        for z in (BACK + 0.045, FRONT - 0.045):
            p.add("body", c.box(x0, x1, BASE_TOP, CASE_TOP, z - 0.020, z + 0.020, slot="metal", bev=0.002,
                                seg=1))
        for y in (BASE_TOP + 0.015, CASE_TOP - 0.030):
            p.add("body", c.box(x0, x1, y, y + 0.030, BACK + 0.035, FRONT - 0.035, slot="metal", bev=0.002,
                                seg=1))
    # the two front doors: stiles, top/bottom/mid rails and pull handles at the meeting stiles
    zf0, zf1 = FRONT - 0.055, FRONT - 0.030
    for sx in (-1, 1):
        for x in (sx * 0.030, sx * (HW - 0.060)):
            xa, xb = sorted((x - 0.016, x + 0.016))
            p.add("body", c.box(xa, xb, BASE_TOP + 0.020, CASE_TOP - 0.020, zf0, zf1, slot="metal",
                                bev=0.001, seg=1))
        for ya, yb in ((BASE_TOP + 0.020, BASE_TOP + 0.055), (CASE_TOP - 0.055, CASE_TOP - 0.020),
                       (0.760, 0.785)):
            xa, xb = sorted((sx * 0.030, sx * (HW - 0.060)))
            p.add("body", c.box(xa, xb, ya, yb, zf0, zf1, slot="metal", bev=0.001, seg=1))
        hx = sx * 0.075
        for y in (0.860, 0.990):
            p.add("body", kit.cyl(0.010, zf1, zf1 + 0.022, (hx, y), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, 0.855, 0.995, (hx, zf1 + 0.012), "y", 10, slot="metal", bev=0.001))
    # top rails front and back, the trimmed top slab and the lamp strip under it
    p.add("body", c.box(-HW, HW, CASE_TOP - 0.020, CASE_TOP, FRONT - 0.055, FRONT - 0.020, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, CASE_TOP, H - 0.035, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.035, H, BACK, FRONT - 0.015, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.520, 0.520, CASE_TOP - 0.028, CASE_TOP - 0.008, 0.060, 0.150, slot="paper",
                        bev=0.002, seg=1))
    # two shelves with front lips, on the deck and between the jars
    for y in SHELVES:
        p.add("body", c.box(-HW + 0.060, HW - 0.060, y - 0.016, y, BACK + 0.035, FRONT - 0.085,
                            slot="enamel", bev=0.001, seg=1))
        p.add("body", c.box(-HW + 0.060, HW - 0.060, y - 0.012, y + 0.014, FRONT - 0.095, FRONT - 0.082,
                            slot="metal", bev=0.001, seg=1))


def stock(p):
    # deck: a row of jars at the front, small boxes behind
    for i in range(8):
        x = -0.560 + i * 0.160
        jar(p, x, BASE_TOP, 0.130, 0.046, 0.125, ("fabric", "wood", "paper", "enamel")[(i // 2) % 4])
        p.add("body", c.box(x - 0.055, x + 0.055, BASE_TOP, BASE_TOP + 0.105, -0.160, -0.020,
                            slot=("wood", "fabric", "enamel", "paper")[(i + 1) % 4], bev=0.004, seg=1))
    # first shelf: tins two deep; second shelf: jars again, smaller
    y = SHELVES[0]
    for i in range(9):
        x = -0.560 + i * 0.140
        for z in (0.110, -0.070):
            tin(p, x, y, z, 0.042, 0.095, ("paper", "fabric", "wood")[(i // 3) % 3])
    y = SHELVES[1]
    for i in range(8):
        x = -0.540 + i * 0.155
        jar(p, x, y, 0.060, 0.040, 0.100, ("enamel", "paper", "fabric", "wood")[i % 4])


def glass_display_case():
    p = c.Prop("glass_display_case", "glass_display_case")
    base(p)
    case(p)
    stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"glass_display_case": glass_display_case}
