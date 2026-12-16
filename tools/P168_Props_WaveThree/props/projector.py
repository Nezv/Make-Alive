"""The video projector (S107 batch 51), not lootable: `projector`. 0.36 x 0.37 x 0.30 m.

Ceiling mounted in a police briefing room, the origin at the underside of the projector body so the room
hangs it: a wide body on little feet with a lens barrel and focus ring on its front (+z, towards the
`projector_screen`), an infrared eye and status lamp beside the lens, vent slots in both flanks, control
buttons on top, a port panel at the back with its cable running up the drop pole to the ceiling plate."""
import common as c
from common import kit

W, H, D = 0.36, 0.365, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BODY0, BODY1 = 0.015, 0.145                    # the body's underside and top


def body(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.012, 0.0, BODY0 + 0.004, (sx * 0.125, sz * 0.082), "y", 10,
                                  slot="plastic", bev=0))
    p.add("body", c.box(-0.160, 0.160, BODY0, BODY1, -0.130, 0.105, slot="enamel", bev=0.010, seg=2))
    p.add("body", c.box(-0.130, 0.130, BODY1, BODY1 + 0.015, -0.100, 0.070, slot="plastic", bev=0.004, seg=1))
    for sx in (-1, 1):                         # vent slots in both flanks
        x0, x1 = sorted((sx * 0.160, sx * 0.165))
        for i in range(4):
            y = 0.045 + i * 0.024
            p.add("body", c.box(x0, x1, y, y + 0.011, -0.085, 0.060, slot="fabric", bev=0, seg=1))
    for x in (-0.070, 0.0, 0.070):             # control buttons on the top inset
        p.add("body", kit.cyl(0.009, BODY1 + 0.015, BODY1 + 0.022, (x, 0.020), "y", 10, slot="metal", bev=0.001))


def lens(p):
    # the lens barrel left of centre on the front face, its focus ring and glass
    p.add("body", kit.cyl(0.047, 0.105, 0.140, (-0.055, 0.082), "z", 24, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.053, 0.112, 0.128, (-0.055, 0.082), "z", 24, slot="fabric", bev=0.001))
    p.add("body", kit.cyl(0.036, 0.140, 0.148, (-0.055, 0.082), "z", 24, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.028, 0.148, 0.150, (-0.055, 0.082), "z", 20, slot="plastic", bev=0))
    # the infrared eye, a small window and the status lamp to the right of the lens
    p.add("body", c.box(0.075, 0.130, 0.058, 0.108, 0.105, 0.112, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.007, 0.105, 0.113, (0.102, 0.128), "z", 10, slot="enamel", bev=0.001))


def back_and_mount(p):
    # the port panel on the back face, ports standing on it
    p.add("body", c.box(-0.105, 0.105, 0.045, 0.115, -0.138, -0.130, slot="plastic", bev=0.002, seg=1))
    for x in (-0.070, -0.025, 0.020, 0.065):
        p.add("body", c.box(x - 0.013, x + 0.013, 0.068, 0.090, -0.144, -0.138, slot="metal", bev=0.001, seg=1))
    # the tilt bracket, short drop pole and ceiling plate
    p.add("body", c.box(-0.045, 0.045, BODY1 + 0.015, 0.185, -0.035, 0.030, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.029, BODY1 + 0.020, BODY1 + 0.045, (0.0, -0.010), "y", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.016, 0.185, 0.315, (0.0, -0.010), "y", 14, slot="metal", bev=0.001))
    p.add("body", c.box(-0.085, 0.085, 0.315, 0.348, -0.095, 0.075, slot="metal", bev=0.004, seg=1))
    p.add("body", kit.cyl(0.045, 0.348, H, (0.0, -0.010), "y", 20, slot="plastic", bev=0.001))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.008, 0.308, 0.318, (sx * 0.065, -0.010 + sz * 0.055), "y", 8,
                                  slot="plastic", bev=0))
    cable = [(0.085, 0.095, -0.138), (0.065, 0.190, -0.070), (0.035, 0.280, -0.032), (0.020, 0.322, -0.020)]
    p.add("body", c.tube(cable, 0.006, 6, closed=False, slot="plastic"))


def projector():
    p = c.Prop("projector", "projector")
    body(p)
    lens(p)
    back_and_mount(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (-0.055, 0.082, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"projector": projector}
