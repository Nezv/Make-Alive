"""The rifle cabinet (S107 batch 43), lootable: `rifle_cabinet_closed` and `rifle_cabinet_open`. 1.10 x 1.95 x 0.52 m.

Against a wall in the military armoury and weapons vault, flat backed: a tall wooden cabinet on a plinth
with a stepped cornice, two framed barred doors on butt hinges carrying long pull handles (the bars leave
the rifles readable in the grey model, as a mesh door would), and inside a barrel rest up top with dividers
and a butt shelf below. Shut, four rifles stand butt-down behind the bars (`clutter`) with cases on the
lower shelf; open, the doors are back and the rack bare. The barred wooden doors and tall body keep it apart
from the steel gun safe."""
import math

import common as c
from common import kit

W, H, D = 1.10, 1.95, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.185                       # the carcass front; the doors lie on it
DOOR_F = 0.225
HINGE_X, HINGE_Z = 0.518, 0.205
OPEN = math.radians(110)
Y0, Y1 = 0.110, 1.870
IX = 0.495
RIFLES = (-0.340, -0.115, 0.115, 0.340)


def carcass(p):
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.014, 0.0), (0.014, 0.075), (0.020, 0.090), (0.020, Y0)],
                              bev=0.0012))
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        for ya, yb in ((Y0, 0.985), (0.985, Y1)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, FACE, slot="wood", bev=0.001, seg=1))
        fx0, fx1 = sorted((s * (IX - 0.045), s * HW))
        p.add("body", c.box(fx0, fx1, Y0, Y1, FACE, FACE + 0.020, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, Y0, Y0 + 0.024, BACK + 0.010, FACE, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, Y1 - 0.024, Y1, BACK + 0.010, FACE, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, 0.965, 1.005, BACK + 0.010, FACE, slot="wood", bev=0.001, seg=1))
    for i in range(5):
        x = -IX + i * (2 * IX / 5)
        p.add("body", c.box(x, x + 2 * IX / 5, Y0, Y1, BACK, BACK + 0.016, slot="wood", bev=0.001, seg=1))
    # the stepped cornice
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.016, Y1), (0.016, 1.895), (0.008, 1.915), (0.002, 1.935),
                                                (0.0, H)], bev=0.001))
    # the lower shelf the rifle butts rest on, and the barrel rest rail near the top with its dividers
    p.add("body", c.box(-IX + 0.004, IX - 0.004, 0.360, 0.400, BACK + 0.016, 0.130, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-IX + 0.004, IX - 0.004, 0.400, 0.418, 0.110, 0.130, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-IX + 0.004, IX - 0.004, 1.690, 1.730, 0.000, 0.070, slot="wood", bev=0.002, seg=1))
    for x in (-0.455, -0.228, 0.0, 0.228, 0.455):
        p.add("body", c.box(x - 0.010, x + 0.010, 1.600, 1.730, 0.000, 0.070, slot="wood", bev=0.001, seg=1))
    # a mid rail the barrels lean against, and the lower shelf for cases under the butt shelf
    p.add("body", c.box(-IX + 0.004, IX - 0.004, 1.040, 1.075, BACK + 0.016, 0.030, slot="wood", bev=0.001, seg=1))
    # hinge knuckles on the doors' axes
    for s in (-1, 1):
        for y in (0.350, 1.000, 1.650):
            p.add("body", kit.lathe([(-0.050, 0.014), (0.050, 0.014)], (s * HINGE_X, y, HINGE_Z), "y", 10,
                                     slot="metal", bev=0))


def door(p, name, s):
    x0, x1 = sorted((s * 0.010, s * 0.505))
    y0, y1 = 0.140, 1.840
    zb, zf = FACE + 0.005, DOOR_F
    # the frame: stiles and rails, a mid rail at the shelf line
    stile = 0.062
    for a in (x0, x1 - stile):
        p.add(name, c.box(a, a + stile, y0, y1, zb, zf, slot="wood", bev=0.002, seg=1))
    for a, b in ((y0, y0 + 0.070), (0.965, 1.005), (y1 - 0.070, y1)):
        p.add(name, c.box(x0, x1, a, b, zb, zf, slot="wood", bev=0.002, seg=1))
    # vertical security bars across the door's lights, the rifles showing between them
    inner0, inner1 = x0 + stile, x1 - stile
    for f in (0.34, 0.67):
        bx = inner0 + (inner1 - inner0) * f
        p.add(name, c.box(bx - 0.013, bx + 0.013, y0 + 0.070, y1 - 0.070, zb + 0.006, zf - 0.006, slot="wood",
                          bev=0.001, seg=1))
    # hinge leaves on the back of the hanging stile
    for y in (0.350, 1.000, 1.650):
        a, b = sorted((s * 0.455, s * 0.502))
        p.add(name, c.box(a, b, y - 0.045, y + 0.045, zb - 0.002, zb + 0.003, slot="metal", bev=0.0005, seg=1))
    # a long vertical pull handle by the meeting edge, on two bosses
    hx = s * 0.055
    for y in (0.760, 1.240):
        p.add(name, kit.cyl(0.010, zf - 0.002, zf + 0.022, (hx, y), "z", 12, slot="metal", bev=0.001))
    p.add(name, kit.cyl(0.012, 0.760, 1.240, (hx, zf + 0.018), "y", 12, slot="metal", bev=0.001))
    # a blank plate on the mid rail
    p.add(name, c.box(s * 0.240 - 0.070, s * 0.240 + 0.070, 0.972, 0.998, zf, zf + 0.003, slot="paper", bev=0.001,
                      seg=1))


def rifle(p, cx, top):
    """One rifle butt-down: the stock's side profile (z, y) pushed across x, barrel up into the rest."""
    b = 0.418
    prof = [(-0.040, b), (0.000, b), (0.025, b + 0.270), (0.034, b + 0.400), (0.036, b + 0.550),
            (0.036, top - 0.250), (0.004, top - 0.215), (0.004, b + 0.600), (-0.043, b + 0.370),
            (-0.040, b + 0.140)]
    stock = kit.prism(prof, cx - 0.019, cx + 0.019, slot="wood", bev=0.002, seg=1)
    p.add("clutter", stock)
    p.add("clutter", kit.cyl(0.008, b + 0.570, top, (cx, 0.005), "y", 12, slot="metal", bev=0.001))
    p.add("clutter", c.box(cx - 0.021, cx + 0.021, b + 0.530, b + 0.690, -0.014, 0.028, slot="metal", bev=0.002,
                            seg=1))
    p.add("clutter", c.box(cx - 0.015, cx + 0.015, b + 0.350, b + 0.530, 0.016, 0.044, slot="metal", bev=0.002,
                            seg=1))
    p.add("clutter", kit.cyl(0.007, cx - 0.040, cx - 0.016, (b + 0.620, 0.008), "x", 8, slot="metal", bev=0.0008))
    p.add("clutter", c.box(cx - 0.009, cx + 0.009, top - 0.310, top - 0.270, -0.005, 0.016, slot="plastic",
                            bev=0.001, seg=1))


def contents(p):
    for i, cx in enumerate(RIFLES):
        rifle(p, cx, 1.660 - 0.030 * (i % 2))
    # a pistol case and cans on the lower shelf, under the butt shelf
    p.add("clutter", c.box(-0.420, -0.080, Y0 + 0.024, Y0 + 0.150, -0.130, 0.090, slot="plastic", bev=0.004, seg=1))
    p.add("clutter", c.box(-0.420, -0.080, Y0 + 0.150, Y0 + 0.168, -0.130, 0.090, slot="metal", bev=0.002, seg=1))
    for i, x in enumerate((0.050, 0.230, 0.390)):
        p.add("clutter", c.box(x, x + 0.130, Y0 + 0.024, Y0 + 0.140 + 0.020 * (i % 2), -0.100, 0.060,
                               slot="fabric" if i % 2 else "metal", bev=0.003, seg=1))


def rifle_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"rifle_cabinet_{state}", "rifle_cabinet", state, f"rifle_cabinet_{other}", lootable=True)
    carcass(p)
    for name, s, swing in (("door_l", -1, -OPEN), ("door_r", 1, OPEN)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"rifle_cabinet_closed": lambda: rifle_cabinet("closed"),
            "rifle_cabinet_open": lambda: rifle_cabinet("open")}
