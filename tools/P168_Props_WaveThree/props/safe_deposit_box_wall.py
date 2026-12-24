"""The wall of safe deposit boxes (S107 batch 68), lootable: `safe_deposit_box_wall_closed` / `_open`.
1.50 x 1.90 x 0.45 m.

A steel cabinet on a kick plinth, five columns of boxes in three heights (small above, tall below). Every box has its
own hinged steel door with a raised field, two key barrels, a number plate and a finger pull. Closed: all shut. Open:
about half of the doors swung out and several of the long boxes drawn from their slots, empty."""
import math

import common as c
from common import kit

W, H, D = 1.50, 1.90, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = FRONT - 0.030                      # the carcass front; doors sit on it
X0, X1 = -HW + 0.045, HW - 0.045
COLS = 5
ROWS = [(0.13, 0.43), (0.43, 0.73), (0.73, 0.94), (0.94, 1.15), (1.15, 1.36), (1.36, 1.51), (1.51, 1.66), (1.66, 1.81)]
OPENED = {1: -1.9, 3: -2.1, 7: -1.6, 11: -2.0, 12: -1.75, 17: -2.15, 21: -1.5, 24: -1.9, 28: -2.0, 33: -1.7, 36: -2.05}
PULLED = {3: 0.24, 12: 0.17, 17: 0.29, 24: 0.20}


def carcass(p):
    add = lambda *q: p.add("body", *q)
    add(c.box(-HW + 0.02, HW - 0.02, 0.0, 0.10, BACK, FRONT - 0.075, "plastic", 0.004))
    add(c.box(-HW, HW, 0.10, 0.13, BACK, FRONT - 0.012, "metal", 0.004))
    add(c.box(-HW, HW, 1.81, H - 0.02, BACK, FRONT - 0.012, "metal", 0.004))
    add(c.box(-HW, HW, H - 0.02, H, BACK, FRONT, "metal", 0.006))
    for s in (-1, 1):
        x0, x1 = sorted((s * X1, s * HW))
        add(c.box(x0, x1, 0.13, 1.81, BACK, FRONT - 0.012, "metal", 0.003))
    add(c.box(X0, X1, 0.13, 1.81, BACK, BACK + 0.02, "plastic", 0))
    cw = (X1 - X0) / COLS
    for i in range(1, COLS):
        x = X0 + cw * i
        add(c.box(x - 0.007, x + 0.007, 0.13, 1.81, BACK + 0.02, FACE, "metal", 0.0015, 1))
    for y0, _ in ROWS[1:]:
        add(c.box(X0, X1, y0 - 0.007, y0 + 0.007, BACK + 0.02, FACE - 0.001, "metal", 0.0015, 1))
    # corner bolts on the surround
    for x in (-HW + 0.022, HW - 0.022):
        for y in (0.20, 0.65, 1.10, 1.55, 1.76):
            add(kit.cyl(0.008, FRONT - 0.012, FRONT - 0.006, (x, y), "z", 10, slot="plastic", bev=0.001))


def door(p, name, x0, x1, y0, y1, turn):
    z = FACE + 0.001
    add = lambda *q: p.add(name, *q)
    add(c.box(x0, x1, y0, y1, z, z + 0.014, "metal", 0.0025, 1))
    add(c.frame_loft(x0 + 0.012, x1 - 0.012, y0 + 0.012, y1 - 0.012,
                     [(0.0, z + 0.014), (0.006, z + 0.019)], "metal", cap=True))
    ym, xm = (y0 + y1) / 2, (x0 + x1) / 2
    for dx in (0.045, 0.085):
        add(kit.cyl(0.0125, z + 0.018, z + 0.025, (x1 - dx, ym), "z", 8, slot="plastic", bev=0))
        add(c.box(x1 - dx - 0.0018, x1 - dx + 0.0018, ym - 0.008, ym + 0.008, z + 0.025, z + 0.0262, "metal", 0, 1))
    add(c.box(xm - 0.085, xm - 0.020, ym - 0.016, ym + 0.016, z + 0.018, z + 0.022, "paper", 0, 1))
    for k in range(2):
        add(c.box(xm - 0.070 + 0.022 * k, xm - 0.058 + 0.022 * k, ym - 0.008, ym + 0.008, z + 0.022, z + 0.0228,
                  "plastic", 0, 1))
    add(c.box(x0, x0 + 0.010, y0 + 0.015, y1 - 0.015, z + 0.012, z + 0.018, "plastic", 0))
    p.hinge(name, (x0, 0.0, z + 0.010), turn)


def tray(p, name, x0, x1, y0, y1, pull):
    """The long box in a slot: an open-topped tin with a front flange and a pull."""
    add = lambda *q: p.add(name, *q)
    h = y0 + (y1 - y0) * 0.62
    zb = BACK + 0.04
    add(c.box(x0, x1, y0, y0 + 0.006, zb, FACE - 0.006, "enamel", 0))
    for x in (x0, x1 - 0.005):
        add(c.box(x, x + 0.005, y0 + 0.006, h, zb, FACE - 0.006, "enamel", 0.001, 1))
    add(c.box(x0 + 0.005, x1 - 0.005, y0 + 0.006, h, zb, zb + 0.005, "enamel", 0))
    add(c.box(x0, x1, y0, h + 0.012, FACE - 0.006, FACE - 0.001, "metal", 0.0015, 1))
    add(c.box((x0 + x1) / 2 - 0.035, (x0 + x1) / 2 + 0.035, h - 0.010, h + 0.004, FACE - 0.001, FACE + 0.0005,
              "plastic", 0.0005, 1))
    p.slide(name, (0.0, y0, FACE), pull)


def build(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"safe_deposit_box_wall_{state}", "safe_deposit_box_wall", state, f"safe_deposit_box_wall_{other}",
               lootable=True)
    carcass(p)
    cw = (X1 - X0) / COLS
    n = 0
    for y0, y1 in ROWS:
        for i in range(COLS):
            a, b = X0 + cw * i, X0 + cw * (i + 1)
            turn = OPENED.get(n, 0.0)
            door(p, f"door_{n}", a + 0.0045, b - 0.0045, y0 + 0.0045, y1 - 0.0045,
                 turn if state == "open" else 0.0)
            if n in PULLED:
                tray(p, f"drawer_{n}", a + 0.018, b - 0.018, y0 + 0.012, y1 - 0.012,
                     PULLED[n] if state == "open" else 0.0)
            n += 1
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"safe_deposit_box_wall_closed": lambda: build("closed"),
            "safe_deposit_box_wall_open": lambda: build("open")}
