"""Supermarket ground-floor plans (P281, Nez 12-14). Plain Python, no bpy.

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Same arguments and return as interior.py's shop_floor (see topology/__init__.py):
`floor` is the Floor, `free` the region left after the stair core, `rng` the
building's seeded random.Random, `entry` the street door on level 0. interior.py
then repairs, shaves and links the rooms as for any building (doors become a tree
from the street door, every room reachable). Only the given `rng` is used; no
decision depends on set/dict iteration order.

The ground floor starts from interior.shop_floor, which already cuts the shop
front from the back rooms with window-safe walls and builds the residential side
hall for mixed buildings. The generic front and back are then partitioned into
supermarket zones:

  customer     entrance (the street door opens into the cart/entry lobby),
               checkout (counter lanes near the entrance), produce (lit fresh
               area by the facade), sales_floor (the big gondola aisle room, the
               largest room on the floor), customer_service (returns/desk), and
               on larger plates deli and/or bakery service counters
  back         storage (stockroom), cold_storage, staff_room, bathroom, office
               (manager's office; manager_office when no window is available),
               with spare back pieces kept as overflow storage

Walls only ever come from floor.find_cut / floor.settle (interior.take and the
cut helper below), so no wall stands across a window or door opening. Missing
zones are carved out of spare hosts with corner takes or window-safe splits, and
every carved room keeps a door-sized wall to the room it was cut from.
"""
import math

import interior as I

DOOR_TOUCH = 1.32           # clearance needed for a 1.14 m doorway plus jambs
MIN_ROOM = 4.35             # over repair()'s 4.05 m2 floor and check_interior's 4.0 m2
CORR_MIN = I.CW             # 1.57 m (SPECS 6.15)

FRONT_REQ = ("entrance", "checkout", "produce", "sales_floor", "customer_service")
BACK_REQ = ("storage", "cold_storage", "staff_room", "bathroom")


# ------------------------------------------------------------------ small helpers

def _area(shell, region):
    return shell.reg_area(region) if region else 0.0


def _centre(region):
    bb = I.reg_bbox(region)
    return ((bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0)


def _touch(shell, a, b, need=DOOR_TOUCH):
    return bool(I.usable_segments(shell, a, b, need))


def _touch_len(shell, a, b):
    return I.touch_length(shell, a, b)


def _blocked(floor, a, b, t=None):
    return any(floor.blocks(s, t) for s in floor.shell.shared(a, b))


def _cut_line(floor, region, axis, want, lo, hi):
    """A window-safe cut line near `want` (find_cut's 0.05 grid fallback, no sliver rule)."""
    shell = floor.shell
    for step in range(41):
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


def _split(floor, region, max_area, min_side, rng, need_light=False, depth=0):
    """interior.split_rooms-style partition; tries lit cuts first when need_light is set."""
    shell = floor.shell
    out = []
    for comp in shell.components(region):
        area = shell.reg_area(comp)
        bb = I.reg_bbox(comp)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        long_thin = max(w, h) / max(min(w, h), 0.1) > 2.4 and max(w, h) >= 2 * min_side and area > 12
        if (area <= max_area and not long_thin) or depth > 7:
            out.append(comp)
            continue
        found = None
        order = ("x", "y") if w >= h else ("y", "x")
        parts_n = max(2, math.ceil(area / max_area))
        light_modes = (True, False) if need_light else (False,)
        for lit_first in light_modes:
            for share in ((parts_n // 2) / parts_n, 0.5, 0.38, 0.62, 0.28, 0.72):
                for axis in order:
                    k = 0 if axis == "x" else 1
                    size = bb[k + 2] - bb[k]
                    if size < 2 * min_side:
                        continue
                    want = bb[k] + size * share * rng.uniform(0.95, 1.05)
                    c = floor.find_cut(comp, axis, want, bb[k] + min_side, bb[k + 2] - min_side)
                    if c is None:
                        c = _cut_line(floor, comp, axis, want, bb[k] + min_side, bb[k + 2] - min_side)
                    if c is None:
                        continue
                    a, b = floor.halves(comp, axis, c)
                    if not a or not b:
                        continue
                    if lit_first and not all(I.lit(floor, p) or shell.reg_area(p) <= 8.5 for p in (a, b)):
                        continue
                    found = (a, b)
                    break
                if found:
                    break
            if found:
                break
        if found:
            for part in found:
                out += _split(floor, part, max_area, min_side, rng, need_light, depth + 1)
        else:
            out.append(comp)
    return out


def _absorb(floor, parts, min_area=MIN_ROOM):
    """Fold pieces too small for a named room into the neighbour they share most wall with."""
    shell = floor.shell
    changed = True
    while changed and len(parts) > 1:
        changed = False
        for p in sorted(parts, key=lambda r: _area(shell, r.region)):
            if _area(shell, p.region) >= min_area:
                break
            nbrs = [(_touch_len(shell, p.region, q.region), n, q)
                    for n, q in enumerate(parts) if q is not p]
            nbrs = [x for x in nbrs if x[0] > 0.2]
            if not nbrs:
                continue
            nbrs.sort(key=lambda x: (-x[0], x[1]))
            nbrs[0][2].region = I.reg_merge(nbrs[0][2].region + p.region)
            parts.remove(p)
            changed = True
            break
    return parts


def _split_to_count(floor, regions, want, min_side, rng, need_light=False, min_part=MIN_ROOM):
    """Split regions into at least `want` usable pieces where the walls allow it."""
    shell = floor.shell
    total = sum(_area(shell, r) for r in regions)
    if total <= 0:
        return []
    max_area = max(min_part + 0.4, total / max(1, want) * rng.uniform(1.02, 1.14))
    parts = []
    for reg in regions:
        for p in _split(floor, reg, max_area, min_side, rng, need_light):
            parts.append(I.Room("_part", I.reg_merge(p)))
    tried = set()
    guard = 0
    while len(parts) < want and guard < 24:
        guard += 1
        cand = sorted(((i, p) for i, p in enumerate(parts) if i not in tried),
                      key=lambda t: (-_area(shell, t[1].region), t[0]))
        done = False
        for i, p in cand:
            area = _area(shell, p.region)
            if area < 2 * min_part + 0.6:
                tried.add(i)
                continue
            sub = _split(floor, p.region, area * 0.56, min_side, rng, need_light)
            if len(sub) < 2 or min(_area(shell, s) for s in sub) < min_part:
                tried.add(i)
                continue
            parts.pop(i)
            for s in sub:
                parts.append(I.Room("_part", I.reg_merge(s)))
            done = True
            break
        if not done:
            break
    return _absorb(floor, parts)


def _room_valid(floor, got, rest, amin, amax, entry_pt=None, lit_req=False, host_min=MIN_ROOM,
                touch_regions=(), require_touch=False):
    shell = floor.shell
    if not got or not rest:
        return False
    area = _area(shell, got.region)
    if not (amin - 1e-9 <= area <= amax + 1e-9):
        return False
    if _area(shell, rest) < host_min - 1e-9:
        return False
    if len(shell.components(rest)) != 1:
        return False
    bb = I.reg_bbox(got.region)
    if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.12:
        return False
    if entry_pt is not None and shell.has(got.region, entry_pt):
        return False
    if lit_req and not I.lit(floor, got.region):
        return False
    if _blocked(floor, got.region, rest):
        return False
    thin = I.thin_parts(got.region, 0.9)
    if thin and _area(shell, thin) > 0.35 * area:
        return False
    touches_rest = _touch(shell, got.region, rest, 1.25)
    if require_touch and touch_regions:
        if not any(_touch(shell, got.region, tr, 1.25) for tr in touch_regions):
            return False
    elif not touches_rest:
        if not any(_touch(shell, got.region, tr, 1.25) for tr in touch_regions):
            return False
    return True


def _corner_rects(region, w, d, rng):
    """Candidate rectangles for a corner/edge carve, seeded order."""
    out = []
    sizes = ((w, d), (d, w), (w * 0.86, d * 0.86), (w * 1.16, d * 1.16))
    for (x0, y0, x1, y1) in region:
        for ww, dd in sizes:
            ww = min(ww * rng.uniform(0.94, 1.06), max(0.1, x1 - x0))
            dd = min(dd * rng.uniform(0.94, 1.06), max(0.1, y1 - y0))
            if ww < 1.15 or dd < 1.15:
                continue
            for x, y in ((x0, y0), (x1 - ww, y0), (x0, y1 - dd), (x1 - ww, y1 - dd),
                         ((x0 + x1 - ww) / 2, y0), ((x0 + x1 - ww) / 2, y1 - dd),
                         (x0, (y0 + y1 - dd) / 2), (x1 - ww, (y0 + y1 - dd) / 2)):
                out.append((I.r4(x), I.r4(y), I.r4(x + ww), I.r4(y + dd)))
    rng.shuffle(out)
    return out


def _carve_room(floor, rooms, kind, w, d, hosts, rng, entry_pt=None, lit_req=False,
                min_host_area=None, touch_regions=(), require_touch=False, extra_regions=()):
    """Cut a room about w x d out of a host, keeping the host usable and walls clear."""
    shell = floor.shell
    target = w * d
    amin = max(MIN_ROOM, target * 0.55)
    amax = max(amin + 0.5, target * 1.95)
    for host in hosts:
        harea = _area(shell, host.region)
        host_min = max(MIN_ROOM, target * 0.52)
        if min_host_area is not None:
            host_min = max(host_min, min_host_area(host) if callable(min_host_area) else min_host_area)
        if harea < amin + host_min:
            continue
        candidates = _corner_rects(host.region, w, d, rng)
        for rect in candidates[:90]:
            got, left = I.take(floor, host.region, rect, kind)
            if not _room_valid(floor, got, left, amin, amax, entry_pt, lit_req, host_min,
                               touch_regions, require_touch):
                continue
            others = [r.region for r in rooms if r is not host] + list(extra_regions)
            if any(_blocked(floor, got.region, o) for o in others if o and floor.shell.shared(got.region, o)):
                continue
            host.region = left
            new = I.Room(kind, got.region)
            rooms.append(new)
            return new
        # fallback: divide the host with a window-safe line near the target size
        bb = I.reg_bbox(host.region)
        for axis in ("x", "y"):
            k = 0 if axis == "x" else 1
            span = bb[k + 2] - bb[k]
            if span < 3.0:
                continue
            for share in (min(0.85, max(0.15, target / max(harea, 0.1))), 0.5, 0.38, 0.62, 0.3, 0.7):
                for high_side in (False, True):
                    want = bb[k] + span * (share if high_side else 1.0 - share)
                    c = floor.find_cut(host.region, axis, want, bb[k] + 1.2, bb[k + 2] - 1.2)
                    if c is None:
                        c = _cut_line(floor, host.region, axis, want, bb[k] + 1.2, bb[k + 2] - 1.2)
                    if c is None:
                        continue
                    lo, hi = floor.halves(host.region, axis, c)
                    part, rest = (hi, lo) if high_side else (lo, hi)
                    if not part or not rest:
                        continue
                    part_r = I.reg_merge(part)
                    rest_r = I.reg_merge(rest)
                    pa = _area(shell, part_r)
                    if not (amin <= pa <= amax):
                        continue
                    if _area(shell, rest_r) < host_min or len(shell.components(rest_r)) != 1:
                        continue
                    pb = I.reg_bbox(part_r)
                    if min(pb[2] - pb[0], pb[3] - pb[1]) < 1.12:
                        continue
                    if entry_pt is not None and shell.has(part_r, entry_pt):
                        continue
                    if lit_req and not I.lit(floor, part_r):
                        continue
                    if _blocked(floor, part_r, rest_r):
                        continue
                    if require_touch and touch_regions and not any(_touch(shell, part_r, tr, 1.25) for tr in touch_regions):
                        continue
                    if not require_touch and not (_touch(shell, part_r, rest_r, 1.25) or
                                                  any(_touch(shell, part_r, tr, 1.25) for tr in touch_regions)):
                        continue
                    others = [r.region for r in rooms if r is not host] + list(extra_regions)
                    if any(_blocked(floor, part_r, o) for o in others if o and shell.shared(part_r, o)):
                        continue
                    host.region = rest_r
                    new = I.Room(kind, part_r)
                    rooms.append(new)
                    return new
    return None


def _ensure_room(floor, rooms, kind, sizes, host_kinds, rng, entry_pt=None,
                 touch_regions=(), require_touch=False, extra_regions=(), max_host_rank=None,
                 lit_req=False):
    shell = floor.shell
    hosts = [r for r in rooms if r.kind in host_kinds]
    if max_host_rank is not None:
        hosts.sort(key=lambda r: (max_host_rank(r), -_area(shell, r.region)))
    else:
        hosts.sort(key=lambda r: -_area(shell, r.region))

    def host_floor(host):
        if host.kind == "sales_floor":
            others = [_area(shell, r.region) for r in rooms if r is not host and r.kind != "stair"]
            return max(9.5, max(others, default=0.0) + 1.2)
        return MIN_ROOM

    for w, d in sizes:
        got = _carve_room(floor, rooms, kind, w, d, hosts, rng, entry_pt=entry_pt,
                          lit_req=lit_req, min_host_area=host_floor, touch_regions=touch_regions,
                          require_touch=require_touch, extra_regions=extra_regions)
        if got is not None:
            return got
    return None


# ------------------------------------------------------------------ mixed side entrance

def _mixed_side_door(floor, entry, spec):
    """The residential side door of a mixed building, as interior.shop_floor expects it."""
    if spec.get("use") != "mixed" or entry is None:
        return None
    street = set(spec.get("street_edges") or ())
    entries = [o for o in floor.openings if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
               and o["edge"] in street]
    eid = entry.get("id")

    def same(a, b):
        return a is b or (eid is not None and a.get("id") == eid) or \
            (a.get("edge"), a.get("u"), a.get("w"), a.get("kind")) == \
            (b.get("edge"), b.get("u"), b.get("w"), b.get("kind"))
    plain = [o for o in entries if o["kind"] == "door" and not same(o, entry)]
    if not plain:
        return None
    # same preference as interior.plan_floor: the last plain street door is the homes' way in
    plain.sort(key=lambda o: (o["edge"], o["u"]))
    return plain[-1]


# ------------------------------------------------------------------ customer zone

def _zone_customer(floor, front_regs, entry, rng, spec, extra_regions=()):
    shell = floor.shell
    entry_pt = I.inner_point(spec, entry, 0.5, 0.15) if entry is not None else None
    total = sum(_area(shell, r) for r in front_regs)
    want = 5 if total < 95 else (6 if total < 130 else 7)
    parts = _split_to_count(floor, front_regs, want, 1.8, rng, need_light=True)
    if not parts:
        return []
    if len(parts) == 1:
        # one wide shop only: split it once more, ignoring the facade-light preference if need be
        parts = _split_to_count(floor, parts[0].region, want, 1.6, rng, need_light=False)

    # the street door's piece is the entrance; trim an oversized entrance lobby down
    ent = None
    if entry_pt is not None:
        for p in parts:
            if shell.has(p.region, entry_pt):
                ent = p
                break
    if ent is None:
        ent = min(parts, key=lambda p: math.dist(_centre(p.region), entry_pt or _centre(p.region)))
    target_ent = max(7.0, min(12.5, total * 0.12))
    if _area(shell, ent.region) > target_ent * 1.5:
        sub = _split(floor, ent.region, target_ent * 1.25, 1.45, rng, need_light=False)
        if len(sub) >= 2:
            pick_reg = next((s for s in sub if entry_pt is not None and shell.has(s, entry_pt)), None)
            if pick_reg is not None:
                pa = _area(shell, pick_reg)
                if 4.6 <= pa <= target_ent * 1.9:
                    parts.remove(ent)
                    ent = I.Room("_front", I.reg_merge(pick_reg))
                    for s in sub:
                        if s is not pick_reg:
                            parts.append(I.Room("_front", I.reg_merge(s)))
                    parts.append(ent)
    ent.kind = "entrance"
    rooms = [ent]
    pool = [p for p in parts if p is not ent]
    _absorb(floor, pool)

    def pick(cond, score, kind):
        cand = []
        for i, p in enumerate(pool):
            if cond(p):
                cand.append((score(p, i), i, p))
        if not cand:
            return None
        cand.sort(key=lambda t: (t[0], t[1]))
        _s, i, p = cand[0]
        pool.pop(i)
        p.kind = kind
        rooms.append(p)
        return p

    def touch_any(p, regs, need=DOOR_TOUCH):
        return any(_touch(shell, p.region, r.region, need) for r in regs if r is not None)

    # keep the shop's front circulation rooms modest: the big remaining swath is the sales floor.
    # Always leave one piece for the sales floor.
    cap_check = max(13.0, min(22.0, total * 0.16))
    cap_prod = max(13.0, min(23.0, total * 0.17))
    checkout = None
    if len(pool) >= 3:
        checkout = pick(lambda p: 4.5 <= _area(shell, p.region) <= cap_check,
                        lambda p, i: (0 if touch_any(p, [ent]) else 1,
                                      0 if I.lit(floor, p.region) else 1,
                                      abs(_area(shell, p.region) - 10.0),
                                      round(math.dist(_centre(p.region), entry_pt or (0, 0)), 3), i),
                        "checkout")
    produce = None
    if len(pool) >= 2:
        produce = pick(lambda p: 4.5 <= _area(shell, p.region) <= cap_prod,
                       lambda p, i: (0 if I.lit(floor, p.region) else 1,
                                     0 if touch_any(p, [ent, checkout]) else 1,
                                     abs(_area(shell, p.region) - 10.0),
                                     round(math.dist(_centre(p.region), entry_pt or (0, 0)), 3), i),
                       "produce")
    sales = None
    if pool:
        sales = max(pool, key=lambda p: (_area(shell, p.region), 1 if I.lit(floor, p.region) else 0))
        pool.remove(sales)
        sales.kind = "sales_floor"
        rooms.append(sales)
        # grow the sales floor through every leftover piece it touches (and through
        # pieces that connect via other leftovers), so no front sliver becomes a stockroom
        moved = True
        while moved and pool:
            moved = False
            for p in sorted(list(pool), key=lambda r: -_area(shell, r.region)):
                if _touch_len(shell, sales.region, p.region) > 0.25:
                    sales.region = I.reg_merge(sales.region + p.region)
                    pool.remove(p)
                    moved = True
        # a piece cut off from the sales floor by the entry strip joins the best
        # customer neighbour it touches (not the entrance, which stays a small foyer)
        while pool:
            done = False
            for p in sorted(list(pool), key=lambda r: -_area(shell, r.region)):
                nbrs = [(_touch_len(shell, p.region, r.region), n, r)
                        for n, r in enumerate(rooms) if r.kind != "entrance"]
                nbrs = [x for x in nbrs if x[0] > 0.25]
                if nbrs:
                    nbrs.sort(key=lambda x: (0 if x[2].kind == "sales_floor" else 1, -x[0], x[1]))
                    host = nbrs[0][2]
                    host.region = I.reg_merge(host.region + p.region)
                    pool.remove(p)
                    done = True
                    break
            if not done:
                p = max(pool, key=lambda r: _area(shell, r.region))
                if _touch_len(shell, ent.region, p.region) > 0.25:
                    ent.region = I.reg_merge(ent.region + p.region)
                elif sales is not None:
                    sales.region = I.reg_merge(sales.region + p.region)
                else:
                    p.kind = "sales_floor"
                    rooms.append(p)
                pool.remove(p)

    def balance_sales():
        nonlocal sales
        sales = next((r for r in rooms if r.kind == "sales_floor"), None)
        if sales is None:
            return
        others = [r for r in rooms if r is not sales and r.kind != "entrance"]
        big = max(others, key=lambda r: _area(shell, r.region)) if others else None
        if big is not None and _area(shell, big.region) > _area(shell, sales.region) * 1.02 \
                and big.kind in ("checkout", "produce", "customer_service", "deli", "bakery"):
            sales.kind, big.kind = big.kind, sales.kind
            sales = big

    balance_sales()

    # ensure the basic customer program survives even if the shop was one narrow piece
    for kind in ("checkout", "produce", "sales_floor", "customer_service"):
        if any(r.kind == kind for r in rooms):
            continue
        sizes = {"checkout": ((3.0, 2.6), (2.5, 2.4), (2.2, 2.2)),
                 "produce": ((2.8, 2.6), (2.4, 2.4), (2.2, 2.0)),
                 "sales_floor": ((3.4, 3.0), (3.0, 2.8), (2.8, 2.4)),
                 "customer_service": ((2.4, 2.0), (2.2, 2.0), (2.0, 1.9))}[kind]
        touch = [ent] + [r for r in rooms if r.kind in ("checkout", "sales_floor", "produce")]
        host_kinds = ("sales_floor", "checkout", "produce", "entrance")
        if kind == "sales_floor":
            host_kinds = ("checkout", "produce", "storage", "entrance")
        _ensure_room(floor, rooms, kind, sizes, host_kinds, rng,
                     entry_pt=entry_pt, touch_regions=[r.region for r in touch],
                     extra_regions=extra_regions)

    # on larger plates the front has room for one or two fresh service counters;
    # they are carved small so the sales floor stays the largest room on the floor.
    counters = []
    if total >= 86:
        counters.append("deli" if rng.random() < 0.5 else "bakery")
    if total >= 140:
        counters.append("bakery" if counters[0] == "deli" else "deli")
    for kind in counters:
        if any(r.kind == kind for r in rooms):
            continue
        _ensure_room(floor, rooms, kind, ((3.0, 2.8), (2.6, 2.5), (2.2, 2.2)),
                     ("sales_floor", "produce", "checkout"), rng, entry_pt=entry_pt,
                     touch_regions=[r.region for r in rooms if r.kind in ("sales_floor", "checkout", "produce", "entrance")],
                     extra_regions=extra_regions)

    # the sales floor should be the biggest room on the floor; if a carved room or
    # an odd plate left produce/checkout larger, exchange their roles.
    balance_sales()
    return rooms


# ------------------------------------------------------------------ back of house

def _zone_back(floor, back_regs, rng, entry_pt, extra_regions=(), mixed_hall=None):
    shell = floor.shell
    total = sum(_area(shell, r) for r in back_regs)
    if not back_regs:
        return []
    want = 5 if total < 24 else (5 if total < 78 else 6)
    parts = _split_to_count(floor, back_regs, want, 1.55, rng, need_light=False)
    if not parts:
        return []
    rooms = []

    def take_part(kind, cond, score):
        cand = []
        for i, p in enumerate(parts):
            if cond(p):
                cand.append((score(p, i), i, p))
        if not cand:
            return None
        cand.sort(key=lambda t: (t[0], t[1]))
        _s, i, p = cand[0]
        parts.pop(i)
        p.kind = kind
        rooms.append(p)
        return p

    # stockroom: the largest back piece
    storage = take_part("storage", lambda p: True,
                        lambda p, i: (-_area(shell, p.region), i))
    # manager office: lit and on the smaller side when a windowed piece exists
    office = take_part("office", lambda p: _area(shell, p.region) >= 4.3 and I.lit(floor, p.region),
                       lambda p, i: (abs(_area(shell, p.region) - 6.5), i))
    if office is None:
        office = take_part("manager_office", lambda p: _area(shell, p.region) >= 4.3,
                           lambda p, i: (abs(_area(shell, p.region) - 6.5), i))
    # staff room: prefer a window, touching storage or the side hall
    def near_anchor(p):
        return ((storage is not None and _touch(shell, p.region, storage.region)) or
                (mixed_hall is not None and _touch(shell, p.region, mixed_hall.region)))
    staff = take_part("staff_room", lambda p: _area(shell, p.region) >= 4.3,
                      lambda p, i: (0 if I.lit(floor, p.region) else 1,
                                    0 if near_anchor(p) else 1,
                                    abs(_area(shell, p.region) - 8.0), i))
    # cold room: usually internal (no window preferred), beside storage/staff
    def near_back(p):
        regs = [r for r in (storage, staff) if r is not None]
        return any(_touch(shell, p.region, r.region) for r in regs)
    cold = take_part("cold_storage", lambda p: _area(shell, p.region) >= 4.3,
                     lambda p, i: (1 if I.lit(floor, p.region) else 0,
                                   0 if near_back(p) else 1,
                                   abs(_area(shell, p.region) - 6.0), i))
    bathroom = take_part("bathroom", lambda p: _area(shell, p.region) >= 4.2,
                         lambda p, i: (0 if near_back(p) else 1,
                                       abs(_area(shell, p.region) - 5.0), i))

    # spare back pieces become overflow storage or grow the stockroom/staff room
    for p in sorted(list(parts), key=lambda r: _area(shell, r.region)):
        if _area(shell, p.region) >= 4.3:
            nbrs = [(_touch_len(shell, p.region, r.region), n, r)
                    for n, r in enumerate(rooms) if r.kind in ("storage", "staff_room")]
            nbrs = [x for x in nbrs if x[0] > 0.35]
            if nbrs:
                nbrs.sort(key=lambda x: (-x[0], x[1]))
                nbrs[0][2].region = I.reg_merge(nbrs[0][2].region + p.region)
                parts.remove(p)
                continue
            p.kind = "storage"
            rooms.append(p)
            parts.remove(p)
    for p in list(parts):
        if _area(shell, p.region) > 0.05:
            p.kind = "storage"
            rooms.append(p)
        parts.remove(p)

    # anything the split could not place is carved out of spare back rooms
    def ensure_back(kind, sizes, lit_req=False):
        if any(r.kind == kind for r in rooms):
            return
        host_kinds = ("storage", "staff_room", "manager_office", "office", "storage_extra")
        touch = [r.region for r in rooms if r.kind in ("storage", "staff_room")]
        extra = list(extra_regions)
        if mixed_hall is not None:
            extra.append(mixed_hall.region)
        got = _ensure_room(floor, rooms, kind, sizes, host_kinds, rng,
                           entry_pt=entry_pt, lit_req=lit_req,
                           touch_regions=touch, extra_regions=extra)
        return got

    ensure_back("storage", ((3.2, 3.0), (2.8, 2.8), (2.4, 2.4)))
    ensure_back("staff_room", ((3.0, 2.8), (2.6, 2.5), (2.2, 2.2)))
    ensure_back("cold_storage", ((2.4, 2.2), (2.2, 2.0), (2.0, 2.0)))
    ensure_back("bathroom", ((2.1, 2.2), (2.0, 2.0), (1.8, 1.9)))
    if not any(r.kind in ("office", "manager_office") for r in rooms):
        got = _ensure_room(floor, rooms, "office", ((2.5, 2.2), (2.2, 2.0), (2.0, 2.0)),
                           ("storage", "staff_room"), rng, entry_pt=entry_pt, lit_req=True,
                           touch_regions=[r.region for r in rooms if r.kind in ("storage", "staff_room")],
                           extra_regions=extra_regions)
        if got is None:
            got = _ensure_room(floor, rooms, "manager_office", ((2.5, 2.2), (2.2, 2.0), (2.0, 2.0)),
                               ("storage", "staff_room"), rng, entry_pt=entry_pt, lit_req=False,
                               touch_regions=[r.region for r in rooms if r.kind in ("storage", "staff_room")],
                               extra_regions=extra_regions)
    return rooms


# ------------------------------------------------------------------ final stabilising pass

def _missing(rooms):
    have = {r.kind for r in rooms if _room_area(r) >= 4.05}
    need = []
    for kind in FRONT_REQ + BACK_REQ:
        if kind not in have:
            need.append(kind)
    if not ({"office", "manager_office"} & have):
        need.append("office")
    return need


def _room_area(room):
    return sum((r[2] - r[0]) * (r[3] - r[1]) for r in room.region)


def _merge_unreachable(floor, st, all_rooms, stair_room, entry, spec):
    shell = floor.shell
    if entry is not None:
        at = I.room_at(shell, all_rooms, I.inner_point(spec, entry))
        starts = [at if at is not None else 0]
    else:
        starts = [0]
    for _ in range(12):
        _pairs, _doors, lost = I.connect(floor, st, all_rooms, starts)
        if not lost:
            return
        best = None
        for i in lost:
            for j, other in enumerate(all_rooms):
                if j == i:
                    continue
                length = I.touch_length(shell, all_rooms[i].region, other.region)
                if length > 0.05 and all_rooms[i].kind != "stair":
                    score = (j not in lost, other.kind != "stair", length)
                    if best is None or score > best[0]:
                        best = (score, i, j)
        if best is None:
            return
        _s, i, j = best
        all_rooms[j].region = I.reg_merge(all_rooms[j].region + all_rooms[i].region)
        gone = all_rooms.pop(i)
        if gone is stair_room and all_rooms[j].kind == "stair":
            stair_room.region = all_rooms[j].region
        starts = [s - 1 if s > i else s for s in starts]


def _clean_unique(floor, all_rooms, stair_room, entry_pt):
    """Repair/shave may split a wrapped room into same-kind fragments; keep one of each
    important kind, turning sales-floor fragments into fresh counters and folding/merging
    the rest into a neighbour so no duplicate sales floor, checkout or office remains."""
    shell = floor.shell
    unique = ("entrance", "checkout", "produce", "sales_floor", "customer_service",
              "deli", "bakery", "cold_storage", "staff_room", "bathroom", "office",
              "manager_office")
    changed = True
    touched = False
    while changed:
        changed = False
        for kind in unique:
            same = [r for r in all_rooms if r.kind == kind and r is not stair_room]
            if len(same) < 2:
                continue
            if kind == "entrance" and entry_pt is not None:
                keep = next((r for r in same if shell.has(r.region, entry_pt)), None)
                if keep is None:
                    keep = max(same, key=_room_area)
            else:
                keep = max(same, key=_room_area)
            extra = min((r for r in same if r is not keep), key=_room_area)
            relabeled = False
            if kind == "sales_floor" and _room_area(extra) >= 4.3:
                for cand in ("deli", "bakery"):
                    if not any(r.kind == cand for r in all_rooms if r is not extra):
                        extra.kind = cand
                        relabeled = True
                        break
            if relabeled:
                changed = True
                touched = True
                continue
            nbrs = [(I.touch_length(shell, extra.region, r.region), n, r)
                    for n, r in enumerate(all_rooms)
                    if r is not extra and r is not stair_room and r.kind != "stair"]
            nbrs = [x for x in nbrs if x[0] > 0.25]
            if nbrs:
                nbrs.sort(key=lambda x: (0 if x[2].kind == "sales_floor" else 1, -x[0], x[1]))
                host = nbrs[0][2]
                host.region = I.reg_merge(host.region + extra.region)
                all_rooms.remove(extra)
                changed = True
                touched = True
            else:
                extra.kind = "storage"
                changed = True
                touched = True
    # a tiny remnant of a stockroom / toilet joins its neighbour; repair keeps 2.6 m2
    # rooms of those kinds, but a floor should not be left with a pocket smaller than a door
    for r in list(all_rooms):
        if r is stair_room or r.kind == "stair":
            continue
        if _room_area(r) >= 4.0:
            continue
        nbrs = [(I.touch_length(shell, r.region, o.region), n, o)
                for n, o in enumerate(all_rooms) if o is not r and o is not stair_room and o.kind != "stair"]
        nbrs = [x for x in nbrs if x[0] > 0.15]
        if nbrs:
            nbrs.sort(key=lambda x: (-x[0], x[1]))
            host = nbrs[0][2]
            host.region = I.reg_merge(host.region + r.region)
            all_rooms.remove(r)
            touched = True
        elif _room_area(r) >= 0.3:
            r.kind = "storage" if r.kind != "storage" else r.kind
    return touched


def _balance_sales_final(floor, rooms):
    shell = floor.shell
    sales = [r for r in rooms if r.kind == "sales_floor"]
    if len(sales) != 1:
        return
    s = sales[0]
    others = [r for r in rooms if r is not s and r.kind in
              ("checkout", "produce", "customer_service", "deli", "bakery")]
    if not others:
        return
    big = max(others, key=_room_area)
    if _room_area(big) > _room_area(s) * 1.02:
        s.kind, big.kind = big.kind, s.kind


def _finish(floor, free, st, stair_room, rooms, rng, entry, level, spec):
    shell = floor.shell
    entry_pt = I.inner_point(spec, entry, 0.5, 0.2) if (level == 0 and entry is not None) else None
    for _attempt in range(10):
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
            stair_room.region = I.reg_merge([rect for st_r in stairs for rect in st_r.region])
            all_rooms = [r for r in all_rooms if r.kind != "stair" or r is stair_room]
        _merge_unreachable(floor, st, all_rooms, stair_room, entry, spec)
        # interior.plan_floor renames a windowless office to storage; make the manager's
        # office an explicit manager_office when it lost its window to a shave instead.
        for r in all_rooms:
            if r.kind == "office" and r is not stair_room and not I.lit(floor, r.region):
                if not any(o.kind == "manager_office" for o in all_rooms if o is not r):
                    r.kind = "manager_office"
                else:
                    r.kind = "storage"
        touched = _clean_unique(floor, all_rooms, stair_room, entry_pt)
        if touched:
            # give repair/shave another pass to settle the merged regions
            _merge_unreachable(floor, st, all_rooms, stair_room, entry, spec)
            rooms = [r for r in all_rooms if r.kind != "stair"]
            if _attempt < 9:
                continue
        rooms = [r for r in all_rooms if r.kind != "stair"]
        _balance_sales_final(floor, rooms)
        missing = _missing(rooms)
        if not missing:
            break
        progress = False
        sizes = {"entrance": ((2.4, 2.0), (2.0, 2.0)),
                 "checkout": ((3.0, 2.6), (2.5, 2.4), (2.2, 2.2)),
                 "produce": ((2.8, 2.6), (2.4, 2.4), (2.2, 2.0)),
                 "sales_floor": ((3.4, 3.0), (3.0, 2.8), (2.8, 2.4)),
                 "customer_service": ((2.4, 2.0), (2.1, 2.0), (2.0, 1.8)),
                 "storage": ((3.2, 3.0), (2.8, 2.8), (2.4, 2.4)),
                 "staff_room": ((3.0, 2.8), (2.6, 2.5), (2.2, 2.2)),
                 "cold_storage": ((2.4, 2.2), (2.2, 2.0), (2.0, 2.0)),
                 "bathroom": ((2.1, 2.2), (2.0, 2.0), (1.8, 1.9)),
                 "office": ((2.5, 2.2), (2.2, 2.0), (2.0, 2.0)),
                 "manager_office": ((2.5, 2.2), (2.2, 2.0), (2.0, 2.0))}
        for kind in missing:
            if kind == "office" and any(r.kind in ("office", "manager_office") for r in rooms):
                continue
            host_kinds = ("sales_floor", "storage", "staff_room", "checkout", "produce",
                          "entrance", "cold_storage", "bathroom")
            if kind == "sales_floor":
                cands = [r for r in rooms if r.kind in ("checkout", "produce", "customer_service", "storage")]
                if cands:
                    big = max(cands, key=_room_area)
                    big.kind = "sales_floor"
                    progress = True
                    continue
            got = _ensure_room(floor, rooms, kind, sizes[kind], host_kinds, rng,
                               entry_pt=entry_pt, lit_req=(kind == "office"))
            if got is not None:
                progress = True
        if not progress:
            break
    return rooms


# ------------------------------------------------------------------ entry point

def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    shell = floor.shell
    if level != 0:
        return I.office_floor(floor, free, st, stair_room, rng)
    if not free:
        return []
    side_door = _mixed_side_door(floor, entry, spec)
    base = I.shop_floor(floor, free, st, stair_room, rng, entry, side_door)
    halls, fronts, backs = [], [], []
    for r in base:
        if r.kind == "hall":
            halls.append(r)
        elif r.kind == "shop":
            fronts.append(r.region)
        else:
            backs.append(r.region)
    # mixed buildings keep the side-entrance hall; if shop_floor could not make one
    # (a narrow/blocked route), try the same window-safe hall path here.
    if side_door is not None and not halls:
        step, _wall = I.doorstep(floor, st, stair_room, free)
        if step is not None:
            start = I.inner_point(spec, side_door, 0.5, 0.5)
            way = I.hall_path(floor, free, start, step)
            if way and _area(shell, way) < 0.4 * _area(shell, free):
                rest = I.reg_sub(free, way)
                if rest and not any(floor.blocks(s) for s in shell.shared(way, rest)):
                    halls.append(I.Room("hall", way))
                    # drop base regions covered by this hall and re-cut what remains
                    hall_reg = halls[0].region
                    new_front, new_back = [], []
                    for reg in fronts:
                        rem = I.reg_sub(reg, hall_reg)
                        for comp in shell.components(rem):
                            if _area(shell, comp) > 4.35:
                                new_front.append(comp)
                    for reg in backs:
                        rem = I.reg_sub(reg, hall_reg)
                        for comp in shell.components(rem):
                            if _area(shell, comp) > 4.35:
                                new_back.append(comp)
                    fronts, backs = new_front, new_back
    hall_regs = [r.region for r in halls]
    entry_pt = I.inner_point(spec, entry, 0.5, 0.15) if entry is not None else None
    extra = [stair_room.region] + hall_regs
    customer = _zone_customer(floor, fronts, entry, rng, spec, extra_regions=extra) if fronts else []
    mixed_hall = halls[0] if halls else None
    service = _zone_back(floor, backs, rng, entry_pt, extra_regions=extra, mixed_hall=mixed_hall) if backs else []
    rooms = halls + customer + service
    return _finish(floor, free, st, stair_room, rooms, rng, entry, level, spec)
