"""The controlled-drugs safe (S107 batch 34), lootable: `controlled_drugs_safe_closed` and
`controlled_drugs_safe_open`. 0.82 x 1.12 x 0.36 m.

Against the pharmacy wall, flat backed: a steel double-door cabinet on a recessed kick, each door hinged at its
outer edge with its own lock and a long pull handle, two shelves inside. Closed, rows of stock bottles and trays
stand on the shelves (`clutter`); open, both doors are back and the shelves are bare."""
import math

import common as c
from common import kit

W, H, D = 0.82, 1.12, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.105                        # the carcass front; the doors lie on it
DOOR_F = 0.160                      # the doors' front face; handles stand proud of it to FRONT
HINGE_X, HINGE_Z = 0.388, 0.140
OPEN = math.radians(112)
SHELVES = (0.450, 0.770)            # their tops
INNER_X = 0.360


def carcass(p):
    p.add("body", c.box(-0.340, 0.340, 0.0, 0.055, BACK + 0.020, 0.055, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * INNER_X, s * HW))
        p.add("body", c.box(x0, x1, 0.055, H, BACK, FACE, slot="metal", bev=0.004))
        fx0, fx1 = sorted((s * (INNER_X - 0.015), s * HW))
        p.add("body", c.box(fx0, fx1, 0.055, H, FACE, FACE + 0.020, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-INNER_X, INNER_X, 0.055, 0.115, BACK, FACE, slot="metal", bev=0.003))
    p.add("body", c.box(-INNER_X, INNER_X, H - 0.060, H, BACK, FACE, slot="metal", bev=0.003))
    p.add("body", c.box(-INNER_X, INNER_X, 0.055, H - 0.060, BACK, BACK + 0.018, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.015, H, BACK, FACE + 0.010, slot="metal", bev=0.004, seg=1))
    # the shelves, and the tray rails under the top one
    for y in SHELVES:
        p.add("body", c.box(-INNER_X + 0.004, INNER_X - 0.004, y - 0.018, y, BACK + 0.020, FACE - 0.004,
                            slot="metal", bev=0.002, seg=1))
    # hinge knuckles on the outer edges, on the doors' own axes, and the centre meeting strip
    for s in (-1, 1):
        for y in (0.280, 0.700, 0.970):
            p.add("body", kit.lathe([(-0.042, 0.016), (0.042, 0.016)], (s * HINGE_X, y, HINGE_Z), "y", 12,
                                    slot="metal", bev=0))
    p.add("body", c.box(-0.022, 0.022, 0.115, H - 0.060, FACE, FACE + 0.014, slot="plastic", bev=0.002, seg=1))
    # the maker's plate blank above the opening
    p.add("body", c.box(-0.110, 0.110, H - 0.048, H - 0.022, FACE + 0.008, FACE + 0.020, slot="enamel",
                        bev=0.001, seg=1))


def door(p, name, s):
    x0, x1 = sorted((s * 0.008, s * (HW - 0.004)))
    y0, y1 = 0.115, H - 0.060
    p.add(name, c.box(x0, x1, y0, y1, FACE, DOOR_F, slot="metal", bev=0.006, seg=2))
    p.add(name, c.frame_loft(x0 + 0.045, x1 - 0.045, y0 + 0.045, y1 - 0.045,
                             [(0.0, DOOR_F - 0.002), (0.004, DOOR_F + 0.001), (0.009, DOOR_F + 0.001),
                              (0.011, DOOR_F - 0.002)], slot="plastic"))
    # hinge leaves on the back of the hanging edge, and the locking bolts on the meeting edge
    for y in (0.280, 0.700, 0.970):
        a, b = sorted((s * (HW - 0.052), s * (HW - 0.010)))
        p.add(name, c.box(a, b, y - 0.038, y + 0.038, FACE - 0.003, FACE + 0.003, slot="metal", bev=0.001, seg=1))
    for y in (0.350, 0.650, 0.920):
        p.add(name, kit.cyl(0.011, 0.045, FACE, (s * 0.030, y), "z", 10, slot="metal", bev=0.001))
    # the lock escutcheon and the vertical pull handle by the meeting edge
    hx = s * 0.075
    p.add(name, kit.lathe([(FACE, 0.030), (DOOR_F + 0.002, 0.028), (DOOR_F + 0.008, 0.020)], (hx, 0.880, 0), "z", 16,
                          slot="plastic", bev=0))
    p.add(name, c.disc((hx, 0.880, DOOR_F + 0.0085), "+z", 0.008, 10, slot="enamel"))
    for y in (0.540, 0.760):
        p.add(name, kit.cyl(0.010, DOOR_F - 0.002, DOOR_F + 0.008, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add(name, kit.cyl(0.010, 0.540, 0.760, (hx, DOOR_F + 0.008), "y", 12, slot="metal", bev=0.001))
    # the blank label plate
    lx = s * 0.240
    p.add(name, c.box(lx - 0.070, lx + 0.070, 0.920, 0.985, DOOR_F, DOOR_F + 0.003, slot="paper", bev=0.001, seg=1))


def contents(p):
    # stock bottles in rows on both shelves and the floor, a tray of vials on the middle shelf
    def bottle(x, y, z, h, r, slot):
        p.add("clutter", kit.cyl(r, y, y + h * 0.78, (x, z), "y", 12, slot=slot, bev=0.001))
        p.add("clutter", kit.cyl(r * 0.55, y + h * 0.78, y + h, (x, z), "y", 12, slot="enamel", bev=0.001))
        p.add("clutter", kit.cyl(r + 0.0012, y + h * 0.22, y + h * 0.52, (x, z), "y", 12, slot="paper", bev=0))
    for i, x in enumerate((-0.270, -0.180, -0.090, 0.000, 0.090, 0.180, 0.270)):
        bottle(x, SHELVES[1], -0.090, 0.150 + 0.020 * (i % 3), 0.034, "enamel" if i % 2 else "fabric")
    for i, x in enumerate((-0.260, -0.155, -0.050, 0.055, 0.160, 0.265)):
        bottle(x, SHELVES[0], -0.095, 0.135 + 0.018 * ((i + 1) % 3), 0.038, "fabric" if i % 2 else "enamel")
    for i, x in enumerate((-0.240, -0.120, 0.000, 0.120, 0.240)):
        bottle(x, 0.115, -0.095, 0.165 + 0.015 * (i % 2), 0.042, "enamel")
    # the vial tray on the middle shelf, right side
    p.add("clutter", c.box(0.120, 0.330, SHELVES[0], SHELVES[0] + 0.014, -0.030, 0.070, slot="plastic", bev=0.003))
    for i in range(6):
        x = 0.140 + 0.034 * i
        p.add("clutter", kit.cyl(0.011, SHELVES[0] + 0.014, SHELVES[0] + 0.058, (x, 0.020), "y", 10,
                                 slot="enamel", bev=0.001))
        p.add("clutter", kit.cyl(0.012, SHELVES[0] + 0.056, SHELVES[0] + 0.066, (x, 0.020), "y", 10,
                                 slot="plastic", bev=0))


def controlled_drugs_safe(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"controlled_drugs_safe_{state}", "controlled_drugs_safe", state,
               f"controlled_drugs_safe_{other}", lootable=True)
    carcass(p)
    for name, s, swing in (("door_l", -1, -OPEN), ("door_r", 1, OPEN)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"controlled_drugs_safe_closed": lambda: controlled_drugs_safe("closed"),
            "controlled_drugs_safe_open": lambda: controlled_drugs_safe("open")}
