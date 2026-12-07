"""The chest of drawers (S107), lootable: `drawers_closed` and `drawers_open`. 0.95 x 0.98 x 0.50 m.

The cabinet's family: an arched plinth, panelled flanks, a boarded back, a face frame, a moulded top. Two small drawers
over three wide ones, each an empty box on its own board; open, each is pulled out by a different amount."""
import common as c
import drawerkit as k
from common import kit

W, H, D = 0.95, 0.98, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SIDE_O, SIDE_I = 0.450, 0.428
FACE0, FACE1 = 0.195, 0.215
Y0, Y1 = 0.105, 0.935
OX = 0.405
# part -> (opening x0, x1, y0, y1, pulled out, handles, keyhole)
DRAWERS = {
    "drawer_1": (-OX, -0.011, 0.808, 0.915, 0.240, 1, False),
    "drawer_2": (0.011, OX, 0.808, 0.915, 0.100, 1, False),
    "drawer_3": (-OX, OX, 0.608, 0.790, 0.310, 2, True),
    "drawer_4": (-OX, OX, 0.383, 0.590, 0.145, 2, True),
    "drawer_5": (-OX, OX, 0.130, 0.365, 0.230, 2, True),
}


def carcass(p):
    plinth = c.plan_loft(HW - 0.008, BACK, FRONT - 0.008, [(0.002, 0.0), (0.002, 0.070), (0.005, 0.079),
                                                           (0.012, 0.092), (0.014, Y0)], bev=0.0012)
    arch = [(-0.355, -0.02), (0.355, -0.02), (0.355, 0.015), (0.318, 0.044, 0.03), (-0.318, 0.044, 0.03),
            (-0.355, 0.015)]
    plinth.cut(kit.section(arch, 0.10, 0.35, slot="wood"))
    p.add("body", plinth)
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        k.flank(p, s * SIDE_O, s, BACK + 0.045, FACE0 - 0.030, Y0 + 0.055, Y1 - 0.055)
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
    n = 7
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    # the rails of the face frame, and the post between the two small drawers
    for ya, yb in ((Y0, 0.130), (0.365, 0.383), (0.590, 0.608), (0.790, 0.808), (0.915, Y1)):
        p.add("body", c.box(-OX, OX, ya, yb, FACE0, FACE1))
    p.add("body", c.box(-0.011, 0.011, 0.808, 0.915, FACE0, FACE1))
    p.add("body", c.box(-0.009, 0.009, 0.796, 0.925, BACK + 0.008, FACE0, bev=0.001, seg=1))
    for y in (0.130, 0.383, 0.608, 0.808):
        k.dust_board(p, -SIDE_I, SIDE_I, y, BACK + 0.008, FACE0)
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.022, Y1), (0.022, 0.944), (0.015, 0.947), (0.009, 0.955),
                                                (0.001, 0.959), (0.0, 0.964), (0.0, 0.975), (0.005, H)], bev=0.0009))


def chest(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"drawers_{state}", "drawers", state, f"drawers_{other}", lootable=True)
    carcass(p)
    for name, (x0, x1, y0, y1, pull, handles, key) in DRAWERS.items():
        k.drawer(p, name, x0, x1, y0, y1, FACE1, 0.385, pull if state == "open" else 0.0, handles, key)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.72, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"drawers_closed": lambda: chest("closed"), "drawers_open": lambda: chest("open")}
