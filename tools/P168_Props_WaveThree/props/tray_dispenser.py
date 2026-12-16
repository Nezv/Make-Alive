"""The spring-loaded tray dispenser (S107 batch 59), not lootable: `tray_dispenser`. 0.56 x 0.95 x 0.62 m.

A stainless cafeteria cabinet on four swivel casters, open at the top where a stack of plastic trays rises out of it
on its spring platform; a dark access panel with a push handle on the front, a rolled top rim, a plinth."""
import common as c
from common import kit

W, H, D = 0.58, 0.95, 0.68
HW = W / 2 - 0.006      # the walls; the rolled rim stands 6 mm proud of them
BACK, FRONT = -0.31, 0.31           # the cabinet's walls; the handle stands proud of them
T = 0.018
TOP = 0.80


def tray_dispenser():
    p = c.Prop("tray_dispenser", "tray_dispenser")
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.065, 0.115, BACK + 0.03, FRONT - 0.03, slot="metal", bev=0.003, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (HW - 0.055), sz * 0.24
            p.add("body", c.box(x - 0.025, x + 0.025, 0.050, 0.068, z - 0.025, z + 0.025, slot="metal", bev=0.002, seg=1))
            p.add("body", kit.cyl(0.040, -0.014, 0.014, (0.040, z), "x", 14, slot="plastic", bev=0.0015)
                  .move(x, 0, 0))
            p.add("body", c.box(x - 0.020, x + 0.020, 0.045, 0.060, z - 0.004, z + 0.004, slot="metal", bev=0.001, seg=1))
    # the four walls and the floor
    p.add("body", c.box(-HW, -HW + T, 0.115, TOP, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(HW - T, HW, 0.115, TOP, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW + T, HW - T, 0.115, TOP, BACK, BACK + T, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW + T, HW - T, 0.115, TOP, FRONT - T, FRONT, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW + T, HW - T, 0.115, 0.135, BACK + T, FRONT - T, slot="metal", bev=0.002, seg=1))
    # rolled top rim
    for x0, x1, z0, z1 in ((-HW - 0.006, HW + 0.006, BACK - 0.006, BACK + 0.034), (-HW - 0.006, HW + 0.006, FRONT - 0.034, FRONT + 0.006),
                           (-HW - 0.006, -HW + 0.034, BACK, FRONT), (HW - 0.034, HW + 0.006, BACK, FRONT)):
        p.add("body", c.box(x0, x1, TOP - 0.012, TOP + 0.014, max(z0, BACK), min(z1, FRONT), slot="metal", bev=0.006, seg=2))
    # a dark panel and a push handle on the front
    p.add("body", c.box(-0.19, 0.19, 0.22, 0.62, FRONT, FRONT + 0.004, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.12, 0.12, 0.64, 0.70, FRONT, FRONT + 0.004, slot="metal", bev=0.002, seg=1))
    for x in (-0.13, 0.13):
        p.add("body", c.box(x - 0.012, x + 0.012, 0.64, 0.70, FRONT, FRONT + 0.018, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.010, -0.13, 0.13, (0.67, FRONT + 0.018), "x", 10, slot="metal", bev=0.0008))
    # the platform and the stack of trays: each a plate with a low lip, tinted alternately
    p.add("body", c.box(-HW + T + 0.004, HW - T - 0.004, 0.52, 0.535, BACK + T + 0.004, FRONT - T - 0.004, slot="metal",
                        bev=0.002, seg=1))
    tw, td = 0.44, 0.36
    n = 18
    y = 0.535
    for i in range(n):
        slot = "plastic" if i % 3 else "fabric"
        x0, x1, z0, z1 = -tw / 2, tw / 2, -td / 2 + 0.01, td / 2 + 0.01
        p.add("body", c.box(x0, x1, y, y + 0.006, z0, z1, slot=slot, bev=0.001, seg=1))
        p.add("body", c.box(x0, x1, y + 0.006, y + 0.020, z0, z0 + 0.010, slot=slot, bev=0.001, seg=1))
        p.add("body", c.box(x0, x1, y + 0.006, y + 0.020, z1 - 0.010, z1, slot=slot, bev=0.001, seg=1))
        p.add("body", c.box(x0, x0 + 0.010, y + 0.006, y + 0.020, z0, z1, slot=slot, bev=0.001, seg=1))
        p.add("body", c.box(x1 - 0.010, x1, y + 0.006, y + 0.020, z0, z1, slot=slot, bev=0.001, seg=1))
        y += 0.0225
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.6)
    p.anchors["interact"] = (0.0, 0.45, D / 2)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"tray_dispenser": tray_dispenser}
