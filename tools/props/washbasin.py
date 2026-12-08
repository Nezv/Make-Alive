"""The washbasin on its two-door vanity (S107), lootable: `washbasin_closed` and `washbasin_open`. 0.80 x 0.85 x 0.50 m.

A one-piece china top with its bowl sunk into it and a low upstand, a pillar mixer between two cross taps, and under it a
carcass on a set-back toe kick with a boarded back, a half-depth shelf, the trap going to the wall and the sideboard's
panelled doors. Shut it holds bottles, rolls and a box (`clutter`)."""
import common as c
import cabinet as cab
from common import kit
from toilet import oval

W, H, D = 0.80, 0.85, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SIDE_O, SIDE_I = 0.380, 0.360
SHIFT = 0.028                          # the sideboard's doors, brought forward to this depth
FACE0, FACE1 = cab.FACE0 + SHIFT, cab.FACE1 + SHIFT
Y0, Y1 = 0.090, 0.746
OX, OY0, OY1 = 0.345, 0.140, 0.700
HINGE_X, HINGE_Z = OX - 0.0005, cab.HINGE_Z + SHIFT
HINGE_YS = (0.225, 0.615)
SHELF_Y = 0.365
TOP = 0.776


def carcass(p):
    p.add("body", c.box(-0.360, 0.360, 0.0, Y0, BACK, 0.150, bev=0.003))
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        m = c.frame_loft(-0.17, 0.15, 0.15, 0.69, [(0.0, 0.0), (0.004, 0.004), (0.014, 0.004), (0.020, 0.0)])
        m.transform(kit.Matrix.Rotation(s * 1.5707963, 4, "Y"))
        m.move(s * SIDE_O, 0, 0)
        p.add("body", m)
        # the foot of each side comes down beside the kick
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, 0.0, Y0, BACK, 0.185, bev=0.002))
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
        for y in HINGE_YS:
            prof = [(-0.040, 0.0), (-0.036, 0.0052), (0.036, 0.0052), (0.040, 0.0)]
            p.add("body", kit.lathe(prof, (s * HINGE_X, y, HINGE_Z), "y", 10, slot="metal", bev=0))
    p.add("body", c.box(-SIDE_I, SIDE_I, OY0 - 0.022, OY0, BACK + 0.008, FACE0))
    n = 6
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    p.add("body", c.box(-OX, OX, OY1, Y1, FACE0, FACE1))
    p.add("body", c.box(-OX, OX, Y0, OY0, FACE0, FACE1))
    p.add("body", c.box(-0.035, 0.035, OY1 - 0.004, OY1 + 0.012, 0.165, FACE0, slot="plastic", bev=0.002))


def shelf(p):
    p.add("shelf_1", c.box(-SIDE_I + 0.001, SIDE_I - 0.001, SHELF_Y, SHELF_Y + 0.020, BACK + 0.008, 0.095, bev=0.003))
    for s in (-1, 1):
        x0, x1 = sorted((s * (SIDE_I - 0.018), s * SIDE_I))
        p.add("shelf_1", c.box(x0, x1, SHELF_Y - 0.022, SHELF_Y, BACK + 0.008, 0.095))


def top(p):
    rings = [oval(y, hw, zb, zf, e, 48) for y, e, hw, zb, zf in (
        (0.638, 2.0, 0.110, -0.080, 0.100), (0.665, 2.0, 0.182, -0.132, 0.152), (0.745, 2.4, 0.238, -0.162, 0.190),
        (0.745, 16, 0.397, -0.247, 0.247), (0.752, 16, 0.400, -0.250, 0.250), (0.771, 16, 0.400, -0.250, 0.250),
        (TOP, 16, 0.395, -0.245, 0.245), (TOP, 2.6, 0.252, -0.146, 0.207), (0.784, 2.6, 0.240, -0.134, 0.196),
        (0.781, 2.6, 0.224, -0.119, 0.181), (0.732, 2.6, 0.195, -0.096, 0.158), (0.692, 2.3, 0.135, -0.052, 0.112),
        (0.679, 2.0, 0.045, -0.015, 0.055))]
    p.add("body", c.loft(rings, "enamel"))
    p.add("body", c.box(-HW, HW, TOP - 0.004, H, BACK, BACK + 0.022, slot="enamel", bev=0.006, seg=3))
    p.add("body", kit.lathe([(0.678, 0.025), (0.682, 0.023), (0.683, 0.012)], (0, 0, 0.020), "y", 16,
                            slot="metal", bev=0))
    # a bar of soap on its dish
    p.add("body", kit.plan(kit.rrect(0.095, 0.070, 0.022, 0.318, 0.070), TOP - 0.001, 0.784, slot="enamel", bev=0.003))
    p.add("body", kit.plan(kit.rrect(0.066, 0.042, 0.018, 0.318, 0.070), 0.783, 0.803, slot="paper", bev=0.007, seg=3))


def taps(p):
    z = -0.185
    p.add("body", kit.lathe([(TOP - 0.002, 0.027), (0.784, 0.025), (0.790, 0.018), (0.832, 0.016), (0.840, 0.019),
                             (0.846, 0.012)], (0, 0, z), "y", 14, slot="metal", bev=0))
    p.add("body", c.tube([(0, 0.815, z), (0, 0.832, z + 0.030), (0, 0.836, z + 0.075), (0, 0.828, z + 0.100),
                          (0, 0.808, z + 0.108)], 0.011, n=10, closed=False, slot="metal"))
    for s in (-1, 1):
        x = s * 0.105
        p.add("body", kit.lathe([(TOP - 0.002, 0.024), (0.784, 0.022), (0.789, 0.012), (0.808, 0.011),
                                 (0.812, 0.015), (0.824, 0.014), (0.829, 0.008)], (x, 0, z), "y", 14,
                                slot="metal", bev=0))
        p.add("body", kit.cyl(0.0055, x - 0.030, x + 0.030, (0.818, z), "x", 8, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.0055, z - 0.030, z + 0.030, (x, 0.818), "z", 8, slot="metal", bev=0.001))


def trap(p):
    p.add("body", c.tube([(0, 0.645, 0.02), (0, 0.520, 0.02), (0, 0.488, 0.012), (0, 0.474, -0.015),
                          (0, 0.488, -0.045), (0, 0.525, -0.062), (0, 0.548, -0.085), (0, 0.552, -0.130),
                          (0, 0.552, BACK + 0.008)], 0.019, n=10, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.027, 0.560, 0.590, (0, 0.02), "y", 12, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.034, BACK + 0.008, BACK + 0.016, (0, 0.552), "z", 14, slot="metal", bev=0.002))


def bottle(p, x, y, z, r, h, slot="plastic"):
    p.add("clutter", kit.lathe([(0.0, r * 0.9), (0.008, r), (h * 0.68, r), (h * 0.80, r * 0.42), (h * 0.88, r * 0.40)],
                               (x, y, z), "y", 8, slot=slot, bev=0))
    p.add("clutter", kit.cyl(r * 0.48, y + h * 0.87, y + h, (x, z), "y", 8, slot="enamel", bev=0))


def roll(p, x, y, z):
    prof = [(0.0, 0.052), (0.006, 0.056), (0.094, 0.056), (0.100, 0.052), (0.100, 0.022), (0.0, 0.022)]
    p.add("clutter", kit.lathe(prof, (x, y, z), "y", 12, closed=True, slot="paper", bev=0))


def contents(p):
    y = OY0
    for x, z, h in ((-0.280, 0.080, 0.0), (-0.165, 0.060, 0.0), (-0.222, -0.050, 0.0)):
        roll(p, x, y + h, z)
    roll(p, -0.222, y + 0.100, 0.045)
    bottle(p, 0.275, y, 0.040, 0.042, 0.205)
    bottle(p, 0.175, y, 0.085, 0.034, 0.170, "enamel")
    bottle(p, 0.195, y, -0.060, 0.046, 0.215, "fabric")
    p.add("clutter", c.box(-0.060, 0.080, y, y + 0.085, -0.080, 0.070, slot="paper", bev=0.003, seg=1))
    y = SHELF_Y + 0.020
    bottle(p, -0.270, y, -0.070, 0.030, 0.150, "enamel")
    bottle(p, -0.190, y, -0.030, 0.026, 0.125)
    p.add("clutter", kit.lathe([(0.0, 0.036), (0.006, 0.040), (0.062, 0.040), (0.068, 0.034)], (0.150, y, -0.050), "y",
                               10, slot="enamel", bev=0))
    p.add("clutter", c.box(0.220, 0.320, y, y + 0.060, -0.120, 0.020, slot="fabric", bev=0.014, seg=2))


def washbasin(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"washbasin_{state}", "washbasin", state, f"washbasin_{other}", lootable=True)
    carcass(p)
    shelf(p)
    top(p)
    taps(p)
    trap(p)
    for name, s, swing in (("door_l", -1, -cab.OPEN[0]), ("door_r", 1, cab.OPEN[1])):
        cab.door(p, name, s, OX, OY0, OY1, HINGE_YS, mid=None, handle=(0.470, 0.580), key=0.420)
        for piece in p.parts[name]:
            piece.move(0.0, 0.0, SHIFT)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.525, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"washbasin_closed": lambda: washbasin("closed"), "washbasin_open": lambda: washbasin("open")}
