"""The tall cabinet with two doors (S107), lootable: `cabinet_closed` and `cabinet_open`. 0.90 x 2.00 x 0.45 m.

A plinth with a cut-out between two feet, a carcass of 22 mm boards with a boarded back, three shelves on pins, a face
frame, two frame-and-panel doors set into it with a 2.5 mm gap on butt hinges, bar handles and a keyhole, a cornice."""
import math

import common as c
from common import kit

W, H, D = 0.90, 2.00, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SIDE_O, SIDE_I = 0.430, 0.408         # the side boards
FACE0, FACE1 = 0.170, 0.190           # the face frame, front to back
Y0, Y1 = 0.100, 1.930                 # the carcass between plinth and cornice
OX, OY0, OY1 = 0.390, 0.160, 1.860    # the door opening
GAP = 0.0025
HINGE_X, HINGE_Z = 0.3895, 0.1955
HINGE_YS = (0.34, 1.01, 1.68)
SHELVES = (0.555, 1.005, 1.455)       # their undersides
SHELF_T = 0.022
OPEN = (math.radians(108), math.radians(128))  # left, right


def carcass(p):
    plinth = c.plan_loft(HW, BACK, FRONT, [(0.010, 0.0), (0.010, 0.068), (0.013, 0.076), (0.019, 0.088),
                                           (0.020, Y0)], bev=0.0012)
    # the front cut out between two feet: a low flat arch
    arch = [(-0.335, -0.02), (0.335, -0.02), (0.335, 0.014), (0.300, 0.040, 0.03), (-0.300, 0.040, 0.03),
            (-0.335, 0.014)]
    plinth.cut(kit.section(arch, 0.10, 0.30, slot="wood"))
    p.add("body", plinth)
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        # a raised frame on the outer side, so the flank is not one blank board
        for yy0, yy1 in ((0.17, 0.94), (1.02, 1.86)):
            prof = [(0.0, 0.0), (0.004, 0.004), (0.014, 0.004), (0.020, 0.0)]
            m = c.frame_loft(-0.14, 0.17, yy0, yy1, prof)
            m.transform(kit.Matrix.Rotation(s * math.pi / 2, 4, "Y"))
            m.move(s * SIDE_O, 0, 0)
            p.add("body", m)
    p.add("body", c.box(-SIDE_I, SIDE_I, Y0, Y0 + 0.022, BACK + 0.008, FACE0))
    p.add("body", c.box(-SIDE_I, SIDE_I, Y1 - 0.022, Y1, BACK + 0.008, FACE0))
    # the back: seven tongue-and-groove boards, their edges chamfered into V grooves
    n = 7
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    # face frame
    for s in (-1, 1):
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
    p.add("body", c.box(-OX, OX, OY1, Y1, FACE0, FACE1))
    p.add("body", c.box(-OX, OX, Y0, OY0, FACE0, FACE1))
    cornice = c.plan_loft(HW, BACK, FRONT, [(0.020, Y1), (0.020, 1.942), (0.016, 1.945), (0.013, 1.956),
                                            (0.006, 1.968), (0.001, 1.973), (0.0, 1.978), (0.0, 1.996),
                                            (0.004, H)], bev=0.0008)
    p.add("body", cornice)
    # the catch the doors close against, and its screws
    p.add("body", c.box(-0.035, 0.035, Y1 - 0.040, Y1 - 0.022, 0.135, 0.168, slot="plastic", bev=0.002))
    for x in (-0.018, 0.018):
        p.add("body", c.box(x - 0.008, x + 0.008, Y1 - 0.037, Y1 - 0.025, 0.168, 0.170, slot="metal", bev=0.0006, seg=1))
    # pin holes up the insides
    for s in (-1, 1):
        for z in (-0.175, 0.120):
            y = 0.30
            while y < 1.72:
                p.add("body", c.disc((s * (SIDE_I - 0.0003), y, z), "-x" if s > 0 else "+x", 0.0032))
                y += 0.050
    # hinge knuckles (on the hinge axis, so they stay put when a door swings) and the leaves on the frame
    for s in (-1, 1):
        for y in HINGE_YS:
            prof = [(-0.047, 0.0), (-0.043, 0.0035), (-0.038, 0.002), (-0.036, 0.0052), (0.036, 0.0052),
                    (0.038, 0.002), (0.043, 0.0035), (0.047, 0.0)]
            p.add("body", kit.lathe(prof, (s * HINGE_X, y, HINGE_Z), "y", 10, slot="metal", bev=0))
            x0, x1 = sorted((s * (OX - 0.0004), s * (OX + 0.0016)))
            p.add("body", c.box(x0, x1, y - 0.034, y + 0.034, 0.168, 0.1905, slot="metal", bev=0.0005, seg=1))


def shelves(p):
    for i, y in enumerate(SHELVES):
        name = f"shelf_{i + 1}"
        prof = [(BACK + 0.008, y), (0.160, y, 0.009), (0.160, y + SHELF_T, 0.009), (BACK + 0.008, y + SHELF_T)]
        p.add(name, kit.prism(prof, -SIDE_I + 0.0012, SIDE_I - 0.0012, slot="wood", bev=0.0008, seg=1))
        # a thin shadow line where the front lipping is glued on
        p.add(name, c.box(-SIDE_I + 0.002, SIDE_I - 0.002, y + SHELF_T - 0.0004, y + SHELF_T + 0.0004, 0.1405, 0.142,
                          slot="plastic", bev=0))
        for s in (-1, 1):
            for z in (-0.175, 0.120):
                x0, x1 = sorted((s * (SIDE_I - 0.012), s * SIDE_I))
                p.add(name, kit.cyl(0.0035, x0, x1, (y - 0.0035, z), "x", 8, slot="metal", bev=0))


def door(p, name, s, ox=OX, oy0=OY0, oy1=OY1, hinges=HINGE_YS, mid=0.93, handle=(1.045, 1.175), key=0.985):
    """s -1: the left door, 1: the right. Drawn shut, front face at z 0.192. The sideboard hangs lower, wider doors with
    one panel each (mid None)."""
    inner, outer = GAP / 2, ox - GAP
    x0, x1 = sorted((s * inner, s * outer))
    y0, y1 = oy0 + GAP, oy1 - GAP
    zb, zf = 0.170, 0.192
    stile, rail = 0.066, 0.078
    for a in (x0, x1 - stile):
        p.add(name, c.box(a, a + stile, y0, y1, zb, zf, bev=0.0016))
    middle = [] if mid is None else [(mid - 0.036, mid + 0.036)]
    for ra, rb in [(y0, y0 + rail), *middle, (y1 - rail, y1)]:
        p.add(name, c.box(x0 + stile - 0.001, x1 - stile + 0.001, ra, rb, zb + 0.0004, zf - 0.0003, bev=0.0012, seg=1))
    for ya, yb in [(y0 + rail, y1 - rail)] if mid is None else [(y0 + rail, mid - 0.036), (mid + 0.036, y1 - rail)]:
        a, b = x0 + stile, x1 - stile
        # the moulding round the opening, front and back
        p.add(name, c.frame_loft(a, b, ya, yb, [(0.0, zf - 0.010), (0.0, zf - 0.001), (0.004, zf + 0.0005),
                                                (0.009, zf - 0.004), (0.014, zf - 0.007), (0.016, zf - 0.010)]))
        p.add(name, c.frame_loft(a, b, ya, yb, [(0.0, zb + 0.008), (0.010, zb + 0.008), (0.007, zb + 0.004),
                                                (0.0, zb + 0.001)]))
        # the panel: flat behind, a raised field in front
        p.add(name, c.box(a - 0.004, b + 0.004, ya - 0.004, yb + 0.004, zb + 0.006, zf - 0.010, bev=0))
        p.add(name, c.frame_loft(a + 0.028, b - 0.028, ya + 0.028, yb - 0.028,
                                 [(0.0, zf - 0.011), (0.022, zf - 0.002), (0.024, zf - 0.002)], cap=True, bev=0.0008))
    # leaves of the butt hinges, let into the back of the hanging stile
    for y in hinges:
        a, b = sorted((s * (outer - 0.026), s * (outer - 0.001)))
        p.add(name, c.box(a, b, y - 0.034, y + 0.034, zb - 0.0012, zb + 0.001, slot="metal", bev=0.0005, seg=1))
        for dy in (-0.022, 0.022):
            p.add(name, c.disc((s * (outer - 0.013), y + dy, zb - 0.0014), "-z", 0.004, 8, slot="plastic"))
    # a bar handle on two bosses by the meeting edge
    hx = s * (inner + stile / 2)
    for y in handle:
        p.add(name, kit.lathe([(zf, 0.0115), (zf + 0.003, 0.0105), (zf + 0.005, 0.0065), (zf + 0.007, 0.0055)],
                              (hx, y, 0), "z", 12, slot="metal", bev=0))
    p.add(name, kit.sweep([(zf + 0.004, handle[0]), (zf + 0.024, handle[0] + 0.005), (zf + 0.024, handle[1] - 0.005),
                           (zf + 0.004, handle[1])],
                          0.0095, 0.0095, x=hx, round_=True, n=10, path_r=0.012, slot="metal", bev=0))
    # keyhole escutcheon under the right handle
    if s > 0:
        p.add(name, kit.lathe([(zf - 0.001, 0.015), (zf + 0.002, 0.0145), (zf + 0.0035, 0.011)], (hx, key, 0), "z",
                              16, slot="metal", bev=0))
        p.add(name, c.disc((hx, key + 0.0035, zf + 0.0038), "+z", 0.0038, 8, slot="plastic"))
        p.add(name, c.box(hx - 0.0016, hx + 0.0016, key - 0.008, key + 0.002, zf + 0.0030, zf + 0.0038, slot="plastic", bev=0))


def cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"cabinet_{state}", "cabinet", state, f"cabinet_{other}", lootable=True)
    carcass(p)
    shelves(p)
    for name, s, swing in (("door_l", -1, -OPEN[0]), ("door_r", 1, OPEN[1])):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.11, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cabinet_closed": lambda: cabinet("closed"), "cabinet_open": lambda: cabinet("open")}
