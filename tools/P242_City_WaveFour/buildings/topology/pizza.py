"""Pizza shop ground-floor plans (pizza program).

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Called for spec["program"] == "pizza" on the ground floor.  The module builds on
interior.shop_floor's mixed-use hall (side entrance to the stair) and its front/back
split, then repartitions that raw floor into a real pizza business:

  customer   entry (beside the street door), counter (till + pickup), dining (seats)
  service    corridor (back-of-house service aisle)
  back       kitchen (oven/cook line), prep (dough + make line), dishwash (optional),
             storage (dry goods), cold_storage (optional)
  staff      staff_room (office/break), bathroom

Every wall is placed by a window-safe geometry check (interior.Floor.blocks) and every
carved room is checked with interior.door_choices before it is accepted; the final
repair/shave/connect pass mirrors the other topology planners so the graph interior.py
returns is reachable and every required room survives.  Same seed, same plan: only the
handed-in rng is used.
"""
import math

import interior as I

CW = I.CW                       # 1.57 m corridor width
DOOR_TOUCH = I.HOLE_W + 0.18    # 1.32 m: wall run a doorway can fit in


# ------------------------------------------------------------------ small helpers

def _area(shell, region):
    return shell.reg_area(region) if region else 0.0


def _centre(region):
    bb = I.reg_bbox(region)
    return ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)


def _corners(bb):
    return [(bb[0], bb[1], 1, 1), (bb[2], bb[1], -1, 1),
            (bb[0], bb[3], 1, -1), (bb[2], bb[3], -1, -1)]


def _anchored(bb, x, y, sx, sy, w, d):
    x0, x1 = sorted((x, x + sx * w))
    y0, y1 = sorted((y, y + sy * d))
    return (x0, y0, x1, y1)


def _blocked(floor, a, b, t=None):
    return any(floor.blocks(s, t) for s in floor.shell.shared(a, b))


def _blocked_any(floor, region, others, t=None):
    return any(any(floor.blocks(s, t) for s in floor.shell.shared(region, other))
               for other in others if other)


def _touches(shell, region, others, need=DOOR_TOUCH):
    return any(I.usable_segments(shell, region, other, need) for other in others if other)


def _corridor_ok(shell, region):
    return bool(region) and not I.thin_parts(region, CW - 0.02)


def _thin_state(shell, region):
    thin = I.thin_parts(region, 0.9)
    ta = _area(shell, thin)
    if ta <= 0.02:
        return ta, False
    rest = I.reg_sub(region, thin)
    bridge = len([c for c in shell.components(rest) if _area(shell, c) >= 0.4]) > 1
    return ta, bridge


def _thin_bad(shell, region, limit=0.45):
    """Thin leftovers are rejected when they are a neck between room parts or sizeable."""
    ta, bridge = _thin_state(shell, region)
    if ta <= 0.02:
        return False
    return bridge or ta > limit


def _cut_line(floor, region, axis, want, lo, hi, reach=2.5):
    """A window-safe cut line near `want`, without find_cut's tight-host sliver rule."""
    shell = floor.shell
    for step in range(int(reach / 0.05) + 1):
        for sign in ((1,) if step == 0 else (1, -1)):
            c = floor.snap(axis, want + sign * step * 0.05)
            if not (lo - 1e-9 <= c <= hi + 1e-9):
                continue
            a, b = floor.halves(region, axis, c)
            if not a or not b:
                continue
            if any(floor.blocks(s) for s in shell.shared(a, b)):
                continue
            return c
    return None


def _main_part(shell, region):
    comps = shell.components(region)
    if not comps:
        return []
    return max(comps, key=shell.reg_area)


def _mixed_entries(floor, spec, entry):
    """(side street door, customer street entry) for a mixed use building.

    Matches interior.plan_floor's mixed-use shop rule: when a plain street door sits
    beside a shopfront, the plain door is the residents' side entrance (a hall to the
    stair) and the first remaining street opening is the shop's customer entry.  Works
    whether the caller already swapped `entry` to the shopfront or handed in the plain
    door (the current interior.plan_floor does the latter for programmed ground floors).
    """
    if spec.get("use") != "mixed":
        return None, entry
    entries = [o for o in floor.openings
               if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
               and o["edge"] in spec["street_edges"]]
    if not entries:
        entries = [o for o in floor.openings
                   if o["floor"] == 0 and o["kind"] in ("door", "shopfront", "garage")]
    plain = [o for o in entries if o["kind"] == "door"]
    if plain and len(entries) > len(plain[:1]):
        side = plain[-1]
        others = [o for o in entries if o is not side]
        customer = others[0] if others else side
        if entry is not None and entry is not side and entry in others:
            customer = entry
        return side, customer
    return None, entry


def _walls_for(floor, st, rooms, stair_room):
    return I.wall_rects(floor, list(rooms) + [stair_room]) + I.lobby_wall(st)


def _has_door(floor, st, got, neighbours, walls):
    return any(I.door_choices(floor, st, got, nb, I.HOLE_W, walls) for nb in neighbours)


# ------------------------------------------------------------------ entry vestibule

def _entry_rect(spec, entry, half_w, depth, shift):
    a, d, n = I.opening_frame(spec, entry)
    c = entry["u"] + entry["w"] / 2 + shift
    v0 = spec["wall_t"] - 0.02
    v1 = spec["wall_t"] + depth
    pts = [(a[0] + d[0] * u + n[0] * v, a[1] + d[1] * u + n[1] * v)
           for u in (c - half_w, c + half_w) for v in (v0, v1)]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


def _carve_entry(floor, host, spec, entry, entry_pt, rng, st, other_rooms, stair_room,
                 protect_pts=()):
    """Take the customer entry vestibule just inside the street door out of `host`.

    Returns (entry_room, rest_room or None) or (None, None).  Direct rectangle geometry
    from the street opening (no settle expansion), then every wall is tested for openings.
    """
    shell = floor.shell
    a, d, n = I.opening_frame(spec, entry)
    # street edges are axis aligned in the building specs; keep rectangles axis aligned
    if abs(d[0]) > 1e-6 and abs(d[1]) > 0.04:
        return None, None
    depths = [rng.uniform(1.95, 2.55), 2.3, 2.7, 1.85, 3.1, 3.5, 4.1, 4.7]
    padds = [rng.uniform(0.2, 0.55), 0.35, 0.7, 0.1, 1.0, 0.0, 1.5, 2.2]
    shifts = [0.0, rng.uniform(-0.3, 0.3), -0.25, 0.25, -0.55, 0.55, -0.85, 0.85, -1.2, 1.2]
    seen = set()
    for depth in depths:
        depth = round(depth, 3)
        if depth in seen:
            continue
        seen.add(depth)
        for padd in padds:
            half_w = max(1.05, entry["w"] / 2 + padd / 2)
            for shift in shifts:
                rect = _entry_rect(spec, entry, half_w, depth, shift)
                part = _main_part(shell, shell.tidy(I.reg_inter(host.region, rect)))
                if not part:
                    continue
                size = _area(shell, part)
                if not (4.05 <= size <= 15.5):
                    continue
                if not shell.has(part, entry_pt):
                    continue
                if any(shell.has(part, p) for p in protect_pts):
                    continue
                bb = I.reg_bbox(part)
                if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.05:
                    continue
                rest = I.reg_sub(host.region, part)
                if not rest or _blocked(floor, part, rest):
                    continue
                rest_main = _main_part(shell, rest)
                if not rest_main or _area(shell, rest_main) < 4.3:
                    continue
                if _thin_bad(shell, rest_main):
                    continue
                got = I.Room("entry", part)
                rest_room = I.Room(host.kind, rest_main)
                others = [r for r in other_rooms] + [got, rest_room]
                if _blocked_any(floor, part, [r.region for r in other_rooms], t=I.TP):
                    continue
                if _blocked_any(floor, part, [stair_room.region], t=I.TC):
                    continue
                if any(_blocked_any(floor, r.region, [part]) for r in other_rooms):
                    continue
                walls = _walls_for(floor, st, others, stair_room)
                if not _has_door(floor, st, got, [rest_room], walls):
                    continue
                return got, rest_room
    return None, None


# ------------------------------------------------------------------ generic carving

_KEEP_MIN = {"entry": 4.3, "counter": 4.3, "dining": 5.5, "corridor": 4.3, "kitchen": 5.5,
             "prep": 4.3, "dishwash": 4.2, "storage": 4.0, "cold_storage": 4.0,
             "staff_room": 4.3, "bathroom": 2.85, "hall": 4.3}


def _try_accept(floor, rooms, host, kind, part, w, d, touch_kinds, st, stair_room,
                entry_pt, require_touch=True, shape=None, protect_pts=(), guard=True,
                part_limit=0.45):
    """Validate one candidate `part` cut from `host`; commit it to rooms if it holds."""
    shell = floor.shell
    part = _main_part(shell, shell.tidy(part))
    if not part:
        return None
    rest = I.reg_sub(host.region, part)
    if not rest:
        return None
    size = _area(shell, part)
    target = w * d
    if kind == "bathroom":
        amin = max(2.85, target * 0.48)
        amax = max(amin + 1.9, target * 1.5)
    elif kind == "corridor":
        amin = max(4.4, target * 0.5)
        amax = max(amin + 2.8, target * 1.55)
    elif kind == "storage":
        amin = max(4.05, target * 0.48)
        amax = max(target * 1.9, target + 3.6)
    else:
        amin = max(4.05, target * 0.5)
        amax = max(target * 1.85, target + 3.5)
    if not (amin <= size <= amax):
        return None
    bb = I.reg_bbox(part)
    if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.05:
        return None
    if entry_pt is not None and shell.has(part, entry_pt):
        return None
    if kind not in ("entry", "counter", "dining") and any(shell.has(part, p) for p in protect_pts):
        return None
    if kind == "corridor":
        if not _corridor_ok(shell, part):
            return None
        if min(bb[2] - bb[0], bb[3] - bb[1]) < CW - 0.02:
            return None
    if _thin_bad(shell, part, part_limit):
        return None
    vcomps = shell.components(rest)
    main = max(vcomps, key=shell.reg_area)
    if guard:
        keep = _KEEP_MIN.get(host.kind, 4.05)
    else:
        keep = 2.85 if host.kind == "bathroom" else 4.05
    if _area(shell, main) < keep:
        return None
    extras = [c for c in vcomps if c is not main and _area(shell, c) > 0.005]
    if any(_area(shell, c) > 0.5 for c in extras):
        return None
    orig_ta, orig_bridge = _thin_state(shell, host.region)
    main_ta, main_bridge = _thin_state(shell, main)
    if (main_bridge and not orig_bridge) or main_ta > max(0.45, orig_ta + 0.15):
        return None
    other_regions = [r.region for r in rooms if r is not host] + extras
    if _blocked_any(floor, part, [main] + other_regions):
        return None
    if _blocked_any(floor, part, [stair_room.region], t=I.TC):
        return None
    if _blocked_any(floor, main, [part]):
        return None
    # the rest of the floor may not have a wall across an opening either
    if _blocked_any(floor, main, other_regions):
        return None
    if require_touch:
        touch_regions = [r.region for r in rooms if r is not host and r.kind in touch_kinds]
        if host.kind in touch_kinds:
            touch_regions.append(main)
        if not touch_regions or not _touches(shell, part, touch_regions):
            return None
    got_room = I.Room(kind, part)
    rest_room = I.Room(host.kind, main)
    new_rooms = ([r for r in rooms if r is not host] + [rest_room, got_room] +
                 [I.Room(host.kind, c) for c in extras])
    walls = _walls_for(floor, st, new_rooms, stair_room)
    if require_touch:
        touch_rooms = [r for r in new_rooms if r is not got_room and
                       (r.kind in touch_kinds or (r is rest_room and host.kind in touch_kinds))]
        if not touch_rooms or not _has_door(floor, st, got_room, touch_rooms, walls):
            return None
    else:
        neigh = [r for r in new_rooms if r is not got_room]
        if not _has_door(floor, st, got_room, neigh, walls):
            return None
    # commit
    host.region = main
    for c in extras:
        rooms.append(I.Room(host.kind, c))
    rooms.append(got_room)
    return got_room


def _ensure(floor, rooms, kind, w, d, touch_kinds, host_kinds, rng, st, stair_room,
            entry_pt=None, require_touch=True, shape="compact", protect_pts=()):
    """Carve a room of `kind` (about w x d) out of the first workable donor host."""
    shell = floor.shell
    target = w * d
    if kind == "bathroom":
        amin = max(2.85, target * 0.48)
    elif kind == "corridor":
        amin = max(4.4, target * 0.5)
    elif kind == "storage":
        amin = max(4.05, target * 0.48)
    else:
        amin = max(4.05, target * 0.5)
    hosts_guard, hosts_loose = [], []
    for hk in host_kinds:
        keep = _KEEP_MIN.get(hk, 4.05)
        group = [r for r in rooms if r.kind == hk and r.kind != kind
                 and _area(shell, r.region) >= amin + 4.05 + 0.05]
        group.sort(key=lambda r: (-_area(shell, r.region), I.reg_bbox(r.region)))
        hosts_loose.extend(group)
        hosts_guard.extend(r for r in group if _area(shell, r.region) >= amin + keep + 0.1)
    if not hosts_loose:
        return None

    def run(hosts_try, guard, part_limit=0.45):
        for host in hosts_try:
            hreg = host.region
            harea = _area(shell, hreg)
            bb = I.reg_bbox(hreg)

            def test(part):
                return _try_accept(floor, rooms, host, kind, part, w, d, touch_kinds, st,
                                   stair_room, entry_pt, require_touch, shape, protect_pts,
                                   guard, part_limit)

            # 0. a rectangle hung off a wall shared with an allowed neighbour
            touch_rooms = [r for r in rooms if r is not host and r.kind in touch_kinds]
            for tr in touch_rooms:
                tb = I.reg_bbox(tr.region)
                for side in ("left", "right", "bottom", "top"):
                    along_touch = (tb[1], tb[3]) if side in ("left", "right") else (tb[0], tb[2])
                    tlen = along_touch[1] - along_touch[0]
                    for a_len, out_d in dict.fromkeys(((min(w, max(tlen, 1.4)), d),
                                                       (min(d, max(tlen, 1.4)), w),
                                                       (w, d), (d, w))):
                        anchors = []
                        for val in (along_touch[0], (along_touch[0] + along_touch[1]) / 2 - a_len / 2,
                                    along_touch[1] - a_len):
                            anchors.append(val)
                        if side == "left":
                            x0, x1 = tb[0] - out_d, tb[0]
                        elif side == "right":
                            x0, x1 = tb[2], tb[2] + out_d
                        elif side == "bottom":
                            y0, y1 = tb[1] - out_d, tb[1]
                        else:
                            y0, y1 = tb[3], tb[3] + out_d
                        for av in anchors:
                            if side in ("left", "right"):
                                rect = (x0, av, x1, av + a_len)
                            else:
                                rect = (av, y0, av + a_len, y1)
                            part = shell.tidy(I.reg_inter(hreg, rect))
                            if not part:
                                continue
                            got = test(part)
                            if got is not None:
                                return got
            # 1. one window-safe straight cut through the host
            area_frac = min(0.84, max(0.16, target / max(harea, 0.1)))
            fracs = []
            for f in (area_frac, 0.5, 1.0 - area_frac, 0.36, 0.64, 0.25, 0.75, 0.42, 0.58, 0.18, 0.82):
                f = round(min(0.86, max(0.14, f)), 3)
                if f not in fracs:
                    fracs.append(f)
            for axis in ("x", "y"):
                k = 0 if axis == "x" else 1
                span = bb[k + 2] - bb[k]
                min_side = 1.05
                if span < 2 * min_side + 0.02:
                    continue
                for frac in fracs:
                    want = bb[k] + span * frac
                    lo, hi = bb[k] + min_side, bb[k + 2] - min_side
                    c = _cut_line(floor, hreg, axis, want, lo, hi)
                    if c is None:
                        continue
                    low, high = floor.halves(hreg, axis, c)
                    for part in (low, high):
                        if not part:
                            continue
                        got = test(part)
                        if got is not None:
                            return got
            # 2. window-safe split_rooms partition; pick the part closest to the target size
            for max_area in dict.fromkeys((max(target * 1.35, harea * 0.45),
                                           max(target * 1.1, harea * 0.52),
                                           target * 1.15, target * 0.88, harea * 0.34)):
                if max_area < 3.6:
                    continue
                parts = I.split_rooms(floor, hreg, max_area, 2.0, rng)
                if len(parts) <= 1:
                    continue
                ranked = sorted(parts, key=lambda p: (abs(_area(shell, p) - target),
                                                      -_area(shell, p)))
                for part in ranked[:4]:
                    got = test(part)
                    if got is not None:
                        return got
            # 3. a corner rectangle taken out of the host
            for x, y, sx, sy in _corners(bb):
                for ww, dd in dict.fromkeys(((w, d), (d, w), (w * 0.86, d * 0.86),
                                             (w * 1.16, d * 1.16), (w * 1.32, d * 1.32))):
                    rect = _anchored(bb, x, y, sx, sy, ww, dd)
                    got_part, left = I.take(floor, hreg, rect, kind)
                    if not got_part or not left:
                        continue
                    got = test(got_part.region)
                    if got is not None:
                        return got
            # 4. a direct rectangle slid over the host's bounding box
            span_x, span_y = bb[2] - bb[0], bb[3] - bb[1]
            sizes = []
            for sc in (1.0, 0.92, 0.86, 1.12):
                for ww, dd in ((w * sc, d * sc), (d * sc, w * sc)):
                    sizes.append((ww, dd))
            for ww, dd in dict.fromkeys(sizes):
                if ww > span_x + 0.05 or dd > span_y + 0.05:
                    continue
                for fx in (0.0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1.0):
                    for fy in (0.0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1.0):
                        x0 = bb[0] + fx * max(0.0, span_x - ww)
                        y0 = bb[1] + fy * max(0.0, span_y - dd)
                        rect = (x0, y0, x0 + ww, y0 + dd)
                        part = shell.tidy(I.reg_inter(hreg, rect))
                        if not part:
                            continue
                        got = test(part)
                        if got is not None:
                            return got
        return None

    got = run(hosts_guard, True)
    if got is None:
        got = run(hosts_loose, False)
    if got is None:
        got = run(hosts_loose, False, 1.4)
    return got


# ------------------------------------------------------------------ the business program

# kind, target w, d, touch kinds, donor kinds (in order of preference)
_PROGRAM = [
    ("counter", 2.8, 2.0, ("entry", "hall"), ("dining",)),
    ("corridor", 3.8, 1.68, ("counter", "entry", "dining", "hall"),
     ("dining", "kitchen", "storage")),
    ("dining", 3.2, 2.4, ("entry", "counter", "hall", "corridor"),
     ("kitchen", "storage", "staff_room")),
    ("kitchen", 3.6, 2.6, ("counter", "corridor", "entry", "hall"),
     ("dining", "storage", "prep")),
    ("prep", 2.8, 2.1, ("kitchen", "corridor", "counter", "dining"),
     ("kitchen", "dining", "storage")),
    ("bathroom", 1.9, 2.2, ("corridor", "staff_room", "hall", "kitchen", "prep"),
     ("dining", "storage", "kitchen", "prep", "staff_room")),
    ("storage", 2.7, 2.0, ("corridor", "kitchen", "prep", "staff_room", "hall", "counter", "dining"),
     ("kitchen", "dining", "prep")),
    ("staff_room", 2.8, 2.1, ("corridor", "hall", "kitchen", "storage", "prep", "dining", "counter"),
     ("dining", "kitchen", "storage", "prep")),
]
_OPTIONAL = [
    ("dishwash", 2.5, 2.0, ("kitchen", "prep", "corridor", "counter"),
     ("kitchen", "dining", "storage", "prep")),
    ("cold_storage", 2.3, 2.0, ("kitchen", "storage", "corridor", "prep"),
     ("kitchen", "storage", "dining", "prep")),
]
_REQ_KINDS = ("entry", "counter", "dining", "corridor", "kitchen", "prep",
              "storage", "staff_room", "bathroom")
_PLAN = {k: (w, d, touch, hosts) for k, w, d, touch, hosts in _PROGRAM + _OPTIONAL}


def _room_area(shell, room):
    return _area(shell, room.region)


def _missing(rooms, shell, entry_kind_ok):
    have = {}
    for r in rooms:
        min_area = 2.85 if r.kind == "bathroom" else 4.0
        if _room_area(shell, r) >= min_area:
            have[r.kind] = have.get(r.kind, 0) + 1
    out = []
    if not entry_kind_ok:
        out.append("entry")
    for kind in _REQ_KINDS:
        if have.get(kind, 0) < 1:
            out.append(kind)
    return out


def _ground(floor, free, st, stair_room, rng, entry, spec):
    shell = floor.shell
    side, customer_entry = _mixed_entries(floor, spec, entry)
    entry_pt = I.inner_point(spec, customer_entry) if customer_entry is not None else None
    entry_o = customer_entry
    protect_pts = [I.inner_point(spec, o) for o in floor.openings
                   if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
                   and o["edge"] in spec["street_edges"]]
    if entry_pt is not None:
        protect_pts = [p for p in protect_pts if math.dist(p, entry_pt) > 0.05]

    # 1. interior.shop_floor gives the facade split, back-of-house block and the mixed-use hall.
    base = I.shop_floor(floor, free, st, stair_room, rng, customer_entry, side)
    rooms = []
    hall_rooms = []
    rest_base = []
    for r in base:
        if r.kind == "hall":
            hall_rooms.append(I.Room("hall", r.region))
        else:
            rest_base.append(r)
    rest_base.sort(key=lambda r: (-_area(shell, r.region), I.reg_bbox(r.region)))

    # 2. customer entry beside the street door, carved out of the shop room that holds it.
    entry_room = None
    host = None
    if entry_o is not None and entry_pt is not None:
        for r in rest_base:
            if r.kind == "shop" and shell.has(r.region, entry_pt):
                host = r
                break
    others = list(hall_rooms)
    if host is not None:
        got, remain = _carve_entry(floor, host, spec, entry_o, entry_pt, rng, st, others,
                                   stair_room, protect_pts)
        if got is not None:
            entry_room = got
            rest_base.remove(host)
            rooms.extend(hall_rooms)
            rooms.append(entry_room)
            rooms.append(I.Room("dining", remain.region))
        else:
            rooms.extend(hall_rooms)
    else:
        rooms.extend(hall_rooms)

    # 3. zone the rest of shop_floor's output: front shop -> dining, back -> kitchen/prep,
    #    stock -> storage, existing bathroom kept.  Further rooms are truly partitioned below.
    for r in rest_base:
        area = _area(shell, r.region)
        if r.kind == "shop":
            rooms.append(I.Room("dining", r.region))
        elif r.kind == "back_room":
            rooms.append(I.Room("kitchen" if area >= 7.5 else "prep", r.region))
        elif r.kind == "storage":
            rooms.append(I.Room("storage", r.region))
        elif r.kind == "bathroom":
            rooms.append(I.Room("bathroom", r.region))
        else:
            rooms.append(I.Room("dining" if area >= 7.5 else "prep", r.region))

    def entry_ok():
        if entry_pt is None:
            return any(r.kind == "entry" for r in rooms)
        for r in rooms:
            if r.kind == "entry" and shell.has(r.region, entry_pt):
                return True
        return False

    free_area = _area(shell, free)
    business_area = free_area - sum(_area(shell, r.region) for r in rooms if r.kind == "hall")
    scale = 1.0 if business_area >= 68.0 else max(0.68, business_area / 68.0)

    # on very tight mixed floors (a wide side hall eats the frontage) tidy thin leftovers
    # before partitioning, so the remaining rooms are carvable rectangles
    if business_area < 55.0 and rooms:
        pre = [stair_room] + rooms
        I.repair(floor, pre)
        I.shave(floor, pre)
        I.repair(floor, pre)
        rooms = [r for r in pre if r.kind != "stair"]

    def ensure_kind(kind):
        w, d, touch, hosts = _PLAN[kind]
        w, d = w * scale, d * scale
        if kind == "entry":
            return False
        got = _ensure(floor, rooms, kind, w, d, touch, hosts, rng, st, stair_room,
                      entry_pt=entry_pt, require_touch=True,
                      shape="corridor" if kind == "corridor" else "compact",
                      protect_pts=protect_pts)
        if got is None and kind == "corridor":
            # a slightly narrower but still full-width aisle fallback
            got = _ensure(floor, rooms, kind, 3.6 * scale, CW + 0.02, touch, hosts, rng, st,
                          stair_room, entry_pt=entry_pt, require_touch=True,
                          shape="corridor", protect_pts=protect_pts)
        return got is not None

    # 4. partition the floor into the rest of the business program.
    for kind, *_rest in _PROGRAM:
        if sum(1 for r in rooms if r.kind == kind and
               _room_area(shell, r) >= (2.85 if kind == "bathroom" else 4.0)) >= 1:
            continue
        ensure_kind(kind)

    # last resort on cramped mixed floors: repurpose an extra interior dining room that
    # holds no street opening
    for _round in range(3):
        lacking = [k for k in ("storage", "staff_room", "bathroom")
                   if sum(1 for r in rooms if r.kind == k and _room_area(shell, r) >=
                          (2.85 if k == "bathroom" else 4.0)) < 1]
        if not lacking:
            break
        dining_all = [r for r in rooms if r.kind == "dining"]
        dining = [r for r in dining_all if _room_area(shell, r) >= 4.0
                  and not any(shell.has(r.region, p) for p in protect_pts)
                  and (entry_pt is None or not shell.has(r.region, entry_pt))]
        if len(dining_all) < 2 or not dining:
            break
        donor = min(dining, key=lambda r: (_room_area(shell, r), I.reg_bbox(r.region)))
        donor.kind = lacking[0]

    # larger floors get a dishroom and a walk-in cold store too
    for kind, threshold in (("dishwash", 95.0), ("cold_storage", 115.0)):
        if free_area >= threshold:
            w, d, touch, hosts = _PLAN[kind]
            _ensure(floor, rooms, kind, w * scale, d * scale, touch, hosts, rng, st, stair_room,
                    entry_pt=entry_pt, require_touch=True, shape="compact",
                    protect_pts=protect_pts)

    # 5. run interior's repair/shave/connect and carve back any required kind that was lost.
    return _finish(floor, rooms, st, stair_room, rng, entry, spec, free, entry_pt, entry_ok, scale)


def _finish(floor, rooms, st, stair_room, rng, entry, spec, free, entry_pt, entry_ok, scale=1.0):
    shell = floor.shell
    side, customer_entry = _mixed_entries(floor, spec, entry)
    entry_o = customer_entry
    protect_pts = [I.inner_point(spec, o) for o in floor.openings
                   if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
                   and o["edge"] in spec["street_edges"]]
    if entry_pt is not None:
        protect_pts = [p for p in protect_pts if math.dist(p, entry_pt) > 0.05]
    for _attempt in range(8):
        all_rooms = [stair_room] + rooms
        left = free
        for r in rooms:
            left = I.reg_sub(left, r.region)
        for comp in shell.components(left):
            if shell.reg_area(comp) > 0.005:
                all_rooms.append(I.Room("storage", comp))
        I.repair(floor, all_rooms)
        I.use_dark_rooms(floor, all_rooms)
        I.shave(floor, all_rooms)
        I.repair(floor, all_rooms)
        I.shave(floor, all_rooms)
        I.repair(floor, all_rooms)
        stairs = [r for r in all_rooms if r.kind == "stair"]
        if len(stairs) > 1:
            stair_room.region = I.reg_merge([r for s in stairs for r in s.region])
            all_rooms = [r for r in all_rooms if r.kind != "stair" or r is stair_room]
        rooms = [r for r in all_rooms if r.kind != "stair"]
        starts = []
        graph_pt = I.inner_point(spec, entry) if entry is not None else None
        for pt in (graph_pt, entry_pt):
            if pt is None:
                continue
            at = I.room_at(shell, all_rooms, pt)
            if at is not None and at not in starts:
                starts.append(at)
        if not starts:
            starts = [0]
        folded_any = False
        for _fold in range(16):
            _pairs, _doors, lost = I.connect(floor, st, all_rooms, starts)
            if not lost:
                break
            best = None
            for i in lost:
                for j, other in enumerate(all_rooms):
                    if j == i:
                        continue
                    length = I.touch_length(shell, all_rooms[i].region, other.region)
                    if length > 0.05 and all_rooms[i].kind != "stair":
                        score = (j not in lost, other.kind != "stair", other.unit == all_rooms[i].unit, length)
                        if best is None or score > best[0]:
                            best = (score, i, j)
            if best is None:
                break
            _score, i, j = best
            folded_any = True
            target_is_stair = all_rooms[j].kind == "stair"
            all_rooms[j].region = I.reg_merge(all_rooms[j].region + all_rooms[i].region)
            gone = all_rooms.pop(i)
            starts = [s - 1 if s > i else s for s in starts]
            if gone in rooms:
                rooms.remove(gone)
            j2 = j - 1 if j > i else j
            if target_is_stair and all_rooms[j2] is not stair_room:
                stair_room.region = all_rooms[j2].region
        missing = _missing(rooms, shell, entry_ok())
        if not missing and not folded_any:
            break
        if not missing:
            continue
        progress = False
        for kind in missing:
            if kind == "entry":
                # carve a new entry room out of whichever room now holds the door point
                at = I.room_at(shell, rooms, entry_pt) if entry_pt is not None else None
                if at is not None and rooms[at].kind not in ("hall", "corridor", "bathroom"):
                    host = rooms[at]
                    others = [r for r in rooms if r is not host]
                    got, remain = _carve_entry(floor, host, spec, entry_o, entry_pt, rng, st,
                                               others, stair_room, protect_pts)
                    if got is not None:
                        host.region = remain.region
                        rooms.append(got)
                        progress = True
                continue
            w, d, touch, hosts = _PLAN[kind]
            got = _ensure(floor, rooms, kind, w * scale, d * scale, touch, hosts, rng, st, stair_room,
                          entry_pt=entry_pt, require_touch=True,
                          shape="corridor" if kind == "corridor" else "compact",
                          protect_pts=protect_pts)
            progress = (got is not None) or progress
        if not progress:
            break
    return rooms


def _upper_fallback(floor, free, st, stair_room, rng, spec):
    """Only used if a caller invokes this planner above ground: a plain office floor."""
    return I.office_floor(floor, free, st, stair_room, rng)


def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    if level != 0:
        return _upper_fallback(floor, free, st, stair_room, rng, spec)
    return _ground(floor, free, st, stair_room, rng, entry, spec)
