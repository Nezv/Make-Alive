"""The heavy family (P202c): fire engine, city bus and 6x6 military cargo truck, each intact / crashed / burned, LOD0-2,
on P202a's kit (Builder, wheels, bumpers, panels, states, hulls, export).

The fire engine follows reference 6 (a cab-forward pumper: crew cab, a recessed pump panel, locker body, ladder and
suction hose on top, a wide steel bumper). The bus and the truck have no reference picture: their proportions are the
era's (an 80s 40-ft transit bus; an 80s 5-ton 6x6 cargo truck) and the same slab-sided, chamfered style.

Every body is a few slab shells: a closed section (flat underside, chamfered bottom edge, flat sides with the window line,
chamfered roof edge) lofted along y through stations at every window, door and arch edge; wheel wells cut into the
section like the vans'; the front and rear caps are cut into horizontal bands (and columns where a windscreen or a rear
window is) so no face has a T-junction with its neighbours. Window and door openings get rubber jambs 4 cm deep at LOD0,
the cabins a lining (door cards, headliner, back wall) so nothing reads as paper through the glass.
Liveries, shut lines, the pump panel and the locker frames are in the trim atlas (atlas_heavy.py), not in the mesh.
"""
import math

import kit
from kit import BODY, DOOR, INTERIOR, WHEEL, Builder
from atlas_heavy import FIRE, BUS

FAMILY = "heavy"
MODELS = ("firetruck", "bus", "military_truck")
LIVERY = {"firetruck": "fire", "bus": "bus", "military_truck": "military"}
PAINT = {"firetruck": "FireRed", "bus": "BusCream", "military_truck": "OliveDrab"}
BUDGET = {"lod0": 5000, "lod1": 1800, "lod2": 500, "states_extra": 0.10, "interior": 600}
JAMB = 0.04

# Reference ratios. Fire engine: read off reference 6 with the wheel as the yardstick (the side's foreshortening from the
# wheel ellipses, 0.74 at the front wheel and 0.55 at the rear one, interpolated along the side): front overhang 1.44 D
# (bumper 0.30 D), wheelbase 3.65 D, rear overhang 1.92 D, cab 2.35 D long, cab roof 2.49 D and the lockers 0.75 D below
# it, the window band 0.62 D, the body's lower edge 0.64 D above the ground. Bus and truck: the era's figures.
REFERENCE = {
    "firetruck": {"length_over_height": 2.64, "wheelbase_over_length": 0.521, "front_overhang_over_length": 0.205,
                  "rear_overhang_over_length": 0.274, "wheel_dia_over_length": 0.143, "glass_height_over_height": 0.232,
                  "body_bottom_over_height": 0.240, "cab_over_length": 0.335, "locker_top_over_height": 0.654},
    "bus": {"length_over_width": 4.71, "length_over_height": 3.87, "wheelbase_over_length": 0.583,
            "front_overhang_over_length": 0.179, "rear_overhang_over_length": 0.238, "wheel_dia_over_length": 0.083,
            "glass_height_over_height": 0.361, "body_bottom_over_height": 0.103},
    "military_truck": {"length_over_width": 3.00, "length_over_height": 2.50, "wheel_dia_over_length": 0.147,
                       "front_overhang_over_length": 0.151, "rear_overhang_over_length": 0.153,
                       "tandem_over_length": 0.187, "hood_over_length": 0.327, "canopy_over_length": 0.415},
}


class Spec:
    pass


def _spec(model):
    s = Spec()
    s.model = model
    if model == "firetruck":
        f = FIRE
        s.R, s.TW, s.RIM = 0.62, 0.34, 0.36
        s.BUMP_F, s.BUMP_R = 4.35, -4.35
        s.AXLE_F, s.AXLES_R = 2.56, [-1.97]
        s.HW = 1.25
        s.TRACK = s.HW - s.TW / 2 - 0.03
        s.DUAL = True
        s.ZB = f["zb"]
        s.CAB_F, s.CAB_R, s.CAB_TOP = f["cab_f"], f["cab_r"], 3.02
        s.BELT, s.WTOP, s.BAND = f["belt"], f["wtop"], f["band"]
        s.BODY_TOP, s.PUMP_R, s.L_REAR = f["body_top"], f["pump_r"], f["rear"]
        s.DOOR = (f["door"][0], f["door"][1])
        s.A = 0.80
        s.H = 3.25
        s.L_FRONT = s.CAB_F
    elif model == "bus":
        s.R, s.TW, s.RIM = 0.50, 0.30, 0.30
        s.BUMP_F, s.BUMP_R = 6.0, -6.0
        s.L_FRONT, s.L_REAR = 5.84, -5.85
        s.AXLE_F, s.AXLES_R = 3.85, [-3.15]
        s.HW = 1.275
        s.TRACK = s.HW - s.TW / 2 - 0.04
        s.DUAL = True
        s.ZB, s.ZT = BUS["zb"], 2.95
        s.WS_BOT, s.BELT, s.WTOP, s.RW_BOT = 1.02, 1.30, 2.42, 1.90
        s.A = 0.66
        s.H = 3.10
        s.DOOR_F = (5.72, 4.70)
        s.DOOR_R = BUS["door_r"]
        # window y edges (front, back): the driver's / the front door's, then eight passenger windows
        s.WINDOWS = [s.DOOR_F] + [(4.56 - j * 1.245, 4.56 - j * 1.245 - 1.115) for j in range(8)]
        s.FLOOR = 0.72
        s.L_FRONT_CAP = s.L_FRONT
    else:  # military_truck
        s.R, s.TW, s.RIM = 0.55, 0.36, 0.34
        s.BUMP_F, s.BUMP_R = 3.75, -3.75
        s.AXLE_F, s.AXLES_R = 2.62, [-1.20, -2.60]
        s.HW = 1.25
        s.TRACK = 0.98
        s.DUAL = False
        s.HOOD = (3.52, 1.30, 0.60, 1.00, 1.80)       # front y, rear y, half width, bottom z, top z
        s.CAB = (1.30, -0.40, 1.12, 1.05, 2.68)
        s.BELT, s.WTOP = 1.92, 2.50
        s.DOOR = (1.18, 0.12)
        s.BED = (-0.52, -3.62, 1.25, 1.42, 1.95)       # front y, rear y, bottom z, floor z, board top z
        s.CANOPY_TOP = 2.98
        s.FLAP = 2.45
        s.BOWS = [-0.52, -1.30, -2.08, -2.86, -3.62]
        s.H = 3.00
        s.L_FRONT = s.HOOD[0]
    return s


SPECS = {m: _spec(m) for m in MODELS}
BODY_SIZE = {"firetruck": {"length": 8.70, "width": 2.50, "height": 3.25},
             "bus": {"length": 12.0, "width": 2.55, "height": 3.10},
             "military_truck": {"length": 7.50, "width": 2.50, "height": 3.00}}


# ------------------------------------------------------------------ faces

def quad(b, pts, slot, part, mode, out=None):
    """A face from up to n corners, repeated corners dropped (a zero-length band between two rings at one y)."""
    clean = []
    for p in pts:
        if not clean or sum((p[j] - clean[-1][j]) ** 2 for j in range(3)) > 1e-10:
            clean.append(p)
    if len(clean) > 2 and sum((clean[0][j] - clean[-1][j]) ** 2 for j in range(3)) < 1e-10:
        clean.pop()
    if len(clean) < 3:
        return None
    return b.face(clean, slot, part, mode, out=out)


def box(b, x0, x1, y0, y1, z0, z1, slot, mode, part=BODY, skip=()):
    return b.box(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1), slot, part, mode, skip=skip)


def cyl_x(b, x0, x1, y, z, r, n, slot, mode, cap_mode=None, part=BODY):
    """A low-sided cylinder along x (hose reel)."""
    rings = []
    for x in (x0, x1):
        rings.append([(x, y + math.cos(2 * math.pi * k / n + math.pi / n) * r, z + math.sin(2 * math.pi * k / n + math.pi / n) * r)
                      for k in range(n)])
    for k in range(n):
        j = (k + 1) % n
        a, c = rings[0], rings[1]
        mid = ((a[k][1] + a[j][1]) / 2 - y, (a[k][2] + a[j][2]) / 2 - z)
        quad(b, [a[k], a[j], c[j], c[k]], slot, part, mode, out=(0, mid[0], mid[1]))
    cm = cap_mode if cap_mode is not None else mode
    b.face(rings[0], slot, part, cm, out=(-1, 0, 0))
    b.face(rings[1], slot, part, cm, out=(1, 0, 0))


def cyl_y(b, y0, y1, x, z, r, n, slot, mode, cap_mode=None, part=BODY, caps=True):
    rings = []
    for y in (y0, y1):
        rings.append([(x + math.cos(2 * math.pi * k / n + math.pi / n) * r, y, z + math.sin(2 * math.pi * k / n + math.pi / n) * r)
                      for k in range(n)])
    for k in range(n):
        j = (k + 1) % n
        a, c = rings[0], rings[1]
        mid = ((a[k][0] + a[j][0]) / 2 - x, (a[k][2] + a[j][2]) / 2 - z)
        quad(b, [a[k], a[j], c[j], c[k]], slot, part, mode, out=(mid[0], 0, mid[1]))
    if caps:
        cm = cap_mode if cap_mode is not None else mode
        b.face(rings[0], slot, part, cm, out=(0, -1, 0) if y0 < y1 else (0, 1, 0))
        b.face(rings[1], slot, part, cm, out=(0, 1, 0) if y0 < y1 else (0, -1, 0))


# ------------------------------------------------------------------ sections

def arch_profile(ax, A, lod, zb, R):
    W = 2 * R + 0.12
    if lod == 0:
        prof = [(A, zb), (0.96 * A, zb + 0.02), (0.76 * A, 0.80 * W), (0.36 * A, W), (-0.40 * A, W), (-0.84 * A, 0.80 * W),
                (-0.96 * A, zb + 0.02), (-A, zb)]
    else:
        prof = [(A, zb), (0.76 * A, 0.80 * W), (0.36 * A, W), (-0.40 * A, W), (-0.84 * A, 0.80 * W), (-A, zb)]
    return [(ax + d, max(w, zb)) for d, w in prof]


def well_at(y, arches, lod, zb):
    """-> (well height, the well's inner wall x) at y, or None outside every arch."""
    if lod == 2:
        return None
    for ax, A, R, p0x in arches:
        if abs(y - ax) < A - 1e-6:
            prof = arch_profile(ax, A, lod, zb, R)
            for (ya, wa), (yb, wb) in zip(prof, prof[1:]):
                if yb - 1e-9 <= y <= ya + 1e-9:
                    return wa + (wb - wa) * (ya - y) / max(ya - yb, 1e-9), p0x
    return None


def section(h, zb, zt, levels, lod, cb=0.06, ct=0.10, well=None, p0x=None, inset=0.0):
    """The closed section at one station, counter-clockwise seen from the front (x right, z up): the left roof edge, down
    the left side, across the flat underside, up the right side. The same point count at every station of a shell (wells
    and insets move points, they never add or drop one)."""
    h = h - inset
    zt = zt - inset
    p0 = p0x if p0x is not None else 0.5 * h
    if lod == 2:
        right = [(p0, zb), (h, zb)] + [(h, z) for z in levels] + [(h, zt)]
    else:
        if well is not None:
            wz, wx = well
            bot = [(wx, zb), (wx, wz), (h, wz)]
        else:
            bot = [(p0, zb), (h - cb, zb), (h, zb + cb)] if lod == 0 else [(p0, zb), (h, zb), (h, zb)]
        lo = bot[-1][1]
        right = bot + [(h, max(z, lo)) for z in levels] + [(h, zt - ct), (h - ct, zt)]
    left = [(-x, z) for x, z in reversed(right)]
    return left + right


def stations(ends, extra, arches, lod, zb, chamfer=0.07):
    """Station ys, front to rear: the two ends (with a station 7 cm inside each, the chamfer), the arch profiles, extra."""
    yf, yr = ends
    ys = {round(yf, 4), round(yr, 4)}
    if lod < 2 and chamfer:
        ys |= {round(yf - chamfer, 4), round(yr + chamfer, 4)}
    for ax, A, R, _ in arches:
        if lod < 2:
            ys |= {round(y, 4) for y, _ in arch_profile(ax, A, lod, zb, R)}
    ys |= {round(y, 4) for y in extra}
    return sorted((y for y in ys if yr - 1e-6 <= y <= yf + 1e-6), reverse=True)


class Shell:
    """A lofted slab: stations ys, a section per station, faces classified (underside, well, side, roof)."""

    def __init__(self, b, ys, rings, h, p0max):
        self.b, self.ys, self.rings, self.h, self.p0max = b, ys, rings, h, p0max


def shell(b, ys, ring_at, h, *, windows=(), side_mode=0, roof_mode=None, under_mode=None, door=None, p0max=0.0,
          glass_slot="glass", skip_side=None):
    """windows: [(y_front, y_back, z_low, z_high, side (-1, 1, 0 both), kind 'glass' | 'open' | 'dark')].
    door: (y_front, y_back, z_low, z_high, side) -> those side faces are the door's part (swung ajar when intact)."""
    plain = b.mode("solid", "plain_paint")
    roof_mode = plain if roof_mode is None else roof_mode
    under_mode = plain if under_mode is None else under_mode
    rings = [ring_at(y) for y in ys]
    n = len(rings[0])
    for k in range(len(ys) - 1):
        ya, yc = ys[k], ys[k + 1]
        ym = (ya + yc) / 2
        A, C = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            dx, dz = A[j][0] - A[i][0], A[j][1] - A[i][1]
            if abs(dx) + abs(dz) < 1e-9:
                dx, dz = C[j][0] - C[i][0], C[j][1] - C[i][1]
            if abs(dx) + abs(dz) < 1e-9:
                continue
            ln = math.hypot(dx, dz)
            nx, nz = dz / ln, -dx / ln
            xm = (A[i][0] + A[j][0] + C[i][0] + C[j][0]) / 4
            zm = (A[i][1] + A[j][1] + C[i][1] + C[j][1]) / 4
            pts = [(A[i][0], ya, A[i][1]), (A[j][0], ya, A[j][1]), (C[j][0], yc, C[j][1]), (C[i][0], yc, C[i][1])]
            slot, part, mode = "paint", BODY, side_mode
            if nz > 0.75:
                mode = roof_mode
            elif nz < -0.75 or (abs(xm) <= p0max + 1e-3 and abs(nx) > abs(nz)):
                mode = under_mode
            else:
                sx = 1 if nx > 0 else -1
                if skip_side and skip_side(ym, zm, sx):
                    continue
                for (wy0, wy1, wz0, wz1, wside, kind) in windows:
                    if wy1 < ym < wy0 and wz0 < zm < wz1 and wside in (0, sx):
                        if kind == "open":
                            slot = None
                        elif kind == "dark":
                            mode = b.mode("solid", "glass_dark")
                        else:
                            slot = glass_slot
                        break
                if slot is None:
                    continue
                if door and door[1] < ym < door[0] and door[2] < zm < door[3] and sx == door[4] and b.lod == 0:
                    part = DOOR
            quad(b, pts, slot, part, mode, out=(nx, 0, nz))
    return rings


def _xr(ring, z):
    """The section's outer half width at height z (the right half's chain)."""
    best = None
    n = len(ring)
    for i in range(n):
        (xa, za), (xb, zb) = ring[i], ring[(i + 1) % n]
        if xa < -1e-9 or xb < -1e-9:
            continue
        lo, hi = min(za, zb), max(za, zb)
        if lo - 1e-7 <= z <= hi + 1e-7:
            x = xa if abs(zb - za) < 1e-9 else xa + (xb - xa) * (z - za) / (zb - za)
            if abs(zb - za) < 1e-9:
                x = max(xa, xb)
            best = x if best is None else max(best, x)
    return best


def cap(b, ring, y, facing, holes=(), mode_at=None, glass_slot="glass", part=BODY, jambs=True):
    """The end face of a shell at y, looking along facing (+1 front, -1 rear), cut into horizontal bands at the section's
    levels; the bands between the lowest and the highest are cut into columns at the holes' edges (the lowest and highest
    carry those points on their edges). holes: [(x0, x1, z0, z1, kind)]; mode_at(xm, zm) -> a paint mode or None."""
    plain = b.mode("solid", "plain_paint")
    levels = sorted({round(z, 5) for x, z in ring})
    nb = len(levels) - 1
    xs = sorted({round(v, 5) for x0, x1, _, _, _ in holes for v in (x0, x1)})
    bottom_pts = sorted({round(x, 5) for x, z in ring if abs(z - levels[0]) < 1e-6})
    top_pts = sorted({round(x, 5) for x, z in ring if abs(z - levels[-1]) < 1e-6})

    def split(k):
        return 0 < k < nb - 1 and xs

    def edge(k, z, which):
        """Points along the band k's bottom (which=0) or top (1) edge at z, left to right."""
        r = _xr(ring, z)
        pts = {-round(r, 5), round(r, 5)}
        if which == 0 and k == 0:
            pts |= set(bottom_pts)
        if which == 1 and k == nb - 1:
            pts |= set(top_pts)
        nbr = k - 1 if which == 0 else k + 1
        if split(k) or (0 <= nbr < nb and split(nbr)):
            pts |= {x for x in xs if -r < x < r}
        return sorted(pts)

    for k in range(nb):
        za, zc = levels[k], levels[k + 1]
        bot, top = edge(k, za, 0), edge(k, zc, 1)
        if split(k):
            cols = sorted(set([bot[0]] + [x for x in xs if bot[0] < x < bot[-1]] + [bot[-1]]))
            colt = sorted(set([top[0]] + [x for x in xs if top[0] < x < top[-1]] + [top[-1]]))
            if len(cols) != len(colt):
                cols, colt = [bot[0], bot[-1]], [top[0], top[-1]]
            pieces = [([(cols[c], za), (cols[c + 1], za)], [(colt[c + 1], zc), (colt[c], zc)]) for c in range(len(cols) - 1)]
        else:
            pieces = [([(x, za) for x in bot], [(x, zc) for x in reversed(top)])]
        for lower, upper in pieces:
            poly = lower + upper
            xm = sum(p[0] for p in poly) / len(poly)
            zm = (za + zc) / 2
            slot, mode = "paint", (mode_at(xm, zm) if mode_at else None)
            if mode is None:
                mode = plain
            for x0, x1, z0, z1, kind in holes:
                if x0 < xm < x1 and z0 < zm < z1:
                    slot = None if kind == "open" else glass_slot
                    if kind == "dark":
                        slot, mode = "paint", b.mode("solid", "glass_dark")
                    break
            if slot is None:
                continue
            quad(b, [(x, y, z) for x, z in poly], slot, part, mode, out=(0, facing, 0))
    if jambs and b.lod == 0:
        for x0, x1, z0, z1, kind in holes:
            if kind != "dark":
                jamb_rect(b, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], (0, -facing, 0))


def jamb_rect(b, corners, inward, depth=JAMB):
    """Rubber jambs round an opening: each edge pulled `depth` inwards, the faces looking at the opening's middle."""
    rubber = b.mode("solid", "rubber")
    c = [sum(p[i] for p in corners) / 4 for i in range(3)]
    for k in range(4):
        p, q = corners[k], corners[(k + 1) % 4]
        pi = tuple(p[i] + inward[i] * depth for i in range(3))
        qi = tuple(q[i] + inward[i] * depth for i in range(3))
        mid = [(p[i] + q[i]) / 2 for i in range(3)]
        quad(b, [p, q, qi, pi], "trim", BODY, rubber, out=tuple(c[i] - mid[i] for i in range(3)))


def side_jambs(b, x, windows, sx, part_of=None):
    if b.lod != 0:
        return
    for (wy0, wy1, wz0, wz1, wside, kind) in windows:
        if wside not in (0, sx) or kind == "dark":
            continue
        corners = [(sx * x, wy0, wz0), (sx * x, wy1, wz0), (sx * x, wy1, wz1), (sx * x, wy0, wz1)]
        jamb_rect(b, corners, (-sx, 0, 0))


def lining(b, x_in, y_front, y_rear, z_floor, z_top, openings, sides=(-1, 1), wall="door_card", burned=False, part_of=None):
    """The cabin's inner walls, facing in: a grid of (y, z) cells between the openings, merged along y."""
    M = b.mode("isolid", "char" if burned else wall)
    for sx in sides:
        ops = [o for o in openings if o[4] in (0, sx)]
        yb = sorted({y_front, y_rear} | {v for o in ops for v in (o[0], o[1]) if y_rear < v < y_front}, reverse=True)
        zb = sorted({z_floor, z_top} | {v for o in ops for v in (o[2], o[3]) if z_floor < v < z_top})
        for za, zc in zip(zb, zb[1:]):
            run = None
            for ya, yc in zip(yb, yb[1:]) + [(None, None)] if False else list(zip(yb, yb[1:])) + [(None, None)]:
                hole = ya is not None and any(o[1] < (ya + yc) / 2 < o[0] and o[2] < (za + zc) / 2 < o[3] for o in ops)
                if ya is None or hole:
                    if run:
                        y0, y1 = run
                        part = part_of(sx, y0, y1) if part_of else INTERIOR
                        quad(b, [(sx * x_in, y0, za), (sx * x_in, y1, za), (sx * x_in, y1, zc), (sx * x_in, y0, zc)],
                             "interior", part, M, out=(-sx, 0, 0))
                    run = None
                    continue
                run = (run[0] if run else ya, yc)


def seat_block(b, x0, x1, y_front, y_back, floor, top, mode, cushion=0.42):
    """A seat (or a pair): cushion box and a back leaning a little, no faces underneath."""
    box(b, x0, x1, y_back + 0.10, y_front, floor, floor + cushion, "interior", mode, INTERIOR, skip=("-z",))
    b.hexa([(x0, y_back, floor + cushion), (x1, y_back, floor + cushion), (x1, y_back + 0.10, floor + cushion),
            (x0, y_back + 0.10, floor + cushion)],
           [(x0, y_back - 0.06, top), (x1, y_back - 0.06, top), (x1, y_back + 0.03, top), (x0, y_back + 0.03, top)],
           "interior", INTERIOR, mode, skip=("bottom",))


def mirror_arm(b, sx, x_body, y, z, tall=0.38, reach=0.14):
    """A west-coast mirror on an arm: the head standing off the side."""
    if b.lod >= 1:
        return
    m = b.mode("solid", "black_plastic")
    box(b, sx * x_body, sx * (x_body + reach), y - 0.02, y + 0.02, z + tall * 0.45, z + tall * 0.55, "trim", m)
    box(b, sx * (x_body + reach), sx * (x_body + reach + 0.06), y - 0.10, y + 0.02, z, z + tall, "trim", m)


def wheels(b, s, state, flats):
    crashed, burned = state == "crashed", state == "burned"
    drop_flat = 0.12
    for sx in (-1, 1):
        for ay in [s.AXLE_F] + s.AXLES_R:
            sy = 1 if ay > 0 else -1
            kind = "rim" if burned else ("flat" if (sx, sy) in flats else "intact")
            yy = ay - (0.10 if crashed and ay > 0 else 0.0)
            drop = drop_flat if kind == "flat" else 0.0
            kit.wheel(b, sx * s.TRACK, yy, s.R, s.TW, kind, rim_r=s.RIM, drop=drop)
            if s.DUAL and ay < 0 and b.lod < 2:
                kit.wheel(b, sx * (s.TRACK - s.TW - 0.03), yy, s.R, s.TW, kind, rim_r=s.RIM, drop=drop)
    return drop_flat


# ------------------------------------------------------------------ the fire engine

def build_fire(b, s, state, lod):
    burned, crashed = state == "burned", state == "crashed"
    plain = b.mode("solid", "plain_paint")
    white = b.mode("solid", "white_paint")
    grey = b.mode("solid", "grey_paint")
    p0f = s.TRACK - s.TW / 2 - 0.06
    p0r = s.TRACK - s.TW - 0.03 - s.TW / 2 - 0.06
    arch_f = [(s.AXLE_F, s.A, s.R, p0f)]
    arch_r = [(s.AXLES_R[0], s.A, s.R, p0r)]
    gkind = "dark" if lod == 2 else "glass"
    # cab windows: front door, crew quarter, crew door (both sides)
    if lod == 2:
        cab_win = [(3.86, 1.22, s.BELT, s.WTOP, 0, gkind)]
    else:
        cab_win = [(3.86, 2.98, s.BELT, s.WTOP, 0, gkind), (2.62, 2.18, s.BELT, s.WTOP, 0, gkind),
                   (2.06, 1.22, s.BELT, s.WTOP, 0, gkind)]
    if burned:
        cab_win = [w[:5] + ("open",) for w in cab_win]
    levels = [s.BELT, s.WTOP] if lod == 2 else [s.BAND[0], s.BAND[1], s.BELT, s.WTOP]
    extra = [v for w in cab_win for v in (w[0], w[1])] + ([s.DOOR[0], s.DOOR[1]] if lod == 0 else [])

    def cab_ring(y):
        inset = 0.04 if lod < 2 and (abs(y - s.CAB_F) < 1e-6 or abs(y - s.CAB_R) < 1e-6) else 0.0
        return section(s.HW, s.ZB, s.CAB_TOP, levels, lod, ct=0.10, well=well_at(y, arch_f, lod, s.ZB), p0x=p0f, inset=inset)
    ys = stations((s.CAB_F, s.CAB_R), extra, arch_f, lod, s.ZB)
    door = (s.DOOR[0], s.DOOR[1], s.ZB - 0.01, s.WTOP + 0.01, -1) if lod == 0 else None
    rings = shell(b, ys, cab_ring, s.HW, windows=cab_win, roof_mode=white, door=door, p0max=p0f)
    side_jambs(b, s.HW, cab_win, -1)
    side_jambs(b, s.HW, cab_win, 1)
    # the cab's front: the windscreen in two panes, the white band, the white cap
    hw_f = s.HW - 0.04
    ws = "open" if burned else ("dark" if lod == 2 else "glass")
    holes = [(-hw_f + 0.12, -0.05, s.BELT, s.WTOP, ws), (0.05, hw_f - 0.12, s.BELT, s.WTOP, ws)]

    def front_mode(xm, zm):
        if s.BAND[0] < zm < s.BAND[1] or zm > s.WTOP:
            return white
        return plain
    cap(b, rings[0], s.CAB_F, 1, holes, front_mode)
    cap(b, rings[-1], s.CAB_R, -1, [], lambda xm, zm: white if zm > s.WTOP else plain)
    # the pump section (recessed 12 cm) and the locker body
    hp = s.HW - 0.12

    def pump_ring(y):
        return section(hp, s.ZB, s.BODY_TOP, [], lod, ct=0.06, p0x=p0r)
    ys_p = [s.CAB_R, s.PUMP_R]
    shell(b, ys_p, pump_ring, hp, roof_mode=grey, p0max=p0r)

    def body_ring(y):
        inset = 0.03 if lod < 2 and abs(y - s.L_REAR) < 1e-6 else 0.0
        return section(s.HW, s.ZB, s.BODY_TOP, [], lod, ct=0.06, well=well_at(y, arch_r, lod, s.ZB), p0x=p0r, inset=inset)
    ys_b = stations((s.PUMP_R, s.L_REAR), [], arch_r, lod, s.ZB)
    if lod < 2:
        ys_b = [y for y in ys_b if abs(y - (s.PUMP_R - 0.07)) > 1e-6]
    rb = shell(b, ys_b, body_ring, s.HW, roof_mode=grey, p0max=p0r)
    cap(b, rb[0], s.PUMP_R, 1, [], None)
    cap(b, rb[-1], s.L_REAR, -1, [], None)
    # bumper, grille, lamps
    box(b, -s.HW, s.HW, s.CAB_F, s.BUMP_F, 0.42, 0.78, "trim", grey, skip=("-y",))
    kit.panel_box(b, -0.40, 0.40, 0.84, 1.86, s.CAB_F, 0.03, "grille")
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.62, sx * 1.02))
        kit.panel_box(b, x0, x1, 1.12, 1.35, s.CAB_F, 0.02, "headlamp")
        x0, x1 = sorted((sx * 0.62, sx * 0.80))
        kit.panel_box(b, x0, x1, 1.55, 1.72, s.CAB_F, 0.02, "amber")
        x0, x1 = sorted((sx * 0.84, sx * 1.02))
        kit.panel_box(b, x0, x1, 1.55, 1.72, s.CAB_F, 0.02, "taillamp")
        x0, x1 = sorted((sx * 1.00, sx * 1.20))
        kit.panel_box(b, x0, x1, 0.50, 0.62, s.BUMP_F, 0.015, "amber")
        # rear: tail lamps, beacons on the top corners
        x0, x1 = sorted((sx * 0.86, sx * 1.14))
        kit.panel_box(b, x0, x1, 0.95, 1.40, s.L_REAR, 0.02, "taillamp", front=False, flip=sx < 0)
        if lod < 2:
            lamp = b.mode("fit", "taillamp", None, "taillamp")
            box(b, sx * 1.00, sx * 1.16, s.L_REAR + 0.05, s.L_REAR + 0.21, s.BODY_TOP, s.BODY_TOP + 0.14, "trim", lamp, skip=("-z",))
            box(b, sx * 0.98, sx * 1.14, s.CAB_R + 0.08, s.CAB_R + 0.24, s.CAB_TOP, s.CAB_TOP + 0.12, "trim", lamp, skip=("-z",))
    if lod == 0:
        kit.panel_box(b, -0.16, 0.16, 0.48, 0.63, s.BUMP_F, 0.006, "plate")
        kit.panel_box(b, -0.16, 0.16, 0.95, 1.10, s.L_REAR, 0.006, "plate", front=False)
    # rear step, the light bar
    box(b, -s.HW + 0.05, s.HW - 0.05, s.L_REAR, s.BUMP_R, 0.46, 0.72, "trim", grey, skip=("+y",))
    blk = b.mode("solid", "black_plastic")
    bar_f = b.mode("fit", "lightbar", "+y", "black_plastic")
    bar_b = b.mode("fit", "lightbar", "-y", "black_plastic", True)
    top = b.mode("fit", "lightbar", "+z", "black_plastic")
    yb1 = s.CAB_F - 0.10
    box(b, -0.95, 0.95, yb1 - 0.30, yb1, s.CAB_TOP, s.CAB_TOP + 0.23, "trim",
        lambda key: bar_f if key == "+y" else bar_b if key == "-y" else top if key == "+z" else blk, skip=("-z",))
    # on top: the ladder (left), the suction hose (right), the hose reel (rear)
    steel = b.mode("solid", "steel")
    alu = b.mode("solid", "chrome")
    rub = b.mode("solid", "rubber")
    zt = s.BODY_TOP
    if lod < 2:
        for x0 in (-1.12, -0.80):
            box(b, x0, x0 + 0.05, 0.40, -3.95, zt + 0.16, zt + 0.28, "trim", alu)
            if lod == 0:
                for yy in (0.20, -3.70):
                    box(b, x0, x0 + 0.05, yy - 0.04, yy + 0.04, zt, zt + 0.16, "trim", steel, skip=("-z", "+z"))
        if lod == 0:
            for k in range(12):
                yy = 0.20 - k * 0.35
                box(b, -1.07, -0.80, yy - 0.025, yy + 0.025, zt + 0.20, zt + 0.24, "trim", alu, skip=("-x", "+x"))
        n = 8 if lod == 0 else 6
        cyl_y(b, 0.95, -2.70, 0.92, zt + 0.17, 0.15, n, "trim", rub, cap_mode=alu)
        cyl_x(b, 0.10, 0.95, -3.70, zt + 0.26, 0.26, n, "trim", b.mode("solid", "taillamp"), cap_mode=steel)
        mirror_arm(b, -1, s.HW, s.CAB_F - 0.12, 1.95)
        mirror_arm(b, 1, s.HW, s.CAB_F - 0.12, 1.95)
    # the cab inside
    if lod == 0:
        _fire_cab(b, s, state, cab_win)
    if crashed and lod == 0:
        pass
    # hulls, anchors
    b.hull([(x, y, z) for x in (-s.HW, s.HW) for y in (s.CAB_F, s.BUMP_F) for z in (0.0, 0.78)])
    b.hull([(x, y, z) for x in (-s.HW, s.HW) for y in (s.CAB_F, s.CAB_R) for z in (0.0, s.CAB_TOP)])
    b.hull([(x, y, z) for x in (-s.HW, s.HW) for y in (s.CAB_R, s.BUMP_R) for z in (0.0, s.BODY_TOP)])
    b.empty("walk_hood", (0.0, (s.CAB_F + s.BUMP_F) / 2, 0.78))
    b.empty("walk_roof", (0.0, (s.CAB_F + s.CAB_R) / 2 - 0.3, s.CAB_TOP))
    b.empty("walk_trunk", (0.0, (s.L_REAR + s.BUMP_R) / 2, 0.72))
    b.empty("trunk", (0.0, s.L_REAR - 0.05, 1.30))
    b.empty("door_driver", (-s.HW, s.DOOR[0] - 0.02, s.ZB + 0.30))


def _fire_cab(b, s, state, wins):
    burned = state == "burned"
    M = (lambda c: b.mode("isolid", "char" if burned else c))
    seat = M("seat_dark")
    xi = s.HW - 0.05
    fl = s.ZB + 0.30
    yf, yr = s.CAB_F - 0.05, s.CAB_R + 0.05
    b.face([(-xi, yf, fl), (xi, yf, fl), (xi, yr, fl), (-xi, yr, fl)], "interior", INTERIOR, M("carpet"), out=(0, 0, 1))
    b.face([(-xi, yr, fl), (xi, yr, fl), (xi, yr, s.CAB_TOP - 0.05), (-xi, yr, s.CAB_TOP - 0.05)], "interior", INTERIOR,
           M("seat_dark"), out=(0, 1, 0))
    b.face([(-xi, yf, s.CAB_TOP - 0.05), (xi, yf, s.CAB_TOP - 0.05), (xi, yr, s.CAB_TOP - 0.05), (-xi, yr, s.CAB_TOP - 0.05)],
           "interior", INTERIOR, M("headliner"), out=(0, 0, -1))
    b.face([(-xi, yf, s.WTOP), (xi, yf, s.WTOP), (xi, yf, s.CAB_TOP - 0.05), (-xi, yf, s.CAB_TOP - 0.05)], "interior",
           INTERIOR, M("headliner"), out=(0, -1, 0))
    ops = [(w[0], w[1], w[2], w[3], 0) for w in wins]

    def part_of(sx, y0, y1):
        return DOOR if (sx < 0 and s.DOOR[1] - 1e-6 <= y1 and y0 <= s.DOOR[0] + 1e-6 and y0 <= s.DOOR[0] and y1 >= s.DOOR[1]) else INTERIOR
    lining(b, xi, yf, yr, fl, s.CAB_TOP - 0.05, ops + [(s.DOOR[0], s.DOOR[1], fl - 1, fl - 0.5, -1)],
           wall="door_card", burned=burned)
    gauges = b.mode("ifit", "char" if burned else "gauges", "-y", "char" if burned else "dash")
    box(b, -xi, xi, yf - 0.40, yf, s.BELT - 0.25, s.BELT - 0.02, "interior", gauges, INTERIOR, skip=("+y",))
    kit.steering_wheel(b, (-0.62, yf - 0.62, s.BELT + 0.02), 0.24, tilt_deg=60, part=INTERIOR, mode=M("wheel"))
    for x0, x1 in ((-1.08, -0.20), (0.20, 1.08)):
        seat_block(b, x0, x1, yf - 0.85, yf - 1.35, fl, fl + 1.20, seat)
    seat_block(b, -1.10, 1.10, 1.95, 1.55, fl, fl + 1.15, seat)       # the crew bench facing forwards


# ------------------------------------------------------------------ the bus

def build_bus(b, s, state, lod):
    burned, crashed, intact = state == "burned", state == "crashed", state == "intact"
    plain = b.mode("solid", "plain_paint")
    p0f = s.TRACK - s.TW / 2 - 0.06
    p0r = s.TRACK - s.TW - 0.03 - s.TW / 2 - 0.06
    arches = [(s.AXLE_F, s.A, s.R, p0f), (s.AXLES_R[0], s.A, s.R, p0r)]
    gk = "open" if burned else ("dark" if lod == 2 else "glass")
    if lod == 2:
        wins = [(s.WINDOWS[0][0], s.WINDOWS[-1][1], s.BELT, s.WTOP, 0, "dark")]
        levels = [s.BELT, s.WTOP]
    else:
        wins = []
        for k, (y0, y1) in enumerate(s.WINDOWS):
            if k == 0:
                wins.append((y0, y1, s.BELT, s.WTOP, -1, gk))
                door_kind = "open" if (lod == 0 and not burned) else ("open" if burned else "dark")
                wins.append((y0, y1, s.ZB + 0.06, s.WTOP, 1, door_kind))
            else:
                wins.append((y0, y1, s.BELT, s.WTOP, 0, gk))
        levels = [s.WS_BOT, s.BELT, s.RW_BOT, s.WTOP] if lod == 0 else [s.WS_BOT, s.BELT, s.WTOP]
        if lod == 1:
            levels = [s.WS_BOT, s.BELT, s.RW_BOT, s.WTOP]
    extra = [v for w in wins for v in (w[0], w[1])]

    def ring(y):
        inset = 0.04 if lod < 2 and (abs(y - s.L_FRONT) < 1e-6 or abs(y - s.L_REAR) < 1e-6) else 0.0
        return section(s.HW, s.ZB, s.ZT, levels, lod, cb=0.06, ct=0.14, well=well_at(y, arches, lod, s.ZB), p0x=p0r,
                       inset=inset)
    ys = stations((s.L_FRONT, s.L_REAR), extra, arches, lod, s.ZB)
    rings = shell(b, ys, ring, s.HW, windows=wins, p0max=p0f)
    for sx in (-1, 1):
        side_jambs(b, s.HW, [w for w in wins if w[5] != "dark"], sx)
    # front: two windscreen panes; rear: the rear window
    hf = s.HW - 0.04
    ws = "open" if burned else ("dark" if lod == 2 else "glass")
    cap(b, rings[0], s.L_FRONT, 1, [(-hf + 0.10, -0.03, s.WS_BOT, s.WTOP, ws), (0.03, hf - 0.10, s.WS_BOT, s.WTOP, ws)]
        if lod < 2 else [(-hf + 0.10, hf - 0.10, s.BELT, s.WTOP, "dark")], None)
    cap(b, rings[-1], s.L_REAR, -1, [(-hf + 0.22, hf - 0.22, s.RW_BOT, s.WTOP, ws)] if lod < 2 else [], None)
    # bumpers, the destination sign, lamps, the engine grille
    kit.bumper(b, s.BUMP_F - 0.022, 0.36, 0.62, s.HW - 0.01, 0.14, front=True, chrome=False, guards=False)
    kit.bumper(b, s.BUMP_R + 0.022, 0.36, 0.62, s.HW - 0.01, 0.14, front=False, chrome=False, guards=False)
    kit.panel_box(b, -0.85, 0.85, 2.50, 2.80, s.L_FRONT, 0.02, "dest_sign")
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.70, sx * 1.12))
        kit.panel_box(b, x0, x1, 0.66, 0.84, s.L_FRONT, 0.02, "headlamp")
        kit.panel_box(b, x0, x1, 0.87, 0.95, s.L_FRONT, 0.015, "amber")
        x0, x1 = sorted((sx * 1.00, sx * 1.20))
        kit.panel_box(b, x0, x1, 0.70, 1.60, s.L_REAR, 0.02, "taillamp", front=False, flip=sx < 0)
        if lod < 2:
            x0, x1 = sorted((sx * 0.60, sx * 1.00))
            kit.panel_box(b, x0, x1, 2.84, 2.90, s.L_FRONT, 0.012, "amber")
            kit.panel_box(b, x0, x1, 2.84, 2.90, s.L_REAR, 0.012, "taillamp", front=False)
    kit.panel_box(b, -0.90, 0.90, 0.72, 1.30, s.L_REAR, 0.02, "grille", front=False)
    if lod == 0:
        kit.panel_box(b, -0.16, 0.16, 0.42, 0.57, s.BUMP_F + 0.022, 0.006, "plate")
        kit.panel_box(b, -0.16, 0.16, 1.40, 1.55, s.L_REAR, 0.006, "plate", front=False)
    # the roof's air conditioning box
    box(b, -0.80, 0.80, 1.20, -1.70, s.ZT, s.ZT + 0.15, "paint", plain, skip=("-z",))
    if lod < 2:
        for sx in (-1, 1):
            mirror_arm(b, sx, s.HW, s.L_FRONT - 0.05, 1.86, tall=0.42, reach=0.20)
    if lod == 0:
        _bus_inside(b, s, state)
    # hulls, anchors: one box (flat roof), the bumpers in it
    b.hull([(x, y, z) for x in (-s.HW, s.HW) for y in (s.BUMP_F, s.BUMP_R) for z in (0.0, s.ZT)])
    b.empty("walk_hood", (0.0, s.BUMP_F - 0.08, 0.62))
    b.empty("walk_roof", (0.0, 2.5, s.ZT))
    b.empty("walk_trunk", (0.0, s.BUMP_R + 0.08, 0.62))
    b.empty("trunk", (0.0, s.L_REAR - 0.05, 1.00))
    b.empty("door_driver", (s.HW, (s.DOOR_F[0] + s.DOOR_F[1]) / 2, s.ZB + 0.10))
    b.empty("door_rear", (s.HW, (s.DOOR_R[0] + s.DOOR_R[1]) / 2, s.ZB + 0.10))


def _bus_inside(b, s, state):
    burned = state == "burned"
    M = (lambda c: b.mode("isolid", "char" if burned else c))
    xi = s.HW - 0.05
    fl, top = s.FLOOR, s.ZT - 0.12
    yf, yr = s.L_FRONT - 0.06, s.L_REAR + 0.06
    b.face([(-xi, yf, fl), (xi, yf, fl), (xi, yr, fl), (-xi, yr, fl)], "interior", INTERIOR, M("bus_floor"), out=(0, 0, 1))
    b.face([(-xi, yf, top), (xi, yf, top), (xi, yr, top), (-xi, yr, top)], "interior", INTERIOR, M("headliner"), out=(0, 0, -1))
    wins = [(y0, y1, s.BELT, s.WTOP, -1) for y0, y1 in s.WINDOWS] + \
           [(y0, y1, s.BELT, s.WTOP, 1) for y0, y1 in s.WINDOWS[1:]] + [(s.DOOR_F[0], s.DOOR_F[1], fl - 1, s.WTOP, 1)]
    lining(b, xi, yf, yr, fl, top, wins, wall="seat_dark", burned=burned)
    # rear wall round the rear window, the front wall above the windscreen
    hr = s.HW - 0.04 - 0.22
    W = M("seat_dark")
    for pts in ([(-xi, yr, fl), (xi, yr, fl), (xi, yr, s.RW_BOT), (-xi, yr, s.RW_BOT)],
                [(-xi, yr, s.WTOP), (xi, yr, s.WTOP), (xi, yr, top), (-xi, yr, top)],
                [(-xi, yr, s.RW_BOT), (-hr, yr, s.RW_BOT), (-hr, yr, s.WTOP), (-xi, yr, s.WTOP)],
                [(hr, yr, s.RW_BOT), (xi, yr, s.RW_BOT), (xi, yr, s.WTOP), (hr, yr, s.WTOP)]):
        b.face(pts, "interior", INTERIOR, W, out=(0, 1, 0))
    b.face([(-xi, yf, s.WTOP), (xi, yf, s.WTOP), (xi, yf, top), (-xi, yf, top)], "interior", INTERIOR, W, out=(0, -1, 0))
    # driver: dash, wheel, seat; steps in the door, the fare box
    gauges = b.mode("ifit", "char" if burned else "gauges", "-y", "char" if burned else "dash")
    box(b, -xi, -0.10, yf - 0.45, yf, fl, s.WS_BOT + 0.02, "interior", gauges, INTERIOR, skip=("+y", "-z"))
    kit.steering_wheel(b, (-0.62, yf - 0.62, s.WS_BOT + 0.06), 0.25, tilt_deg=65, part=INTERIOR, mode=M("wheel"))
    seat_block(b, -1.00, -0.30, yf - 0.85, yf - 1.30, fl, fl + 1.10, M("seat_dark"))
    step = M("bus_floor")
    box(b, s.HW - 0.55, s.HW - 0.07, s.DOOR_F[0] - 0.02, s.DOOR_F[1] + 0.02, s.ZB, s.ZB + 0.20, "interior", step, INTERIOR,
        skip=("-z", "+x"))
    box(b, 0.12, 0.36, yf - 0.95, yf - 1.20, fl, fl + 0.95, "interior", M("dash"), INTERIOR, skip=("-z",))
    # passenger seats, pairs in rows, the aisle between; none at the doors
    seat = M("bus_seat")
    for sx in (-1, 1):
        y = 4.30
        while y > s.L_REAR + 0.95:
            ya, yb = y, y - 0.48
            blocked = sx > 0 and (s.DOOR_R[0] + 0.10 > yb and ya > s.DOOR_R[1] - 0.10)
            if not blocked:
                x0, x1 = sorted((sx * 0.30, sx * (xi - 0.04)))
                seat_block(b, x0, x1, ya, yb, fl, fl + 0.95, seat, cushion=0.44)
            y -= 0.86
    # the open front door: two glass leaves folded back against the jambs
    if not burned:
        g = b.mode("solid", "black_plastic")
        for yy in (s.DOOR_F[0] - 0.04, s.DOOR_F[1] + 0.04):
            box(b, s.HW - 0.05, s.HW - 0.55, yy - 0.02, yy + 0.02, s.ZB + 0.24, s.WTOP - 0.04, "trim", g,
                skip=("-y", "+y"))
            for sgn in (-1, 1):
                b.face([(s.HW - 0.05, yy + sgn * 0.02, s.ZB + 0.24), (s.HW - 0.55, yy + sgn * 0.02, s.ZB + 0.24),
                        (s.HW - 0.55, yy + sgn * 0.02, s.WTOP - 0.04), (s.HW - 0.05, yy + sgn * 0.02, s.WTOP - 0.04)],
                       "glass", BODY, 0, out=(0, sgn, 0))


# ------------------------------------------------------------------ the military truck

def build_military(b, s, state, lod):
    burned, crashed = state == "burned", state == "crashed"
    plain = b.mode("solid", "plain_paint")
    blk = b.mode("solid", "black_plastic")
    canvas = b.mode("solid", "canvas")
    canvas_in = b.mode("solid", "canvas_in")
    yf, yr, hh, zb, zt = s.HOOD
    gk = "open" if burned else ("dark" if lod == 2 else "glass")
    # the hood: a narrow box on the frame, its top chamfered
    def hood_ring(y):
        return section(hh, zb, zt, [], lod, cb=0.03, ct=0.07, p0x=0.3,
                       inset=0.025 if lod < 2 and abs(y - yf) < 1e-6 else 0.0)
    ys = [yf, yf - 0.05, yr] if lod < 2 else [yf, yr]
    rh = shell(b, ys, hood_ring, hh)
    cap(b, rh[0], yf, 1, [], None)
    kit.panel_box(b, -0.46, 0.46, zb + 0.06, zt - 0.10, yf, 0.02, "grille")
    # fenders: flat plates over the front wheels, a front lip with the lamps, a back lip down to the step
    for sx in (-1, 1):
        x0, x1 = sx * hh, sx * 1.22
        box(b, x0, x1, 3.44, 1.42, 1.28, 1.34, "paint", plain, skip=("-x",) if sx > 0 else ("+x",))
        box(b, x0, x1, 3.40, 3.44, 1.02, 1.28, "paint", plain, skip=("-x",) if sx > 0 else ("+x",))
        box(b, sx * 0.64, x1, 1.42, 1.38, 0.70, 1.28, "paint", plain, skip=("-x",) if sx > 0 else ("+x",))
        a, c = sorted((sx * 0.72, sx * 1.04))
        kit.panel_box(b, a, c, 1.08, 1.24, 3.44, 0.02, "headlamp")
        a, c = sorted((sx * 1.06, sx * 1.18))
        kit.panel_box(b, a, c, 1.10, 1.22, 3.44, 0.015, "amber")
    # bumper (stencilled), frame rails, mud flaps, rear bumper
    box(b, -1.22, 1.22, 3.52, s.BUMP_F, 0.72, 1.02, "paint", plain, skip=("-y",))
    kit.panel_box(b, -1.12, 1.12, 0.76, 0.98, s.BUMP_F, 0.004, "mil_bumper")
    for sx in (-1, 1):
        a, c = sorted((sx * 0.42, sx * 0.54))
        box(b, a, c, 3.52, -3.62, 0.78, 1.02, "paint", plain, skip=("+y", "-y") if lod < 2 else ())
        if lod < 2:
            a, c = sorted((sx * 0.78, sx * 1.18))
            box(b, a, c, -3.22, -3.25, 0.30, 1.25, "trim", b.mode("solid", "rubber"))
    box(b, -1.12, 1.12, -3.62, s.BUMP_R, 0.78, 1.02, "paint", plain, skip=("+y",))
    for sx in (-1, 1):
        a, c = sorted((sx * 0.78, sx * 1.04))
        kit.panel_box(b, a, c, 0.82, 0.98, s.BUMP_R, 0.02, "taillamp", front=False, flip=sx < 0)
    # the cab
    cy0, cy1, ch, cz0, cz1 = s.CAB
    cab_win = [(1.08, 0.28, s.BELT, s.WTOP, 0, gk)] if lod < 2 else [(1.08, 0.28, s.BELT, s.WTOP, 0, "dark")]

    def cab_ring(y):
        inset = 0.03 if lod < 2 and (abs(y - cy0) < 1e-6 or abs(y - cy1) < 1e-6) else 0.0
        return section(ch, cz0, cz1, [s.BELT, s.WTOP], lod, cb=0.04, ct=0.08, p0x=0.4, inset=inset)
    extra = [1.08, 0.28] + ([s.DOOR[0], s.DOOR[1]] if lod == 0 else [])
    ys = stations((cy0, cy1), extra, [], lod, cz0, chamfer=0.06)
    door = (s.DOOR[0], s.DOOR[1], cz0 - 0.01, s.WTOP + 0.01, -1) if lod == 0 else None
    rc = shell(b, ys, cab_ring, ch, windows=cab_win, door=door)
    side_jambs(b, ch, cab_win, -1)
    side_jambs(b, ch, cab_win, 1)
    hcf = ch - 0.03
    ws = "open" if burned else ("dark" if lod == 2 else "glass")
    cap(b, rc[0], cy0, 1, [(-hcf + 0.12, -0.04, s.BELT, s.WTOP, ws), (0.04, hcf - 0.12, s.BELT, s.WTOP, ws)], None)
    cap(b, rc[-1], cy1, -1, [], None)
    if lod < 2:
        for sx in (-1, 1):
            mirror_arm(b, sx, ch, 1.12, 1.90, tall=0.34, reach=0.16)
        # the step under the driver's door, the fuel tank on the right
        box(b, -ch - 0.02, -ch + 0.30, 1.00, 0.30, 0.66, 0.72, "trim", blk)
        box(b, 0.62, 1.06, 0.95, 0.05, 0.62, 1.00, "paint", plain)
    if lod == 0:
        kit.panel_box(b, -0.05, 0.05, 0.0, 0.0, 0.0, 0.0, "plain_paint") if False else None
        _side_decal(b, -1, ch, 0.95, 0.35, 1.30, 1.60)
        _side_decal(b, 1, ch, 0.95, 0.35, 1.30, 1.60)
        _mil_cab(b, s, state)
    # the bed: boards, their top lip, the inner walls, the floor
    by0, by1, bz0, bfl, btop = s.BED
    hb, th = s.HW, 0.06

    def bed_ring(y):
        return section(hb, bz0, btop, [], lod, cb=0.03, ct=0.0, p0x=0.5)
    ys = [by0, by1]
    # outer: sides and underside (the ring's top edge is the lip, built below)
    rbed = [bed_ring(y) for y in ys]
    n = len(rbed[0])
    for i in range(n - 1):
        A, C = rbed[0], rbed[1]
        (xa, za), (xb, zb_) = A[i], A[i + 1]
        if abs(za - btop) < 1e-6 and abs(zb_ - btop) < 1e-6:
            continue
        dx, dz = xb - xa, zb_ - za
        ln = math.hypot(dx, dz) or 1
        quad(b, [(xa, by0, za), (xb, by0, zb_), (C[i + 1][0], by1, C[i + 1][1]), (C[i][0], by1, C[i][1])], "paint", BODY,
             plain, out=(dz / ln, 0, -dx / ln))
    for y, f in ((by0, 1), (by1, -1)):
        r = bed_ring(y)
        pts = [(x, y, z) for x, z in r]
        b.face(pts, "paint", BODY, plain, out=(0, f, 0))
    hi = hb - th
    yi0, yi1 = by0 - th, by1 + th
    # lip: the ring between the outer top edge and the inner one
    outer = [(-hb, by0), (hb, by0), (hb, by1), (-hb, by1)]
    inner = [(-hi, yi0), (hi, yi0), (hi, yi1), (-hi, yi1)]
    for k in range(4):
        a, c = outer[k], outer[(k + 1) % 4]
        ai, ci = inner[k], inner[(k + 1) % 4]
        quad(b, [(a[0], a[1], btop), (c[0], c[1], btop), (ci[0], ci[1], btop), (ai[0], ai[1], btop)], "paint", BODY, plain,
             out=(0, 0, 1))
        mid = ((ai[0] + ci[0]) / 2, (ai[1] + ci[1]) / 2)
        quad(b, [(ai[0], ai[1], btop), (ci[0], ci[1], btop), (ci[0], ci[1], bfl), (ai[0], ai[1], bfl)], "paint", BODY, plain,
             out=(-mid[0], -(mid[1] - (yi0 + yi1) / 2), 0))
    b.face([(-hi, yi0, bfl), (hi, yi0, bfl), (hi, yi1, bfl), (-hi, yi1, bfl)], "paint", BODY, b.mode("solid", "steel"),
           out=(0, 0, 1))
    # the canopy (or, burned, its bows)
    _canopy(b, s, state, lod, canvas, canvas_in)
    if lod == 0:
        crate = b.mode("isolid", "char" if burned else "crate")
        for sx in (-1, 1):
            a, c = sorted((sx * 0.80, sx * (hi - 0.01)))
            box(b, a, c, -0.70, -3.40, bfl, bfl + 0.42, "interior", crate, INTERIOR, skip=("-z",))
        box(b, -0.45, 0.25, -0.75, -1.30, bfl, bfl + 0.50, "interior", crate, INTERIOR, skip=("-z",))
        box(b, -0.35, 0.15, -0.85, -1.20, bfl + 0.50, bfl + 0.82, "interior", crate, INTERIOR, skip=("-z",))
    # hulls, anchors
    b.hull([(x, y, z) for x in (-1.22, 1.22) for y in (s.BUMP_F, cy0) for z in (0.0, 1.34)] +
           [(x, y, zt) for x in (-hh, hh) for y in (yf, cy0)])
    b.hull([(x, y, z) for x in (-ch, ch) for y in (cy0, cy1) for z in (0.0, cz1)])
    b.hull([(x, y, z) for x in (-hb, hb) for y in (by0, s.BUMP_R) for z in (0.0, btop)] +
           [(x, y, s.CANOPY_TOP) for x in (-hb + 0.17, hb - 0.17) for y in (by0, by1)] +
           [(x, y, s.CANOPY_TOP - 0.18) for x in (-hb, hb) for y in (by0, by1)])
    b.empty("walk_hood", (0.0, (yf + yr) / 2, zt))
    b.empty("walk_roof", (0.0, (cy0 + cy1) / 2, cz1))
    b.empty("walk_trunk", (0.0, -2.2, bfl))
    b.empty("trunk", (0.0, by1 - 0.02, (bfl + btop) / 2))
    b.empty("door_driver", (-ch, s.DOOR[0] - 0.02, cz0 + 0.30))


def _side_decal(b, sx, x, y0, y1, z0, z1):
    """A stencil decal 4 mm off the cab door."""
    xx = sx * (x + 0.004)
    m = b.mode("fit", "mil_door", "+x" if sx > 0 else "-x", "plain_paint")
    pts = [(xx, y0, z0), (xx, y1, z0), (xx, y1, z1), (xx, y0, z1)]
    b.face(pts, "trim", DOOR if sx < 0 else BODY, m, out=(sx, 0, 0))


def _canopy_ring(s, y, sag=0.0):
    hb = s.HW
    t = s.CANOPY_TOP - sag
    return [(-(hb - 0.17) + sag * 0.3, t), (-hb + sag * 0.5, t - 0.18), (-hb + sag * 0.5, s.FLAP), (-hb, s.BED[4]),
            (hb, s.BED[4]), (hb - sag * 0.5, s.FLAP), (hb - sag * 0.5, t - 0.18), ((hb - 0.17) - sag * 0.3, t)]


def _canopy(b, s, state, lod, canvas, canvas_in):
    burned = state == "burned"
    bows = s.BOWS
    if burned:
        if lod == 2:
            return
        steel = b.mode("solid", "steel")
        for y in bows[1:-1] + ([bows[0], bows[-1]] if lod == 0 else []):
            r = _canopy_ring(s, y)
            path = [r[3], r[2], r[1], r[0], r[7], r[6], r[5], r[4]]
            for (xa, za), (xb, zb) in zip(path, path[1:]):
                dx, dz = xb - xa, zb - za
                ln = math.hypot(dx, dz) or 1
                nx, nz = -dz / ln, dx / ln          # inward normal of the path (it runs clockwise seen from the front)
                w, d = 0.025, 0.03
                o = [(xa, za), (xb, zb)]
                i_ = [(xa + nx * d, za + nz * d), (xb + nx * d, zb + nz * d)]
                for yy, f in ((y + w, 1), (y - w, -1)):
                    quad(b, [(o[0][0], yy, o[0][1]), (o[1][0], yy, o[1][1]), (i_[1][0], yy, i_[1][1]), (i_[0][0], yy, i_[0][1])],
                         "trim", BODY, steel, out=(0, f, 0))
                quad(b, [(o[0][0], y - w, o[0][1]), (o[1][0], y - w, o[1][1]), (o[1][0], y + w, o[1][1]), (o[0][0], y + w, o[0][1])],
                     "trim", BODY, steel, out=(-nx, 0, -nz))
                quad(b, [(i_[0][0], y - w, i_[0][1]), (i_[1][0], y - w, i_[1][1]), (i_[1][0], y + w, i_[1][1]),
                         (i_[0][0], y + w, i_[0][1])], "trim", BODY, steel, out=(nx, 0, nz))
        return
    # stations: the bows, the cloth sagging a little between them
    ys, sags = [], []
    for k, y in enumerate(bows):
        ys.append(y)
        sags.append(0.0)
        if k < len(bows) - 1 and lod == 0:
            ys.append((y + bows[k + 1]) / 2)
            sags.append(0.035)
    rings = [_canopy_ring(s, y, sg) for y, sg in zip(ys, sags)]
    n = len(rings[0])
    for k in range(len(ys) - 1):
        A, C = rings[k], rings[k + 1]
        for i in range(n):
            if i == 3:                     # the open bottom (the bed's lip)
                continue
            j = (i + 1) % n
            dx, dz = A[j][0] - A[i][0], A[j][1] - A[i][1]
            ln = math.hypot(dx, dz) or 1
            nx, nz = -dz / ln, dx / ln     # the ring runs clockwise seen from the front: outward is the left normal
            o = [(A[i][0], ys[k], A[i][1]), (A[j][0], ys[k], A[j][1]), (C[j][0], ys[k + 1], C[j][1]), (C[i][0], ys[k + 1], C[i][1])]
            quad(b, o, "paint", BODY, canvas, out=(nx, 0, nz))
            if lod == 0:
                inn = [(p[0] - nx * 0.012, p[1], p[2] - nz * 0.012) for p in o]
                quad(b, inn, "paint", BODY, canvas_in, out=(-nx, 0, -nz))
    # the front (against the cab), the rear: the flap rolled up to FLAP, open below (LOD1-2: closed)
    f = rings[0]
    b.face([(x, ys[0], z) for x, z in f], "paint", BODY, canvas, out=(0, 1, 0))
    r = rings[-1]
    yr = ys[-1]
    upper = [p for p in r if p[1] >= s.FLAP - 1e-6]
    b.face([(x, yr, z) for x, z in upper], "paint", BODY, canvas, out=(0, -1, 0))
    if lod == 0:
        b.face([(x, yr + 0.012, z) for x, z in upper], "paint", BODY, canvas_in, out=(0, 1, 0))
        b.face([(x, ys[0] - 0.012, z) for x, z in f], "paint", BODY, canvas_in, out=(0, -1, 0))
        cyl_x(b, -s.HW + 0.02, s.HW - 0.02, yr - 0.06, s.FLAP + 0.02, 0.07, 6, "paint", canvas)
    else:
        low = [(-s.HW, s.BED[4]), (s.HW, s.BED[4]), (s.HW, s.FLAP), (-s.HW, s.FLAP)]
        b.face([(x, yr, z) for x, z in low], "paint", BODY, canvas_in, out=(0, -1, 0))


def _mil_cab(b, s, state):
    burned = state == "burned"
    M = (lambda c: b.mode("isolid", "char" if burned else c))
    cy0, cy1, ch, cz0, cz1 = s.CAB
    xi = ch - 0.05
    fl = cz0 + 0.12
    yf, yr = cy0 - 0.05, cy1 + 0.05
    top = cz1 - 0.05
    b.face([(-xi, yf, fl), (xi, yf, fl), (xi, yr, fl), (-xi, yr, fl)], "interior", INTERIOR, M("carpet"), out=(0, 0, 1))
    b.face([(-xi, yr, fl), (xi, yr, fl), (xi, yr, top), (-xi, yr, top)], "interior", INTERIOR, M("tarp"), out=(0, 1, 0))
    b.face([(-xi, yf, top), (xi, yf, top), (xi, yr, top), (-xi, yr, top)], "interior", INTERIOR, M("headliner"), out=(0, 0, -1))
    b.face([(-xi, yf, s.WTOP), (xi, yf, s.WTOP), (xi, yf, top), (-xi, yf, top)], "interior", INTERIOR, M("dash"), out=(0, -1, 0))
    lining(b, xi, yf, yr, fl, top, [(1.08, 0.28, s.BELT, s.WTOP, 0)], wall="tarp", burned=burned)
    gauges = b.mode("ifit", "char" if burned else "gauges", "-y", "char" if burned else "dash")
    box(b, -xi, xi, yf - 0.30, yf, s.BELT - 0.24, s.BELT - 0.02, "interior", gauges, INTERIOR, skip=("+y",))
    kit.steering_wheel(b, (-0.50, yf - 0.55, s.BELT + 0.02), 0.22, tilt_deg=55, part=INTERIOR, mode=M("wheel"))
    seat_block(b, -1.00, 1.00, yr + 0.55, yr + 0.12, fl, fl + 0.95, M("tarp"))


# ------------------------------------------------------------------ the build

def build(model, state, lod):
    s = SPECS[model]
    b = Builder(LIVERY[model], lod, state)
    b.notes["model"] = model
    intact = state == "intact"
    {"firetruck": build_fire, "bus": build_bus, "military_truck": build_military}[model](b, s, state, lod)
    flats = {"firetruck": [(-1, 1)], "bus": [(1, -1)], "military_truck": [(1, 1)]}[model] if intact else []
    drop = wheels(b, s, state, flats)
    b.notes.update({"flats": flats, "drop_flat": drop})
    return b


def deform_for(b, state):
    s = SPECS[b.notes["model"]]
    if state == "crashed":
        return kit.crash_field(front_y=s.BUMP_F, start_y=s.BUMP_F - 2.0, crush=0.42, lean=0.30, buckle=0.05, noise=0.05)
    if state == "burned":
        top, sag_y, sag_len = {"firetruck": (lambda: (s.CAB_TOP, (s.CAB_F + s.CAB_R) / 2, 1.6)),
                               "bus": (lambda: (s.ZT, 0.0, 4.5)),
                               "military_truck": (lambda: (s.CANOPY_TOP, -1.5, 3.0))}[s.model]()
        return kit.burn_field(drop=s.R - s.RIM, sag=0.14, sag_y=sag_y, sag_len=sag_len, roof_z0=top - 0.45)
    flats = b.notes.get("flats", [])
    if flats:
        return kit.corner_drop([(x * s.TRACK, y) for x in (-1, 1) for y in (s.AXLE_F, s.AXLES_R[-1])],
                               {(sx, sy): b.notes["drop_flat"] for sx, sy in flats})
    return None


def door_faces(b):
    return [f for f in b.bm.faces if f[b.l_part] == DOOR]


def door_hinge(model):
    s = SPECS[model]
    if model == "military_truck":
        return (-s.CAB[2], s.DOOR[0])
    return (-s.HW, s.DOOR[0])


def colour(b):
    s = SPECS[b.notes["model"]]
    arches = [(s.AXLE_F, s.A if hasattr(s, "A") else 0.7)] + [(a, s.A if hasattr(s, "A") else 0.7) for a in s.AXLES_R]
    zb = s.ZB if hasattr(s, "ZB") else 1.0
    no_rust = {"canvas", "canvas_in", "rubber", "glass_dark", "steel", "chrome", "black_plastic"}

    def fn(f, co):
        part = f[b.l_part]
        if part in (WHEEL, INTERIOR):
            return 0.0, 1.0
        m = b.modes[f[b.l_mode]]
        x, y, z = co
        rust = 0.0
        if not (len(m) > 1 and m[1] in no_rust):
            if s.model != "military_truck":
                for ay, A in arches:
                    d = math.hypot(y - ay, (z - s.R) * 1.15)
                    rust = max(rust, max(0.0, 1 - abs(d - A) / 0.18))
            if z < zb + 0.14:
                rust = max(rust, 0.7)
            if (y > s.BUMP_F - 0.45 or y < s.BUMP_R + 0.45) and z < 1.0:
                rust = max(rust, 0.5)
        ao = 1.0
        if z < 2 * s.R + 0.15 and any(abs(y - ay) < A for ay, A in arches) and abs(x) < s.HW - 0.03:
            ao = 0.35
        if f.normal.z < -0.7:
            ao = min(ao, 0.25)
        return min(rust, 1.0), ao
    return fn


def measure_model(model):
    s = SPECS[model]
    L, W = BODY_SIZE[model]["length"], BODY_SIZE[model]["width"]
    H = s.H
    front, rear = s.BUMP_F, s.BUMP_R
    wb = s.AXLE_F - s.AXLES_R[-1]
    out = {"length_over_height": L / H, "wheel_dia_over_length": 2 * s.R / L,
           "front_overhang_over_length": (front - s.AXLE_F) / L, "rear_overhang_over_length": (s.AXLES_R[-1] - rear) / L}
    if model == "firetruck":
        out.update({"wheelbase_over_length": wb / L, "glass_height_over_height": (s.WTOP - s.BELT) / H,
                    "body_bottom_over_height": s.ZB / H, "cab_over_length": (s.CAB_F - s.CAB_R) / L,
                    "locker_top_over_height": s.BODY_TOP / H})
    elif model == "bus":
        out.update({"length_over_width": L / W, "wheelbase_over_length": wb / L,
                    "glass_height_over_height": (s.WTOP - s.BELT) / H, "body_bottom_over_height": s.ZB / H})
    else:
        out.update({"length_over_width": L / W, "tandem_over_length": (s.AXLES_R[0] - s.AXLES_R[1]) / L,
                    "hood_over_length": (s.BUMP_F - s.HOOD[1]) / L, "canopy_over_length": (s.BED[0] - s.BED[1]) / L})
    return {k: out[k] for k in REFERENCE[model]}
