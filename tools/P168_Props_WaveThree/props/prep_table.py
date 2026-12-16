"""The prep table (S107 batch 43), not lootable: `prep_table`. 1.80 x 0.92 x 0.75 m (1.13 m with the bottles).

Free standing in the fast-food and pizza kitchens and the military kitchen: a stainless work table with a
thick top and a back upstand, four square legs on adjustable feet, and a slatted undershelf carrying pans.
Inset ingredient pans sit in a row along the back of the top; a cutting board with a knife, a stack of trays
and squeeze bottles finish the working surface."""
import common as c
from common import kit

W, H, D = 1.80, 0.92, 0.75
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.875                      # the top face
UNDER = 0.265                    # the undershelf's top


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.820, sz * 0.310
            p.add("body", c.box(x - 0.022, x + 0.022, 0.035, TOP - 0.040, z - 0.022, z + 0.022, slot="metal",
                                bev=0.002, seg=1))
            p.add("body", kit.cyl(0.016, 0.012, 0.045, (x, z), "y", 12, slot="metal", bev=0.0008))
            p.add("body", kit.cyl(0.032, 0.0, 0.014, (x, z), "y", 14, slot="plastic", bev=0.001))
    # stretchers joining the legs, just under the undershelf
    p.add("body", c.box(-0.820, 0.820, 0.150, 0.190, -0.328, -0.292, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.820, 0.820, 0.150, 0.190, 0.292, 0.328, slot="metal", bev=0.002, seg=1))
    # the slatted undershelf
    for i in range(6):
        z = -0.290 + i * 0.116
        p.add("body", c.box(-0.800, 0.800, UNDER - 0.016, UNDER, z - 0.048, z + 0.048, slot="metal", bev=0.001,
                            seg=1))
    # pans stacked on the undershelf at the left, a crate of bottles at the right
    for i in range(3):
        y = UNDER + i * 0.052
        p.add("body", c.box(-0.720, -0.250, y, y + 0.045, -0.180, 0.120, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(-0.735, -0.235, y + 0.040, y + 0.052, -0.195, 0.135, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.300, 0.720, UNDER, UNDER + 0.170, -0.190, 0.140, slot="plastic", bev=0.004, seg=1))
    for ix in range(4):
        for iz in range(2):
            x, z = 0.345 + ix * 0.098, -0.120 + iz * 0.140
            p.add("body", kit.cyl(0.034, UNDER + 0.050, UNDER + 0.230, (x, z), "y", 12, slot="fabric", bev=0.001))
            p.add("body", kit.cyl(0.017, UNDER + 0.225, UNDER + 0.265, (x, z), "y", 10, slot="enamel", bev=0.001))


def top(p):
    # the slab in three boards, an upstand along the back edge only
    for i in range(3):
        x = -HW + i * (W / 3)
        p.add("body", c.box(x, x + W / 3, TOP - 0.040, TOP, BACK, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, TOP, H, BACK, BACK + 0.022, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, TOP, H, BACK + 0.022, BACK + 0.030, slot="metal", bev=0.001, seg=1))
    # inset ingredient pans along the back: a rim frame each with a dark well inside
    for cx in (-0.600, -0.200, 0.200, 0.600):
        w, d = 0.300, 0.180
        zc = -0.230
        for a, b, za, zb in ((cx - w / 2, cx + w / 2, zc - d / 2, zc - d / 2 + 0.022),
                             (cx - w / 2, cx + w / 2, zc + d / 2 - 0.022, zc + d / 2),
                             (cx - w / 2, cx - w / 2 + 0.022, zc - d / 2, zc + d / 2),
                             (cx + w / 2 - 0.022, cx + w / 2, zc - d / 2, zc + d / 2)):
            p.add("body", c.box(a, b, TOP - 0.004, TOP + 0.006, za, zb, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(cx - w / 2 + 0.022, cx + w / 2 - 0.022, TOP - 0.016, TOP + 0.001, zc - d / 2 + 0.022,
                            zc + d / 2 - 0.022, slot="plastic", bev=0.001, seg=1))


def work(p):
    y = TOP
    # the cutting board, turned a few degrees, with a knife lying on it
    board = c.box(-0.560, -0.060, y, y + 0.020, -0.020, 0.300, slot="wood", bev=0.004, seg=1)
    p.add("body", board.rot("Y", 0.10, (-0.310, 0.0, 0.140)))
    knife = [c.box(-0.480, -0.300, y + 0.020, y + 0.024, 0.120, 0.145, slot="metal", bev=0.001, seg=1),
             c.box(-0.300, -0.190, y + 0.020, y + 0.032, 0.128, 0.142, slot="plastic", bev=0.002, seg=1)]
    for q in knife:
        p.add("body", q.rot("Y", 0.10, (-0.310, 0.0, 0.140)))
    # chopped pieces on the board
    for i, (dx, dz) in enumerate(((-0.450, 0.200), (-0.410, 0.230), (-0.430, 0.160), (-0.370, 0.195))):
        piece = c.box(dx - 0.018, dx + 0.018, y + 0.020, y + 0.038, dz - 0.014, dz + 0.014, slot="enamel",
                      bev=0.003, seg=1)
        p.add("body", piece.rot("Y", 0.10 + 0.3 * i, (dx, 0.0, dz)))
    # a stack of trays at the right end
    for i in range(4):
        p.add("body", c.box(0.450, 0.780, y + i * 0.024, y + i * 0.024 + 0.018, 0.060, 0.300, slot="metal",
                            bev=0.002, seg=1))
    # squeeze bottles against the upstand
    for cx, h, slot in ((-0.800, 0.190, "fabric"), (-0.730, 0.165, "enamel"), (0.840, 0.180, "fabric")):
        p.add("body", kit.lathe([(y, 0.0), (y, 0.030), (y + 0.010, 0.034), (y + h, 0.030), (y + h + 0.030, 0.013)],
                                (cx, 0, -0.280), "y", 14, slot=slot, bev=0))
        p.add("body", kit.cyl(0.012, y + h + 0.024, y + h + 0.052, (cx, -0.280), "y", 12, slot="plastic", bev=0.001))


def prep_table():
    p = c.Prop("prep_table", "prep_table")
    frame(p)
    top(p)
    work(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, 1.130, BACK, FRONT)]
    return p


BUILDERS = {"prep_table": prep_table}
