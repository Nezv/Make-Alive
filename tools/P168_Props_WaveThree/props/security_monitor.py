"""The security monitor bank (S107 batch 54), not lootable: `security_monitor`. 1.20 x 0.70 x 0.11 m.

A wall-mounted bank of four camera screens in one housing, flat backed on its wall plate: two articulated
arms from the plate to the housing's back, four bezelled screens in a 2 x 2 grid showing views in four
different greys (no pictures, no text), a status-lamp strip along the bottom and vent slots along the top.
It hangs with its own bottom at the origin, so it is distinct from the desk-standing `cctv_monitor`."""
import common as c
from common import kit

W, H, D = 1.20, 0.70, 0.11
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HB = FRONT - 0.045             # the housing's back face (the bracket fills the space behind it)
# screen quadrants: (x0, x1, y0, y1, slot, (patch x0,x1,y0,y1) or None)
QUADS = (
    (-0.565, -0.035, 0.385, 0.655, "enamel", (-0.500, -0.260, 0.500, 0.600)),
    (0.035, 0.565, 0.385, 0.655, "fabric", None),
    (-0.565, -0.035, 0.115, 0.365, "plastic", None),
    (0.035, 0.565, 0.115, 0.365, "paper", (0.180, 0.360, 0.185, 0.260)),
)


def bracket(p):
    # the wall plate flat at the back, two arms forward to the housing, a tilt knuckle on each arm
    p.add("body", c.box(-0.200, 0.200, 0.180, 0.520, BACK, BACK + 0.010, slot="metal", bev=0.002, seg=1))
    for x in (-0.170, 0.170):
        for y in (0.215, 0.485):
            p.add("body", kit.cyl(0.009, BACK + 0.009, BACK + 0.013, (x, y), "z", 12, slot="plastic", bev=0))
    for y in (0.275, 0.430):
        p.add("body", c.box(-0.045, 0.045, y - 0.022, y + 0.022, BACK + 0.008, HB + 0.006, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", kit.cyl(0.020, -0.050, 0.050, (y, HB + 0.004), "x", 14, slot="plastic", bev=0.001))
    # cable dropping from the housing's bottom edge to the wall plate
    p.add("body", c.tube([( -0.480, 0.045, HB + 0.004), (-0.480, 0.030, BACK + 0.020),
                          (-0.300, 0.030, BACK + 0.016), (-0.180, 0.210, BACK + 0.014)], 0.008, 8,
                         closed=False, slot="plastic"))


def housing(p):
    # the housing as tile blocks: a back band, the front face round the screens, a bottom status band
    for x0, x1 in ((-HW, -0.200), (-0.200, 0.200), (0.200, HW)):
        p.add("body", c.box(x0, x1, 0.030, 0.670, HB, HB + 0.012, slot="plastic", bev=0.001, seg=1))
    # front face pieces between and around the screens: bottom band and the strip between the rows, full width
    p.add("body", c.box(-HW, HW, 0.015, 0.115, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 0.365, 0.385, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.002, seg=1))
    # top band
    p.add("body", c.box(-HW, HW, 0.655, 0.685, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.002, seg=1))
    # centre mullion and side pillars between the bands
    p.add("body", c.box(-0.035, 0.035, 0.115, 0.365, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.002,
                        seg=1))
    p.add("body", c.box(-0.035, 0.035, 0.385, 0.655, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.002,
                        seg=1))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.565, s * HW))
        p.add("body", c.box(xa, xb, 0.115, 0.365, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.002, seg=1))
        p.add("body", c.box(xa, xb, 0.385, 0.655, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.002, seg=1))
    # the housing's bottom edge rail, below the status band, and its top edge rail
    p.add("body", c.box(-HW, HW, 0.0, 0.015, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, 0.685, H, HB + 0.012, FRONT - 0.018, slot="plastic", bev=0.001, seg=1))
    # vent slots along the top band, split on its tile thirds
    for x0, x1 in ((-0.560, -0.200), (-0.200, 0.200), (0.200, 0.560)):
        n = 6
        for i in range(n):
            a = x0 + (x1 - x0) * i / n + 0.012
            b = x0 + (x1 - x0) * (i + 1) / n - 0.012
            p.add("body", c.box(a, b, 0.662, 0.678, FRONT - 0.019, FRONT - 0.016, slot="fabric", bev=0, seg=1))
    # status lamps in the bottom band
    for i in range(6):
        x = -0.400 + i * 0.160
        slot = "enamel" if i % 2 == 0 else "paper"
        p.add("body", kit.cyl(0.008, FRONT - 0.020, FRONT - 0.014, (x, 0.065), "z", 12, slot=slot, bev=0))
    for i in range(4):
        x = -0.320 + i * 0.160
        p.add("body", c.box(x - 0.045, x + 0.045, 0.038, 0.050, FRONT - 0.019, FRONT - 0.016, slot="fabric",
                            bev=0, seg=1))


def screens(p):
    for x0, x1, y0, y1, slot, patch in QUADS:
        # bezel: a frame proud of the housing face round the screen
        zf = FRONT - 0.018
        for a, b, ya, yb in ((x0 - 0.012, x0, y0 - 0.012, y1 + 0.012), (x1, x1 + 0.012, y0 - 0.012, y1 + 0.012),
                             (x0, x1, y0 - 0.012, y0), (x0, x1, y1, y1 + 0.012)):
            p.add("body", c.box(a, b, ya, yb, zf, FRONT - 0.006, slot="fabric", bev=0.001, seg=1))
        # the screen itself in a 2 x 2 tile grid on the quadrant's own edges
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        for a, b in ((x0, mx), (mx, x1)):
            for ya, yb in ((y0, my), (my, y1)):
                p.add("body", c.box(a, b, ya, yb, zf, FRONT - 0.012, slot=slot, bev=0.0008, seg=1))
        # a bright or dark patch in two views to tell them apart (no pictures, no text)
        if patch:
            px0, px1, py0, py1 = patch
            pslot = "paper" if slot != "paper" else "plastic"
            # split the patch on the screen's tile edges so no tile face spans it
            xs = [px0] + [e for e in (mx,) if px0 < e < px1] + [px1]
            ys = [py0] + [e for e in (my,) if py0 < e < py1] + [py1]
            for a, b in zip(xs, xs[1:]):
                for ya, yb in zip(ys, ys[1:]):
                    p.add("body", c.box(a, b, ya, yb, FRONT - 0.012, FRONT - 0.009, slot=pslot, bev=0, seg=1))


def security_monitor():
    p = c.Prop("security_monitor", "security_monitor")
    bracket(p)
    housing(p)
    screens(p)
    p.anchors["front"] = (0.0, 0.35, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.35, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"security_monitor": security_monitor}
