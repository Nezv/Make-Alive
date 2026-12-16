"""The stack of cafeteria trays (S107 batch 59), not lootable: `tray_stack`. 0.46 x 0.30 x 0.36 m.

Fourteen moulded plastic trays nested on each other and slightly skewed, as they pile up on a service counter: a flat
tray plate with a raised lip and a shallow thumb notch on the long side, alternately dark and mid grey."""
import common as c
from common import kit

W, H, D = 0.46, 0.30, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
N = 14
STEP = 0.0205


def tray(p, i):
    slot = "plastic" if i % 2 == 0 else "fabric"
    y = i * STEP
    dx = 0.0045 * ((i * 7) % 5 - 2) / 2
    dz = 0.0035 * ((i * 3) % 5 - 2) / 2
    x0, x1, z0, z1 = -0.215 + dx, 0.215 + dx, -0.165 + dz, 0.165 + dz
    p.add("body", c.box(x0, x1, y, y + 0.005, z0, z1, slot=slot, bev=0.0012, seg=1))
    t = 0.011
    p.add("body", c.box(x0, x1, y + 0.005, y + 0.019, z0, z0 + t, slot=slot, bev=0.0012, seg=1))
    p.add("body", c.box(x0, x1, y + 0.005, y + 0.019, z1 - t, z1, slot=slot, bev=0.0012, seg=1))
    p.add("body", c.box(x0, x0 + t, y + 0.005, y + 0.019, z0 + t, z1 - t, slot=slot, bev=0.0012, seg=1))
    p.add("body", c.box(x1 - t, x1, y + 0.005, y + 0.019, z0 + t, z1 - t, slot=slot, bev=0.0012, seg=1))


def tray_stack():
    p = c.Prop("tray_stack", "tray_stack")
    for i in range(N):
        tray(p, i)
    # on top, the tray's moulded cup ring and compartments
    y = N * STEP - 0.0155
    p.add("body", c.box(-0.19, -0.03, y + 0.0, y + 0.0035, -0.13, 0.13, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.01, 0.19, y + 0.0, y + 0.0035, -0.13, 0.0, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.040, y, y + 0.0035, (0.100, 0.075), "y", 16, slot="metal", bev=0.0008))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"tray_stack": tray_stack}
