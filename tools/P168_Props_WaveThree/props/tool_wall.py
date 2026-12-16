"""The tool wall (S107 batch 44), not lootable: `tool_wall`. 1.80 x 1.20 x 0.10 m.

Hung on the wall of the military workshop above the bench: the origin is at
the panel's own bottom, flat backed, and the room lifts it. A framed
pegboard tiled one cell under every hole, a low ledge shelf with two cans,
and the hand tools hung on it in a row: claw hammer, hand saw with a wooden
handle, ring spanner, adjustable spanner, pliers, tape measure, spirit
level, try square and three screwdrivers. The named tools on their pegs set
it apart from the card grid of the `duty_roster_board`."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.20, 0.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = -0.015                       # the pegboard's front face
IX = 0.820                          # the panel's half width inside the frame
IY0, IY1 = 0.060, 1.140             # the panel's bottom and top inside the frame
COLS = 14
ROWS = 9


def board(p):
    # the pegboard in tiles, one tile exactly under each hole
    xs = [-IX + i * (2 * IX / COLS) for i in range(COLS + 1)]
    ys = [IY0 + j * (IY1 - IY0) / ROWS for j in range(ROWS + 1)]
    for i in range(COLS):
        for j in range(ROWS):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], BACK, FACE,
                                slot="fabric", bev=0, seg=1))
            p.add("body", c.disc(((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, FACE + 0.0005),
                                 "+z", 0.008, 8, slot="plastic"))
    # the frame: rails top and bottom, stiles at the ends, fronts a shade proud of the panel
    p.add("body", c.box(-HW, HW, 0.0, IY0, BACK, FACE + 0.010, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, IY1, H, BACK, FACE + 0.010, slot="wood", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FACE + 0.010, slot="wood", bev=0.003, seg=1))
    # the low ledge shelf across the panel's foot, on three brackets, with two cans on it
    p.add("body", c.box(-IX, IX, IY0, IY0 + 0.015, FACE, 0.045, slot="wood", bev=0.002, seg=1))
    for x in (-0.600, 0.0, 0.600):
        p.add("body", c.box(x - 0.012, x + 0.012, IY0 - 0.045, IY0, -0.005, 0.040,
                            slot="metal", bev=0.001, seg=1))
    for cx, h, slot in ((-0.650, 0.095, "metal"), (0.650, 0.075, "fabric")):
        p.add("body", kit.cyl(0.034, IY0 + 0.015, IY0 + 0.015 + h - 0.016, (cx, 0.015), "y", 16,
                              slot=slot, bev=0.001))
        p.add("body", kit.cyl(0.019, IY0 + 0.015 + h - 0.016, IY0 + 0.015 + h, (cx, 0.015), "y", 14,
                              slot="enamel", bev=0.001))


def hook(p, x, y):
    p.add("body", kit.cyl(0.004, FACE, 0.012, (x, y), "z", 8, slot="metal", bev=0))


def hammer(p):
    x = -0.680
    p.add("body", c.box(x - 0.015, x + 0.015, 0.420, 0.825, 0.008, 0.028, slot="wood",
                        bev=0.003, seg=1))
    p.add("body", c.box(x - 0.085, x + 0.085, 0.820, 0.868, 0.004, 0.030, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", kit.cyl(0.021, x + 0.058, x + 0.088, (0.844, 0.017), "x", 14, slot="metal",
                          bev=0.001))
    p.add("body", c.tube([(x - 0.080, 0.844, 0.017), (x - 0.118, 0.878, 0.017),
                          (x - 0.105, 0.928, 0.017)], 0.013, 10, closed=False, slot="metal"))
    hook(p, x, 0.800)


def saw(p):
    blade = [(-0.680, 0.905), (0.030, 0.962), (0.030, 1.042), (-0.680, 1.025)]
    p.add("body", kit.section(blade, 0.004, 0.014, slot="metal", bev=0.0008, seg=1))
    # teeth along the blade's lower edge: small angled blocks under the slope
    for i in range(11):
        t = i / 10
        x = -0.650 + 0.580 * t
        y = 0.905 + 0.055 * t
        tooth = c.box(x - 0.016, x + 0.016, y - 0.022, y - 0.004, 0.004, 0.014, slot="metal",
                      bev=0, seg=1)
        p.add("body", tooth.rot("Z", math.atan2(0.055, 0.580), (x, y - 0.013, 0.009)))
    # the wooden handle at the blade's right end: four bars round a hand hole
    hx0, hx1, hy0, hy1 = 0.010, 0.205, 0.885, 1.065
    for ya, yb in ((hy0, hy0 + 0.035), (hy1 - 0.035, hy1)):
        p.add("body", c.box(hx0, hx1, ya, yb, 0.002, 0.032, slot="wood", bev=0.003, seg=1))
    for xa, xb in ((hx0, hx0 + 0.040), (hx1 - 0.040, hx1)):
        p.add("body", c.box(xa, xb, hy0 + 0.035, hy1 - 0.035, 0.002, 0.032, slot="wood",
                            bev=0.003, seg=1))
    for x, y in ((-0.660, 0.950), (0.100, 1.040)):
        hook(p, x, y)


def spanners(p):
    # the tall ring spanner right of the saw
    x = 0.420
    p.add("body", c.box(x - 0.016, x + 0.016, 0.545, 0.985, 0.008, 0.024, slot="metal",
                        bev=0.002, seg=1))
    for cy, r_out, r_in in ((1.012, 0.046, 0.027), (0.522, 0.038, 0.022)):
        ring = kit.lathe([(0.008, r_in), (0.008, r_out), (0.024, r_out), (0.024, r_in)],
                         (x, cy, 0.0), "z", 20, closed=True, slot="metal", bev=0)
        p.add("body", ring)
    hook(p, x, 1.045)
    # the adjustable spanner in the middle: shaft, round head and jaw
    ax = 0.050
    p.add("body", c.box(ax - 0.014, ax + 0.014, 0.520, 0.790, 0.010, 0.026, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", kit.cyl(0.048, 0.008, 0.026, (ax, 0.815), "z", 20, slot="metal", bev=0.001))
    p.add("body", c.box(ax + 0.018, ax + 0.056, 0.828, 0.862, 0.006, 0.028, slot="metal",
                        bev=0.001, seg=1))
    p.add("body", c.box(ax + 0.026, ax + 0.050, 0.806, 0.834, 0.006, 0.028, slot="fabric",
                        bev=0, seg=1))
    p.add("body", kit.cyl(0.014, 0.024, 0.034, (ax, 0.765), "z", 14, slot="plastic", bev=0.001))
    hook(p, ax, 0.855)


def pliers_and_tape(p):
    # pliers at the right: crossed handles with plastic grips, jaws up, pivot disc
    px, py = 0.620, 0.720
    for s in (-1, 1):
        grip = c.tube([(px, py, 0.018), (px + s * 0.045, py - 0.130, 0.018),
                       (px + s * 0.070, py - 0.200, 0.018)], 0.012, 10, closed=False,
                      slot="plastic")
        p.add("body", grip)
        jaw = c.box(px - 0.011, px + 0.011, py, py + 0.150, 0.008, 0.024, slot="metal",
                    bev=0.001, seg=1)
        p.add("body", jaw.rot("Z", -s * 0.20, (px + s * 0.006, py, 0.016)).move(s * 0.004, 0, 0))
    p.add("body", kit.cyl(0.020, 0.004, 0.030, (px, py), "z", 14, slot="metal", bev=0.001))
    hook(p, px, 0.860)
    # the tape measure above them: rounded case, pale label, belt clip at its back
    p.add("body", c.box(0.630, 0.790, 0.930, 1.070, 0.002, 0.038, slot="plastic", bev=0.012, seg=2))
    p.add("body", c.box(0.665, 0.755, 0.975, 1.025, 0.036, 0.042, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(0.695, 0.725, 0.930, 0.960, 0.010, FRONT - 0.004, slot="metal",
                        bev=0.001, seg=1))
    hook(p, 0.710, 1.080)


def low_tools(p):
    # three screwdrivers along the lower middle, handles up
    for x, slot in ((-0.500, "plastic"), (-0.300, "fabric"), (0.250, "enamel")):
        p.add("body", kit.cyl(0.017, 0.390, 0.520, (x, 0.018), "y", 14, slot=slot, bev=0.002))
        p.add("body", kit.lathe([(0.380, 0.017), (0.395, 0.008)], (x, 0, 0.018), "y", 14,
                                slot=slot, bev=0))
        p.add("body", kit.cyl(0.006, 0.200, 0.385, (x, 0.018), "y", 10, slot="metal", bev=0.001))
        hook(p, x, 0.505)
    # the spirit level along the foot, two vials in its face
    p.add("body", c.box(-0.540, 0.160, 0.120, 0.175, 0.008, 0.030, slot="enamel", bev=0.003, seg=1))
    for cx in (-0.380, -0.115):
        p.add("body", c.box(cx - 0.045, cx + 0.045, 0.138, 0.157, 0.030, 0.034, slot="plastic",
                            bev=0.001, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted(((-0.540 if sx < 0 else 0.160) - sx * 0.018,
                         (-0.540 if sx < 0 else 0.160) + sx * 0.001))
        p.add("body", c.box(min(x0, x1), max(x0, x1), 0.120, 0.175, 0.008, 0.030, slot="plastic",
                            bev=0.002, seg=1))
    # the try square at the lower right: steel blades, wooden stock on the vertical one
    p.add("body", c.box(0.640, 0.675, 0.210, 0.540, 0.008, 0.020, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.640, 0.855, 0.210, 0.245, 0.008, 0.020, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.605, 0.645, 0.210, 0.460, 0.004, 0.032, slot="wood", bev=0.002, seg=1))
    hook(p, 0.660, 0.525)


def tool_wall():
    p = c.Prop("tool_wall", "tool_wall")
    board(p)
    hammer(p)
    saw(p)
    spanners(p)
    pliers_and_tape(p)
    low_tools(p)
    p.anchors["front"] = (0.0, 0.60, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"tool_wall": tool_wall}
