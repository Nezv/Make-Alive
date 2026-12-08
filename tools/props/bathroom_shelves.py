"""Three bathroom wall shelves (S107), lootable: `bathroom_shelves_closed` (full) and `_open` (bare).
0.60 x 0.70 x 0.15 m; hangs on a wall, so the origin is at its own bottom.

Dark boards with a rounded front on flat metal brackets, a low back strip. On them: a tumbler with toothbrushes, bottles,
jars with lids, boxes, a soap bar and a comb. Nothing opens: looted, the goods are gone."""
import common as c
from common import kit

W, H, D = 0.60, 0.70, 0.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2
T = 0.022
TOPS = (0.082, 0.292, 0.502)     # the walking surface of each board


def shelf(p, y):
    prof = [(BACK, y - T), (FRONT, y - T, 0.009), (FRONT, y, 0.009), (BACK, y)]
    p.add("body", kit.prism(prof, -HW, HW, slot="wood", bev=0.002, seg=2))
    p.add("body", c.box(-HW + 0.03, HW - 0.03, y, y + 0.020, BACK, BACK + 0.010, bev=0.002, seg=1))
    for x in (-0.215, 0.215):
        # a wall plate, an arm under the board and the brace between them
        p.add("body", c.box(x - 0.012, x + 0.012, y - T - 0.060, y - T, BACK, BACK + 0.008, slot="metal", bev=0.0015, seg=1))
        p.add("body", c.box(x - 0.009, x + 0.009, y - T - 0.008, y - T, BACK, BACK + 0.120, slot="metal", bev=0.0015, seg=1))
        p.add("body", kit.prism([(BACK + 0.006, y - T - 0.052), (BACK + 0.016, y - T - 0.052),
                                 (BACK + 0.105, y - T - 0.006), (BACK + 0.090, y - T - 0.006)],
                                x - 0.005, x + 0.005, slot="metal", bev=0.001, seg=1))


def bottle(x, y, z, r, h, slot="plastic", cap="enamel"):
    body = kit.lathe([(0.0, r - 0.004), (0.005, r), (h * 0.66, r), (h * 0.74, r * 0.82), (h * 0.80, r * 0.42),
                      (h * 0.86, r * 0.40)], (x, y, z), "y", 14, slot=slot, bev=0)
    top = kit.lathe([(h * 0.855, r * 0.50), (h - 0.003, r * 0.50), (h, r * 0.40)], (x, y, z), "y", 12, slot=cap, bev=0)
    label = kit.lathe([(h * 0.22, r + 0.0008), (h * 0.55, r + 0.0008)], (x, y, z), "y", 14, slot="paper", bev=0)
    return [body, top, label]


def jar(x, y, z, r, h, slot="enamel", lid="metal"):
    return [kit.lathe([(0.0, r - 0.004), (0.005, r), (h * 0.76, r), (h * 0.80, r - 0.004)], (x, y, z), "y", 16,
                      slot=slot, bev=0),
            kit.lathe([(h * 0.79, r - 0.001), (h - 0.003, r - 0.001), (h, r - 0.004)], (x, y, z), "y", 16,
                      slot=lid, bev=0),
            kit.lathe([(h * 0.20, r + 0.0008), (h * 0.58, r + 0.0008)], (x, y, z), "y", 16, slot="paper", bev=0)]


def carton(x, y, z, w, h, d, turn=0.0, slot="paper"):
    out = [c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.002, seg=1),
           c.box(x - w * 0.32, x + w * 0.32, y + h * 0.25, y + h * 0.70, z + d / 2 - 0.001, z + d / 2 + 0.0012,
                 slot="fabric", bev=0)]
    for o in out:
        o.rot((0, 1, 0), turn, (x, y, z))
    return out


def tumbler(x, y, z):
    out = [kit.lathe([(0.0, 0.028), (0.095, 0.034), (0.095, 0.027), (0.012, 0.023)], (x, y, z), "y", 16,
                     slot="enamel", bev=0)]
    for dx, lean, slot in ((-0.010, 0.17, "plastic"), (0.011, -0.20, "fabric")):
        stick = c.box(x + dx - 0.0045, x + dx + 0.0045, y + 0.014, y + 0.165, z - 0.004, z + 0.004, slot=slot,
                      bev=0.002, seg=1)
        head = c.box(x + dx - 0.007, x + dx + 0.007, y + 0.150, y + 0.178, z - 0.002, z + 0.011, slot="paper",
                     bev=0.002, seg=1)
        for o in (stick, head):
            o.rot((0, 0, 1), lean, (x + dx, y + 0.014, z))
        out += [stick, head]
    return out


def goods(p):
    y0, y1, y2 = TOPS
    add = lambda *s: p.add("clutter", *[o for group in s for o in group])
    # lowest board: bottles, rolled flannel, a comb
    add(bottle(-0.215, y0, -0.005, 0.034, 0.175, "fabric", "plastic"), bottle(-0.138, y0, 0.012, 0.028, 0.135),
        bottle(-0.070, y0, -0.012, 0.024, 0.115, "enamel", "plastic"))
    add([kit.cyl(0.032, 0.045, 0.165, (y0 + 0.032, -0.008), "x", 14, slot="fabric", bev=0.006, seg=2),
         kit.cyl(0.014, 0.164, 0.168, (y0 + 0.032, -0.008), "x", 12, slot="paper", bev=0)])
    add([c.box(0.185, 0.275, y0, y0 + 0.010, 0.016, 0.034, slot="plastic", bev=0.002, seg=1)]
        + [c.box(0.188 + 0.014 * i, 0.196 + 0.014 * i, y0, y0 + 0.008, 0.033, 0.058, slot="plastic", bev=0.001, seg=1)
           for i in range(6)])
    # middle board: boxes, a tin and two jars
    add(carton(-0.200, y1, 0.000, 0.085, 0.060, 0.070, 0.12), carton(-0.197, y1 + 0.060, 0.002, 0.070, 0.045, 0.060, -0.18),
        carton(-0.105, y1, 0.005, 0.065, 0.095, 0.060, -0.10, "enamel"))
    add(jar(0.060, y1, -0.008, 0.040, 0.130, "fabric"), jar(0.160, y1, 0.012, 0.042, 0.080),
        jar(0.240, y1, -0.020, 0.028, 0.070, "plastic"))
    # top board: the tumbler, a tall spray can, a pot, soap
    add(tumbler(-0.185, y2, 0.000))
    add(jar(0.035, y2, 0.010, 0.032, 0.058), bottle(0.130, y2, -0.015, 0.031, 0.196, "metal", "plastic"),
        bottle(0.210, y2, 0.010, 0.027, 0.140, "enamel", "fabric"))
    soap = kit.plan(kit.rrect(0.080, 0.050, 0.022, -0.070, 0.012), y2, y2 + 0.024, slot="enamel", bev=0.008, seg=2)
    add([soap])


def shelves(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"bathroom_shelves_{state}", "bathroom_shelves", state, f"bathroom_shelves_{other}", lootable=True)
    for y in TOPS:
        shelf(p, y)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.34, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bathroom_shelves_closed": lambda: shelves("closed"), "bathroom_shelves_open": lambda: shelves("open")}
