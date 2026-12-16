"""The shelf price tag (S107 batch 54), not lootable: `price_tag`. 0.30 x 0.15 x 0.035 m.

A shelf-edge price ticket hung from its rail: a metal ticket rail along the top, two spring clips over it, a
dark plastic holder frame, and a pale paper card inside with ruled price lines and a dark price block (no
numbers or text). The origin is at the card's own bottom edge, flat backed, so the room hangs it on a shelf
edge. The card is three tiles across by two down, and every line on it is split on those tile edges, so no
wide face spans a print change."""
import common as c
from common import kit

W, H, D = 0.30, 0.15, 0.035
HW, BACK, FRONT = W / 2, -D / 2, D / 2
COLS = (-0.140, -0.047, 0.047, 0.140)     # the card's tile columns
ROWS = (0.010, 0.065, 0.120)              # and its tile rows


def rail_and_clips(p):
    # the ticket rail the tag hangs from, full width, along the top
    p.add("body", c.box(-HW, HW, 0.118, 0.150, BACK, 0.002, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, 0.118, 0.126, 0.002, 0.008, slot="metal", bev=0.001, seg=1))
    # two spring clips over the rail: a bridge on top, jaws down front and back
    for x in (-0.095, 0.095):
        p.add("body", c.box(x - 0.020, x + 0.020, 0.146, 0.150, BACK + 0.002, 0.007, slot="plastic", bev=0.001,
                            seg=1))
        p.add("body", c.box(x - 0.020, x + 0.020, 0.118, 0.146, 0.003, 0.007, slot="plastic", bev=0.001, seg=1))
        p.add("body", c.box(x - 0.020, x + 0.020, 0.120, 0.150, BACK, BACK + 0.004, slot="plastic", bev=0.001,
                            seg=1))
    # rail end caps
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.144, s * HW))
        p.add("body", c.box(x0, x1, 0.118, 0.150, -0.006, 0.008, slot="plastic", bev=0.001, seg=1))


def card(p):
    # the holder's back panel, tiled on the card grid, and the paper card tiled the same way in front of it
    for i in range(3):
        for j in range(2):
            p.add("body", c.box(COLS[i], COLS[i + 1], ROWS[j], ROWS[j + 1], BACK, -0.011, slot="plastic", bev=0,
                                seg=1))
            p.add("body", c.box(COLS[i], COLS[i + 1], ROWS[j], ROWS[j + 1], -0.011, -0.006, slot="paper", bev=0,
                                seg=1))
    # the holder frame round the card: side strips, a bottom lip and a top strip under the rail
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.140, s * 0.148))
        p.add("body", c.box(x0, x1, 0.010, 0.124, BACK, -0.002, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.148, 0.148, 0.0, 0.010, BACK, -0.002, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.148, 0.148, 0.118, 0.126, BACK, -0.002, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.140, 0.140, 0.002, 0.010, -0.002, 0.002, slot="plastic", bev=0.001, seg=1))
    # two ruled lines on the left of the card, each split where it crosses a tile edge
    for y0 in (0.082, 0.056):
        for a, b in ((-0.122, -0.047), (-0.047, 0.016)):
            p.add("body", c.box(a, b, y0, y0 + 0.008, -0.006, -0.004, slot="fabric", bev=0, seg=1))
    for y0 in (0.030,):
        for a, b in ((-0.122, -0.047), (-0.047, -0.010)):
            p.add("body", c.box(a, b, y0, y0 + 0.006, -0.006, -0.004, slot="fabric", bev=0, seg=1))
    # the dark price block on the right, with three pale bars standing for the digits (no figures)
    p.add("body", c.box(0.056, 0.128, 0.038, 0.104, -0.006, -0.0035, slot="plastic", bev=0.0008, seg=1))
    for i in range(3):
        x = 0.066 + i * 0.022
        p.add("body", c.box(x, x + 0.013, 0.058, 0.084, -0.0035, -0.0022, slot="paper", bev=0, seg=1))
    p.add("body", c.box(0.056, 0.128, 0.042, 0.048, -0.0035, -0.0022, slot="paper", bev=0, seg=1))
    # two tiny screws through the holder's bottom lip
    for x in (-0.120, 0.120):
        p.add("body", kit.cyl(0.004, -0.002, 0.0005, (x, 0.006), "z", 10, slot="metal", bev=0))


def price_tag():
    p = c.Prop("price_tag", "price_tag")
    rail_and_clips(p)
    card(p)
    p.anchors["front"] = (0.0, 0.07, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.07, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"price_tag": price_tag}
