"""The service window (S107 batch 44), not lootable: `service_window`. 1.40 x 1.10 x 0.24 m (the ledge included).

Hung in the wall of the military issue counter: the origin is at its own
bottom, flat backed, and the room lifts it to counter height. A deep framed
reveal with a solid lower panel, twin sliding panes offset front-to-back, a
small pass hatch in the right pane, a speaking slot and a deep sill ledge the
forms rest on. Beside the barred `security_grille` it is the glazed half of
the issue counter's opening."""
import common as c
from common import kit

W, H, D = 1.40, 1.10, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.060                        # the frame's front face, inside the ledge depth
PANE0, PANE1 = 0.340, 0.950         # the glazing between lower panel and header
IX = 0.600                          # the opening's half width inside the frame


def frame(p):
    # the back surround: a flat flange at the back plane, wider than the reveal
    p.add("body", c.box(-HW, HW, 0.0, 0.070, BACK, BACK + 0.016, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.070, H, BACK, BACK + 0.016, slot="wood", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, BACK + 0.016, slot="metal", bev=0.002, seg=1))
        # the deep reveal cheeks running from the flange to the front face
        p.add("body", c.box(x0, x1, 0.070, H - 0.070, BACK + 0.016, FACE, slot="wood", bev=0.003, seg=1))
    # header and sill rails across the front of the reveal
    p.add("body", c.box(-IX, IX, H - 0.070, H, BACK + 0.016, FACE, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-IX, IX, 0.0, 0.070, BACK + 0.016, FACE, slot="wood", bev=0.003, seg=1))
    # screw heads on the back flange corners
    for sx in (-1, 1):
        for y in (0.035, H - 0.035):
            p.add("body", kit.cyl(0.009, BACK + 0.014, BACK + 0.018, (sx * (HW - 0.045), y), "z", 10,
                                  slot="plastic", bev=0))
    # a blank header plate centred on the top rail
    p.add("body", c.box(-0.210, 0.210, H - 0.052, H - 0.018, FACE, FACE + 0.005, slot="enamel",
                        bev=0.001, seg=1))


def lower_panel(p):
    # the solid panel below the glazing, tiled in columns under its speaking slot
    xs = (-IX, -0.300, 0.0, 0.300, IX)
    ys = (0.070, 0.200, PANE0)
    for i in range(4):
        for j in range(2):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], -0.010, 0.030,
                                slot="fabric", bev=0.001, seg=1))
    # the speaking slot: a dark recess strip across the panel's top row, centred in its tiles
    for xa, xb in ((-0.240, 0.0), (0.0, 0.240)):
        p.add("body", c.box(xa, xb, 0.272, 0.298, 0.030, 0.038, slot="plastic", bev=0.001, seg=1))
    for x in (-0.180, -0.060, 0.060, 0.180):
        p.add("body", c.box(x - 0.007, x + 0.007, 0.278, 0.292, 0.038, 0.042, slot="metal",
                            bev=0, seg=1))
    # a pencil ledge strip along the panel's foot
    p.add("body", c.box(-IX, IX, 0.070, 0.095, 0.028, FACE, slot="wood", bev=0.001, seg=1))


def panes(p):
    # twin sliding panes, left proud of right, each tiled 2x2 inside a metal edge frame
    for (x0, x1, z0) in ((-IX, 0.030, 0.018), (-0.030, IX, -0.004)):
        z1 = z0 + 0.012
        xm = (x0 + x1) / 2
        ym = (PANE0 + PANE1) / 2
        for xa, xb in ((x0, xm), (xm, x1)):
            for ya, yb in ((PANE0, ym), (ym, PANE1)):
                p.add("body", c.box(xa, xb, ya, yb, z0, z1, slot="enamel", bev=0.0008, seg=1))
        # the pane's edge frame: stiles and rails standing a shade proud
        for x in (x0, x1 - 0.028):
            p.add("body", c.box(x, x + 0.028, PANE0, PANE1, z0 - 0.004, z1 + 0.004, slot="metal",
                                bev=0.001, seg=1))
        for ya, yb in ((PANE0, PANE0 + 0.028), (PANE1 - 0.028, PANE1)):
            p.add("body", c.box(x0, x1, ya, yb, z0 - 0.004, z1 + 0.004, slot="metal", bev=0.001, seg=1))
    # the meeting stiles where the panes overlap, and their pull handles
    p.add("body", c.box(-0.020, 0.045, PANE0, PANE1, 0.026, 0.042, slot="metal", bev=0.001, seg=1))
    for (x, z) in ((-0.055, 0.034), (0.085, 0.012)):
        p.add("body", kit.cyl(0.009, z, z + 0.024, (x, 0.640), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.011, 0.595, 0.685, (x, z + 0.026), "y", 10, slot="metal", bev=0.001))
    # the small sliding pass hatch in the right pane's lower corner, with its finger pull
    hx0, hx1, hy0, hy1 = 0.330, 0.545, PANE0 + 0.060, PANE0 + 0.255
    p.add("body", c.box(hx0, hx1, hy0, hy1, 0.010, 0.020, slot="fabric", bev=0.001, seg=1))
    for x in (hx0, hx1 - 0.020):
        p.add("body", c.box(x, x + 0.020, hy0, hy1, 0.008, 0.024, slot="metal", bev=0.001, seg=1))
    for ya, yb in ((hy0, hy0 + 0.020), (hy1 - 0.020, hy1)):
        p.add("body", c.box(hx0, hx1, ya, yb, 0.008, 0.024, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(hx0 + 0.070, hx0 + 0.140, hy0 + 0.085, hy0 + 0.105, 0.020, 0.028,
                        slot="plastic", bev=0.001, seg=1))


def ledge(p):
    # the deep sill ledge across the foot, its top tiled and a form resting on it
    p.add("body", c.box(-HW + 0.020, HW - 0.020, 0.0, 0.055, -0.020, FRONT,
                        slot="wood", bev=0.004, seg=1))
    for i in range(4):
        x = -HW + 0.020 + i * (W - 0.040) / 4
        p.add("body", c.box(x, x + (W - 0.040) / 4, 0.055, 0.062, 0.010, FRONT,
                            slot="enamel", bev=0.0008, seg=1))
    for i, turn in enumerate((0.10, -0.06)):
        sheet = c.box(-0.560, -0.235, 0.062 + i * 0.0022, 0.0642 + i * 0.0022, -0.005, 0.095,
                      slot="paper", bev=0.0005, seg=1)
        p.add("body", sheet.rot("Y", turn, (-0.398, 0.062, 0.045)))
    # a pen resting across the sheets
    pen = kit.cyl(0.006, -0.500, -0.335, (0.070, 0.060), "x", 10, slot="plastic", bev=0.001)
    p.add("body", pen.rot("Y", 0.35, (-0.418, 0.070, 0.060)))


def service_window():
    p = c.Prop("service_window", "service_window")
    frame(p)
    lower_panel(p)
    panes(p)
    ledge(p)
    p.anchors["front"] = (0.0, 0.55, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"service_window": service_window}
