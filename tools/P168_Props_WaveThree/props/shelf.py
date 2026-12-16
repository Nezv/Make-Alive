"""The bookshelf (S107), lootable: `shelf_full` and `shelf_empty`. 0.90 x 1.90 x 0.30 m, five compartments.

The unit: a recessed toe board, sides with rounded front edges and pin holes, a boarded back, four shelves with a
lipped front on pins, a small cornice. What is in it: hardbacks (cloth or leatherette over a page block, rounded
spine with raised bands or a label), paperbacks, lever-arch binders, card boxes with lids. The arrangement is drawn
from a fixed seed, so every build is the same. The looted one keeps two books."""
import math
import random

import common as c
from common import kit

W, H, D = 0.90, 1.90, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SIDE_O, SIDE_I = 0.440, 0.418
SIDE_FRONT = 0.140
FLOORS = (0.112, 0.462, 0.812, 1.162, 1.512)   # what things stand on, bottom to top
SHELF_T = 0.022
TOP = 1.840                                    # underside of the top board


def unit(p):
    p.add("body", c.box(-SIDE_I, SIDE_I, 0.0, 0.090, 0.098, 0.116))                       # toe board
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        top = [(x0, BACK), (x1, BACK), (x1, SIDE_FRONT, 0.007), (x0, SIDE_FRONT, 0.007)]
        p.add("body", kit.plan(top, 0.0, TOP + 0.022, slot="wood", bev=0.0015, seg=1))
        for z in (-0.105, 0.095):
            y = 0.19
            while y < 1.76:
                p.add("body", c.disc((s * (SIDE_I - 0.0003), y, z), "-x" if s > 0 else "+x", 0.003))
                y += 0.050
    p.add("body", c.box(-SIDE_I, SIDE_I, 0.090, FLOORS[0], BACK + 0.007, SIDE_FRONT - 0.002))  # bottom board
    p.add("body", c.box(-SIDE_I, SIDE_I, TOP, TOP + 0.022, BACK + 0.007, SIDE_FRONT - 0.002))  # top board
    n = 6
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, 0.090, TOP + 0.022, BACK, BACK + 0.007, bev=0.002, seg=1))
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.012, TOP + 0.022), (0.012, 1.866), (0.008, 1.869), (0.006, 1.878),
                                                (0.001, 1.884), (0.0, 1.888), (0.0, 1.897), (0.003, H)]))
    for i, floor in enumerate(FLOORS[1:]):
        name = f"shelf_{i + 1}"
        y1, y0 = floor, floor - SHELF_T
        prof = [(BACK + 0.007, y0), (0.126, y0), (0.126, y0 - 0.006, 0.002), (0.139, y0 - 0.006, 0.005),
                (0.139, y1, 0.005), (BACK + 0.007, y1)]
        p.add(name, kit.prism(prof, -SIDE_I + 0.001, SIDE_I - 0.001, slot="wood", bev=0.0007, seg=1))
        for s in (-1, 1):
            for z in (-0.105, 0.095):
                x0, x1 = sorted((s * (SIDE_I - 0.011), s * SIDE_I))
                p.add(name, kit.cyl(0.0032, x0, x1, (y0 - 0.0032, z), "x", 8, slot="metal", bev=0))


# ------------------------------------------------------------------ books

def _spine(t, bulge, front, off=0.0, n=4):
    """Points across a rounded spine, left to right: (x, z)."""
    out = []
    for i in range(n + 1):
        a = -1 + 2 * i / n
        out.append((a * (t / 2 + off * abs(a)), front - bulge * a * a + off))
    return out


def book(t, h, w, kind, trim):
    """A book standing on y 0, spine out at z 0, the back edge at -w, t thick about x 0. Returns its pieces."""
    bt = 0.0018 if kind == "paper" else 0.0032          # board thickness
    bulge = min(0.006, t * 0.18) if kind != "paper" else 0.0012
    over = 0.0006 if kind == "paper" else 0.0030         # how far the boards stand past the pages
    outer = [(-t / 2, -w)] + _spine(t, bulge, 0.0) + [(t / 2, -w)]
    inner = [(t / 2 - bt, -w), (t / 2 - bt, -bulge - 0.003), (0.0, -0.003), (-t / 2 + bt, -bulge - 0.003),
             (-t / 2 + bt, -w)]
    cover = {"cloth": "fabric", "leather": "plastic", "paper": "paper", "board": "wood"}[kind]
    out = [kit.plan(outer + inner, 0.0, h, slot=cover, bev=0)]
    out.append(c.box(-t / 2 + bt, t / 2 - bt, over, h - over, -w + over, -bulge - 0.002, slot="paper", bev=0))
    trim_slot = "paper" if cover in ("plastic", "wood") else "plastic"

    def strip(y0, y1, lift, slot, narrow=1.0):
        face = _spine(t * narrow, bulge * narrow * narrow, 0.0, lift)
        back = [(x, z - lift - 0.0006) for x, z in reversed(face)]
        out.append(kit.plan(face + back, y0, y1, slot=slot, bev=0))

    if trim == "bands":                                  # raised cords across the spine
        for u in (0.16, 0.74, 0.84):
            strip(h * u, h * u + 0.006, 0.0014, cover)
    elif trim == "label":
        strip(h * 0.62, h * 0.82, 0.0006, trim_slot, 0.86)
    elif trim == "lines":
        strip(h * 0.09, h * 0.09 + 0.004, 0.0004, trim_slot)
        strip(h * 0.86, h * 0.86 + 0.012, 0.0004, trim_slot)
    return out


def stand(pieces, x, y, z):
    for q in pieces:
        q.move(x, y, z)
    return pieces


def lean(pieces, t, x_left, y, z, angle):
    """Tips a standing book over to the left about its lower left edge, which sits at x_left."""
    stand(pieces, x_left + t / 2, y, z)
    for q in pieces:
        q.rot("Z", angle, (x_left, y, z))
    return pieces


def lie(pieces, t, h, x_mid, y, z, yaw=0.0):
    """Lays a book flat, its spine still out, centred on x_mid."""
    for q in pieces:
        q.rot("Z", math.pi / 2, (0.0, 0.0, 0.0))        # height now runs to -x, thickness along y
        q.move(x_mid + h / 2, y + t / 2, z)
        if yaw:
            q.rot("Y", yaw, (x_mid, y, z - 0.08))
    return pieces


def row(p, rng, x, x_end, floor, h_range=(0.19, 0.285)):
    """Books side by side from x until x_end. Returns (the right face of the last one, its height)."""
    last = (x, 0.0)
    run_h = None
    run = 0
    while True:
        t = rng.choice((0.017, 0.021, 0.026, 0.030, 0.036, 0.043))
        if x + t > x_end:
            return last
        if run == 0:
            run = rng.choice((1, 1, 1, 2, 3, 4))          # sets of volumes now and then
            run_h = rng.uniform(*h_range)
            run_look = (rng.choice(("cloth", "cloth", "leather", "paper", "paper", "board")),
                        rng.choice(("bands", "label", "label", "lines", "lines", "")),
                        rng.uniform(0.140, 0.200))
        run -= 1
        kind, trim, w = run_look
        if kind == "paper" and trim == "bands":
            trim = "lines"
        h = min(run_h + rng.uniform(-0.002, 0.002), 0.315)
        p.add("books", *stand(book(t, h, w, kind, trim), x + t / 2, floor, 0.112 - rng.uniform(0.0, 0.022)))
        last = (x + t, h)
        x += t + rng.uniform(0.0006, 0.0018)


def leaning(p, floor, support_x, support_h, t, h, w, kind, trim, angle):
    """A book leaning left onto whatever ends at support_x and is support_h tall."""
    x_left = support_x + min(support_h * math.tan(angle), h * math.sin(angle)) + 0.0008
    p.add("books", *lean(book(t, h, w, kind, trim), t, x_left, floor, 0.100, angle))
    return x_left + t / math.cos(angle)


def stack(p, rng, x_mid, floor, sizes):
    """Books lying flat on each other, biggest first."""
    y = floor
    for t, h, w, kind, trim in sizes:
        p.add("books", *lie(book(t, h, w, kind, trim), t, h, x_mid + rng.uniform(-0.008, 0.008), y,
                            0.105 - rng.uniform(0.0, 0.012), rng.uniform(-0.05, 0.05)))
        y += t + 0.0004
    return y


# ------------------------------------------------------------------ binders and boxes

def binder(p, x, floor, t=0.072, h=0.315, d=0.250, tip=0.0):
    """A lever-arch binder standing, spine out: two boards, a spine, a label in its holder, a finger ring."""
    zf, zb = 0.112, 0.112 - d
    bt = 0.0035
    got = []
    top = [(x, zb), (x + bt, zb), (x + bt, zf - bt), (x + t - bt, zf - bt), (x + t - bt, zb), (x + t, zb),
           (x + t, zf, 0.006), (x, zf, 0.006)]
    got.append(kit.plan(top, floor, floor + h, slot="plastic", bev=0.0008, seg=1))
    got.append(c.box(x + bt + 0.003, x + t - bt - 0.003, floor + 0.006, floor + h - 0.012, zb + 0.008, zf - 0.012,
                     slot="paper", bev=0.001, seg=1))
    mx = x + t / 2
    lw = t * 0.36
    got.append(c.box(mx - lw, mx + lw, floor + h * 0.52, floor + h * 0.86, zf - 0.0004, zf + 0.0006, slot="paper", bev=0))
    got.append(c.frame_loft(mx - lw - 0.003, mx + lw + 0.003, floor + h * 0.52 - 0.003, floor + h * 0.86 + 0.003,
                            [(0.0, zf), (0.001, zf + 0.0018), (0.004, zf + 0.0012), (0.004, zf)], slot="plastic"))
    got.append(kit.lathe([(zf - 0.001, 0.0135), (zf + 0.0022, 0.0130), (zf + 0.0022, 0.0095), (zf - 0.001, 0.0090)],
                         (mx, floor + h * 0.22, 0), "z", 14, closed=True, slot="metal", bev=0))
    got.append(c.disc((mx, floor + h * 0.22, zf + 0.0002), "+z", 0.0095, 12, slot="plastic"))
    if tip:
        for q in got:
            q.rot("Z", tip, (x, floor, 0))
    p.add("binders", *got)


def card_box(p, x, floor, w, h, d, yaw=0.0):
    """A card storage box: a body, a lid with a skirt, a hand slot, a label frame."""
    zf = 0.122
    zb = zf - d
    mx = x + w / 2
    got = [c.box(x + 0.004, x + w - 0.004, floor, floor + h - 0.012, zb + 0.004, zf - 0.004, slot="paper", bev=0.0025),
           c.box(x, x + w, floor + h - 0.045, floor + h, zb, zf, slot="paper", bev=0.003)]
    ly = floor + h * 0.36
    got.append(c.box(mx - 0.040, mx + 0.040, ly - 0.020, ly + 0.020, zf - 0.0045, zf - 0.0030, slot="wood", bev=0))
    got.append(c.frame_loft(mx - 0.045, mx + 0.045, ly - 0.025, ly + 0.025,
                            [(0.0, zf - 0.004), (0.001, zf - 0.0015), (0.006, zf - 0.0020), (0.006, zf - 0.004)],
                            slot="metal"))
    hy = floor + h - 0.074
    got.append(kit.section(kit.rrect(0.062, 0.018, 0.009, mx, hy), zf - 0.0055, zf - 0.0034, slot="plastic", bev=0))
    if yaw:
        for q in got:
            q.rot("Y", yaw, (mx, floor, (zf + zb) / 2))
    p.add("boxes", *got)


# ------------------------------------------------------------------ the two states

L, R = -SIDE_I + 0.002, SIDE_I - 0.002


def full(p):
    rng = random.Random(1070)
    f0, f1, f2, f3, f4 = FLOORS
    # bottom: two boxes and a pair of binders
    card_box(p, L + 0.012, f0, 0.285, 0.215, 0.235, 0.035)
    card_box(p, L + 0.318, f0, 0.255, 0.190, 0.225, -0.025)
    binder(p, 0.205, f0)
    binder(p, 0.2795, f0)
    end, hh = row(p, rng, 0.356, R, f0, (0.22, 0.27))
    # second: binders, then books, one leaning on them
    x = L + 0.004
    for _ in range(3):
        binder(p, x, f1)
        x += 0.0735
    end, hh = row(p, rng, x + 0.004, 0.18, f1)
    leaning(p, f1, end, hh, 0.028, 0.232, 0.165, "cloth", "label", math.radians(17))
    row(p, rng, 0.292, R, f1, (0.20, 0.25))
    # middle: a full row, a gap with a tipped book near its end
    end, hh = row(p, rng, L, 0.245, f2, (0.21, 0.30))
    leaning(p, f2, end, hh, 0.034, 0.255, 0.180, "leather", "bands", math.radians(20))
    # fourth: a flat stack with one on top, then a short row
    top = stack(p, rng, L + 0.140, f3, [(0.046, 0.262, 0.185, "cloth", "lines"),
                                       (0.034, 0.240, 0.172, "leather", "label"),
                                       (0.027, 0.222, 0.160, "paper", "lines"),
                                       (0.031, 0.205, 0.150, "board", "label")])
    p.add("books", *lie(book(0.018, 0.175, 0.125, "paper", "lines"), 0.018, 0.175, L + 0.128, top, 0.088, 0.22))
    row(p, rng, L + 0.300, R, f3, (0.19, 0.28))
    # top: a few books, a small box, two leaning
    end, hh = row(p, rng, L, -0.150, f4, (0.20, 0.26))
    next_x = leaning(p, f4, end, hh, 0.022, 0.222, 0.150, "paper", "lines", math.radians(13))
    leaning(p, f4, next_x, 0.0, 0.030, 0.245, 0.165, "cloth", "bands", math.radians(13))
    card_box(p, 0.045, f4, 0.200, 0.150, 0.210, 0.06)
    row(p, rng, 0.268, R, f4, (0.20, 0.255))


def looted(p):
    """What is left: one book fallen against the side, one flat on the bottom."""
    angle = math.radians(27)
    t, h = 0.034, 0.255
    leaning(p, FLOORS[2], -SIDE_I, 2.0, t, h, 0.180, "leather", "bands", angle)
    p.add("books", *lie(book(0.027, 0.222, 0.160, "paper", "lines"), 0.027, 0.222, 0.19, FLOORS[0], 0.075, -0.35))


def shelf(state):
    other = {"full": "empty", "empty": "full"}[state]
    # the catalogue's words for the two states are closed (something inside) and open (looted)
    p = c.Prop(f"shelf_{state}", "shelf", {"full": "closed", "empty": "open"}[state], f"shelf_{other}", lootable=True)
    unit(p)
    (full if state == "full" else looted)(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.17, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shelf_full": lambda: shelf("full"), "shelf_empty": lambda: shelf("empty")}
