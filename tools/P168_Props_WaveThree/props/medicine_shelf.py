"""The medicine shelf (S107 batch 43), lootable: `medicine_shelf_closed` (full) and `medicine_shelf_open` (bare).
1.10 x 0.95 x 0.24 m.

Wall hung in the military medical bay, flat backed so the origin is at its own bottom and the room lifts it:
three enamel shelves with raised gallery lips and a top rail between two cheek plates on triangular wall
brackets. Bottles, jars, tins and cartons stand in rows on the shelves (`clutter`); searched, they are gone.
Wider and shallower than the bathroom shelves, with lips and brackets instead of boards on arms."""
import common as c
from common import kit

W, H, D = 1.10, 0.95, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOPS = (0.120, 0.420, 0.690)     # the shelves' walking surfaces
IX = 0.490                       # half the inside width


def shelves(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT - 0.020, slot="enamel", bev=0.003, seg=1))
        # triangular wall brackets under the lowest shelf
        p.add("body", kit.prism([(BACK, 0.012), (BACK + 0.010, 0.012), (BACK + 0.150, 0.098), (BACK + 0.140, 0.098)],
                                x0 + 0.012, x1 - 0.012, slot="metal", bev=0.001, seg=1))
        for y in (0.040, 0.100):
            p.add("body", kit.cyl(0.007, BACK, BACK + 0.010, (s * 0.520, y), "z", 10, slot="metal", bev=0.001))
    # the boarded back, in vertical boards
    for i in range(5):
        x = -IX + i * (2 * IX / 5)
        p.add("body", c.box(x, x + 2 * IX / 5, 0.0, H, BACK, BACK + 0.012, slot="enamel", bev=0.001, seg=1))
    for y in TOPS:
        p.add("body", c.box(-IX, IX, y - 0.018, y, BACK + 0.012, FRONT - 0.030, slot="enamel", bev=0.002, seg=1))
        # the gallery lip: a low rail on small posts round the front and ends of each shelf
        p.add("body", c.box(-IX, IX, y + 0.055, y + 0.068, FRONT - 0.042, FRONT - 0.030, slot="metal", bev=0.001, seg=1))
        for x in (-IX + 0.030, -IX * 0.5, 0.0, IX * 0.5, IX - 0.030):
            p.add("body", c.box(x - 0.006, x + 0.006, y, y + 0.062, FRONT - 0.040, FRONT - 0.032, slot="metal",
                                bev=0.001, seg=1))
        for s in (-1, 1):
            x0, x1 = sorted((s * (IX - 0.010), s * IX))
            p.add("body", c.box(x0, x1, y + 0.055, y + 0.068, BACK + 0.012, FRONT - 0.030, slot="metal", bev=0.001,
                                seg=1))
    # the top rail and a blank label strip on its front face
    p.add("body", c.box(-IX, IX, H - 0.055, H - 0.035, BACK + 0.012, FRONT - 0.040, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.220, 0.220, H - 0.050, H - 0.040, FRONT - 0.040, FRONT - 0.032, slot="paper", bev=0.001,
                        seg=1))


def bottle(p, x, y, z, r, h, slot):
    p.add("clutter", kit.cyl(r, y, y + h * 0.72, (x, z), "y", 14, slot=slot, bev=0.001))
    p.add("clutter", kit.cyl(r * 0.55, y + h * 0.72, y + h * 0.88, (x, z), "y", 12, slot=slot, bev=0.001))
    p.add("clutter", kit.cyl(r * 0.60, y + h * 0.86, y + h, (x, z), "y", 12, slot="enamel", bev=0.001))
    p.add("clutter", kit.cyl(r + 0.0012, y + h * 0.20, y + h * 0.50, (x, z), "y", 14, slot="paper", bev=0))


def jar(p, x, y, z, r, h, slot="enamel"):
    p.add("clutter", kit.cyl(r, y, y + h * 0.78, (x, z), "y", 16, slot=slot, bev=0.001))
    p.add("clutter", kit.cyl(r * 1.02, y + h * 0.78, y + h, (x, z), "y", 16, slot="metal", bev=0.001))
    p.add("clutter", kit.cyl(r + 0.0012, y + h * 0.18, y + h * 0.55, (x, z), "y", 16, slot="paper", bev=0))


def carton(p, x, y, z, w, h, d, slot="paper"):
    p.add("clutter", c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.003, seg=1))
    p.add("clutter", c.box(x - w * 0.30, x + w * 0.30, y + h * 0.30, y + h * 0.68, z + d / 2 - 0.001, z + d / 2 + 0.002,
                           slot="fabric" if slot != "fabric" else "paper", bev=0.001, seg=1))


def contents(p):
    y0, y1, y2 = TOPS
    # top shelf: a row of medicine bottles of three heights
    for i, x in enumerate((-0.410, -0.320, -0.230, -0.140, -0.050, 0.040, 0.130, 0.220, 0.310, 0.400)):
        bottle(p, x, y2, -0.030, 0.030, 0.150 + 0.022 * (i % 3), "enamel" if i % 2 else "fabric")
    # middle shelf: jars and tins, cartons stacked at the left
    for i, x in enumerate((-0.120, -0.015, 0.090, 0.195, 0.300, 0.405)):
        jar(p, x, y1, -0.025, 0.038, 0.135 + 0.018 * (i % 2), "enamel" if i % 2 else "fabric")
    carton(p, -0.380, y1, -0.020, 0.150, 0.090, 0.110)
    carton(p, -0.375, y1 + 0.090, -0.018, 0.140, 0.080, 0.100, "enamel")
    carton(p, -0.385, y1 + 0.170, -0.022, 0.130, 0.070, 0.095)
    # bottom shelf: tins in a row, a tray of vials and a stack of dressings
    for i, x in enumerate((-0.420, -0.330, -0.240)):
        jar(p, x, y0, -0.020, 0.042, 0.150, "metal")
    p.add("clutter", c.box(-0.100, 0.170, y0, y0 + 0.018, -0.075, 0.035, slot="plastic", bev=0.002, seg=1))
    for ix in range(6):
        for iz in range(2):
            x, z = -0.075 + ix * 0.042, -0.048 + iz * 0.048
            p.add("clutter", kit.cyl(0.012, y0 + 0.018, y0 + 0.062, (x, z), "y", 10, slot="enamel", bev=0.001))
            p.add("clutter", kit.cyl(0.013, y0 + 0.060, y0 + 0.072, (x, z), "y", 10, slot="plastic", bev=0))
    for i in range(3):
        p.add("clutter", c.box(0.270, 0.450, y0 + i * 0.052, y0 + i * 0.052 + 0.046, -0.070, 0.040,
                               slot="fabric" if i % 2 else "paper", bev=0.003, seg=1))


def medicine_shelf(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"medicine_shelf_{state}", "medicine_shelf", state, f"medicine_shelf_{other}", lootable=True)
    shelves(p)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.42, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"medicine_shelf_closed": lambda: medicine_shelf("closed"),
            "medicine_shelf_open": lambda: medicine_shelf("open")}
