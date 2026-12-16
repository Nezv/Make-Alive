"""The parts bins (S107 batch 43), not lootable: `parts_bin`. 1.00 x 1.10 x 0.44 m.

Against a wall in the military workshop and store room: a steel frame cabinet on feet, four shelves deep,
each carrying a row of three open hopper bins whose low sloped fronts and dark interiors read from metres
away. A paper label on every bin front, small fittings loose in a few of them. The tiered hopper fronts set
the bin rack apart from totes, crates and plain shelving."""
import common as c
from common import kit

W, H, D = 1.00, 1.10, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
IX = 0.450
ROWS = (0.140, 0.380, 0.620, 0.860)    # each row's shelf top
BIN_W = 0.270


def frame(p):
    for sx in (-1, 1):
        x0, x1 = sorted((sx * IX, sx * HW))
        # the sides run the cabinet's full depth, over the feet at front and back
        p.add("body", c.box(x0, x1, 0.045, H - 0.030, BACK, 0.190, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x0, x1, 0.045, H, BACK, BACK + 0.018, slot="metal", bev=0.002, seg=1))
        for z in (-0.180, 0.160):
            p.add("body", c.box(x0 + 0.006, x1 - 0.006, 0.0, 0.045, z - 0.022, z + 0.022, slot="plastic", bev=0.002,
                                seg=1))
        # the front edge strip of each side, proud of the side panel
        p.add("body", c.box(x0, x1, 0.045, H - 0.030, 0.188, 0.196, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.030, H, BACK, 0.196, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-IX, IX, H - 0.070, H - 0.030, BACK, 0.050, slot="metal", bev=0.001, seg=1))
    # boarded back in vertical boards
    for i in range(4):
        x = -IX + i * (2 * IX / 4)
        p.add("body", c.box(x, x + 2 * IX / 4, 0.045, H - 0.030, BACK, BACK + 0.014, slot="metal", bev=0.001, seg=1))
    for y in ROWS:
        p.add("body", c.box(-IX, IX, y - 0.018, y, BACK + 0.014, 0.050, slot="metal", bev=0.001, seg=1))
    # a blank plate high on the top rail's front face
    p.add("body", c.box(-0.180, 0.180, H - 0.026, H - 0.006, 0.196, 0.202, slot="paper", bev=0.001, seg=1))


def bin_unit(p, cx, y, slot):
    """One hopper bin: sides, back, bottom, a low sloped front and a dark interior seen over the lip."""
    hw = BIN_W / 2
    zb = -0.190                       # the bin's back, near the cabinet back
    # bottom and back, tiled
    p.add("body", c.box(cx - hw, cx + hw, y, y + 0.014, zb, 0.150, slot=slot, bev=0.001, seg=1))
    p.add("body", c.box(cx - hw, cx + hw, y + 0.014, y + 0.190, zb, zb + 0.014, slot=slot, bev=0.001, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((cx + sx * (hw - 0.014), cx + sx * hw))
        p.add("body", c.box(x0, x1, y + 0.014, y + 0.190, zb, 0.150, slot=slot, bev=0.001, seg=1))
    # the sloped front: a panel leaning out at its top, its top edge at the lip height
    front = c.box(cx - hw, cx + hw, y + 0.010, y + 0.150, 0.168, 0.180, slot=slot, bev=0.002, seg=1)
    p.add("body", front.rot("X", 0.42, (cx, y + 0.080, 0.174)))
    # the dark opening just behind and below the lip
    p.add("body", c.box(cx - hw + 0.018, cx + hw - 0.018, y + 0.128, y + 0.136, -0.020, 0.165, slot="plastic",
                        bev=0))
    # the label plate on the sloped front, following its tilt
    label = c.box(cx - 0.075, cx + 0.075, y + 0.055, y + 0.095, 0.181, 0.186, slot="paper", bev=0.0008, seg=1)
    p.add("body", label.rot("X", 0.42, (cx, y + 0.080, 0.174)))
    # a finger scoop: a dark slot low on the front panel
    scoop = c.box(cx - 0.055, cx + 0.055, y + 0.020, y + 0.038, 0.176, 0.180, slot="plastic", bev=0.0008, seg=1)
    p.add("body", scoop.rot("X", 0.42, (cx, y + 0.080, 0.174)))


def fittings(p):
    # loose fittings in three of the bins: bolts, washers and brass-coloured bits (grey slots only)
    spots = ((-0.290, ROWS[3]), (0.0, ROWS[2]), (0.290, ROWS[1]))
    for cx, y in spots:
        for i in range(5):
            x = cx - 0.070 + i * 0.034
            z = 0.060 + 0.020 * ((i * 7) % 3)
            p.add("body", kit.cyl(0.011, y + 0.090, y + 0.118, (x, z), "y", 6, slot="metal", bev=0.0005))
        for i in range(3):
            p.add("body", kit.cyl(0.016, y + 0.092, y + 0.100, (cx - 0.050 + i * 0.050, 0.010), "y", 12,
                                  slot="metal", bev=0))


def parts_bin():
    p = c.Prop("parts_bin", "parts_bin")
    frame(p)
    slots = ("fabric", "plastic", "fabric")
    for ri, y in enumerate(ROWS):
        for ci, cx in enumerate((-0.290, 0.0, 0.290)):
            bin_unit(p, cx, y, slots[(ri + ci) % 3])
    fittings(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"parts_bin": parts_bin}
