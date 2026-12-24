"""The banking hall's standing writing desk (S107 batch 68): `writing_desk_with_pens`. 1.20 x 1.38 x 0.56 m.

A chest-high customer desk: two panelled pedestal legs on feet, a modesty panel, a writing top with a lip and a blotter,
a raised back gallery with pigeonholes of deposit slips, and two ball pens in holders on coiled chains."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.38, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 1.04


def writing_desk_with_pens():
    p = c.Prop("writing_desk_with_pens", "writing_desk_with_pens")
    add = lambda *q: p.add("body", *q)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.46, s * 0.54))
        add(c.box(x0, x1, 0.06, TOP - 0.06, BACK + 0.07, FRONT - 0.09, "wood", 0.006))
        add(c.box(x0 - 0.015, x1 + 0.015, 0.0, 0.06, BACK + 0.02, FRONT - 0.03, "metal", 0.008))
        xf = (x0 + x1) / 2
        add(c.frame_loft(xf - 0.028, xf + 0.028, 0.14, TOP - 0.14,
                         [(0.0, FRONT - 0.09), (0.006, FRONT - 0.082), (0.012, FRONT - 0.088)], "wood", cap=True))
    add(c.box(-0.46, 0.46, 0.30, 0.82, BACK + 0.09, BACK + 0.11, "wood", 0.003))
    add(c.box(-0.46, 0.46, 0.14, 0.18, BACK + 0.08, BACK + 0.12, "metal", 0.006))
    add(c.box(-0.56, 0.56, TOP - 0.06, TOP - 0.02, BACK + 0.04, FRONT - 0.05, "wood", 0.003))
    add(c.box(-HW, HW, TOP - 0.02, TOP + 0.02, BACK, FRONT, "wood", 0.010, 3))
    add(c.box(-HW + 0.02, HW - 0.02, TOP + 0.02, TOP + 0.028, FRONT - 0.020, FRONT - 0.006, "metal", 0.003))
    # blotter with a slip on it
    add(c.box(-0.26, 0.26, TOP + 0.020, TOP + 0.025, -0.06, FRONT - 0.05, "fabric", 0.002, 1))
    for x in (-0.245, 0.245):
        add(c.box(x - 0.02, x + 0.02, TOP + 0.020, TOP + 0.027, -0.06, FRONT - 0.05, "plastic", 0.002, 1))
    add(c.box(-0.08, 0.08, TOP + 0.025, TOP + 0.026, 0.02, 0.14, "paper", 0).rot("Y", 0.12, (0, 0, 0.08)))
    for i in range(4):
        add(c.box(-0.06, 0.06, TOP + 0.026, TOP + 0.0264, 0.04 + 0.022 * i, 0.044 + 0.022 * i, "plastic", 0)
            .rot("Y", 0.12, (0, 0, 0.08)))
    # the gallery: back board, shelf top, dividers, slips
    y0, y1 = TOP + 0.02, H - 0.02
    add(c.box(-HW + 0.03, HW - 0.03, y0, y1, BACK + 0.01, BACK + 0.03, "wood", 0.003))
    add(c.box(-HW + 0.02, HW - 0.02, y1, H, BACK, BACK + 0.17, "wood", 0.006))
    for i in range(6):
        x = -HW + 0.04 + (W - 0.08) * i / 5
        add(c.box(x - 0.008, x + 0.008, y0, y1, BACK + 0.03, BACK + 0.16, "wood", 0.003, 1))
    for i in range(5):
        cx = -HW + 0.04 + (W - 0.08) * (i + 0.5) / 5
        add(c.box(cx - 0.095, cx + 0.095, y0, y0 + 0.03, BACK + 0.14, BACK + 0.16, "metal", 0.003, 1))
        for k in range(5 + (i * 3) % 4):
            dx = 0.006 * math.sin(k * 2.1 + i)
            add(c.box(cx - 0.075 + dx, cx + 0.075 + dx, y0 + 0.002, y0 + 0.17 + 0.008 * math.sin(k + i * 2),
                      BACK + 0.05 + 0.012 * k, BACK + 0.053 + 0.012 * k, "paper" if k % 2 else "enamel", 0))
        add(c.box(cx - 0.045, cx + 0.045, y1 + 0.006, y1 + 0.020, BACK + 0.170, BACK + 0.173, "enamel", 0.001, 1))
    # pens in their sockets, chained
    for s in (-1, 1):
        x = s * 0.40
        add(kit.lathe([(0.0, 0.040), (0.012, 0.038), (0.028, 0.016), (0.040, 0.013)], (x, TOP + 0.02, 0.02), "y", 16,
                      slot="metal", bev=0))
        tip = c.Vector((x, TOP + 0.050, 0.02))
        end = tip + c.Vector((s * 0.045, 0.125, -0.02))
        add(c.tube([tip, end], 0.0065, 8, closed=False, slot="plastic"))
        add(c.tube([end, end + (end - tip) * 0.12], 0.0045, 8, closed=False, slot="metal"))
        pts = []
        for i in range(41):
            t = i / 40
            base = c.Vector((x + s * (0.02 + 0.10 * math.sin(math.pi * t)), TOP + 0.028,
                             0.03 + 0.13 * t))
            if t > 0.85:
                base = base.lerp(c.Vector((x + s * 0.02, TOP + 0.028, 0.16)), (t - 0.85) / 0.15)
            pts.append(base + c.Vector((0, 0.004 * (1 + math.sin(i * 2.4)), 0.004 * math.cos(i * 2.4))))
        add(c.tube([tip] + pts, 0.0022, 5, closed=False, slot="metal"))
        add(kit.cyl(0.012, TOP + 0.020, TOP + 0.030, (x + s * 0.02, 0.16), "y", 10, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"writing_desk_with_pens": writing_desk_with_pens}
