"""The vending machine (S107 batch 39), not lootable: `vending_machine`. 1.02 x 1.86 x 0.72 m.

Against a wall in the staff room and police break room: a tall enamel cabinet
with a blank header panel, a wide display window on the left showing cans,
bottles and packs on four shelves against a dark back, a selection panel with
a display, keypad and coin slot on the right, and a wide pickup flap low down
across the front. No logos or text."""
import common as c
from common import kit

W, H, D = 1.02, 1.86, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.320
SHELVES = (0.620, 0.920, 1.220, 1.485)   # top face of each display shelf


def body(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.032, 0.0, 0.060, (sx * 0.430, sz * 0.270), "y", 12, slot="plastic", bev=0.002))
    p.add("body", c.box(-0.500, 0.500, 0.055, 1.840, BACK + 0.010, FACE, slot="enamel", bev=0.008, seg=2))
    # kick plate at the foot of the front, and the blank header panel at the top
    p.add("body", c.box(-0.450, 0.450, 0.060, 0.150, FACE - 0.002, FACE + 0.012, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.470, 0.470, 1.685, 1.815, FACE - 0.001, FACE + 0.022, slot="plastic", bev=0.005, seg=1))
    p.add("body", c.box(-0.420, 0.420, 1.715, 1.785, FACE + 0.021, FACE + 0.026, slot="enamel", bev=0.001, seg=1))
    # vent slits low on the right cheek
    for i in range(4):
        z = -0.100 + i * 0.075
        p.add("body", c.box(0.498, 0.506, 0.220, 0.300, z, z + 0.040, slot="plastic", bev=0.001, seg=1))


def window(p):
    # dark back of the display cavity, shelves, and goods standing in front of it
    p.add("body", c.box(-0.460, 0.105, 0.505, 1.595, 0.200, 0.228, slot="plastic", bev=0.001, seg=1))
    for y in SHELVES:
        p.add("body", c.box(-0.450, 0.095, y - 0.016, y, 0.228, 0.315, slot="metal", bev=0.001, seg=1))
    # cans on the bottom shelf, bottles above them, packs, then tall bottles
    for i in range(6):
        x = -0.400 + i * 0.088
        p.add("body", kit.cyl(0.033, SHELVES[0], SHELVES[0] + 0.115, (x, 0.272), "y", 12,
                              slot="enamel" if i % 2 else "fabric", bev=0.001))
        p.add("body", kit.cyl(0.0335, SHELVES[0] + 0.070, SHELVES[0] + 0.118, (x, 0.272), "y", 12,
                              slot="metal", bev=0.0005))
    for i in range(5):
        x = -0.380 + i * 0.105
        p.add("body", kit.lathe([(0.0, 0.030), (0.012, 0.036), (0.150, 0.036), (0.185, 0.016), (0.215, 0.014)],
                                (x, SHELVES[1], 0.272), "y", 14, slot="fabric" if i % 2 else "enamel", bev=0))
        p.add("body", kit.cyl(0.015, SHELVES[1] + 0.210, SHELVES[1] + 0.235, (x, 0.272), "y", 10, slot="plastic",
                              bev=0.001))
    for i in range(4):
        x = -0.385 + i * 0.135
        p.add("body", c.box(x - 0.050, x + 0.050, SHELVES[2], SHELVES[2] + 0.150, 0.240, 0.305,
                            slot="paper" if i % 2 else "fabric", bev=0.004, seg=1))
        p.add("body", c.box(x - 0.050, x + 0.050, SHELVES[2] + 0.060, SHELVES[2] + 0.090, 0.303, 0.306,
                            slot="enamel", bev=0.0005, seg=1))
    for i in range(5):
        x = -0.380 + i * 0.105
        p.add("body", kit.lathe([(0.0, 0.028), (0.010, 0.033), (0.105, 0.033), (0.140, 0.017)],
                                (x, SHELVES[3], 0.272), "y", 14, slot="enamel" if i % 2 else "plastic", bev=0))
    # the frame round the window, standing proud of the goods
    for a, b in ((-0.500, -0.452), (0.098, 0.148)):
        p.add("body", c.box(a, b, 0.465, 1.640, FACE - 0.002, FACE + 0.028, slot="metal", bev=0.003, seg=1))
    for a, b in ((0.465, 0.505), (1.600, 1.640)):
        p.add("body", c.box(-0.500, 0.148, a, b, FACE - 0.002, FACE + 0.028, slot="metal", bev=0.003, seg=1))


def controls_and_pickup(p):
    # display window, keypad, coin slot and card reader on the right column
    p.add("body", c.box(0.190, 0.445, 1.455, 1.600, FACE - 0.001, FACE + 0.018, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(0.215, 0.420, 1.478, 1.577, FACE + 0.017, FACE + 0.021, slot="enamel", bev=0.001, seg=1))
    for i in range(3):
        p.add("body", c.box(0.230, 0.330, 1.510 + i * 0.024, 1.520 + i * 0.024, FACE + 0.021, FACE + 0.023,
                            slot="fabric", bev=0, seg=1))
    for r in range(4):
        for col in range(3):
            x = 0.205 + col * 0.082
            y = 1.050 + r * 0.082
            p.add("body", c.box(x, x + 0.062, y, y + 0.062, FACE - 0.001, FACE + 0.012,
                                slot="enamel" if (r + col) % 2 else "plastic", bev=0.003, seg=1))
    p.add("body", c.box(0.370, 0.400, 1.360, 1.430, FACE - 0.001, FACE + 0.014, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.379, 0.391, 1.378, 1.414, FACE + 0.013, FACE + 0.016, slot="metal", bev=0, seg=1))
    p.add("body", c.box(0.205, 0.445, 1.340, 1.355, FACE - 0.001, FACE + 0.010, slot="metal", bev=0.001, seg=1))
    for i in range(4):
        p.add("body", kit.cyl(0.007, FACE, FACE + 0.008, (0.230 + i * 0.055, 1.445), "z", 10,
                              slot="enamel" if i else "fabric", bev=0.001))
    # the pickup flap low across the front, dark with a metal pull bar
    p.add("body", c.box(-0.450, 0.450, 0.185, 0.455, FACE - 0.002, FACE + 0.014, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.frame_loft(-0.420, 0.420, 0.215, 0.425,
                               [(0.0, FACE + 0.013), (0.004, FACE + 0.018), (0.012, FACE + 0.018),
                                (0.016, FACE + 0.013)], slot="metal"))
    p.add("body", kit.cyl(0.011, -0.150, 0.150, (0.395, FACE + 0.028), "x", 12, slot="metal", bev=0.001))
    for x in (-0.150, 0.150):
        p.add("body", kit.cyl(0.008, FACE + 0.012, FACE + 0.030, (x, 0.395), "z", 10, slot="metal", bev=0.001))


def vending_machine():
    p = c.Prop("vending_machine", "vending_machine")
    body(p)
    window(p)
    controls_and_pickup(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.320, 1.450, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"vending_machine": vending_machine}
