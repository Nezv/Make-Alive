"""The washing machine (S107), lootable: `washing_machine_closed` and `washing_machine_open`. 0.60 x 0.85 x 0.60 m.

A front loader in white enamel: a pressed cabinet on four feet, a round porthole door hinged on the left, a rubber
gasket, a steel drum with three lifters, a control panel with a soap drawer, a programme dial and buttons. Full: laundry
in the drum as `clutter`."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.85, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.250                  # the front panel; the door stands out from it
CY, HOLE = 0.405, 0.172       # the porthole
FOOT, LID = 0.030, 0.815


def round_z(profile, n=36, slot="enamel", closed=True):
    """Turned about the porthole's axis: profile [(z, radius)]."""
    return kit.lathe(profile, (0.0, CY, 0.0), "z", n, closed=closed, slot=slot, bev=0)


def cabinet(p):
    for sx in (-1, 1):
        for z in (BACK + 0.050, FACE - 0.050):
            p.add("body", kit.cyl(0.024, 0.0, FOOT + 0.004, (sx * 0.245, z), "y", 12, slot="plastic", bev=0.003))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.018), s * HW))
        p.add("body", c.box(x0, x1, FOOT, LID, BACK, FACE - 0.012, slot="enamel", bev=0.006))
    p.add("body", c.box(-HW + 0.016, HW - 0.016, FOOT, FOOT + 0.018, BACK + 0.010, FACE - 0.012, slot="enamel"))
    p.add("body", c.box(-HW + 0.016, HW - 0.016, FOOT, LID, BACK, BACK + 0.012, slot="enamel"))
    front = c.box(-HW, HW, FOOT, LID, FACE - 0.018, FACE, slot="enamel", bev=0.005)
    front.cut(kit.cyl(HOLE, 0.0, 0.5, (0.0, CY), "z", 36, slot="enamel"))
    p.add("body", front)
    p.add("body", c.box(-HW, HW, LID, H, BACK, FACE + 0.014, slot="enamel", bev=0.010, seg=2))
    # the pump flap and the kick line
    p.add("body", c.box(0.140, 0.265, 0.060, 0.135, FACE - 0.001, FACE + 0.003, slot="enamel", bev=0.0015, seg=1))
    p.add("body", c.box(-HW + 0.010, HW - 0.010, 0.150, 0.160, FACE - 0.001, FACE + 0.002, slot="plastic", bev=0))


def drum(p):
    p.add("body", round_z([(-0.150, 0.190), (0.232, 0.190), (0.232, 0.174), (-0.138, 0.174)], slot="metal"))
    p.add("body", kit.cyl(0.180, -0.150, -0.138, (0.0, CY), "z", 36, slot="metal", bev=0))
    p.add("body", round_z([(-0.139, 0.060), (-0.126, 0.040), (-0.122, 0.0)], 20, "metal", closed=False))
    for a in (90, 210, 330):
        lifter = c.box(-0.024, 0.024, CY - 0.176, CY - 0.150, -0.135, 0.180, slot="metal", bev=0.010)
        lifter.rot("Z", math.radians(a - 270), (0.0, CY, 0.0))
        p.add("body", lifter)
    p.add("body", round_z([(0.228, 0.184), (0.252, 0.180), (0.258, 0.168), (0.250, 0.157), (0.232, 0.166)],
                          slot="plastic"))


def panel(p):
    y0, y1 = 0.665, 0.800
    p.add("body", c.box(-HW + 0.008, HW - 0.008, y0, y1, FACE - 0.001, FACE + 0.008, slot="enamel", bev=0.003))
    # the soap drawer and its grip
    p.add("body", c.box(-0.272, -0.095, y0 + 0.016, y1 - 0.016, FACE + 0.006, FACE + 0.018, slot="enamel", bev=0.004))
    p.add("body", c.box(-0.235, -0.132, y0 + 0.030, y0 + 0.048, FACE + 0.016, FACE + 0.022, slot="plastic", bev=0.003))
    # the programme dial
    z = FACE + 0.007
    p.add("body", kit.lathe([(z, 0.046), (z + 0.006, 0.044), (z + 0.007, 0.034), (z + 0.028, 0.030),
                             (z + 0.032, 0.022), (z + 0.032, 0.0)], (0.0, 0.732, 0.0), "z", 24, slot="metal", bev=0))
    p.add("body", c.box(-0.0045, 0.0045, 0.735, 0.761, z + 0.030, z + 0.036, slot="plastic", bev=0.0015, seg=1))
    p.add("body", c.box(0.085, 0.255, 0.735, 0.778, FACE + 0.006, FACE + 0.011, slot="plastic", bev=0.002))
    for i in range(4):
        x = 0.095 + 0.045 * i
        p.add("body", c.box(x, x + 0.028, 0.688, 0.712, FACE + 0.006, FACE + 0.017, slot="metal", bev=0.004))


def door(p, name):
    p.add(name, round_z([(0.251, 0.216), (0.272, 0.214), (0.287, 0.200), (0.290, 0.180), (0.282, 0.158),
                         (0.262, 0.148), (0.251, 0.150)]))
    p.add(name, round_z([(0.280, 0.165), (0.291, 0.160), (0.293, 0.152), (0.284, 0.145), (0.272, 0.150)],
                        slot="metal"))
    # the dark porthole glass, bulging
    p.add(name, round_z([(0.262, 0.0), (0.256, 0.080), (0.254, 0.150), (0.274, 0.150), (0.289, 0.105),
                         (0.297, 0.050), (0.299, 0.0)], slot="plastic", closed=False))
    p.add(name, c.box(0.172, 0.206, CY - 0.050, CY + 0.050, 0.280, 0.299, slot="metal", bev=0.007))
    for y in (CY - 0.085, CY + 0.085):
        p.add(name, c.box(-0.224, -0.190, y - 0.020, y + 0.020, 0.250, 0.272, slot="metal", bev=0.004))


def cloth(size, at, turn, seed):
    def crease(v):
        f = 0.014 * math.sin(31 * v.x + 17 * v.z + seed) + 0.010 * math.sin(43 * v.y - 29 * v.x + 2 * seed)
        v = v.copy()
        v.x += f * 0.6
        v.y += f
        v.z += f * 0.8
        return v

    piece = c.soft_box(size, min(size) * 0.45, crease, flat=(5, 2, 5), round_=2)
    piece.rot("Z", math.radians(turn))
    return piece.move(*at)


def laundry(p):
    p.add("clutter",
          cloth((0.230, 0.085, 0.220), (-0.010, CY - 0.115, 0.040), 4, 0.3),
          cloth((0.160, 0.090, 0.190), (-0.070, CY - 0.062, 0.095), -28, 1.9),
          cloth((0.170, 0.080, 0.170), (0.072, CY - 0.052, 0.080), 31, 4.1),
          cloth((0.150, 0.095, 0.180), (0.005, CY - 0.012, -0.020), -9, 2.7))


def washing_machine(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"washing_machine_{state}", "washing_machine", state, f"washing_machine_{other}", lootable=True)
    cabinet(p)
    drum(p)
    panel(p)
    door(p, "door")
    p.hinge("door", (-0.222, 0.0, 0.260), math.radians(-112) if state == "open" else 0.0)
    if state == "closed":
        laundry(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, CY, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"washing_machine_closed": lambda: washing_machine("closed"),
            "washing_machine_open": lambda: washing_machine("open")}
