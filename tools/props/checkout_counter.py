"""The supermarket till (S107), lootable: `checkout_counter_closed` (drawer shut with the money in it, shopping on the
belt) and `checkout_counter_open` (drawer out and empty, belt bare). 2.20 x 1.10 x 0.80 m.

The cashier's side is the front: a long counter on a dark kick, a belt in a metal frame on rollers, a scanner plate,
and a till standing on its cash drawer with a keyboard, a screen on a stalk, a card terminal and a guard rail towards
the customer. The shopping and the money are `clutter`."""
import math

import common as c
from common import kit

W, H, D = 2.20, 1.10, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.86                          # the counter's top face
BELT0, BELT1 = -1.04, 0.16          # the belt, along x
BZ0, BZ1 = -0.29, 0.27              # and across
TX0, TX1 = 0.56, 1.02               # the till's drawer case
TZ0, TZ1 = -0.12, 0.36
PULL = 0.27


def counter(p):
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.0, 0.09, BACK + 0.02, FRONT - 0.09, slot="plastic", bev=0.004))
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.085, TOP - 0.05, BACK, FRONT - 0.045, slot="fabric", bev=0.006))
    # panels on the cashier's side, a rail on the customer's end faces
    for a, b in ((-1.05, -0.37), (-0.33, 0.35), (0.39, 1.05)):
        p.add("body", c.frame_loft(a, b, 0.14, 0.76, [(0.0, FRONT - 0.047), (0.006, FRONT - 0.032),
                                                      (0.028, FRONT - 0.032), (0.038, FRONT - 0.047)]))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.016), s * HW))
        p.add("body", c.box(x0, x1, 0.30, 0.36, BACK + 0.02, FRONT - 0.07, slot="metal", bev=0.006))
    # the top: a metal deck round the belt's well
    y0, y1 = TOP - 0.052, TOP
    p.add("body", c.box(-HW, HW, y0, y1, BACK, BZ0, slot="metal", bev=0.008))
    p.add("body", c.box(-HW, HW, y0, y1, BZ1, FRONT, slot="metal", bev=0.008))
    p.add("body", c.box(-HW, BELT0, y0, y1 - 0.001, BZ0 - 0.004, BZ1 + 0.004, slot="metal", bev=0.006))
    p.add("body", c.box(BELT1, HW, y0, y1 - 0.001, BZ0 - 0.004, BZ1 + 0.004, slot="metal", bev=0.006))
    p.add("body", c.box(BELT0, BELT1, y0, y1 - 0.016, BZ0, BZ1, slot="plastic", bev=0))
    p.add("body", c.box(BELT0 + 0.025, BELT1 - 0.025, y1 - 0.018, y1 - 0.006, BZ0 + 0.012, BZ1 - 0.012, slot="plastic",
                        bev=0.003))
    for x in (BELT0 + 0.024, BELT1 - 0.024):
        p.add("body", kit.cyl(0.019, BZ0 + 0.008, BZ1 - 0.008, (x, y1 - 0.023), "z", 12, slot="metal", bev=0.001))
    for i in range(11):                       # the belt's ribs
        x = BELT0 + 0.10 + 0.10 * i
        p.add("body", c.box(x - 0.006, x + 0.006, y1 - 0.008, y1 - 0.003, BZ0 + 0.014, BZ1 - 0.014, slot="fabric",
                            bev=0.001, seg=1))
    # the scanner plate
    p.add("body", c.box(0.22, 0.48, TOP - 0.002, TOP + 0.008, -0.14, 0.16, slot="metal", bev=0.004))
    p.add("body", c.box(0.25, 0.45, TOP + 0.006, TOP + 0.010, -0.10, 0.12, slot="plastic", bev=0.001, seg=1))
    for i in range(3):
        z = -0.06 + 0.07 * i
        p.add("body", c.box(0.27, 0.43, TOP + 0.009, TOP + 0.012, z - 0.006, z + 0.006, slot="enamel", bev=0))
    # the guard rail towards the customer
    for x in (0.20, 0.98):
        p.add("body", kit.cyl(0.014, TOP - 0.01, 1.03, (x, BACK + 0.035), "y", 10, slot="metal", bev=0.001))
    for y in (0.935, 1.02):
        p.add("body", kit.cyl(0.011, 0.19, 0.99, (y, BACK + 0.035), "x", 10, slot="metal", bev=0.001))


def till(p):
    y0, y1 = TOP, TOP + 0.115
    # the drawer's case, open to the front
    p.add("body", c.box(TX0, TX1, y0, y0 + 0.012, TZ0, TZ1, slot="plastic", bev=0.002))
    p.add("body", c.box(TX0, TX1, y1 - 0.016, y1, TZ0, TZ1, slot="enamel", bev=0.004))
    for a, b in ((TX0, TX0 + 0.016), (TX1 - 0.016, TX1)):
        p.add("body", c.box(a, b, y0 + 0.008, y1 - 0.012, TZ0, TZ1, slot="enamel", bev=0.003))
    p.add("body", c.box(TX0 + 0.012, TX1 - 0.012, y0 + 0.008, y1 - 0.012, TZ0, TZ0 + 0.016, slot="enamel", bev=0.002))
    # the keyboard: a wedge with its keys
    za, zb, ya, yb = -0.08, 0.20, y1 + 0.090, y1 + 0.028
    p.add("body", kit.prism([(za - 0.04, y1 - 0.002), (zb, y1 - 0.002), (zb, yb), (za, ya), (za - 0.04, ya)],
                            TX0 + 0.05, TX1 - 0.05, slot="enamel", bev=0.006, seg=2))
    tilt = math.atan2(ya - yb, zb - za)
    mz, my = (za + zb) / 2, (ya + yb) / 2
    for i in range(6):
        for j in range(4):
            x = TX0 + 0.092 + 0.052 * i + (0.020 if i > 3 else 0.0)
            z = mz - 0.096 + 0.064 * j
            k = c.box(x - 0.020, x + 0.020, my - 0.004, my + 0.012, z - 0.023, z + 0.023,
                      slot="paper" if i > 3 else "plastic", bev=0.003, seg=1)
            p.add("body", k.rot("X", tilt, (x, my, mz)))
    # the screen on its stalk
    cx = (TX0 + TX1) / 2
    p.add("body", kit.cyl(0.016, y1 + 0.06, 1.02, (cx, -0.10), "y", 10, slot="metal", bev=0.001))
    p.add("body", c.box(cx - 0.14, cx + 0.14, 0.985, H, -0.118, -0.080, slot="plastic", bev=0.006))
    p.add("body", c.box(cx - 0.12, cx + 0.12, 1.000, 1.086, -0.081, -0.077, slot="metal", bev=0.001, seg=1))
    # the card terminal beside the scanner
    p.add("body", c.box(0.255, 0.345, TOP, TOP + 0.014, -0.265, -0.185, slot="plastic", bev=0.003))
    p.add("body", kit.cyl(0.011, TOP, TOP + 0.07, (0.30, -0.225), "y", 8, slot="metal", bev=0))
    t = c.box(0.258, 0.342, TOP + 0.062, TOP + 0.092, -0.285, -0.150, slot="plastic", bev=0.007)
    p.add("body", t.rot("X", 0.45, (0.30, TOP + 0.075, -0.22)))
    s = c.box(0.270, 0.330, TOP + 0.090, TOP + 0.095, -0.270, -0.222, slot="enamel", bev=0.001, seg=1)
    p.add("body", s.rot("X", 0.45, (0.30, TOP + 0.075, -0.22)))


def drawer(p, state):
    x0, x1 = TX0 + 0.019, TX1 - 0.019
    y0, y1 = TOP + 0.014, TOP + 0.097
    face = TZ1
    back = TZ0 + 0.03
    d = "drawer"
    p.add(d, c.box(TX0 + 0.004, TX1 - 0.004, TOP + 0.004, TOP + 0.108, face, face + 0.022, slot="enamel", bev=0.005))
    p.add(d, c.box(x0, x1, y0, y0 + 0.010, back, face + 0.002, slot="plastic", bev=0.001, seg=1))
    for a, b in ((x0, x0 + 0.012), (x1 - 0.012, x1)):
        p.add(d, c.box(a, b, y0, y1 - 0.012, back, face + 0.002, slot="plastic", bev=0.002, seg=1))
    p.add(d, c.box(x0, x1, y0, y1 - 0.012, back, back + 0.012, slot="plastic", bev=0.002, seg=1))
    # the tray: five note slots at the back, coin cups in front
    inner0, inner1 = x0 + 0.012, x1 - 0.012
    step = (inner1 - inner0) / 5
    for i in range(1, 5):
        x = inner0 + step * i
        p.add(d, c.box(x - 0.004, x + 0.004, y0 + 0.008, y1 - 0.020, back + 0.01, face, slot="enamel", bev=0.001, seg=1))
    mid = face - 0.15
    p.add(d, c.box(inner0, inner1, y0 + 0.008, y1 - 0.018, mid - 0.005, mid + 0.005, slot="enamel", bev=0.001, seg=1))
    # the lock and the pull lip
    cx = (TX0 + TX1) / 2
    p.add(d, kit.lathe([(0.0, 0.016), (0.006, 0.014), (0.008, 0.0)], (cx, TOP + 0.072, face + 0.021), "z", 12,
                       slot="metal", bev=0))
    p.add(d, c.box(cx - 0.09, cx + 0.09, TOP + 0.022, TOP + 0.038, face + 0.020, face + 0.036, slot="metal", bev=0.005))
    p.slide(d, (cx, y0, face), PULL if state == "open" else 0.0)
    if state == "closed":
        for i in range(5):
            x = inner0 + step * (i + 0.5)
            h = 0.018 + 0.008 * ((i * 3) % 4)
            p.add("clutter", c.box(x - step * 0.36, x + step * 0.36, y0 + 0.010, y0 + 0.010 + h, back + 0.02, mid - 0.02,
                                   slot="paper", bev=0.002, seg=1))
            p.add("clutter", kit.cyl(0.022, y0 + 0.010, y0 + 0.030, (x, mid + 0.07), "y", 10, slot="metal", bev=0))


def bottle(x, z, h=0.215, r=0.042, slot="fabric"):
    y = TOP - 0.007
    return [kit.lathe([(0.0, r * 0.85), (0.012, r), (h * 0.62, r), (h * 0.76, r * 0.40), (h * 0.92, r * 0.36)],
                      (x, y, z), "y", 12, slot=slot, bev=0),
            kit.cyl(r * 0.44, y + h * 0.91, y + h, (x, z), "y", 10, slot="plastic", bev=0),
            kit.cyl(r + 0.0015, y + h * 0.22, y + h * 0.50, (x, z), "y", 12, slot="paper", bev=0)]


def carton(x, z, w, h, d, turn, slot="paper"):
    y = TOP - 0.007
    m = [c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.005, seg=1),
         c.box(x - w * 0.34, x + w * 0.34, y + h * 0.28, y + h * 0.72, z + d / 2 - 0.001, z + d / 2 + 0.003,
               slot="fabric" if slot != "fabric" else "paper", bev=0.001, seg=1)]
    return [q.rot("Y", turn, (x, y, z)) for q in m]


def shopping(p):
    y = TOP - 0.007
    p.add("clutter", *carton(-0.88, -0.08, 0.20, 0.245, 0.08, 0.25))
    p.add("clutter", *carton(-0.82, 0.12, 0.16, 0.10, 0.12, -0.35, "enamel"))
    p.add("clutter", *bottle(-0.66, -0.12))
    p.add("clutter", *bottle(-0.56, -0.03, 0.245, 0.046, "enamel"))
    for x, z in ((-0.62, 0.15), (-0.53, 0.18), (-0.45, 0.12)):
        p.add("clutter", kit.lathe([(0.0, 0.036), (0.007, 0.040), (0.103, 0.040), (0.11, 0.036)], (x, y, z), "y", 12,
                                   slot="metal", bev=0),
              kit.cyl(0.0415, y + 0.025, y + 0.085, (x, z), "y", 12, slot="paper", bev=0))
    p.add("clutter", *carton(-0.28, -0.05, 0.24, 0.075, 0.18, 0.5, "fabric"))
    p.add("clutter", *carton(-0.30, -0.05, 0.17, 0.14, 0.12, 0.15))
    # a loaf
    loaf = c.soft_box((0.30, 0.10, 0.12), 0.045, flat=(4, 1, 2), round_=3, slot="wood")
    p.add("clutter", loaf.rot("Y", 1.15).move(-0.02, y + 0.05, 0.03))
    # the divider bar
    p.add("clutter", c.box(0.08, 0.125, y, y + 0.04, -0.23, 0.21, slot="enamel", bev=0.01, seg=2))


def checkout_counter(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"checkout_counter_{state}", "checkout_counter", state, f"checkout_counter_{other}", lootable=True)
    counter(p)
    till(p)
    drawer(p, state)
    if state == "closed":
        shopping(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = ((TX0 + TX1) / 2, TOP + 0.06, FRONT)
    p.col = [(-HW, HW, 0.0, TOP, BACK, FRONT), (TX0, TX1, TOP, H, TZ0, TZ1)]
    return p


BUILDERS = {"checkout_counter_closed": lambda: checkout_counter("closed"),
            "checkout_counter_open": lambda: checkout_counter("open")}
