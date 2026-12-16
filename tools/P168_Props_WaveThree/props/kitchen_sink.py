"""The kitchen sink unit (S107), lootable: `kitchen_sink_closed` and `kitchen_sink_open`. 0.80 x 0.90 x 0.60 m, the tap
above that.

Stands in a run beside `kitchen_base`: its worktop, toe kick, face frame and doors, with a false drawer front that hides
a steel bowl. A two-knob mixer tap, the waste trap under the bowl; full: bottles and a bucket as `clutter`."""
import math

import common as c
import drawerkit as k
import kitchen_base as base
from common import kit

W, H, D = 0.80, base.H, base.D
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SIDE_O, SIDE_I = 0.395, 0.375
FACE0, FACE1 = base.FACE0, base.FACE1
Y0, Y1 = base.Y0, base.Y1
OX = 0.350
DOOR_Y0, DOOR_Y1, DR_Y0, DR_Y1 = base.DOOR_Y0, base.DOOR_Y1, base.DR_Y0, base.DR_Y1
GAP = base.GAP
BOWL_Z = 0.015      # the middle of the bowl
BOWL_Y = 0.725      # its underside
TAP_Z = -0.230
TOP = 1.12          # the tap's reach


def carcass(p):
    p.add("body", c.box(-SIDE_I, SIDE_I, 0.0, Y0, 0.175, 0.195, slot="plastic", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, 0.0, Y0, BACK, 0.195))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        k.flank(p, s * SIDE_O, s, BACK + 0.055, FACE0 - 0.040, Y0 + 0.060, Y1 - 0.060)
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
    p.add("body", c.box(-SIDE_I, SIDE_I, DOOR_Y0 - 0.022, DOOR_Y0, BACK + 0.008, FACE0, bev=0.001, seg=1))
    n = 6
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    for ya, yb in ((Y0, DOOR_Y0), (DOOR_Y1, DR_Y0), (DR_Y1, Y1)):
        p.add("body", c.box(-OX, OX, ya, yb, FACE0, FACE1))
    # the false drawer front
    a0, a1, b0, b1, zf = -OX + GAP, OX - GAP, DR_Y0 + GAP, DR_Y1 - GAP, FACE1 + 0.004
    p.add("body", c.box(a0, a1, b0, b1, zf - 0.022, zf, bev=0.0025))
    p.add("body", c.frame_loft(a0 + 0.014, a1 - 0.014, b0 + 0.014, b1 - 0.014,
                               [(0.0, zf - 0.001), (0.003, zf + 0.004), (0.009, zf + 0.004), (0.013, zf - 0.001)]))
    for s in (-1, 1):
        for y in (0.215, 0.580):
            p.add("body", kit.lathe([(-0.036, 0.0), (-0.032, 0.0055), (0.032, 0.0055), (0.036, 0.0)],
                                    (s * (OX - 0.001), y, FACE1 + 0.004), "y", 8, slot="metal", bev=0))


def ring(hx, hz, r, y, n=4):
    """A rounded rectangle about the bowl's middle, at height y."""
    pts = []
    for cx, cz, a0 in ((hx - r, hz - r, 0), (r - hx, hz - r, 90), (r - hx, r - hz, 180), (hx - r, r - hz, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), y, BOWL_Z + cz + r * math.sin(a)))
    return pts


def top_and_bowl(p):
    slab = kit.prism([(BACK, Y1), (FRONT, Y1, 0.012), (FRONT, H, 0.016), (BACK, H)], -HW, HW,
                     slot="plastic", bev=0.0015, seg=1)
    slab.cut(c.box(-0.240, 0.240, Y1 - 0.05, H + 0.05, BOWL_Z - 0.180, BOWL_Z + 0.180, slot="plastic", bev=0))
    p.add("body", slab)
    p.add("body", c.box(-HW, -0.250, Y1 - 0.006, Y1, 0.255, FRONT - 0.012, bev=0.001, seg=1))
    p.add("body", c.box(0.250, HW, Y1 - 0.006, Y1, 0.255, FRONT - 0.012, bev=0.001, seg=1))
    # one skin: the underside, up the outside, over the rim and down the inside
    p.add("body", c.loft([ring(0.200, 0.140, 0.045, BOWL_Y), ring(0.232, 0.172, 0.055, BOWL_Y + 0.030),
                          ring(0.237, 0.177, 0.055, H - 0.001), ring(0.262, 0.202, 0.060, H - 0.001),
                          ring(0.260, 0.200, 0.058, H + 0.006), ring(0.232, 0.172, 0.052, H + 0.006),
                          ring(0.222, 0.162, 0.050, H - 0.006), ring(0.212, 0.152, 0.048, BOWL_Y + 0.040),
                          ring(0.185, 0.125, 0.045, BOWL_Y + 0.012)], slot="metal"))
    p.add("body", kit.lathe([(0.0, 0.040), (0.004, 0.036), (0.004, 0.026), (0.001, 0.022), (0.001, 0.0)],
                            (0.0, BOWL_Y + 0.012, BOWL_Z), "y", 16, slot="plastic", bev=0))


def tap(p):
    p.add("body", c.box(-0.120, 0.120, H, H + 0.016, TAP_Z - 0.024, TAP_Z + 0.024, slot="metal", bev=0.007))
    p.add("body", kit.lathe([(0.0, 0.026), (0.030, 0.022), (0.045, 0.016)], (0.0, H + 0.014, TAP_Z), "y", 14,
                            slot="metal", bev=0))
    pts = [(0.0, H + 0.030, TAP_Z), (0.0, 1.030, TAP_Z)]
    for i in range(1, 8):       # the swan neck
        a = math.pi * (1 - i / 8)
        pts.append((0.0, 1.030 + 0.072 * math.sin(a), TAP_Z + 0.095 + 0.095 * math.cos(a)))
    pts += [(0.0, 1.030, TAP_Z + 0.190), (0.0, 0.995, TAP_Z + 0.190)]
    p.add("body", c.tube(pts, 0.014, 10, closed=False, slot="metal"))
    for s in (-1, 1):
        x = s * 0.088
        p.add("body", kit.lathe([(0.0, 0.018), (0.030, 0.014), (0.048, 0.012)], (x, H + 0.014, TAP_Z), "y", 12,
                                slot="metal", bev=0))
        for dx, dz in ((0.034, 0.009), (0.009, 0.034)):
            p.add("body", c.box(x - dx, x + dx, H + 0.060, H + 0.076, TAP_Z - dz, TAP_Z + dz, slot="metal", bev=0.006))


def waste(p):
    """Down from the drain, round the trap, and back into the wall."""
    z = BOWL_Z
    pts = [(0.0, BOWL_Y + 0.005, z), (0.0, 0.440, z)]       # low enough to be seen under the front rail
    for i in range(1, 8):
        a = math.pi * i / 8
        pts.append((0.0, 0.440 - 0.055 * math.sin(a), z - 0.055 + 0.055 * math.cos(a)))
    pts += [(0.0, 0.440, z - 0.110), (0.0, 0.485, z - 0.118), (0.0, 0.500, z - 0.150), (0.0, 0.500, BACK + 0.006)]
    p.add("body", c.tube(pts, 0.025, 10, closed=False, slot="plastic"))
    for y in (0.690, 0.465):
        p.add("body", kit.cyl(0.035, y - 0.014, y + 0.014, (0.0, z), "y", 12, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.046, BACK + 0.008, BACK + 0.018, (0.0, 0.500), "z", 16, slot="metal", bev=0.002))


def door(p, name, s):
    """kitchen_base's door at this unit's width."""
    a0, a1 = sorted((s * (OX - GAP), s * GAP / 2))
    b0, b1 = DOOR_Y0 + GAP, DOOR_Y1 - GAP
    zb, zf = FACE1 - 0.018, FACE1 + 0.004
    rail = 0.062
    slab = c.box(a0, a1, b0, b1, zb, zf, bev=0.0025)
    slab.cut(c.box(a0 + rail, a1 - rail, b0 + rail, b1 - rail, zf - 0.009, 0.45))
    p.add(name, slab)
    p.add(name, c.frame_loft(a0 + rail - 0.001, a1 - rail + 0.001, b0 + rail - 0.001, b1 - rail + 0.001,
                             [(0.0, zf - 0.001), (0.006, zf + 0.002), (0.012, zf - 0.010)]))
    p.add(name, c.frame_loft(a0 + rail + 0.022, a1 - rail - 0.022, b0 + rail + 0.022, b1 - rail - 0.022,
                             [(0.0, zf - 0.011), (0.022, zf - 0.001)], cap=True))
    p.add(name, kit.lathe([(zf - 0.001, 0.011), (zf + 0.006, 0.007), (zf + 0.012, 0.014), (zf + 0.020, 0.016),
                           (zf + 0.025, 0.009), (zf + 0.026, 0.0)], (s * 0.032, b1 - 0.085, 0), "z", 14,
                          slot="metal", bev=0))


def bottle(x, y, z, r, h, slot):
    return [kit.lathe([(0.0, 0.0), (0.0, r - 0.005), (0.008, r), (h * 0.66, r), (h * 0.80, r * 0.42),
                       (h * 0.90, r * 0.40)], (x, y, z), "y", 12, slot=slot, bev=0),
            kit.lathe([(h * 0.89, r * 0.52), (h, r * 0.50), (h, 0.0)], (x, y, z), "y", 10, slot="metal", bev=0)]


def stock(p):
    low = DOOR_Y0
    x, z, r = -0.185, 0.030, 0.125
    p.add("clutter", kit.lathe([(0.0, 0.0), (0.0, r * 0.76), (0.230, r), (0.240, r + 0.008), (0.248, r - 0.004),
                                (0.236, r - 0.010), (0.012, r * 0.72), (0.012, 0.0)], (x, low, z), "y", 20,
                               slot="metal", bev=0))
    arc = [(x - r * math.cos(math.pi * i / 10), low + 0.228 - 0.060 * math.sin(math.pi * i / 10),
            z + 0.004 + (r + 0.012) * math.sin(math.pi * i / 10)) for i in range(11)]
    p.add("clutter", c.tube(arc, 0.0055, 6, closed=False, slot="metal"))
    for bx, bz, br, bh, slot in ((0.090, 0.090, 0.043, 0.300, "enamel"), (0.190, 0.020, 0.048, 0.260, "plastic"),
                                 (0.285, 0.110, 0.038, 0.230, "paper"), (0.270, -0.110, 0.052, 0.320, "plastic")):
        p.add("clutter", *bottle(bx, low, bz, br, bh, slot))
    p.add("clutter", c.box(0.070, 0.200, low, low + 0.200, -0.180, -0.100, slot="paper", bev=0.006))


def kitchen_sink(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"kitchen_sink_{state}", "kitchen_sink", state, f"kitchen_sink_{other}", lootable=True)
    carcass(p)
    top_and_bowl(p)
    tap(p)
    waste(p)
    opened = state == "open"
    for name, s, swing in (("door_l", -1, -105), ("door_r", 1, 92)):
        door(p, name, s)
        p.hinge(name, (s * (OX - 0.001), 0.0, FACE1 + 0.004), math.radians(swing) if opened else 0.0)
    if not opened:
        stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT), (-0.125, 0.125, H, TOP, TAP_Z - 0.030, TAP_Z + 0.215)]
    return p


BUILDERS = {"kitchen_sink_closed": lambda: kitchen_sink("closed"),
            "kitchen_sink_open": lambda: kitchen_sink("open")}
