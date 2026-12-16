"""The sign-in sheet on its clipboard (S107 batch 44), not lootable: `sign_in_sheet`.
0.36 x 0.52 x 0.036 m.

Hung flat backed by the military issue counter (the room lifts it): the
origin is at the clipboard's own bottom. A wood clipboard board, a white
sheet tiled in rows under its ruled lines, a blank heading strip across the
top, one ruled row and short signature strokes per line in the right-hand
column, the metal clip with its lever at the top, and a pen hanging from
it on the right. Marks only in the rows, no words or names."""
import common as c
from common import kit

W, H, D = 0.36, 0.52, 0.036
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.006                        # the sheet's front face, inside the footprint
SX0, SX1 = -0.145, 0.145            # the sheet, inside the board's margins
SY0, SY1 = 0.035, 0.465             # the sheet's bottom and top
ROWS = [0.105 + i * 0.045 for i in range(8)]   # ruled rows below the heading
SIGN_LENS = (0.062, 0.045, 0.075, 0.038, 0.058, 0.070, 0.041, 0.052)


def clipboard(p):
    # the board in vertical tiles, its back plain and flat at the wall plane
    for i in range(4):
        x = -HW + i * (W / 4)
        p.add("body", c.box(x, x + W / 4, 0.0, H, BACK, FACE - 0.004, slot="wood", bev=0.001, seg=1))


def sheet(p):
    # the sheet in a grid tiled under every ruled line and heading strip
    xs = (-0.145, -0.020, 0.020, 0.145)
    # sheet tiles fill the bottom margin, the eight ruled row bands, then the top margin, by column
    edges = [SY0] + [v for y in ROWS for v in (y - 0.0225, y + 0.0225)] + [SY1]
    for i in range(3):
        for j in range(len(edges) - 1):
            if edges[j + 1] - edges[j] < 0.004:
                continue
            p.add("body", c.box(xs[i], xs[i + 1], edges[j], edges[j + 1], FACE - 0.004, FACE,
                                slot="paper", bev=0, seg=1))
    # the heading strip across the sheet's top, inside the top band's middle tile row
    hy0, hy1 = SY1 - 0.055, SY1 - 0.018
    for xa, xb in ((-0.115, -0.020), (-0.020, 0.020), (0.020, 0.115)):
        p.add("body", c.box(xa, xb, hy0, hy1, FACE, FACE + 0.002, slot="fabric", bev=0, seg=1))
    # ruled lines across each row, and a short signature stroke in the right column
    for k, y in enumerate(ROWS):
        for xa, xb in ((-0.130, -0.020), (-0.020, 0.130)):
            p.add("body", c.box(xa, xb, y - 0.014, y - 0.011, FACE, FACE + 0.0018, slot="fabric",
                                bev=0, seg=1))
        # the signature: two short strokes, the second a little waved, no letters
        ln = SIGN_LENS[k]
        x0 = 0.115 - ln
        p.add("body", c.box(x0, 0.115, y + 0.004, y + 0.007, FACE, FACE + 0.0018, slot="plastic",
                            bev=0, seg=1))
        p.add("body", c.box(x0 + ln * 0.35, x0 + ln * 0.35 + ln * 0.42, y + 0.010, y + 0.013,
                            FACE, FACE + 0.0018, slot="plastic", bev=0, seg=1))
        p.add("body", c.box(x0 + ln * 0.55, x0 + ln * 0.55 + ln * 0.30, y - 0.004, y - 0.001,
                            FACE, FACE + 0.0018, slot="plastic", bev=0, seg=1))


def clip_and_pen(p):
    # the spring clip at the top: base plate over the sheet, jaw and wire lever
    p.add("body", c.box(-0.055, 0.055, H - 0.075, H - 0.012, FACE - 0.002, FRONT - 0.004,
                        slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.008, -0.045, 0.045, (H - 0.038, FRONT - 0.008), "x", 12,
                          slot="metal", bev=0.001))
    lever = c.tube([(-0.038, H - 0.038, FRONT - 0.009), (-0.038, H - 0.014, FRONT - 0.005),
                    (0.038, H - 0.014, FRONT - 0.005), (0.038, H - 0.038, FRONT - 0.009)],
                   0.0045, 8, closed=False, slot="metal")
    p.add("body", lever)
    # two rivets through the clip base
    for x in (-0.035, 0.035):
        p.add("body", kit.cyl(0.006, FACE - 0.004, FRONT - 0.002, (x, H - 0.060), "z", 10,
                              slot="plastic", bev=0))
    # the pen hanging at the right edge on its cord from the clip
    p.add("body", c.tube([(0.050, H - 0.030, FRONT - 0.005), (0.150, H - 0.060, FRONT - 0.006),
                          (0.158, 0.330, FRONT - 0.006)], 0.0028, 6, closed=False, slot="plastic"))
    pen = [kit.cyl(0.0055, 0.205, 0.320, (0.158, FRONT - 0.006), "y", 10, slot="plastic", bev=0.001),
           kit.lathe([(0.205, 0.0055), (0.188, 0.0008)], (0.158, 0, FRONT - 0.006), "y", 10,
                     slot="metal", bev=0),
           kit.cyl(0.0062, 0.295, 0.320, (0.158, FRONT - 0.006), "y", 10, slot="enamel", bev=0.001)]
    for q in pen:
        p.add("body", q.rot("Z", 0.06, (0.158, 0.320, FRONT - 0.006)))


def sign_in_sheet():
    p = c.Prop("sign_in_sheet", "sign_in_sheet")
    clipboard(p)
    sheet(p)
    clip_and_pen(p)
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.35)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sign_in_sheet": sign_in_sheet}
