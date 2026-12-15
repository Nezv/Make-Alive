"""The welding mask (S107 batch 45), not lootable: `welding_mask`. 0.30 x 0.34 x 0.32 m.

It hangs on the wall of the military workshop or stands on its lower edge
on the bench: the origin is at the mask's own bottom, and the room lifts
it. A moulded shell: a flat front plate rounded at the top corners and
narrower at the chin, straight side cheeks wrapping back, a top hood
panel, and the dark rectangular viewing window in a screwed frame high on
the face. Inside, the adjustable headgear band arcs across the back with
a top strap over the crown and a sweatband pad on its front. The long
flat face and small dark window set it apart from every other prop."""
import math

import common as c
from common import kit

W, H, D = 0.30, 0.34, 0.32
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE_F = 0.110                    # the front plate's front face
FACE_B = 0.100


def shell(p):
    # the front plate: wider at the window, tapering to the chin, top corners rounded
    # (points run clockwise, so the plate's front face shades to the front)
    prof = [(0.095, 0.000, 0.015), (-0.095, 0.000, 0.015), (-0.118, 0.090, 0.010), (-0.125, 0.240, 0.025),
            (-0.100, H, 0.045), (0.100, H, 0.045), (0.125, 0.240, 0.025), (0.118, 0.090, 0.010)]
    p.add("body", kit.section(prof, FACE_B, FACE_F, slot="plastic", bev=0.001, seg=1))
    # the side cheeks wrapping back from the front plate's edges, and the top hood panel
    for s in (-1, 1):
        p.add("body", c.box(s * 0.118 - 0.005, s * 0.118 + 0.005, 0.035, H - 0.008, BACK + 0.020, FACE_B,
                            slot="plastic", bev=0.002, seg=1))
        p.add("body", c.box(s * 0.118 - 0.005, s * 0.118 + 0.005, 0.000, 0.035, 0.045, FACE_B,
                            slot="plastic", bev=0.001, seg=1))
    # the hood panel caps the plate's top edge, its front face 6 mm proud of the plate's, never coplanar
    p.add("body", c.box(-0.108, 0.108, H - 0.012, H, BACK + 0.020, FACE_F + 0.006, slot="plastic", bev=0.002, seg=1))
    # a reinforced rim strip down the front plate's lower edge and a vent slot row above the chin
    p.add("body", c.box(-0.098, 0.098, 0.000, 0.018, FACE_B, FACE_F + 0.002, slot="plastic", bev=0.001, seg=1))
    for i in range(5):
        x = -0.048 + 0.024 * i
        p.add("body", c.box(x - 0.007, x + 0.007, 0.045, 0.058, FACE_F, FACE_F + 0.003, slot="fabric",
                            bev=0, seg=1))


def window(p):
    # the viewing window: a screwed metal frame round the darkest pane, high on the face
    p.add("body", c.box(-0.068, 0.068, 0.205, 0.275, FACE_F, FACE_F + 0.007, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.058, 0.058, 0.215, 0.265, FACE_F + 0.006, FACE_F + 0.010, slot="plastic",
                        bev=0.001, seg=1))
    # the pane's inner glint strip, a pale line across its lower third
    p.add("body", c.box(-0.050, 0.020, 0.225, 0.232, FACE_F + 0.010, FACE_F + 0.012, slot="enamel",
                        bev=0, seg=1))
    for x, y in ((-0.060, 0.213), (0.060, 0.213), (-0.060, 0.267), (0.060, 0.267)):
        p.add("body", kit.cyl(0.005, FACE_F + 0.006, FACE_F + 0.011, (x, y), "z", 10, slot="plastic",
                              bev=0.0005))
    # side pivot knobs where the headgear attaches, one each cheek
    for s in (-1, 1):
        xa, xb = sorted((s * 0.118, s * 0.140))
        p.add("body", kit.cyl(0.021, xa, xb, (0.225, 0.010), "x", 14, slot="plastic", bev=0.001))
        xb2, xa2 = sorted((s * 0.138, s * 0.150))
        p.add("body", kit.cyl(0.011, xa2, xb2, (0.225, 0.010), "x", 10, slot="metal", bev=0.001))


def headgear(p):
    # the headband loop round the head space, with its front sweatband pad
    pts = []
    for i in range(16):
        a = 2 * math.pi * i / 16
        pts.append((0.105 * math.cos(a), 0.235, -0.020 + 0.105 * math.sin(a)))
    p.add("body", c.tube(pts, 0.011, 8, closed=True, slot="fabric"))
    pad_pts = []
    for i in range(5):
        a = math.radians(45 + 90 * i / 4)
        pad_pts.append((0.102 * math.cos(a), 0.235, -0.020 + 0.102 * math.sin(a)))
    p.add("body", c.tube(pad_pts, 0.017, 8, closed=False, slot="plastic"))
    # the top strap from the band's front point back over the crown to its rear point,
    # and a rear cradle strap low across the back of the head
    top = [(0.0, 0.250, 0.082), (0.0, 0.285, 0.020), (0.0, 0.285, -0.060), (0.0, 0.250, -0.118)]
    p.add("body", c.tube(top, 0.010, 8, closed=False, slot="fabric"))
    rear = [(-0.085, 0.175, -0.055), (0.0, 0.160, -0.120), (0.085, 0.175, -0.055)]
    p.add("body", c.tube(rear, 0.009, 8, closed=False, slot="fabric"))


def welding_mask():
    p = c.Prop("welding_mask", "welding_mask")
    shell(p)
    window(p)
    headgear(p)
    p.anchors["front"] = (0.0, 0.17, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.24, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"welding_mask": welding_mask}
