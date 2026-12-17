"""The sedan family (P202a): sedan, taxi, police, each intact / crashed / burned, LOD0-2.

A late-70s/80s full-size four-door after references 1-4 (library/references/ref_vehicles_1..4.jpg): long flat hood, long
trunk, upright greenhouse, slab sides with chamfered edges, big bumpers, small wheels in trapezoid arches.
About 5.40 x 1.98 x 1.40 m, wheelbase 2.90 m. Door shut lines, handles and liveries are in the trim atlas, not in the mesh.
"""
import math

import kit
from kit import BODY, DOOR, INTERIOR, WHEEL, Builder

FAMILY = "sedan"
MODELS = ("sedan", "taxi", "police")
LIVERY = {"sedan": "civ_sedan", "taxi": "taxi", "police": "police"}

# the dimensions (metres)
L_FRONT, L_REAR = 2.62, -2.62          # body front and rear faces (the bumpers stand 0.08 proud)
BUMP_F, BUMP_R = 2.70, -2.70
HALF_W = 0.99                          # widest point (the crease)
AXLE_F, AXLE_R = 1.48, -1.42           # wheelbase 2.90
TYRE_R, TYRE_W, TRACK = 0.32, 0.22, 0.80
ZB = 0.24                              # body bottom (sills, underside)
CREASE = 0.70
ROOF = 1.40
WS_BASE, ROOF_F, B_F, B_R, ROOF_R, C_BASE = 0.94, 0.22, -0.30, -0.40, -0.98, -1.62
ROOF_HW, WIN_HW = 0.72, 0.80           # half width of the roof and of the window tops
FLOOR = 0.40

# the reference ratios, measured off refs 1-4 (three-quarter views, read with the wheels as the yardstick: a wheel's
# ellipse gives the scale along the body at its axle), against which check.py holds every model within 5 %
REFERENCE = {
    "length_over_width": 2.72, "length_over_height": 3.85, "wheelbase_over_length": 0.535,
    "front_overhang_over_length": 0.225, "rear_overhang_over_length": 0.240, "wheel_dia_over_length": 0.118,
    "glass_height_over_height": 0.335, "body_bottom_over_height": 0.172, "hood_over_length": 0.310,
    "roof_over_length": 0.225,
}


# the shaping per LOD (kit.soften): edges split to ~0.5 m, a 1.8 % crown on the big panels, 3 cm rounded creases
SOFT = {0: dict(lmax=0.5, crown=0.018, crown_side=0.05, bevel=0.04, bevel_seg=2), 1: dict(lmax=1.1, crown=0.012, bevel=0)}


def top_z(y):
    """The belt / hood / trunk top along the body (it rises a little from the nose to the windscreen and the deck)."""
    pts = [(BUMP_R, 0.88), (L_REAR, 0.88), (-2.52, 0.92), (C_BASE, 0.945), (WS_BASE, 0.93), (2.52, 0.885), (L_FRONT, 0.86),
           (BUMP_F, 0.86)]
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        if ya <= y <= yb:
            return za + (zb - za) * (y - ya) / (yb - ya)
    return pts[0][1] if y < pts[0][0] else pts[-1][1]


ARCH_R = 0.43                          # the wheel arches are round: radius round the wheel's centre


def arch_well(y, lod):
    """The arch's top at y (None outside both arches): a circle ARCH_R round each wheel's centre."""
    if lod == 2:
        return None
    for ay in (AXLE_F, AXLE_R):
        dy = y - ay
        h = TYRE_R + math.sqrt(max(ARCH_R ** 2 - dy * dy, 0.0)) if abs(dy) < ARCH_R else None
        if h is not None and h > ZB + 0.09:
            return h
    return None


def stations(lod):
    """(y, kind, well height) along the body, front to back; kind 'r' regular, 'a' arch (the bottom up at `well`).
    The cabin's stations are the greenhouse's (so the glass sits on the shell's own vertices); the arches' stations
    follow a circle."""
    if lod == 2:
        return [(L_FRONT, "r", 0), (2.50, "r", 0), (WS_BASE, "r", 0), (ROOF_F, "r", 0), (ROOF_R, "r", 0), (C_BASE, "r", 0),
                (-2.50, "r", 0), (L_REAR, "r", 0)]
    need = [L_FRONT, 2.52, WS_BASE, ROOF_F, ROOF_R, C_BASE, -2.52, L_REAR] + ([B_F, B_R] if lod == 0 else [])
    steps = (0.44, 0.41, 0.35, 0.27, 0.15, 0.0) if lod == 0 else (0.44, 0.40, 0.24, 0.0)
    ys = set(need)
    for ay in (AXLE_F, AXLE_R):
        for d in steps:
            for sgn in (1, -1):
                y = round(ay + sgn * d, 3)
                if all(abs(y - q) > 0.035 for q in need):
                    ys.add(y)
    out = []
    for y in sorted(ys, reverse=True):
        w = arch_well(y, lod)
        out.append((y, "a" if w else "r", w or 0))
    return out


def half_ring(y, kind, well, lod):
    """The left half of the body's section at y, bottom middle to the top edge: [(x, z)]."""
    zt = top_z(y)
    end = abs(y) > 2.55
    k = 0.965 if end else 1.0                              # the ends tuck in a little (the chamfered corners)
    zb = ZB + (0.10 if end else 0.0)
    if lod == 2:
        return [(0.80 * k, zb), (HALF_W * k, CREASE), (0.95 * k, zt)]
    if kind == "a":
        p0, p1, p2 = (0.64, zb), (0.64, well), (0.97 * k, well)
    else:
        p0, p1, p2 = (0.64, zb), (0.82 * k, zb), (0.965 * k, zb + 0.07)
    p3 = (HALF_W * k, max(CREASE, p2[1] + 0.04))
    p5 = (0.95 * k, zt)
    if lod == 1:
        return [p0, p1, p2, p3, p5]
    p4 = (0.985 * k, zt - 0.05)
    return [p0, p1, p2, p3, p4, p5]


def full_ring(y, kind, well, lod):
    """Left top edge down, across the bottom, up to the right top edge (counter-clockwise seen from behind)."""
    h = half_ring(y, kind, well, lod)
    return [(-x, y, z) for x, z in reversed(h)] + [(x, y, z) for x, z in h]


def is_door_face(y_mid, i, n_half, lod):
    """The driver's (left) front door: left side faces between the windscreen base and the B pillar, above the sill."""
    return lod == 0 and B_F < y_mid < WS_BASE and i <= n_half - 4


def build(model, state, lod):
    b = Builder(LIVERY[model], lod, state)
    b.detail = True
    intact, crashed, burned = state == "intact", state == "crashed", state == "burned"
    st = stations(lod)
    rings = [full_ring(y, k, w, lod) for y, k, w in st]
    n = len(rings[0])
    nh = n // 2

    def slot_of(k, i):
        return "paint"

    def part_of_face(k, i):
        ym = (st[k][0] + st[k + 1][0]) / 2
        return DOOR if is_door_face(ym, i, nh, lod) else BODY

    # the shell: sides, wells and the flat underside, faces sorted into body and driver's door
    open_doors = burned and lod == 0                         # a burned-out shell: the front doors' skins are gone
    for k in range(len(rings) - 1):
        for i in range(n - 1):
            a, c = rings[k], rings[k + 1]
            ym = (st[k][0] + st[k + 1][0]) / 2
            if open_doors and B_F < ym < WS_BASE - 0.02 and (i <= nh - 4 or i >= n - 4):
                continue
            b.face([a[i], a[i + 1], c[i + 1], c[i]], "paint", part_of_face(k, i), 0)
    # front and rear panels (paint behind the lamps and grille)
    b.face(list(reversed(rings[0])), "paint", BODY, 0, out=(0, 1, 0))
    b.face(rings[-1], "paint", BODY, 0, out=(0, -1, 0))
    # hood and trunk: the top between the top edges, nose to windscreen, deck to tail
    for k in range(len(st) - 1):
        y0, y1 = st[k][0], st[k + 1][0]
        if (y1 >= WS_BASE - 1e-6 and not (burned and lod == 0)) or y0 <= C_BASE + 1e-6:
            a, c = rings[k], rings[k + 1]
            b.face([a[-1], a[0], c[0], c[-1]], "paint", BODY, 0, out=(0, 0, 1))
    zt_ws, zt_c = top_z(WS_BASE), top_z(C_BASE)

    # the greenhouse: right base, window top, roof edge, ... left base (counter-clockwise seen from behind)
    def gring(y, base):
        zt = top_z(y)
        if base:
            # the windscreen's or back glass's foot: every point on the belt (the A / C pillar is the chamfer face)
            return [(0.95, y, zt), (0.86, y, zt), (0.78, y, zt), (-0.78, y, zt), (-0.86, y, zt), (-0.95, y, zt)]
        return [(0.95, y, zt), (WIN_HW, y, ROOF - 0.07), (ROOF_HW, y, ROOF), (-ROOF_HW, y, ROOF), (-WIN_HW, y, ROOF - 0.07),
                (-0.95, y, zt)]
    gst = [WS_BASE, ROOF_F] + ([B_F, B_R] if lod == 0 else []) + [ROOF_R, C_BASE]
    if lod == 2:
        gst = [WS_BASE, ROOF_F, ROOF_R, C_BASE]
    grings = [gring(y, y in (WS_BASE, C_BASE)) for y in gst]
    last = len(gst) - 2
    ajar_glass = intact and lod == 0          # the driver's window is down in the abandoned car

    def g_slot(k, i):
        y0, y1 = gst[k], gst[k + 1]
        if i in (0, 4):                        # side windows (i 0 right, 4 left)
            pillar = (y0, y1) == (B_F, B_R) or k == last
            if pillar:
                return "paint"
            if burned:
                return None
            if ajar_glass and i == 4 and y0 > B_F - 1e-6:
                return None
            return "glass"
        if i == 2 and k in (0, last):          # windscreen and back glass
            return None if burned else "glass"
        return "paint"
    gfaces = []
    for k in range(len(grings) - 1):
        for i in range(5):
            s = g_slot(k, i)
            if s is None:
                continue
            if lod == 0 and s == "glass":
                continue                       # set into its frame below (kit.window_glass)
            a, c = grings[k], grings[k + 1]
            f = b.face([a[i], a[i + 1], c[i + 1], c[i]], s, BODY, 0)
            gfaces.append((f, s))
    if lod == 0:
        kit.window_glass(b, grings, g_slot, state,
                         broken=(lambda i, k0, k1: {2: 0.9, 0: 0.5}.get(i, 0.0)) if crashed else None)
    # inside: the headliner and the pillars' inner skin (looking in through the glass), 3-4 cm inside the outer one,
    # and rubber-lined jambs round every window opening joining the two: no paper-thin edges with the glass gone
    def inner(p):
        return (p[0] * 0.955, p[1], p[2] - 0.035)

    def opening(k, i):
        return g_slot(k, i) != "paint"

    if lod == 0:
        for k in range(len(grings) - 1):
            for i in range(5):
                if opening(k, i):
                    continue
                a, c = grings[k], grings[k + 1]
                q = [inner(p) for p in (a[i], a[i + 1], c[i + 1], c[i])]
                b.face(q[::-1], "interior", INTERIOR, b.mode("isolid", "char" if burned else "headliner"))
        rubber = b.mode("solid", "rubber")
        for k in range(len(grings) - 1):
            for i in range(5):
                if not opening(k, i):
                    continue
                a, c = grings[k], grings[k + 1]
                centre = [sum(p[j] for p in (a[i], a[i + 1], c[i + 1], c[i])) / 4 for j in range(3)]
                for (p, q), (k2, i2) in (((a[i], a[i + 1]), (k - 1, i)), ((a[i + 1], c[i + 1]), (k, i + 1)),
                                         ((c[i + 1], c[i]), (k + 1, i)), ((c[i], a[i]), (k, i - 1))):
                    inside = 0 <= k2 < len(grings) - 1 and 0 <= i2 < 5
                    if inside and opening(k2, i2):
                        continue
                    if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 < 1e-6:
                        continue
                    mid = [(p[j] + q[j]) / 2 for j in range(3)]
                    b.face([p, q, inner(q), inner(p)], "trim", BODY, rubber,
                           out=tuple(centre[j] - mid[j] for j in range(3)))
        _interior(b, model, state, st)
    # wheels
    flats = {"sedan": [(-1, 1)], "taxi": [(1, -1), (-1, -1)], "police": [(1, 1)]}[model] if intact else []
    drop_flat = 0.10
    for sx in (-1, 1):
        for ay in (AXLE_F, AXLE_R):
            sy = 1 if ay > 0 else -1
            kind = "rim" if burned else ("flat" if (sx, sy) in flats else "intact")
            yy = ay - (0.08 if crashed and ay > 0 else 0.0)
            kit.wheel(b, sx * TRACK, yy, TYRE_R, TYRE_W, kind, rim_r=0.21, drop=drop_flat if kind == "flat" else 0.0)
    # bumpers, grille, lamps, plates, mirrors
    police = model == "police"
    kit.bumper(b, BUMP_F, 0.26, 0.46, 1.00, 0.20, front=True, guards=not police)
    kit.bumper(b, BUMP_R, 0.28, 0.48, 1.00, 0.20, front=False, guards=False)
    kit.panel_box(b, -0.52, 0.52, 0.52, 0.76, L_FRONT, 0.025, "grille")
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.57, sx * 0.90))
        kit.panel_box(b, x0, x1, 0.60, 0.77, L_FRONT, 0.02, "headlamp")
        kit.panel_box(b, x0, x1, 0.52, 0.585, L_FRONT, 0.015, "amber")
        x0, x1 = sorted((sx * 0.38, sx * 0.90))
        kit.panel_box(b, x0, x1, 0.56, 0.76, L_REAR, 0.015, "taillamp", front=False, flip=sx < 0)
    if lod < 2:
        kit.panel_box(b, -0.37, 0.37, 0.56, 0.76, L_REAR, 0.008, "black_plastic", front=False)
    if lod == 0:
        kit.panel_box(b, -0.16, 0.16, 0.30, 0.44, BUMP_F + 0.022, 0.006, "plate")
        kit.panel_box(b, -0.15, 0.15, 0.585, 0.735, L_REAR - 0.008, 0.006, "plate", front=False)
        kit.mirror(b, -1, 0.78, 0.95, part=DOOR, x=-0.99)
        kit.mirror(b, 1, 0.78, 0.95, x=0.99)
        # door handles (front door's is on the swinging door), bezels, wipers, the underside
        kit.door_handle(b, -1, -0.995, -0.14, 0.77, part=DOOR)
        kit.door_handle(b, 1, 0.995, -0.14, 0.77)
        kit.door_handle(b, -1, -0.995, -1.20, 0.77)
        kit.door_handle(b, 1, 0.995, -1.20, 0.77)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * 0.57, sx * 0.90))
            kit.bezel(b, x0, x1, 0.60, 0.77, L_FRONT, 0.03, 0.016)
        kit.bezel(b, -0.52, 0.52, 0.52, 0.76, L_FRONT, 0.034, 0.02)
        zt = top_z(WS_BASE)
        sl = math.atan2(ROOF - 0.07 - zt, WS_BASE - ROOF_F)
        along = (0.0, -math.cos(sl), math.sin(sl))
        nrm = (0.0, math.sin(sl), math.cos(sl))
        kit.wipers(b, (-0.55, WS_BASE - 0.01, zt + 0.012), (-0.02, WS_BASE - 0.01, zt + 0.012), along, nrm, 0.5)
        kit.underside(b, AXLE_F, AXLE_R, track=TRACK, tail_y=BUMP_R + 0.06)

    if burned and lod == 0:
        kit.engine_bay(b, WS_BASE, L_FRONT - 0.2, ZB + 0.12, 0.70)
    if model == "taxi":
        _taxi_sign(b)
    if police:
        _light_bar(b)
        _push_bar(b)
    # collision: front (nose to windscreen), cabin (with the roof), rear (deck to tail); flat tops
    zf = top_z(WS_BASE)
    b.hull([(x, y, z) for x in (-HALF_W, HALF_W) for y in (BUMP_F + 0.03, WS_BASE) for z in (0.0,)] +
           [(x, y, top_z(y)) for x in (-0.95, 0.95) for y in (L_FRONT, WS_BASE)] +
           [(x, BUMP_F + 0.03, 0.50) for x in (-0.97, 0.97)] + [(x, WS_BASE, CREASE) for x in (-HALF_W, HALF_W)])
    b.hull([(x, y, 0.0) for x in (-HALF_W, HALF_W) for y in (WS_BASE, C_BASE)] +
           [(x, y, CREASE) for x in (-HALF_W, HALF_W) for y in (WS_BASE, C_BASE)] +
           [(x, y, top_z(y)) for x in (-0.95, 0.95) for y in (WS_BASE, C_BASE)] +
           [(x, y, ROOF) for x in (-ROOF_HW, ROOF_HW) for y in (ROOF_F, ROOF_R)])
    b.hull([(x, y, 0.0) for x in (-HALF_W, HALF_W) for y in (C_BASE, BUMP_R - 0.03)] +
           [(x, y, top_z(y)) for x in (-0.95, 0.95) for y in (C_BASE, L_REAR)] +
           [(x, BUMP_R - 0.03, 0.50) for x in (-0.97, 0.97)] + [(x, C_BASE, CREASE) for x in (-HALF_W, HALF_W)])
    # anchors
    b.empty("walk_hood", (0.0, 1.75, top_z(1.75)))
    b.empty("walk_roof", (0.0, (ROOF_F + ROOF_R) / 2, ROOF + (0.0 if model == "sedan" else 0.0)))
    b.empty("walk_trunk", (0.0, -2.10, top_z(-2.10)))
    b.empty("door_driver", (-0.97, WS_BASE - 0.02, 0.62))
    b.empty("trunk", (0.0, L_REAR - 0.05, 0.80))
    b.notes.update({"flats": flats, "drop_flat": drop_flat})
    return b


def _interior(b, model, state, st):
    """Floor, door cards, firewall, rear wall, parcel shelf, two benches, the dash and the wheel (<= 300 triangles)."""
    burned = state == "burned"
    M = (lambda c: b.mode("isolid", "char" if burned else c))
    seat = b.mode("isolid", "char_seat" if burned else "seat")
    zt_ws, zt_c = top_z(WS_BASE), top_z(C_BASE)
    # floor (facing up), firewall (facing back), rear wall (facing forward)
    b.face([(-0.87, WS_BASE, FLOOR), (0.87, WS_BASE, FLOOR), (0.87, C_BASE, FLOOR), (-0.87, C_BASE, FLOOR)], "interior",
           INTERIOR, M("carpet"), out=(0, 0, 1))
    b.face([(-0.95, WS_BASE, zt_ws), (0.95, WS_BASE, zt_ws), (0.87, WS_BASE, FLOOR), (-0.87, WS_BASE, FLOOR)], "interior",
           INTERIOR, M("dash"), out=(0, -1, 0))
    b.face([(-0.95, C_BASE, zt_c), (0.95, C_BASE, zt_c), (0.87, C_BASE, FLOOR), (-0.87, C_BASE, FLOOR)], "interior",
           INTERIOR, M("seat_dark"), out=(0, 1, 0))
    # door cards: from the belt edge (shared with the outer skin) down to the floor, per station so the door can swing
    cab = [s[0] for s in st if C_BASE - 1e-6 <= s[0] <= WS_BASE + 1e-6]
    for sx in (-1, 1):
        for ya, yb in zip(cab, cab[1:]):
            za, zb_ = max(FLOOR, (arch_well(ya, 0) or 0) + 0.03), max(FLOOR, (arch_well(yb, 0) or 0) + 0.03)
            q = [(sx * 0.95, ya, top_z(ya)), (sx * 0.95, yb, top_z(yb)), (sx * 0.87, yb, zb_), (sx * 0.87, ya, za)]
            part = DOOR if (sx < 0 and B_F <= yb and ya <= WS_BASE + 1e-6 and yb >= B_F - 1e-6) else INTERIOR
            b.face(q, "interior", part, M("door_card"), out=(-sx, 0, 0))
    # benches: front at y 0.05..-0.45, rear at -0.95..-1.45 (seat boxes and backs)
    for y_front, y_back, xs, ztop in (((0.02, -0.48, ((-0.82, -0.04), (0.04, 0.82)), 1.04)),
                                      ((-0.98, -1.48, ((-0.70, 0.70),), 0.97))):
        for x0, x1 in xs:
            b.box(x0, x1, y_back + 0.10, y_front, FLOOR, 0.62, "interior", INTERIOR, seat, skip=("-z",))
            b.hexa([(x0, y_back, FLOOR + 0.18), (x1, y_back, FLOOR + 0.18), (x1, y_back + 0.14, FLOOR + 0.18),
                    (x0, y_back + 0.14, FLOOR + 0.18)],
                   [(x0, y_back - 0.10, ztop), (x1, y_back - 0.10, ztop), (x1, y_back + 0.02, ztop),
                    (x0, y_back + 0.02, ztop)], "interior", INTERIOR, seat, skip=("bottom",))
            if y_front > 0:                      # headrests on the front seats
                xm = (x0 + x1) / 2
                b.box(xm - 0.12, xm + 0.12, y_back - 0.08, y_back + 0.0, ztop, ztop + 0.14, "interior", INTERIOR, seat)
    # parcel shelf behind the rear bench
    b.face([(-0.74, C_BASE + 0.02, zt_c - 0.02), (0.74, C_BASE + 0.02, zt_c - 0.02), (0.74, -1.48, 0.95), (-0.74, -1.48, 0.95)],
           "interior", INTERIOR, M("seat_dark"), out=(0, 0, 1))
    # dash: a slab across under the windscreen, the gauges facing the driver
    gauges = b.mode("ifit", "char" if burned else "gauges", "-y", "char" if burned else "dash")
    b.box(-0.90, 0.90, WS_BASE - 0.32, WS_BASE, 0.72, 0.90, "interior", INTERIOR, gauges, skip=("+y",))
    kit.steering_wheel(b, (-0.40, WS_BASE - 0.52, 0.88), 0.19, part=INTERIOR, mode=M("wheel"))
    if state == "crashed":
        kit.pillow(b, (-0.40, WS_BASE - 0.70, 0.88), (0.46, 0.26, 0.40), "interior", INTERIOR, b.mode("isolid", "airbag"))


def _taxi_sign(b):
    y0, y1, z0 = ROOF_F - 0.30, ROOF_F - 0.14, ROOF
    m = b.mode("fit", "taxi_sign", None, "black_plastic")
    sign = b.mode("fit", "taxi_sign", "+y", "black_plastic")
    sign_b = b.mode("fit", "taxi_sign", "-y", "black_plastic")
    del m
    b.box(-0.06, 0.06, y0 + 0.02, y1 - 0.02, z0, z0 + 0.03, "trim", BODY, b.mode("solid", "black_plastic"), skip=("-z",))
    b.box(-0.28, 0.28, y0, y1, z0 + 0.03, z0 + 0.17, "trim", BODY,
          lambda key: sign if key == "+y" else sign_b if key == "-y" else b.mode("solid", "black_plastic"))
    b.notes["roof_extra"] = 0.17


def _light_bar(b):
    y0, y1, z0 = -0.18, 0.06, ROOF
    bar_f = b.mode("fit", "lightbar", "+y", "black_plastic")
    bar_b = b.mode("fit", "lightbar", "-y", "black_plastic", True)
    top = b.mode("fit", "lightbar", "+z", "black_plastic")
    for x in (-0.50, 0.50):
        b.box(x - 0.04, x + 0.04, y0 + 0.04, y1 - 0.04, z0, z0 + 0.04, "trim", BODY, b.mode("solid", "black_plastic"),
              skip=("-z",))
    b.box(-0.60, 0.60, y0, y1, z0 + 0.04, z0 + 0.15, "trim", BODY,
          lambda key: bar_f if key == "+y" else bar_b if key == "-y" else top if key == "+z" else b.mode("solid", "black_plastic"))
    b.notes["roof_extra"] = 0.15


def _push_bar(b):
    if b.lod == 2:
        return
    blk = b.mode("solid", "black_plastic")
    y = BUMP_F + 0.10
    for x in (-0.30, 0.30):
        b.box(x - 0.035, x + 0.035, BUMP_F - 0.02, y + 0.04, 0.22, 0.86, "trim", BODY, blk)
    for z in (0.62, 0.80):
        b.box(-0.42, 0.42, y, y + 0.05, z - 0.03, z + 0.03, "trim", BODY, blk)


def deform_for(b, state):
    """The state's shape change on top of the built mesh (UVs are already set from the intact shape)."""
    if state == "crashed":
        return kit.crash_field(front_y=BUMP_F, start_y=1.10, crush=0.46, lean=0.35, buckle=0.20, noise=0.07)
    if state == "burned":
        return kit.burn_field(drop=TYRE_R - 0.21, sag=0.13, sag_y=(ROOF_F + ROOF_R) / 2, sag_len=0.95, roof_z0=1.05)
    flats = b.notes.get("flats", [])
    if flats:
        return kit.corner_drop([(x * TRACK, y) for x in (-1, 1) for y in (AXLE_F, AXLE_R)],
                               {(sx, sy): b.notes["drop_flat"] for sx, sy in flats})
    return None


def door_faces(b):
    return [f for f in b.bm.faces if f[b.l_part] == DOOR]


def colour(b):
    """COLOR_0 per corner: R rust (round the arches, the sills, the panel ends' lower edges), G occlusion."""
    arches = [(AXLE_F, TYRE_R), (AXLE_R, TYRE_R)]

    def fn(f, co):
        part = f[b.l_part]
        if part in (WHEEL, INTERIOR):
            return 0.0, 1.0
        x, y, z = co
        rust = 0.0
        for ay, r in arches:
            d = math.hypot(y - ay, (z - r) * 1.15)
            rust = max(rust, max(0.0, 1 - abs(d - 0.50) / 0.16))
        if z < ZB + 0.14 and abs(x) > 0.75:
            rust = max(rust, 0.75)
        if abs(y) > 2.45 and z < 0.5:
            rust = max(rust, 0.55)
        ao = 1.0
        if abs(x) < 0.97 and z < 0.80 and any(abs(y - ay) < 0.55 for ay, _ in arches) and abs(x) > 0.6:
            ao = 0.35
        if f.normal.z < -0.7:
            ao = min(ao, 0.25)
        return min(rust, 1.0), ao
    return fn


def measure(info):
    """The model's proportions from its intact LOD0 (the numbers REFERENCE is held against)."""
    L = BUMP_F - BUMP_R
    W = 2 * HALF_W
    H = ROOF
    return {
        "length_over_width": L / W, "length_over_height": L / H, "wheelbase_over_length": (AXLE_F - AXLE_R) / L,
        "front_overhang_over_length": (BUMP_F - AXLE_F) / L, "rear_overhang_over_length": (AXLE_R - BUMP_R) / L,
        "wheel_dia_over_length": 2 * TYRE_R / L, "glass_height_over_height": (ROOF - top_z(WS_BASE)) / H,
        "body_bottom_over_height": ZB / H, "hood_over_length": (L_FRONT - WS_BASE) / L, "roof_over_length": (ROOF_F - ROOF_R) / L,
    }
