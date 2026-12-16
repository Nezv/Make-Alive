"""The dishwasher (S107 batch 11), lootable: `dishwasher_closed` and `dishwasher_open`. 0.60 x 0.85 x 0.60 m.

A freestanding enamel case with a lid, a fixed control strip, a recessed kick plate, a steel tub with a spray arm, two
wire racks that slide (`drawer_rack_*`) and a door that folds down with its soap box inside. Full: plates, bowls and
mugs in the racks, the door shut. Looted: the door down, the racks pulled out and bare."""
import common as c
from common import kit

W, H, D = 0.60, 0.85, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.255                          # the case's front; the door stands before it
TX, TY0, TY1 = 0.265, 0.130, 0.722    # the tub
HINGE = (0.0, 0.116, 0.270)
LOW_Y, UP_Y = 0.185, 0.470
RX, RZ0, RZ1 = 0.250, -0.245, 0.235


def case(p):
    for x in (-0.255, 0.255):
        for z in (-0.250, 0.190):
            p.add("body", kit.lathe([(0.0, 0.022), (0.022, 0.022)], (x, 0, z), "y", 10, slot="plastic", bev=0.001))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.275, s * HW))
        p.add("body", c.box(x0, x1, 0.020, 0.822, BACK, FACE, slot="enamel", bev=0.006))
        x0, x1 = sorted((s * TX, s * 0.276))
        p.add("body", c.box(x0, x1, 0.112, 0.730, BACK + 0.020, FACE - 0.002, slot="metal"))
        for y in (LOW_Y - 0.022, UP_Y - 0.022):
            x0, x1 = sorted((s * (TX - 0.012), s * TX))
            p.add("body", c.box(x0, x1, y, y + 0.010, -0.240, 0.235, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.276, 0.276, 0.040, 0.815, BACK, BACK + 0.022, slot="enamel"))
    p.add("body", c.box(-0.276, 0.276, 0.100, TY0, BACK + 0.021, FACE - 0.004, slot="metal"))
    p.add("body", c.box(-0.276, 0.276, TY1, 0.745, BACK + 0.021, FACE - 0.004, slot="metal"))
    p.add("body", c.box(-0.276, 0.276, 0.022, 0.101, 0.200, 0.218, slot="plastic"))
    for i in range(5):
        y = 0.036 + i * 0.012
        p.add("body", c.box(0.060, 0.220, y, y + 0.006, 0.216, 0.221, slot="metal", bev=0))
    # the lid
    p.add("body", c.box(-HW, HW, 0.820, H, BACK, FRONT - 0.012, slot="enamel", bev=0.007))
    # the control strip: a dial, four keys, a lamp
    p.add("body", c.box(-0.274, 0.274, 0.723, 0.821, FACE - 0.030, FACE + 0.028, slot="enamel", bev=0.004))
    z = FACE + 0.027
    p.add("body", kit.lathe([(0.0, 0.034), (0.005, 0.034), (0.007, 0.026), (0.017, 0.022)], (0.190, 0.772, z), "z", 18,
                            slot="plastic", bev=0.001))
    p.add("body", c.box(0.186, 0.194, 0.774, 0.794, z + 0.015, z + 0.018, slot="enamel", bev=0))
    for i in range(4):
        x = -0.220 + i * 0.048
        p.add("body", c.box(x, x + 0.034, 0.760, 0.784, z - 0.002, z + 0.007, slot="plastic", bev=0.002))
    p.add("body", c.box(0.010, 0.095, 0.757, 0.788, z - 0.002, z + 0.003, slot="plastic", bev=0.001))
    # the spray arm
    p.add("body", kit.lathe([(0.0, 0.034), (0.012, 0.030), (0.022, 0.018)], (0.0, TY0, -0.010), "y", 12,
                            slot="plastic", bev=0.001))
    p.add("body", c.box(-0.215, 0.215, TY0 + 0.010, TY0 + 0.022, -0.030, 0.010, slot="plastic", bev=0.005))


def rack(p, part, y, tall):
    def bar(x0, x1, y0, y1, z0, z1):
        p.add(part, c.box(x0, x1, y0, y1, z0, z1, slot="metal", bev=0.001, seg=1))

    for h in (0.0, tall):             # the two rims
        for s in (-1, 1):
            x0, x1 = sorted((s * (RX - 0.010), s * RX))
            bar(x0, x1, y + h, y + h + 0.010, RZ0, RZ1)
        bar(-RX + 0.010, RX - 0.010, y + h, y + h + 0.0095, RZ0, RZ0 + 0.010)
        bar(-RX + 0.010, RX - 0.010, y + h, y + h + 0.0095, RZ1 - 0.010, RZ1)
    for s in (-1, 1):                 # uprights down the sides
        for i in range(6):
            z = RZ0 + 0.001 + i * (RZ1 - RZ0 - 0.010) / 5
            x0, x1 = sorted((s * (RX - 0.009), s * (RX - 0.001)))
            bar(x0, x1, y + 0.009, y + tall + 0.001, z, z + 0.008)
    for z in (RZ0 + 0.001, RZ1 - 0.009):
        for i in range(1, 6):
            x = -RX + i * 2 * RX / 6
            bar(x - 0.004, x + 0.004, y + 0.009, y + tall + 0.001, z, z + 0.008)
    for i in range(1, 10):            # the floor
        x = -RX + i * 2 * RX / 10
        bar(x - 0.004, x + 0.004, y + 0.001, y + 0.009, RZ0 + 0.008, RZ1 - 0.008)
    for z in (-0.120, 0.0, 0.120):
        bar(-RX + 0.008, RX - 0.008, y - 0.002, y + 0.006, z - 0.004, z + 0.004)
    p.add(part, c.box(-0.075, 0.075, y + tall - 0.006, y + tall + 0.018, RZ1 - 0.006, RZ1 + 0.008,
                      slot="plastic", bev=0.004))


def goods(p):
    # plates on edge in the lower rack, a row each side
    for x in (-0.125, 0.115):
        for i in range(6):
            p.add("clutter", kit.lathe([(0.0, 0.070), (0.007, 0.098), (0.010, 0.104)],
                                       (x, LOW_Y + 0.112, -0.185 + i * 0.062), "z", 14, slot="enamel", bev=0))
    # mugs and bowls upside down in the upper one
    for x in (-0.170, -0.060):
        for z in (-0.160, -0.040, 0.080):
            p.add("clutter", kit.lathe([(0.0, 0.043), (0.095, 0.038), (0.100, 0.030)], (x, UP_Y + 0.009, z), "y", 12,
                                       slot="enamel", bev=0))
    for z in (-0.130, 0.070):
        p.add("clutter", kit.lathe([(0.0, 0.088), (0.030, 0.075), (0.060, 0.040), (0.066, 0.030)],
                                   (0.120, UP_Y + 0.009, z), "y", 18, slot="enamel", bev=0))


def door(p):
    x, y0, y1 = 0.274, 0.116, 0.719
    z0, z1 = FACE + 0.002, FACE + 0.030
    p.add("door", c.box(-x, x, y0, y1, z0 + 0.008, z1, slot="enamel", bev=0.005))
    p.add("door", c.box(-0.258, 0.258, y0 + 0.016, y1 - 0.012, z0, z0 + 0.010, slot="metal", bev=0.003))
    # the soap box and rinse cap inside
    p.add("door", c.box(-0.075, 0.075, 0.400, 0.505, z0 - 0.010, z0 + 0.002, slot="plastic", bev=0.004))
    p.add("door", c.box(-0.060, 0.000, 0.420, 0.485, z0 - 0.014, z0 - 0.008, slot="enamel", bev=0.002))
    p.add("door", kit.lathe([(0.0, 0.016), (0.008, 0.016)], (0.040, 0.452, z0 - 0.017), "z", 12, slot="enamel",
                            bev=0.001))
    # the handle across the top and a raised panel below it
    for hx in (-0.190, 0.190):
        p.add("door", c.box(hx - 0.012, hx + 0.012, 0.663, 0.687, z1 - 0.002, FRONT - 0.008, slot="metal", bev=0.003))
    p.add("door", kit.cyl(0.011, -0.225, 0.225, (0.675, FRONT - 0.011), "x", 14, slot="metal", bev=0.002))
    p.add("door", c.frame_loft(-0.225, 0.225, 0.170, 0.615, [(0.0, z1 - 0.002), (0.012, z1 + 0.005)],
                               slot="enamel", cap=True))


def dishwasher(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"dishwasher_{state}", "dishwasher", state, f"dishwasher_{other}", lootable=True)
    case(p)
    out = state == "open"
    for part, y, tall, pull in (("drawer_rack_low", LOW_Y, 0.085, 0.390), ("drawer_rack_up", UP_Y, 0.085, 0.220)):
        rack(p, part, y, tall)
        p.slide(part, (0.0, y, RZ1), pull if out else 0.0)
    door(p)
    p.hinge("door", HINGE, 1.56 if out else 0.0, axis="x")
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.675, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dishwasher_closed": lambda: dishwasher("closed"), "dishwasher_open": lambda: dishwasher("open")}
