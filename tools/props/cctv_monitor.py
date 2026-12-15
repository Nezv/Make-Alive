"""The security-room CCTV monitor (S107 batch 34), not lootable: `cctv_monitor`. 0.98 x 0.68 x 0.26 m.

Its origin is at its own bottom: it stands on the security desk. A wide flat panel on a neck over a broad foot,
tilted a touch back, the screen split into four camera views of different greys by a dark cross, with a row of
status lamps in the lower bezel."""
import common as c
from common import kit

W, H, D = 0.98, 0.68, 0.26
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL_Y, PANEL_Z = 0.400, -0.020
TILT = -0.06
QUADS = (("enamel", "plastic"), ("plastic", "fabric"))   # (top-left, top-right), (bottom-left, bottom-right)


def stand(p):
    p.add("body", kit.plan(kit.rrect(0.34, 0.24, 0.040, 0.0, 0.005), 0.0, 0.018, slot="plastic", bev=0.004, seg=2))
    p.add("body", kit.plan(kit.rrect(0.28, 0.19, 0.030, 0.0, 0.002), 0.018, 0.030, slot="plastic", bev=0.003, seg=2))
    prof = [(-0.085, 0.024), (-0.038, 0.024), (-0.052, 0.235), (-0.088, 0.235)]
    p.add("body", kit.prism(prof, -0.045, 0.045, slot="plastic", bev=0.004, seg=2))
    p.add("body", c.box(-0.085, 0.085, 0.205, 0.275, -0.088, -0.052, slot="plastic", bev=0.004))
    # vents low on the back of the neck
    for i in range(3):
        y = 0.070 + i * 0.030
        p.add("body", c.box(-0.030, 0.030, y, y + 0.012, -0.092, -0.088, slot="fabric", bev=0))


def panel(p):
    box = c.box(-0.470, 0.470, PANEL_Y - 0.235, PANEL_Y + 0.235, PANEL_Z - 0.016, PANEL_Z + 0.016,
                slot="plastic", bev=0.008, seg=2)
    p.add("body", box.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # the four camera views, divided by the bezel showing through between them
    for row, (ya, yb) in enumerate(((PANEL_Y + 0.012, PANEL_Y + 0.205), (PANEL_Y - 0.181, PANEL_Y - 0.004))):
        for col, (xa, xb) in enumerate(((-0.440, -0.008), (0.008, 0.440))):
            slot = QUADS[row][col]
            p.add("body", c.box(xa, xb, ya, yb, PANEL_Z + 0.015, PANEL_Z + 0.018, slot=slot, bev=0.001, seg=1)
                  .rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # a bright patch and a dark shape in two of the views, to tell them apart (no text)
    patch = c.box(-0.400, -0.180, PANEL_Y + 0.090, PANEL_Y + 0.175, PANEL_Z + 0.0175, PANEL_Z + 0.019,
                  slot="paper", bev=0)
    p.add("body", patch.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    shape = c.box(0.060, 0.240, PANEL_Y - 0.150, PANEL_Y - 0.040, PANEL_Z + 0.0175, PANEL_Z + 0.019,
                  slot="plastic", bev=0)
    p.add("body", shape.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # vents low on the back and the maker's plate, carried round with the tilt like the monitor's own
    for i in range(4):
        y = PANEL_Y - 0.190 + i * 0.020
        v = c.box(-0.300, 0.300, y, y + 0.009, PANEL_Z - 0.0175, PANEL_Z - 0.0155, slot="fabric", bev=0)
        p.add("body", v.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # status lamps in the lower bezel
    for i in range(5):
        x = -0.120 + 0.060 * i
        led = kit.cyl(0.006, PANEL_Z + 0.014, PANEL_Z + 0.018, (x, PANEL_Y - 0.212), "z", 10,
                      slot="enamel" if i != 2 else "fabric", bev=0)
        p.add("body", led.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    plate = c.box(0.330, 0.430, PANEL_Y - 0.220, PANEL_Y - 0.204, PANEL_Z + 0.015, PANEL_Z + 0.017,
                  slot="metal", bev=0.0008, seg=1)
    p.add("body", plate.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))


def cctv_monitor():
    p = c.Prop("cctv_monitor", "cctv_monitor")
    stand(p)
    panel(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.38, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cctv_monitor": cctv_monitor}
