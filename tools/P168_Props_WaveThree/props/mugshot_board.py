"""The mugshot board (S107 batch 51), not lootable: `mugshot_board`. 1.30 x 2.02 x 0.40 m.

Free standing in a police booking room, flat backed: a tall panel on two foot rails with triangular gussets,
its face banded in alternating light and mid rows with a dark measuring line at every band edge, a dark
height ruler down the right side with a pale tick at every 10 cm, a blank header strip across the top and a
dark kick plate at the foot. The suspect stands in front of it (+z) for the camera."""
import common as c
from common import kit

W, H, D = 1.30, 2.02, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = -0.158                                  # the front of the banded field


def panel(p):
    p.add("body", c.box(-0.580, 0.580, 0.040, 1.980, BACK, -0.170, slot="wood", bev=0.003, seg=1))
    rows = [(0.180, 0.368), (0.378, 0.566), (0.576, 0.764), (0.774, 0.962), (0.972, 1.160),
            (1.170, 1.358), (1.368, 1.556), (1.566, 1.754), (1.764, 1.880)]
    for i, (ya, yb) in enumerate(rows):
        p.add("body", c.box(-0.560, 0.560, ya, yb, -0.170, FACE, slot="enamel" if i % 2 == 0 else "fabric",
                            bev=0.001, seg=1))
        p.add("body", c.box(-0.560, 0.560, yb, yb + 0.010, FACE, FACE + 0.004, slot="plastic", bev=0, seg=1))
    # the kick plate along the foot of the field
    p.add("body", c.box(-0.560, 0.560, 0.050, 0.170, -0.170, FACE + 0.004, slot="plastic", bev=0.002, seg=1))
    # the height ruler on the right of the field, pale ticks every 10 cm
    p.add("body", c.box(0.480, 0.560, 0.180, 1.880, FACE, FACE + 0.008, slot="plastic", bev=0.001, seg=1))
    y = 0.280
    while y < 1.860:
        p.add("body", c.box(0.488, 0.528, y - 0.006, y + 0.006, FACE + 0.008, FACE + 0.012, slot="enamel",
                            bev=0, seg=1))
        y += 0.100
    # the blank header strip across the top, with its blank blocks
    p.add("body", c.box(-0.560, 0.560, 1.890, 1.970, FACE, FACE + 0.008, slot="plastic", bev=0.001, seg=1))
    for i in range(5):
        x = -0.400 + i * 0.200
        p.add("body", c.box(x - 0.055, x + 0.055, 1.912, 1.948, FACE + 0.008, FACE + 0.012, slot="enamel",
                            bev=0.001, seg=1))


def frame_and_feet(p):
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.560, sx * 0.600))
        p.add("body", c.box(x0, x1, 0.040, 1.980, BACK, -0.155, slot="plastic", bev=0.003, seg=1))
        xa, xb = sorted((sx * 0.380, sx * 0.520))
        p.add("body", c.box(xa, xb, 0.0, 0.040, BACK, FRONT, slot="metal", bev=0.003, seg=1))
        for z in (-0.160, 0.160):
            p.add("body", kit.cyl(0.011, 0.038, 0.046, ((xa + xb) / 2, z), "y", 8, slot="plastic", bev=0))
        # the triangular gusset tying the foot rail to the panel
        prof = [(-0.165, 0.040), (-0.165, 0.340), (0.020, 0.040)]
        p.add("body", kit.prism(prof, xa, xb, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.600, 0.600, 1.980, H, BACK, -0.150, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.600, 0.600, 0.0, 0.045, BACK, -0.165, slot="plastic", bev=0.002, seg=1))


def mugshot_board():
    p = c.Prop("mugshot_board", "mugshot_board")
    panel(p)
    frame_and_feet(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.60, FACE)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"mugshot_board": mugshot_board}
