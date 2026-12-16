"""The bank of mail boxes (S107 batch 33), not lootable: `mail_boxes`. 1.20 x 1.32 x 0.40 m.

Flat backed against a hall wall on a recessed plinth: a steel cabinet with a wide outgoing-mail flap under the
top cap, a grid of twelve small enamel doors, each with its number plate and knob, two larger parcel doors
below with bar handles, and vent slots in the bottom rail.

The dark backing behind the doors and the doors themselves are tiled to the door grid (one backing tile per
door, centred on it; each door a grid of tiles with the number plate as its own tile): a single backing panel
behind the whole grid is one pair of big triangles, and a door laid on it can be painted over by a whole
triangle of the panel, which shades as a black diagonal across the bank."""
import common as c
from common import kit

W, H, D = 1.20, 1.32, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.160                       # the carcass front; the doors lie on it
DOOR1 = 0.178                      # the front of the small doors
SMALL_X = (-0.405, -0.135, 0.135, 0.405)
SMALL_ROWS = ((0.565, 0.740), (0.765, 0.955), (0.985, 1.175))


def backing(p):
    # dark tiles behind the doors on the doors' own tile grid (every door tile edge, so a tile behind a door
    # tile has the same footprint and centre), filling the gaps in the bank as cells of the same grid
    xs = {-0.540, 0.540}
    for cx in SMALL_X:
        xs.update((cx - 0.125, cx - 0.030, cx + 0.030, cx + 0.125))
    ys = {0.545, 1.200}
    for y0, y1 in SMALL_ROWS:
        py = y1 - 0.034
        ys.update((y0, py - 0.014, py + 0.014, y1))
    xs, ys = sorted(xs), sorted(ys)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], FACE - 0.015, FACE, slot="plastic", bev=0,
                                seg=1))
    xs = {-0.540, 0.540}
    for cx in (-0.272, 0.272):
        xs.update((cx - 0.260, cx - 0.210, cx - 0.035, cx + 0.035, cx + 0.210, cx + 0.260))
    ys = (0.160, 0.240, 0.275, 0.455, 0.480, 0.495)
    xs = sorted(xs)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], FACE - 0.015, FACE, slot="plastic", bev=0,
                                seg=1))
    # the vent rail low down: a tile centred on each vent slot, the slot standing proud of it
    for x0, x1 in ((-0.545, -0.420), (-0.420, -0.180), (-0.180, 0.180), (0.180, 0.420), (0.420, 0.545)):
        p.add("body", c.box(x0, x1, 0.120, 0.160, 0.090, 0.100, slot="metal", bev=0, seg=1))
    for x in (-0.300, 0.0, 0.300):
        p.add("body", c.box(x - 0.120, x + 0.120, 0.132, 0.148, 0.100, 0.104, slot="plastic", bev=0.001, seg=1))


def carcass(p):
    p.add("body", c.box(-0.560, 0.560, 0.0, 0.080, BACK + 0.030, 0.100, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.545, s * HW))
        p.add("body", c.box(x0, x1, 0.080, 1.320, BACK, FACE, slot="metal", bev=0.003))
    p.add("body", c.box(-0.545, 0.545, 1.280, H, BACK, FRONT, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-0.545, 0.545, 0.080, 0.120, BACK, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.545, 0.545, 0.080, 1.280, BACK, BACK + 0.015, slot="metal", bev=0.002, seg=1))
    backing(p)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.545, s * 0.570))
        p.add("body", c.box(x0, x1, 0.120, 1.280, FACE, FACE + 0.018, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.545, 0.545, 1.200, 1.280, FACE, FACE + 0.018, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.545, 0.545, 0.500, 0.545, FACE, FACE + 0.018, slot="metal", bev=0.002, seg=1))
    # the outgoing flap in the top rail, with its slot under it
    p.add("body", c.box(-0.200, 0.200, 1.218, 1.262, FACE + 0.018, FACE + 0.026, slot="enamel", bev=0.003))
    p.add("body", c.box(-0.170, 0.170, 1.206, 1.216, FACE + 0.016, FACE + 0.024, slot="plastic", bev=0.001, seg=1))


def small_door(p, cx, y0, y1):
    # a grid of tiles; the middle tile of the top row is the number plate, standing a touch proud
    py = y1 - 0.034
    xs = (cx - 0.125, cx - 0.030, cx + 0.030, cx + 0.125)
    ys = (y0, py - 0.014, py + 0.014, y1)
    for i in range(3):
        for j in range(3):
            plate = i == 1 and j == 2
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], FACE, DOOR1 + 0.003 if plate else DOOR1,
                                slot="plastic" if plate else "enamel", bev=0, seg=1))
    p.add("body", kit.cyl(0.008, DOOR1, DOOR1 + 0.010, (cx + 0.092, (y0 + y1) / 2), "z", 10, slot="metal",
                          bev=0.0005))


def parcel_door(p, cx):
    # a framed door as one grid of tiles: metal frame round the edge, enamel field, the plate tile proud
    xs = (cx - 0.260, cx - 0.210, cx - 0.035, cx + 0.035, cx + 0.210, cx + 0.260)
    ys = (0.240, 0.275, 0.455, 0.480, 0.495)
    for i in range(5):
        for j in range(4):
            plate = i == 2 and j == 2
            frame = i in (0, 4) or j in (0, 3)
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], FACE,
                                DOOR1 + 0.003 if (plate or frame) else DOOR1,
                                slot="plastic" if plate else ("metal" if frame else "enamel"), bev=0, seg=1))
    # the bar handle on two standoffs
    for hx in (cx - 0.090, cx + 0.090):
        p.add("body", kit.cyl(0.007, DOOR1, DOOR1 + 0.012, (hx, 0.425), "z", 10, slot="metal", bev=0.0005))
    p.add("body", kit.cyl(0.009, cx - 0.110, cx + 0.110, (0.425, DOOR1 + 0.012), "x", 12, slot="metal",
                          bev=0.001))


def mail_boxes():
    p = c.Prop("mail_boxes", "mail_boxes")
    carcass(p)
    for cx in SMALL_X:
        for y0, y1 in SMALL_ROWS:
            small_door(p, cx, y0, y1)
    for cx in (-0.272, 0.272):
        parcel_door(p, cx)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"mail_boxes": mail_boxes}
