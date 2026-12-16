"""The counter cash register (S107), lootable: `cash_register_closed` and `cash_register_open`. 0.44 x 0.46 x 0.43 m.

Origin at its own bottom: it sits on a counter. A stepped enamel body on a dark plinth, the operator's key deck
sloping up to a raised display housing at the back, a receipt curling out of the top, and the cash drawer in the
front of its case. Closed, the notes and coins are in the tray (`clutter`); open, the drawer is out and empty."""
import math

import common as c
from common import kit

W, H, D = 0.44, 0.46, 0.43
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DX0, DX1 = -0.200, 0.200                # the drawer case
DZ1 = FRONT - 0.022                     # the drawer front's face, set by the front panel behind it
PULL = 0.20


def case(p):
    p.add("body", c.box(-0.205, 0.205, 0.0, 0.016, -0.185, 0.185, slot="plastic", bev=0.004))
    p.add("body", c.box(DX0, DX1, 0.016, 0.030, BACK, DZ1, slot="plastic", bev=0.002, seg=1))
    for a, b in ((DX0, DX0 + 0.016), (DX1 - 0.016, DX1)):
        p.add("body", c.box(a, b, 0.016, 0.135, BACK, DZ1, slot="enamel", bev=0.003))
    p.add("body", c.box(DX0, DX1, 0.016, 0.135, BACK, BACK + 0.016, slot="enamel", bev=0.002, seg=1))
    # the case top, only where the upper body stands: the tray slides out under it at the front
    p.add("body", c.box(DX0, DX1, 0.118, 0.136, BACK, -0.020, slot="enamel", bev=0.003))


def upper(p):
    # the wedge the keys lie on: low at the drawer, high at the back, in bands along the slope (one band
    # centred on each key row) and strips across (one centred on each key column): one wide wedge paints
    # its slope triangles across the keys laid on it
    def top(z):
        return 0.168 + (0.193 - z) * (0.090 / 0.223)
    bands = []
    edges = (0.193, 0.1285, 0.0755, 0.0225, -0.030)
    for za, zb in zip(edges, edges[1:]):
        bands.append([(zb, 0.136), (za, 0.136), (za, top(za)), (zb, top(zb))])
    bands[0] = [(0.193, 0.136), (0.193, 0.168), (0.1285, top(0.1285)), (0.1285, 0.136)]
    bands.append([(-0.030, 0.258), (-0.195, 0.262), (-0.195, 0.136), (-0.030, 0.136)])
    strips = (-0.195, -0.180, -0.132, -0.084, -0.036, 0.012, 0.060, 0.120, 0.168, 0.195)
    for prof in bands:
        for x0, x1 in zip(strips, strips[1:]):
            p.add("body", kit.prism(prof, x0, x1, slot="enamel", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.195, s * HW))
        p.add("body", c.box(x0, x1, 0.136, 0.360, BACK, -0.010, slot="enamel", bev=0.006))
    # the raised housing at the back, its display tilted up towards the operator
    p.add("body", c.box(-0.195, 0.195, 0.262, 0.362, BACK, -0.105, slot="enamel", bev=0.008))
    disp = c.box(-0.145, 0.145, 0.278, 0.352, -0.098, -0.078, slot="plastic", bev=0.005)
    p.add("body", disp.rot("X", -0.42, (0.0, 0.315, -0.088)))
    face = c.box(-0.125, 0.125, 0.288, 0.342, -0.079, -0.075, slot="metal", bev=0.002, seg=1)
    p.add("body", face.rot("X", -0.42, (0.0, 0.315, -0.088)))
    # a receipt coming out of the slot on top, and the clamp bar it comes under
    p.add("body", c.box(-0.085, 0.085, 0.360, 0.372, -0.205, -0.150, slot="metal", bev=0.002, seg=1))
    rec = c.box(-0.070, 0.070, 0.368, 0.445, -0.188, -0.184, slot="paper", bev=0.001, seg=1)
    p.add("body", rec.rot("X", 0.18, (0.0, 0.368, -0.186)))
    # the keys on the slope: four rows, the right-hand column wider
    zf, zb = 0.155, -0.015
    yf = 0.168 + (0.193 - zf) * (0.090 / 0.223)
    yb = 0.168 + (0.193 - zb) * (0.090 / 0.223)
    tilt = math.atan2(yb - yf, zf - zb)
    for r in range(4):
        z = zf - r * 0.053
        y = 0.168 + (0.193 - z) * (0.090 / 0.223)
        for col in range(7):
            x = -0.156 + col * 0.048 + (0.012 if col > 4 else 0.0)
            slot = "enamel" if col == 6 else ("paper" if r == 0 and col in (3, 4) else "plastic")
            # a prism piece like the wedge, so the key's top face triangulates with the slope behind it
            k = kit.prism([(z - 0.020, y + 0.006), (z + 0.020, y + 0.006), (z + 0.020, y + 0.018),
                           (z - 0.020, y + 0.018)], x - 0.019, x + 0.019, slot=slot, bev=0.003, seg=1)
            p.add("body", k.rot("X", tilt, (x, y + 0.012, z)))


def drawer(p, state):
    x0, x1 = DX0 + 0.018, DX1 - 0.018
    y0, y1 = 0.032, 0.112
    face = DZ1
    d = "drawer"
    p.add(d, c.box(DX0 + 0.004, DX1 - 0.004, 0.020, 0.130, face, FRONT - 0.012, slot="enamel", bev=0.005))
    p.add(d, c.box(x0, x1, y0, y0 + 0.009, BACK + 0.030, face + 0.002, slot="plastic", bev=0.001, seg=1))
    for a, b in ((x0, x0 + 0.011), (x1 - 0.011, x1)):
        p.add(d, c.box(a, b, y0 + 0.004, y1 - 0.014, BACK + 0.030, face + 0.002, slot="plastic", bev=0.002, seg=1))
    p.add(d, c.box(x0, x1, y0 + 0.004, y1 - 0.014, BACK + 0.030, BACK + 0.041, slot="plastic", bev=0.002, seg=1))
    inner0, inner1 = x0 + 0.011, x1 - 0.011
    step = (inner1 - inner0) / 5
    for i in range(1, 5):
        x = inner0 + step * i
        p.add(d, c.box(x - 0.0035, x + 0.0035, y0 + 0.007, y1 - 0.022, BACK + 0.040, face - 0.150,
                         slot="enamel", bev=0.001, seg=1))
    mid = face - 0.150
    p.add(d, c.box(inner0, inner1, y0 + 0.007, y1 - 0.020, mid - 0.004, mid + 0.004, slot="enamel", bev=0.001, seg=1))
    cx = 0.0
    p.add(d, kit.lathe([(0.0, 0.015), (0.005, 0.013), (0.007, 0.0)], (cx, 0.082, FRONT - 0.014), "z", 12,
                       slot="metal", bev=0))
    p.add(d, c.box(cx - 0.085, cx + 0.085, 0.032, 0.046, FRONT - 0.012, FRONT, slot="metal", bev=0.003))
    p.slide(d, (cx, y0, face), PULL if state == "open" else 0.0)
    if state == "closed":
        for i in range(5):
            x = inner0 + step * (i + 0.5)
            h = 0.016 + 0.007 * ((i * 3) % 4)
            p.add("clutter", c.box(x - step * 0.36, x + step * 0.36, y0 + 0.009, y0 + 0.009 + h,
                                   BACK + 0.050, mid - 0.018, slot="paper", bev=0.002, seg=1))
            p.add("clutter", kit.cyl(0.021, y0 + 0.009, y0 + 0.026, (x, mid + 0.065), "y", 10, slot="metal", bev=0))


def cash_register(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"cash_register_{state}", "cash_register", state, f"cash_register_{other}", lootable=True)
    case(p)
    upper(p)
    drawer(p, state)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cash_register_closed": lambda: cash_register("closed"),
            "cash_register_open": lambda: cash_register("open")}
