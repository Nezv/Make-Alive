"""The bank teller's screen (S107 batch 68): `teller_window_glass`. 1.20 x 0.80 x 0.20 m.

Stands on a service counter: a steel base plate with a dished deal tray passing under, two side posts and a head rail,
a narrow frame round the glass with a round perforated voice port on a centre strip, polished edge clamps,
safety dashes on the glass line, and a closed-window plate hung on the right."""
import math

import common as c
from common import kit

W, H, D = 1.20, 0.80, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def teller_window_glass():
    p = c.Prop("teller_window_glass", "teller_window_glass")
    add = lambda *q: p.add("body", *q)
    # base rail in two halves, the tray's gap between
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.22, s * HW))
        add(c.box(x0, x1, 0.0, 0.085, -0.028, 0.028, "metal", 0.004))
        add(c.box(x0, x1, 0.085, 0.097, -0.014, 0.014, "plastic", 0.001))
        # posts and their feet
        x = s * (HW - 0.025)
        add(c.box(x - 0.022, x + 0.022, 0.0, H - 0.02, -0.022, 0.022, "metal", 0.006))
        add(c.box(x - 0.025, x + 0.025, 0.0, 0.012, BACK, FRONT, "metal", 0.003))
        for z in (-0.07, 0.07):
            add(kit.cyl(0.007, 0.012, 0.018, (x, z), "y", 10, slot="plastic", bev=0.001))
    add(c.box(-HW, HW, H - 0.055, H, -0.026, 0.026, "metal", 0.008))
    # deal tray: a sunk floor and raised rims, reaching both sides
    add(c.box(-0.19, 0.19, 0.0, 0.008, BACK, FRONT, "metal", 0.002))
    for s in (-1, 1):
        add(c.box(s * 0.19 - 0.012, s * 0.19 + 0.012, 0.0, 0.028, BACK, FRONT, "metal", 0.005))
    for z in (BACK + 0.008, FRONT - 0.008):
        add(c.box(-0.19, 0.19, 0.0, 0.018, z - 0.008, z + 0.008, "metal", 0.004))
    add(c.box(-0.22, 0.22, 0.075, 0.097, -0.020, 0.020, "metal", 0.004))     # the pane's edge over the tray
    # inner frame round the pane
    add(c.frame_loft(-HW + 0.047, HW - 0.047, 0.097, H - 0.055,
                     [(0.0, -0.012), (0.0, 0.012), (0.010, 0.012), (0.014, 0.006), (0.014, -0.012)], "plastic"))
    add(c.box(-HW + 0.058, HW - 0.058, 0.108, H - 0.066, -0.003, 0.003, "glass", 0))
    # voice port: a centre strip and a drilled disc
    add(c.box(-0.012, 0.012, 0.097, H - 0.055, -0.008, 0.008, "metal", 0.002))
    cy = 0.40
    add(kit.cyl(0.095, -0.009, 0.010, (0.0, cy), "z", 32, slot="metal", bev=0.003))
    add(kit.lathe([(0.008, 0.096), (0.008, 0.110), (0.016, 0.108), (0.016, 0.096)], (0, cy, 0), "z", 32, closed=True,
                  slot="plastic", bev=0))
    for r, n in ((0.0, 1), (0.026, 8), (0.052, 14), (0.076, 20)):
        for i in range(n):
            a = 2 * math.pi * i / n
            add(c.disc((r * math.cos(a), cy + r * math.sin(a), 0.0108), "+z", 0.0072, 8, "plastic"))
    # glass clamps and the dashes that mark the pane
    for sx in (-1, 1):
        for y in (0.20, 0.62):
            x = sx * (HW - 0.070)
            add(c.box(x - 0.018, x + 0.018, y - 0.022, y + 0.022, -0.016, 0.016, "metal", 0.004))
            add(kit.cyl(0.006, 0.016, 0.020, (x, y), "z", 10, slot="plastic", bev=0))
    for i in range(22):
        x = -0.50 + i * 1.0 / 21
        if abs(x) > 0.13:
            add(c.box(x - 0.012, x + 0.012, 0.555, 0.567, -0.002, 0.002, "enamel", 0))
    # hanging plate
    for x in (0.26, 0.42):
        add(c.box(x - 0.002, x + 0.002, 0.66, H - 0.055, 0.012, 0.016, "metal", 0))
    add(c.box(0.22, 0.46, 0.60, 0.67, 0.010, 0.022, "enamel", 0.003))
    for i, w in enumerate((0.035, 0.025, 0.045, 0.030)):
        x = 0.25 + i * 0.053
        add(c.box(x, x + w, 0.622, 0.648, 0.022, 0.0235, "plastic", 0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"teller_window_glass": teller_window_glass}
