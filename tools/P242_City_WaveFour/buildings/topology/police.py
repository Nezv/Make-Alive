"""Police station floor plans (P279, Nez 12-14). Plain Python, no bpy.

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Called by interior.plan_floor for spec["program"] == "police" (city_layout.PROGRAM). `free` is the floor
left after the stair core; rooms are returned with plain lowercase kinds, and interior.py then repairs,
shaves and links them exactly as for any other building (doors become a tree from the street door).

Room program (the counts test_police.py checks per building):
  ground  reception (the public entrance, front desk behind its counter), waiting, interview x2-3,
          booking, holding_corridor, cell x3-6 (along the holding corridor, behind booking),
          evidence, armory (at the back), locker_room (with showers), toilet x1+, corridor
  upper   corridor, bullpen (open-plan detectives), chief_office, briefing, records, break_room,
          radio_room, toilet x1+   (on every upper floor)

Every corridor leg is at least 1.57 m wide (SPECS 6.15, CW in interior.py). Every cell and the booking
opens off the holding corridor by a door-sized usable wall run (DOOR_TOUCH): the holding block is
validated without thin corridor arms, can wrap a corner with an L-shaped corridor on tight floors, and
the finish pass swaps/reassigns a stranded room with a safe neighbour (or a spare cell) rather than
leaving it off the corridor. Walls are only ever placed with floor.find_cut / floor.settle (via
interior.take), so no wall stands across a window. Same seed, same plan: the only randomness is the
`rng` handed in, and every choice that could depend on iteration order is sorted by geometry first.
"""
import math

import interior as I

CW = I.CW                     # 1.57 m
DOOR_TOUCH = 1.32             # a shared wall run a doorway can fit in (hole 1.14 + jambs)


# ------------------------------------------------------------------ small helpers

def _area(shell, region):
    return shell.reg_area(region) if region else 0.0


def _valid(floor, got, rest, amin, amax):
    """A carved room of usable size whose walls against the rest stand clear of the openings."""
    shell = floor.shell
    if not got or not rest:
        return False
    size = _area(shell, got.region)
    if not (amin <= size <= amax):
        return False
    bb = I.reg_bbox(got.region)
    if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.05:
        return False
    return not any(floor.blocks(s) for s in shell.shared(got.region, rest))


def _touches(shell, region, others, need=DOOR_TOUCH):
    return any(I.usable_segments(shell, region, other, need) for other in others if other)


def _take(floor, region, rect, kind, amin, amax, touch=()):
    """interior.take plus the checks above; (room, rest) or (None, region)."""
    got, rest = I.take(floor, region, rect, kind)
    if not _valid(floor, got, rest, amin, amax):
        return None, region
    if touch and not _touches(floor.shell, got.region, list(touch)):
        return None, region
    return got, rest


def _centre(region):
    bb = I.reg_bbox(region)
    return ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)


def _corners(bb):
    """Bounding-box corners in a fixed order: far corner first is the caller's job."""
    return [(bb[0], bb[1], 1, 1), (bb[2], bb[1], -1, 1), (bb[0], bb[3], 1, -1), (bb[2], bb[3], -1, -1)]


def _anchored(bb, x, y, sx, sy, w, d):
    x0, x1 = sorted((x, x + sx * w))
    y0, y1 = sorted((y, y + sy * d))
    return (x0, y0, x1, y1)


def _blocked(floor, a, b, t=None):
    return any(floor.blocks(s, t) for s in floor.shell.shared(a, b))


def _corridor_ok(shell, region):
    """No leg of this region is narrower than a corridor (CW, 2 cm snap tolerance)."""
    return bool(region) and not I.thin_parts(region, CW - 0.02)


def _cut_line(floor, region, axis, want, lo, hi):
    """A window-safe cut line near `want`, without Floor.find_cut's sliver rule (which rejects
    every line on the small hosts _ensure works with: hard lines are closer than 0.95 m apart)."""
    shell = floor.shell
    for step in range(31):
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


def _blocked_any(floor, region, others, t=None):
    """Would repair() fold this region into a neighbour? (a wall of it stands across an opening)"""
    return any(any(floor.blocks(s, t) for s in floor.shell.shared(region, other))
               for other in others if other)


# ------------------------------------------------------------------ the staff corridor (upper floors, and a fallback)

def _staff_corridor(floor, free, st, stair_room, rng):
    """A straight corridor past the stair core's door, as in interior.corridor_for but >= CW wide."""
    shell = floor.shell
    core = I.reg_bbox(stair_room.region)
    k = 1 if st["axis"] == "y" else 0
    along = 1 - k
    face = core[k] if st["end"] == "lo" else core[k + 2]
    sign = -1 if st["end"] == "lo" else 1
    bb = I.reg_bbox(free)
    width = rng.uniform(CW + 0.08, CW + 0.30)

    def strip(a, b, c0, c1):
        return (a, c0, b, c1) if k == 1 else (c0, a, c1, b)

    for i in range(70):
        near = face + sign * i * 0.05
        far = near + sign * width
        c0, c1 = sorted((near, far))
        if c0 < bb[k] + 0.9 or c1 > bb[k + 2] - 0.9:
            continue
        before, after = c0 - bb[k], bb[k + 2] - c1
        if 0.05 < before < 2.6 or 0.05 < after < 2.6:
            continue
        a_want = min(bb[along] + rng.uniform(3.2, 4.6), core[along])
        b_want = max(bb[along + 2] - rng.uniform(3.2, 4.6), core[along + 2])
        axis = "x" if along == 0 else "y"
        seed_strip = I.reg_inter(free, strip(bb[along], bb[along + 2], c0, c1)) or free
        a = floor.find_cut(seed_strip, axis, a_want, bb[along] + 2.4, core[along + 2] - 1.3, reach=2.0)
        b = floor.find_cut(seed_strip, axis, b_want, core[along] + 1.3, bb[along + 2] - 2.4, reach=2.0)
        a = core[along] if a is None else a
        b = core[along + 2] if b is None else b
        got = shell.tidy(I.reg_inter(free, strip(a, b, c0, c1)))
        if not got:
            continue
        rest = I.reg_sub(free, got)
        if any(floor.blocks(s) for s in shell.shared(got, rest)):
            continue
        if i:
            n0, n1 = sorted((near, face))
            neck = I.reg_inter(free, strip(core[along], core[along + 2], n0, n1))
            got = I.reg_merge(got + I.reg_sub(neck, got))
        got = max(shell.components(got), key=shell.reg_area)
        if not I.usable_segments(shell, stair_room.region, got, 1.2):
            continue
        if not _corridor_ok(shell, got):
            continue
        return got
    return None


def _spine_to_far(floor, free, st, stair_room, rng):
    """Fallback circulation: a window-safe hall from the stair doorstep to the far end of the floor.

    Several inset goals are tried (farthest first): a corner right against a chamfer or a
    curtain wall can make the hall's boundary cross an opening, which repair would fold away."""
    shell = floor.shell
    step, _wall = I.doorstep(floor, st, stair_room, free)
    if step is None:
        return None
    bb = I.reg_bbox(free)
    total = _area(shell, free)
    goals = []
    for inset in (1.0, 1.5, 2.0, 2.5, 3.0, 3.5):
        for x in (bb[0] + inset, bb[2] - inset):
            for y in (bb[1] + inset, bb[3] - inset):
                if bb[0] + 0.2 < x < bb[2] - 0.2 and bb[1] + 0.2 < y < bb[3] - 0.2:
                    goals.append((x, y))
    # a coarse grid inside odd footprints (a cut corner can put every bbox corner in the notch)
    for i in range(7):
        for j in range(7):
            x = bb[0] + (bb[2] - bb[0]) * (0.12 + 0.76 * i / 6)
            y = bb[1] + (bb[3] - bb[1]) * (0.12 + 0.76 * j / 6)
            goals.append((x, y))
    goals = sorted(set((round(x, 4), round(y, 4)) for x, y in goals),
                   key=lambda p: (-math.dist(p, step), p[0], p[1]))
    min_area, max_area = max(4.6, total * 0.06), total * 0.55
    for x, y in goals:
        if not shell.has(free, (x, y)):
            continue
        hall = I.hall_path(floor, free, step, (x, y))
        if not hall:
            continue
        area = _area(shell, hall)
        if not (min_area <= area <= max_area) or not shell.has(hall, (x, y)):
            continue
        rest = I.reg_sub(free, hall)
        if any(floor.blocks(s) for s in shell.shared(hall, rest)):
            continue
        if len(shell.components(hall)) != 1:
            continue
        if not I.usable_segments(shell, stair_room.region, hall, 1.2):
            continue
        if _corridor_ok(shell, hall):
            return hall
    return None


# ------------------------------------------------------------------ rooms against the core

_CORE_SIZES = {"toilet": (2.0, 2.7), "records": (3.4, 3.0), "radio_room": (3.0, 2.8),
               "break_room": (3.6, 3.0), "briefing": (4.2, 3.4), "chief_office": (3.8, 3.2)}


def _by_core(floor, free, stair_room, kinds, corridor):
    """Rooms against the core's sides, clear of its door (after interior.rooms_by_core, own sizes)."""
    shell = floor.shell
    core = I.reg_bbox(stair_room.region)
    rooms, rest = [], free
    spots = [(side, end) for end in (1, 0, 2) for side in (2, 0, 3, 1)]
    for kind in kinds:
        for n, (side, end) in enumerate(spots):
            wide, deep = _CORE_SIZES[kind]
            if side in (0, 2):
                x0, x1 = (core[2], core[2] + min(wide, deep)) if side == 2 else (core[0] - min(wide, deep), core[0])
                run = max(wide, deep)
                y0 = (core[1], core[3] - run, (core[1] + core[3] - run) / 2)[end]
                y1 = y0 + run
            else:
                y0, y1 = (core[3], core[3] + min(wide, deep)) if side == 3 else (core[1] - min(wide, deep), core[1])
                run = max(wide, deep)
                x0 = (core[0], core[2] - run, (core[0] + core[2] - run) / 2)[end]
                x1 = x0 + run
            rect = (x0, y0, x1, y1)
            depth = min(wide, deep)
            if shell.reg_area(I.reg_inter(rest, rect)) < wide * deep * 0.8:
                continue
            got, left = _take(floor, rest, rect, kind, wide * deep * 0.8, wide * deep * 2.1,
                              touch=[corridor])
            if not got:
                # a core room may instead open off the open floor that stays behind it
                got2, left2 = I.take(floor, rest, rect, kind)
                if _valid(floor, got2, left2, wide * deep * 0.8, wide * deep * 2.1) and \
                        _touches(shell, got2.region, [corridor, left2]):
                    got, left = got2, left2
                else:
                    continue
            if _area(shell, left) < 14:
                continue
            if _blocked_any(floor, got.region,
                            [corridor, stair_room.region] + [r.region for r in rooms]):
                continue
            rooms.append(got)
            rest = left
            spots.pop(n)
            break
    return rooms, rest


# ------------------------------------------------------------------ carving a named room out of a host room

def _has_door(floor, st, got, neighbours, walls):
    return any(I.door_choices(floor, st, got, nb, I.HOLE_W, walls) for nb in neighbours)


def _ensure(floor, rooms, kind, w, d, touch_regions, host_kinds, rng=None, entry_pt=None, st=None,
            require_touch=False, preserve=None, extra_regions=()):
    """Cut `kind` (about w x d) out of a host room, opening off a touch region or the host itself.

    First choice: split the host with split_rooms (its cuts are window-safe by construction) and
    rename one part. The part must keep a door-sized run against a touch region or the host's
    remainder, and none of its walls may stand across an opening (repair would fold it away).
    The street-door point is never carved away and reception/corridor hosts are the caller's choice.
    """
    shell = floor.shell
    amin, amax = max(4.7, w * d * 0.5), w * d * 2.3

    def preserves(host, rest_region):
        """Splitting `host` must not drop the preserved kind (e.g. cells) below its minimum."""
        if preserve is None:
            return True
        pkind, pmin = preserve
        if host.kind != pkind:
            return True   # splitting another kind cannot reduce the preserved kind's count
        have = sum(1 for r in rooms if r is not host and r.kind == pkind and _area(shell, r.region) >= 4.3)
        have += sum(1 for c in shell.components(rest_region) if _area(shell, c) >= 4.3)
        return have >= pmin
    hosts = sorted((r for r in rooms if r.kind in host_kinds),
                   key=lambda r: (r.kind != "storage", -_area(shell, r.region)))
    others_all = [r.region for r in rooms] + list(extra_regions)
    for host in hosts:
        harea = _area(shell, host.region)
        if harea < amin + 4.0:
            continue
        def attempt(part, rest):
            if not (amin <= _area(shell, part) <= amax):
                return None
            if entry_pt is not None and shell.has(part, entry_pt):
                return None
            if _blocked_any(floor, part, [rest] + others_all) or \
                    _blocked_any(floor, part, list(extra_regions), t=I.TC):
                return None
            if require_touch:
                if not _touches(shell, part, list(touch_regions)):
                    return None
            elif not _touches(shell, part, list(touch_regions) + [rest]):
                return None
            if st is not None:
                got_room = I.Room(kind, [tuple(r) for r in part])
                nbs = [I.Room(r.kind, r.region) for r in rooms if r is not host]
                nbs.append(I.Room(host.kind, rest))
                nbs += [I.Room("stair", [tuple(r) for r in reg]) for reg in extra_regions]
                walls = I.wall_rects(floor, rooms + [got_room]) + I.lobby_wall(st)
                if not _has_door(floor, st, got_room, nbs, walls):
                    return None
            if not preserves(host, rest):
                return None
            comps = sorted(shell.components(rest), key=shell.reg_area, reverse=True)
            if host.kind == "cell" and kind != "cell":
                # the cell left behind must still open off the holding corridor
                hreg = next((r.region for r in rooms if r.kind == "holding_corridor"), None)
                if hreg and not _touches(shell, comps[0], [hreg]):
                    return None
            if kind != host.kind and sum(1 for r in rooms if r.kind == host.kind) == 1 \
                    and _area(shell, comps[0]) < 4.3:
                return None
            if kind != host.kind and sum(1 for r in rooms if r.kind == host.kind) == 1 \
                    and any(_area(shell, c) >= 4.3 for c in comps[1:]):
                return None   # would leave a second room of the donor's kind behind
            host.region = comps[0]
            for extra in comps[1:]:
                rooms.append(I.Room(host.kind, extra))
            got = I.Room(kind, I.reg_merge(part))
            rooms.append(got)
            return got

        # first: single window-safe halves of narrow hosts split_rooms cannot cut (min_side)
        hbb = I.reg_bbox(host.region)
        for axis in ("y", "x"):
            k = 0 if axis == "x" else 1
            span = hbb[k + 2] - hbb[k]
            if span < 3.4:
                continue
            for frac in (0.5, 0.42, 0.58, 0.35, 0.65):
                c = _cut_line(floor, host.region, axis, hbb[k] + span * frac,
                              hbb[k] + 1.6, hbb[k + 2] - 1.6)
                if c is None:
                    continue
                low, high = floor.halves(host.region, axis, c)
                for part, rest in ((low, high), (high, low)):
                    if part and rest:
                        got = attempt(I.reg_merge(part), I.reg_merge(rest))
                        if got is not None:
                            return got
        if rng is not None:
          for max_area_try in dict.fromkeys(
                  (max(amin * 1.3, min(w * d * 1.7, harea * 0.45)), amin * 1.6, w * d * 1.15)):
            parts = I.split_rooms(floor, host.region, max_area_try, 2.0, rng)
            if len(parts) > 1:
                ranked = sorted(parts, key=lambda p: (not (amin <= _area(shell, p) <= amax),
                                                      abs(_area(shell, p) - w * d)))
                for part in ranked:
                    rest = I.reg_merge([r for p in parts if p is not part for r in p])
                    got = attempt(part, rest)
                    if got is not None:
                        return got
        # fallback: a corner rectangle out of the host
        bb = I.reg_bbox(host.region)
        for x, y, sx, sy in _corners(bb):
          for ww, dd in dict.fromkeys(((w, d), (d, w), (w * 0.85, d * 0.85), (w * 1.18, d * 1.18))):
            rect = _anchored(bb, x, y, sx, sy, ww, dd)
            got, left = I.take(floor, host.region, rect, kind)
            if not _valid(floor, got, left, amin, amax):
                continue
            if entry_pt is not None and shell.has(got.region, entry_pt):
                continue
            if _area(shell, left) < max(7.0, 0.35 * harea):
                continue
            if not preserves(host, left):
                continue
            if kind != host.kind and sum(1 for r in rooms if r.kind == host.kind) == 1:
                lcomps = shell.components(left)
                if not lcomps or max(_area(shell, c) for c in lcomps) < 4.3:
                    continue
            if _blocked_any(floor, got.region, [left] + others_all) or \
                    _blocked_any(floor, got.region, list(extra_regions), t=I.TC):
                continue
            if require_touch:
                if not _touches(shell, got.region, list(touch_regions)):
                    continue
            elif not _touches(shell, got.region, list(touch_regions) + [left]):
                continue
            if st is not None:
                nbs = [I.Room(r.kind, r.region) for r in rooms if r is not host]
                nbs.append(I.Room(host.kind, left))
                nbs += [I.Room("stair", [tuple(r) for r in reg]) for reg in extra_regions]
                walls = I.wall_rects(floor, rooms + [got]) + I.lobby_wall(st)
                if not _has_door(floor, st, got, nbs, walls):
                    continue
            host.region = left
            rooms.append(got)
            return got
    return None


def _merge_leftovers(floor, rooms, pool, fallback_kind="storage"):
    """Every unassigned chunk joins the neighbour it shares most wall with (or becomes storage).

    A chunk whose wall against a room stands across an opening is never folded into a named room
    repair() would then fold that room away; such chunks go to storage/reception/corridor/bullpen."""
    shell = floor.shell
    safe = ("storage", "reception", "corridor", "bullpen")
    for chunk in sorted(pool, key=lambda c: _area(shell, c)):
        if _area(shell, chunk) >= 13 and not any(I.touch_length(shell, chunk, r.region) > 0.4 for r in rooms):
            rooms.append(I.Room(fallback_kind, chunk))
            continue
        best, best_touch = None, 0.4
        for r in rooms:
            t = I.touch_length(shell, chunk, r.region)
            if t <= best_touch:
                continue
            if r.kind not in safe and _blocked(floor, chunk, r.region):
                continue
            best, best_touch = r, t
        if best is None:
            rooms.append(I.Room(fallback_kind, chunk))
        else:
            best.region = I.reg_merge(best.region + chunk)
    return rooms


# ------------------------------------------------------------------ the holding block

def _subdivide_L(floor, block, ncell, rng, outside=None):
    """Corner cells with an L-shaped holding corridor wrapping their two free sides.

    Used when a straight block on a small floor puts the corridor against an outer wall (or a
    shopfront keeps cell partitions off the wall): the L's side arm reaches the rest of the floor
    so booking can open off the corridor, and the bottom arm keeps cells off the shopfront."""
    shell = floor.shell
    bb = I.reg_bbox(block)
    first = None
    for arm in (rng.uniform(CW + 0.05, CW + 0.25), CW + 0.08):
        for sx_cell in (1, -1):
            for sy_cell in (1, -1):
                # horizontal cut: cells at the sy_cell side, corridor arm on the other side
                if sy_cell > 0:
                    want_h = bb[3] - arm
                    lo_h, hi_h = bb[1] + DOOR_TOUCH, bb[3] - CW + 0.01
                else:
                    want_h = bb[1] + arm
                    lo_h, hi_h = bb[1] + CW - 0.01, bb[3] - DOOR_TOUCH
                if hi_h < lo_h:
                    continue
                ch = floor.find_cut(block, "y", want_h, lo_h, hi_h)
                if ch is None:
                    ch = _cut_line(floor, block, "y", want_h, lo_h, hi_h)
                if ch is None:
                    continue
                low, high = floor.halves(block, "y", ch)
                cells_band, corr_h = (low, high) if sy_cell > 0 else (high, low)
                if not cells_band or not corr_h:
                    continue
                # vertical cut: cells at the sx_cell side, side corridor arm on the other side
                if sx_cell > 0:
                    want_v = bb[2] - arm
                    lo_v, hi_v = bb[0] + 1.05, bb[2] - CW + 0.01
                else:
                    want_v = bb[0] + arm
                    lo_v, hi_v = bb[0] + CW - 0.01, bb[2] - 1.05
                if hi_v < lo_v:
                    continue
                cv = floor.find_cut(cells_band, "x", want_v, lo_v, hi_v)
                if cv is None:
                    cv = _cut_line(floor, cells_band, "x", want_v, lo_v, hi_v)
                if cv is None:
                    continue
                left, right = floor.halves(cells_band, "x", cv)
                cell_reg, corr_v = (left, right) if sx_cell > 0 else (right, left)
                if not cell_reg or not corr_v:
                    continue
                corr_region = I.reg_merge(corr_h + corr_v)
                if len(shell.components(corr_region)) != 1 or not _corridor_ok(shell, corr_region):
                    continue
                cb = I.reg_bbox(cell_reg)
                cw, chh = cb[2] - cb[0], cb[3] - cb[1]
                axes = ["y", "x"] if chh >= cw else ["x", "y"]
                for axis in axes:
                    k = 1 if axis == "y" else 0
                    span = (chh if axis == "y" else cw)
                    per = span / ncell
                    if per < DOOR_TOUCH or span < ncell * DOOR_TOUCH:
                        continue
                    # cells touch the side arm along their row height, or bottom arm along width
                    widths = [rng.uniform(0.85, 1.18) for _ in range(ncell)]
                    widths = [w * span / sum(widths) for w in widths]
                    parts, rest_band = [], cell_reg
                    pos = cb[k]
                    ok = True
                    for i in range(ncell - 1):
                        pos += widths[i]
                        rb = I.reg_bbox(rest_band)
                        c = floor.find_cut(rest_band, axis, pos, rb[k] + DOOR_TOUCH, rb[k + 2] - DOOR_TOUCH)
                        if c is None:
                            c = _cut_line(floor, rest_band, axis, pos, rb[k] + DOOR_TOUCH,
                                          rb[k + 2] - DOOR_TOUCH)
                        if c is None:
                            ok = False
                            break
                        a, b = floor.halves(rest_band, axis, c)
                        if not a or not b:
                            ok = False
                            break
                        parts.append(I.reg_merge(a))
                        rest_band = I.reg_merge(b)
                    if not ok:
                        continue
                    parts.append(rest_band)
                    cells = [I.Room("cell", p) for p in parts]
                    good = True
                    for cell in cells:
                        if not (4.6 <= _area(shell, cell.region) <= 16.0):
                            good = False
                            break
                        if I.thin_parts(cell.region, 0.9):
                            good = False
                            break
                        if not _touches(shell, cell.region, [corr_region], DOOR_TOUCH):
                            good = False
                            break
                        rest_reg = I.reg_sub(block, cell.region)
                        if any(floor.blocks(s) for s in shell.shared(cell.region, rest_reg)):
                            good = False
                            break
                    if not good:
                        continue
                    corr = I.Room("holding_corridor", corr_region)
                    if outside is not None and I.usable_segments(shell, corr.region, outside, DOOR_TOUCH):
                        return corr, cells, cell_reg
                    if first is None:
                        first = (corr, cells, cell_reg)
                    if outside is None:
                        return first
    if outside is None and first is not None:
        return first
    return None, None, block


def _subdivide_holding(floor, block, entry_pt, corridor_reg, ncell, rng, outside=None):
    """One block region -> (holding corridor room, [cell rooms], band) or (None, None, block).

    The corridor is cut off one long edge of the block with find_cut (window-safe), then the
    remaining band is cut into cells across its length, also with find_cut. The entry-side edge
    and the block's long direction are tried first, the other three combinations after. When
    `outside` (the floor left around the block) is given, a corridor wall on that side is
    preferred so booking and other rooms can open off the corridor itself."""
    shell = floor.shell
    bb = I.reg_bbox(block)
    bw, bd = bb[2] - bb[0], bb[3] - bb[1]
    corr_w = rng.uniform(CW + 0.05, CW + 0.25)
    pref_along_x = bw >= bd
    pref_low_y = entry_pt[1] < (bb[1] + bb[3]) / 2 if entry_pt else True
    pref_low_x = entry_pt[0] < (bb[0] + bb[2]) / 2 if entry_pt else True
    options = []
    for along_x in (pref_along_x, not pref_along_x):
        for low in ((pref_low_y, not pref_low_y) if along_x else (pref_low_x, not pref_low_x)):
            if (along_x, low) not in options:
                options.append((along_x, low))
    first = None
    for along_x, entry_low in options:
        got = _subdivide_once(floor, block, bb, corr_w, ncell, rng, along_x, entry_low)
        if got is None:
            continue
        if outside is None:
            return got
        if first is None:
            first = got
        if I.usable_segments(shell, got[0].region, outside, DOOR_TOUCH):
            return got
    if outside is not None:
        bw, bd = bb[2] - bb[0], bb[3] - bb[1]
        if max(bw, bd) >= ncell * DOOR_TOUCH + CW:
            got = _subdivide_L(floor, block, ncell, rng, outside=outside)
            if got[0] is not None:
                return got
    if first is not None:
        return first
    return None, None, block


def _subdivide_once(floor, block, bb, corr_w, ncell, rng, along_x, entry_low):
    shell = floor.shell
    if along_x:
        want = bb[1] + corr_w if entry_low else bb[3] - corr_w
        cut_axis, axis = "y", "x"
        lo, hi = bb[1] + 1.45, bb[3] - 1.45
    else:
        want = bb[0] + corr_w if entry_low else bb[2] - corr_w
        cut_axis, axis = "x", "y"
        lo, hi = bb[0] + 1.45, bb[2] - 1.45
    c = floor.find_cut(block, cut_axis, want, lo, hi)
    if c is None:
        c = _cut_line(floor, block, cut_axis, want, lo, hi)
    if c is None:
        return None
    low, high = floor.halves(block, cut_axis, c)
    corr_reg, band = (low, high) if entry_low else (high, low)
    if not corr_reg or not band:
        return None
    corr = I.Room("holding_corridor", I.reg_merge(corr_reg))
    band = shell.tidy(I.reg_merge(band))
    if not _valid(floor, corr, band, 5.0, 1e9):
        return None
    cbb = I.reg_bbox(corr.region)
    if min(cbb[2] - cbb[0], cbb[3] - cbb[1]) < CW - 0.02:
        return None
    if len(shell.components(corr.region)) != 1 or not _corridor_ok(shell, corr.region):
        return None
    if _area(shell, band) < ncell * 4.6:
        return None
    # split the band (the cells) across its length, one cut at a time
    widths = [rng.uniform(0.85, 1.18) for _ in range(ncell)]
    total = (bb[2] - bb[0]) if axis == "x" else (bb[3] - bb[1])
    widths = [w * total / sum(widths) for w in widths]
    cells, rest_band = [], band
    pos = I.reg_bbox(band)[0 if axis == "x" else 1]
    for i in range(ncell - 1):
        pos += widths[i]
        rest_bb = I.reg_bbox(rest_band)
        k = 0 if axis == "x" else 1
        c = floor.find_cut(rest_band, axis, pos, rest_bb[k] + 1.45, rest_bb[k + 2] - 1.45)
        if c is None:
            c = _cut_line(floor, rest_band, axis, pos, rest_bb[k] + 1.45, rest_bb[k + 2] - 1.45)
        if c is None:
            return None
        a, b = floor.halves(rest_band, axis, c)
        if not a or not b:
            return None
        cell = I.Room("cell", I.reg_merge(a))
        if not _valid(floor, cell, I.reg_merge(b + corr.region), 4.6, 16.0):
            return None
        if not _touches(shell, cell.region, [corr.region], DOOR_TOUCH):
            return None
        if I.thin_parts(cell.region, 0.9):
            return None
        cells.append(cell)
        rest_band = I.reg_merge(b)
    last = I.Room("cell", rest_band)
    if not _valid(floor, last, corr.region, 4.6, 16.0) or \
            not _touches(shell, last.region, [corr.region], DOOR_TOUCH) or I.thin_parts(last.region, 0.9):
        return None
    cells.append(last)
    return corr, cells, band


def _holding_block(floor, rest, entry_pt, rng):
    """Reserve a holding block at the back of `rest`: corridor + cells. (corr, cells, rest) or Nones."""
    shell = floor.shell
    counts = [3, 4, 5, 6]
    rng.shuffle(counts)
    if shell.area < 150 and 3 in counts:
        counts.remove(3)
        counts.insert(0, 3)
    comps = shell.components(rest)
    corners = []
    for comp in comps:
        for c in _corners(I.reg_bbox(comp)):
            corners.append((math.dist((c[0], c[1]), entry_pt) if entry_pt else 0.0, c, comp))
    corners.sort(key=lambda t: -t[0])
    fallback = None
    rest_area = _area(shell, rest)
    for ncell in counts:
        for mode in range(2):
            if mode == 0:
                cell_w = rng.uniform(2.3, 3.1)
                cell_d = rng.uniform(2.3, 2.9)
            else:                       # compact blocks for the narrow arms of U / T / chamfer plans
                cell_w = rng.uniform(1.95, 2.35)
                cell_d = rng.uniform(2.15, 2.65)
            corr_w = rng.uniform(CW + 0.05, CW + 0.25)
            tall_l = ncell * (DOOR_TOUCH + 0.12) + corr_w + 0.12
            for bw, bd in ((ncell * cell_w, cell_d + corr_w), (cell_d + corr_w, ncell * cell_w),
                           (ncell * cell_w, tall_l), (tall_l, ncell * cell_w)):
                for _dist, (x, y, sx, sy), comp in corners:
                    # reserve the block with two window-safe cuts (depth line, then width line)
                    cbb = I.reg_bbox(comp)
                    yline, xline = y + sy * bd, x + sx * bw
                    cy = _cut_line(floor, comp, "y", yline, cbb[1] + 1.45, cbb[3] - 1.45) \
                        if bd < (cbb[3] - cbb[1]) - 2.9 else None
                    if cy is None and bd < (cbb[3] - cbb[1]) - 2.9:
                        cy = floor.find_cut(comp, "y", yline, cbb[1] + 1.45, cbb[3] - 1.45)
                    candidates = []
                    if cy is not None:
                        lo, hi = floor.halves(comp, "y", cy)
                        side = hi if sy < 0 else lo
                        other = lo if sy < 0 else hi
                        if side:
                            sbb = I.reg_bbox(side)
                            if bw < (sbb[2] - sbb[0]) - 2.9:
                                cx = floor.find_cut(side, "x", xline, sbb[0] + 1.45, sbb[2] - 1.45)
                                if cx is None:
                                    cx = _cut_line(floor, side, "x", xline, sbb[0] + 1.45, sbb[2] - 1.45)
                                if cx is not None:
                                    lo2, hi2 = floor.halves(side, "x", cx)
                                    block_reg = hi2 if sx < 0 else lo2
                                    rest_side = lo2 if sx < 0 else hi2
                                    if block_reg and _area(shell, I.reg_merge(block_reg)) >= (bw * bd) * 0.55:
                                        tail = I.reg_merge(rest_side) if rest_side else []
                                        left_parts = I.reg_sub(rest, comp) + tail + (I.reg_merge(other) if other else [])
                                        if left_parts:
                                            candidates.append((I.reg_merge(block_reg), I.reg_merge(left_parts)))
                            else:
                                # leaving a strip thinner than 2.9 m would only make a sliver: take the whole
                                # depth band, and let _subdivide_holding size its corridor and cells to it
                                if _area(shell, I.reg_merge(side)) >= (bw * bd) * 0.55:
                                    left_parts = I.reg_sub(rest, comp) + (I.reg_merge(other) if other else [])
                                    if left_parts:
                                        candidates.append((I.reg_merge(side), I.reg_merge(left_parts)))
                    found_here = False
                    for block, left in candidates:
                        if _area(shell, block) > max(20.0, 0.46 * rest_area):
                            continue
                        corr, cells, _band = _subdivide_holding(floor, block, entry_pt, None, ncell, rng,
                                                               outside=left)
                        if corr is not None:
                            found_here = True
                            if ncell >= 4 or _touches(shell, corr.region, [left], DOOR_TOUCH):
                                return corr, cells, left
                            if fallback is None:
                                fallback = (corr, cells, left)
                            break
                    if found_here:
                        continue
                    # the settled rectangle fallback, which can grow to a better line than the corner cuts
                    rect = _anchored(None, x, y, sx, sy, bw, bd)
                    got, left2 = I.take(floor, rest, rect, "holding_corridor")
                    if got and _area(shell, got.region) >= (bw * bd) * 0.55 \
                            and not _blocked(floor, got.region, left2) \
                            and _area(shell, got.region) <= max(20.0, 0.46 * rest_area):
                        block, left = got.region, left2
                        corr, cells, _band = _subdivide_holding(floor, block, entry_pt, None, ncell, rng,
                                                               outside=left)
                        if corr is not None:
                            if ncell >= 4 or _touches(shell, corr.region, [left], DOOR_TOUCH):
                                return corr, cells, left
                            if fallback is None:
                                fallback = (corr, cells, left)
    if fallback is not None:
        return fallback
    return None, None, rest


# ------------------------------------------------------------------ ground floor

def _split_reception(floor, spine, entry, entry_pt, step, rng):
    """Spine -> (reception region, corridor region); the reception is the part behind the street door."""
    shell = floor.shell
    _a, _d, n = I.opening_frame(floor.spec, entry)
    axis = 0 if abs(n[0]) >= abs(n[1]) else 1
    sign = 1 if n[axis] > 0 else -1
    base = rng.uniform(3.4, 4.9)
    big = 1e4
    for depth in (base, max(2.7, base - 1.1), 3.0, base + 1.1, 6.2):
        line = entry_pt[axis] + sign * depth
        if axis == 0:
            entry_rect = (-big, -big, line, big) if sign > 0 else (line, -big, big, big)
        else:
            entry_rect = (-big, -big, big, line) if sign > 0 else (-big, line, big, big)
        rec = shell.tidy(I.reg_inter(spine, entry_rect))
        corr = I.reg_sub(spine, rec)
        if not rec or not corr or not shell.has(rec, entry_pt):
            continue
        if step is not None and not shell.has(corr, step):
            continue
        if len(shell.components(rec)) != 1 or len(shell.components(corr)) != 1:
            continue
        if not (6.0 <= _area(shell, rec) <= 42.0) or _area(shell, corr) < 6.5:
            continue
        if not _corridor_ok(shell, corr):
            continue
        if _blocked(floor, rec, corr):
            continue
        if not _touches(shell, rec, [corr]):
            continue
        return rec, corr
    # fallback: split the spine itself near the door (window-safe cuts)
    parts = I.split_rooms(floor, spine, max(8.0, _area(shell, spine) * 0.55), 2.0, rng)
    if len(parts) > 1:
        for part in parts:
            if shell.has(part, entry_pt):
                corr = I.reg_sub(spine, part)
                if corr and (step is None or shell.has(corr, step)) and not _blocked(floor, part, corr) \
                        and _touches(shell, part, [corr]) and _corridor_ok(shell, corr):
                    return I.reg_merge(part), corr
                break
    return spine, None


def _ground_spine(floor, free, st, stair_room, rng, entry_pt, step):
    """Circulation from the street door to the stair: a hall on a small floor, otherwise the staff
    corridor past the core with a link hall from the door (as interior.home_floor does)."""
    shell = floor.shell
    total = _area(shell, free)
    if entry_pt and step and total < 150:
        spine = I.hall_path(floor, free, entry_pt, step) or None
        if spine and _area(shell, spine) <= 0.34 * total and _corridor_ok(shell, spine) \
                and not _blocked(floor, spine, I.reg_sub(free, spine)):
            return spine
    corridor = _staff_corridor(floor, free, st, stair_room, rng)
    if corridor is not None:
        if entry_pt is None or shell.has(corridor, entry_pt):
            return corridor
        targets = []
        for r in corridor:
            targets.append((min(max(entry_pt[0], r[0] + 0.2), r[2] - 0.2),
                            min(max(entry_pt[1], r[1] + 0.2), r[3] - 0.2)))
        target = min(targets, key=lambda p: math.dist(p, entry_pt))
        link = I.hall_path(floor, I.reg_sub(free, corridor), entry_pt, target)
        if link:
            merged = I.reg_merge(corridor + I.reg_sub(link, corridor))
            comps = shell.components(merged)
            if comps:
                return max(comps, key=shell.reg_area)
        return corridor
    if entry_pt and step:
        spine = I.hall_path(floor, free, entry_pt, step) or None
        if spine:
            return spine
    return _spine_to_far(floor, free, st, stair_room, rng) or free


def _ground(floor, free, st, stair_room, rng, entry):
    shell = floor.shell
    entry_pt = I.inner_point(floor.spec, entry, 0.5, 0.35) if entry else None
    step, _wall = I.doorstep(floor, st, stair_room, free)
    spine = _ground_spine(floor, free, st, stair_room, rng, entry_pt, step)
    rooms = []
    if entry is not None and spine is not free:
        rec, corr = _split_reception(floor, spine, entry, entry_pt, step, rng)
    else:
        rec, corr = spine, None
    circulation = []
    if rec:
        rooms.append(I.Room("reception", rec))
        circulation.append(rec)
    if corr:
        rooms.append(I.Room("corridor", corr))
        circulation.append(corr)
    elif rec is spine and entry is None:
        rooms[0].kind = "corridor"
        circulation = [rec]
    rest = I.reg_sub(free, spine)
    corridor_reg = corr if corr else spine

    corr_room, cells, rest = _holding_block(floor, rest, entry_pt, rng)
    holding_reg = None
    if corr_room is not None:
        rooms.append(corr_room)
        rooms.extend(cells)
        holding_reg = corr_room.region

    # partition what is left into room-sized chunks, then name them
    total_rest = _area(shell, rest)
    n_interview = 2 if total_rest < 85 else rng.randint(2, 3)
    want_chunks = n_interview + 6
    max_area = max(11.0, total_rest / max(1, want_chunks))
    pool = []
    for comp in shell.components(rest):
        pool += [I.reg_merge(p) for p in I.split_rooms(floor, comp, max_area, 2.0, rng)]
    jitter = {i: rng.random() for i in range(len(pool))}
    fixed = list(circulation) + ([holding_reg] if holding_reg else []) + [r.region for r in rooms if r.kind == "cell"]
    dirty = {id(c): _blocked_any(floor, c, fixed) for c in pool}

    def pick(cond, score, kind):
        cand = []
        for i, c in enumerate(pool):
            if not cond(c):
                continue
            s = score(c, i)
            s = (dirty.get(id(c), False),) + (s if isinstance(s, tuple) else (s,))
            cand.append((s, i, c))
        if not cand:
            return None
        cand.sort(key=lambda t: (t[0], t[1]))
        _s, i, c = cand[0]
        pool.pop(i)
        room = I.Room(kind, c)
        rooms.append(room)
        return room

    def touch_any(c, regions, need=DOOR_TOUCH):
        return _touches(shell, c, regions, need)

    rec_reg = rooms[0].region if rooms and rooms[0].kind == "reception" else corridor_reg
    # waiting: beside the reception, lit, door into it or the corridor
    pick(lambda c: _area(shell, c) >= 6 and touch_any(c, [rec_reg, corridor_reg]) and I.lit(floor, c),
         lambda c, i: (-I.touch_length(shell, c, rec_reg), math.dist(_centre(c), entry_pt) if entry_pt else 0, jitter[i]),
         "waiting")
    # interviews: public rooms off the corridor/reception, lit where the plan allows
    for _ in range(n_interview):
        got = pick(lambda c: _area(shell, c) >= 6 and touch_any(c, circulation + [r.region for r in rooms if r.kind == "waiting"]),
                   lambda c, i: (not I.lit(floor, c), _area(shell, c) > 20, math.dist(_centre(c), entry_pt) if entry_pt else 0, jitter[i]),
                   "interview")
        if got is None:
            break
    # booking: the locked door between the corridor and the holding corridor
    if holding_reg:
        pick(lambda c: _area(shell, c) >= 6.5 and touch_any(c, [holding_reg]),
             lambda c, i: (not touch_any(c, [corridor_reg], 1.0), _area(shell, c), jitter[i]),
             "booking")
    else:
        pick(lambda c: _area(shell, c) >= 6.5 and touch_any(c, [corridor_reg]),
             lambda c, i: (_area(shell, c), jitter[i]), "booking")
    # evidence: secure, near booking/holding
    anchor = holding_reg or corridor_reg
    pick(lambda c: _area(shell, c) >= 6 and touch_any(c, [corridor_reg]),
         lambda c, i: (math.dist(_centre(c), _centre(anchor)), jitter[i]), "evidence")
    # armory: small, at the back (farthest from the street door)
    pick(lambda c: _area(shell, c) >= 5.5 and touch_any(c, [corridor_reg]),
         lambda c, i: (-(math.dist(_centre(c), entry_pt) if entry_pt else 0), jitter[i]), "armory")
    # locker room with showers
    pick(lambda c: _area(shell, c) >= 8 and touch_any(c, [corridor_reg]),
         lambda c, i: (-_area(shell, c), jitter[i]), "locker_room")
    # toilets: the smallest suitable chunk off the corridor
    pick(lambda c: 4.8 <= _area(shell, c) <= 10.5 and touch_any(c, [corridor_reg]),
         lambda c, i: (_area(shell, c), jitter[i]), "toilet")

    _merge_leftovers(floor, rooms, pool)

    # anything the partition could not place is carved out of the biggest rooms
    have = {r.kind for r in rooms}
    big_hosts = ("storage", "waiting", "interview", "locker_room", "booking", "evidence")
    sizes = {"waiting": (3.4, 2.8), "interview": (3.2, 2.8), "booking": (3.4, 3.0), "evidence": (3.2, 2.8),
             "armory": (2.6, 2.4), "locker_room": (3.6, 3.0), "toilet": (2.1, 2.6)}
    if holding_reg is None:
        # last resort for the holding block: split the largest dark-ish chunk at the back
        hosts = sorted((r for r in rooms if r.kind in ("storage", "interview", "locker_room")),
                       key=lambda r: -_area(shell, r.region))
        for host in hosts:
            corr2, cells2, _b = _subdivide_holding(floor, host.region, entry_pt, corridor_reg,
                                                   rng.randint(3, 4), rng)
            if corr2 is not None:
                belt = [r for r in rooms if r is not host]
                belt.append(corr2)
                belt.extend(cells2)
                rooms = belt
                holding_reg = corr2.region
                have = {r.kind for r in rooms}
                break
    for kind in ("booking", "evidence", "armory", "locker_room", "toilet", "waiting"):
        if kind not in {r.kind for r in rooms}:
            w, d = sizes[kind]
            touch = [corridor_reg] + ([holding_reg] if kind == "booking" and holding_reg else [])
            _ensure(floor, rooms, kind, w, d, touch, big_hosts, rng=rng, entry_pt=entry_pt, st=st)
    while sum(1 for r in rooms if r.kind == "interview") < 2:
        w, d = sizes["interview"]
        if _ensure(floor, rooms, "interview", w, d, [corridor_reg], big_hosts,
                   rng=rng, entry_pt=entry_pt, st=st) is None:
            break
    return rooms


# ------------------------------------------------------------------ upper floors

_KIND_SIZE = {"chief_office": (3.8, 3.2), "briefing": (4.4, 3.4), "records": (3.6, 3.0),
              "break_room": (3.6, 3.0), "radio_room": (3.0, 2.8), "toilet": (2.1, 2.7)}


def _upper(floor, free, st, stair_room, rng):
    shell = floor.shell
    total = _area(shell, free)
    corridor = _staff_corridor(floor, free, st, stair_room, rng) or _spine_to_far(floor, free, st, stair_room, rng) or free
    rooms = [I.Room("corridor", corridor)]
    rest = I.reg_sub(free, corridor)

    n_toilet = 2 if total > 175 else 1
    made, rest = _by_core(floor, rest, stair_room, ["toilet"] * n_toilet, corridor)
    rooms += made

    order = ["chief_office", "briefing", "records", "break_room", "radio_room"]
    rng.shuffle(order)
    for kind in order:
        w0, d0 = _KIND_SIZE[kind]
        spots = []
        for comp in shell.components(rest):
            bb = I.reg_bbox(comp)
            for x, y, sx, sy in _corners(bb):
                spots.append(_anchored(bb, x, y, sx, sy, w0 * rng.uniform(0.95, 1.2), d0 * rng.uniform(0.95, 1.2)))
        # core-side spots too, for the rooms that need no window
        core = I.reg_bbox(stair_room.region)
        spots += [(core[2], core[1], core[2] + d0, core[1] + w0), (core[0] - d0, core[3] - w0, core[0], core[3]),
                  (core[0], core[3], core[0] + w0, core[3] + d0), (core[2] - w0, core[1] - d0, core[2], core[1])]
        jitter = [rng.random() for _ in spots]
        ranked = sorted(range(len(spots)),
                        key=lambda i: (kind in ("chief_office", "briefing") and not _spot_lit(floor, spots[i]),
                                       jitter[i]))
        placed = False
        for i in ranked:
            rect = spots[i]
            got, left = _take(floor, rest, rect, kind, max(6.0, w0 * d0 * 0.55), w0 * d0 * 2.6,
                              touch=[corridor])
            if got is None:
                got, left = I.take(floor, rest, rect, kind)
                if not (_valid(floor, got, left, max(6.0, w0 * d0 * 0.55), w0 * d0 * 2.6) and
                        _touches(shell, got.region, [corridor, left])):
                    continue
            if _area(shell, left) < max(22.0, total * 0.28):
                continue
            if _blocked_any(floor, got.region, [r.region for r in rooms] + [stair_room.region]):
                continue
            rooms.append(got)
            rest = left
            placed = True
            break
        if not placed:
            continue

    for comp in shell.components(rest):
        if _area(shell, comp) >= 2.0:
            rooms.append(I.Room("bullpen", comp))

    # missing kinds are carved out of the bullpen (it stays the open floor around them)
    for kind in ("chief_office", "briefing", "records", "break_room", "radio_room", "toilet"):
        if kind not in {r.kind for r in rooms}:
            w, d = _KIND_SIZE[kind]
            _ensure(floor, rooms, kind, w, d, [corridor],
                    ("bullpen", "storage", "records", "briefing", "break_room", "chief_office", "radio_room"),
                    rng=rng, st=st)
    return rooms


def _spot_lit(floor, rect):
    return I.lit(floor, floor.shell.tidy(I.reg_inter(floor.shell.region, rect)))


# ------------------------------------------------------------------ finishing: survive repair/shave/connect

def _room_area(room):
    return sum((r[2] - r[0]) * (r[3] - r[1]) for r in room.region)


_GROUND_REQ = (("reception", 1), ("waiting", 1), ("interview", 2), ("booking", 1), ("holding_corridor", 1),
               ("cell", 3), ("evidence", 1), ("armory", 1), ("locker_room", 1), ("toilet", 1))
_UPPER_REQ = (("bullpen", 1), ("chief_office", 1), ("briefing", 1), ("records", 1), ("break_room", 1),
              ("radio_room", 1), ("toilet", 1), ("corridor", 1))
_SIZES = {"waiting": (3.4, 2.8), "interview": (3.2, 2.8), "booking": (3.4, 3.0), "evidence": (3.2, 2.8),
          "armory": (2.6, 2.4), "locker_room": (3.6, 3.0), "toilet": (2.1, 2.6),
          "chief_office": (3.8, 3.2), "briefing": (4.4, 3.4), "records": (3.6, 3.0),
          "break_room": (3.6, 3.0), "radio_room": (3.0, 2.8), "bullpen": (4.5, 3.6)}
_SAFE_DONORS = ("storage", "waiting", "interview", "evidence", "armory", "locker_room", "toilet")


def _missing(rooms, level, shell=None):
    from collections import Counter
    # only rooms repair() will keep count: at least 4.3 m2 (its small-room floor is 4.05)
    def area(r):
        return shell.reg_area(r.region) if shell is not None else _room_area(r)
    have = Counter(r.kind for r in rooms if area(r) >= 4.3)
    req = _GROUND_REQ if level == 0 else _UPPER_REQ
    return [(k, n - have[k]) for k, n in req if have[k] < n]


def _ensure_reception(floor, rooms, st, entry_pt, rng, stair_reg=None):
    """The room behind the street door must be the reception.

    A corridor entry room is split near the door; any other entry room is renamed (splitting a
    holding corridor to make the reception would cut the cell row off its corridor). If the entry
    room was the holding corridor, its cells become storage and _finish re-carves the block."""
    shell = floor.shell

    def dedupe():
        seen = False
        for r in rooms:
            if r.kind == "reception":
                if seen:
                    r.kind = "waiting" if not any(x.kind == "waiting" for x in rooms) else "storage"
                seen = True

    at = I.room_at(shell, rooms, entry_pt)
    if at is None:
        return False
    host = rooms[at]
    if host.kind == "reception":
        dedupe()
        return True
    if host.kind == "corridor":
        parts = I.split_rooms(floor, host.region, max(8.0, _area(shell, host.region) * 0.55), 2.0, rng)
        if len(parts) > 1:
            part = next((p for p in parts if shell.has(p, entry_pt)), None)
            if part is not None and _area(shell, part) >= 5.0:
                rest = I.reg_merge([r for p in parts if p is not part for r in p])
                if rest and not _blocked(floor, part, rest) and not (stair_reg and _blocked(floor, part, stair_reg, I.TC)):
                    got = I.Room("reception", I.reg_merge(part))
                    nbs = [I.Room(r.kind, r.region) for r in rooms if r is not host] + [I.Room(host.kind, rest)]
                    if stair_reg:
                        nbs.append(I.Room("stair", [tuple(r) for r in stair_reg]))
                    walls = I.wall_rects(floor, rooms + [got]) + I.lobby_wall(st)
                    if _has_door(floor, st, got, nbs, walls):
                        comps = sorted(shell.components(rest), key=shell.reg_area, reverse=True)
                        host.region = comps[0]
                        for extra in comps[1:]:
                            rooms.append(I.Room(host.kind, extra))
                        rooms.append(got)
                        dedupe()
                        return True
    if host.kind == "holding_corridor":
        for r in rooms:
            if r.kind == "cell" and _touches(shell, r.region, [host.region]):
                r.kind = "storage"
    host.kind = "reception"
    dedupe()
    return _area(shell, host.region) >= 4.3


def _split_cell(floor, rooms, st, stair_reg):
    """One oversized cell, cut in two along the holding corridor, makes the missing third cell."""
    shell = floor.shell
    holding = next((r for r in rooms if r.kind == "holding_corridor"), None)
    if holding is None:
        return False
    others = [r.region for r in rooms] + ([stair_reg] if stair_reg else [])
    for host in sorted((r for r in rooms if r.kind == "cell"), key=lambda r: -_area(shell, r.region)):
        if _area(shell, host.region) < 11.0:
            continue
        bb = I.reg_bbox(host.region)
        for axis in ("x", "y"):
            k = 0 if axis == "x" else 1
            span = bb[k + 2] - bb[k]
            if span < 3.6:
                continue
            for frac in (0.5, 0.42, 0.58):
                c = floor.find_cut(host.region, axis, bb[k] + span * frac, bb[k] + 1.8, bb[k + 2] - 1.8)
                if c is None:
                    continue
                a, b = (I.reg_merge(p) for p in floor.halves(host.region, axis, c))
                if not (_area(shell, a) >= 4.6 and _area(shell, b) >= 4.6):
                    continue
                if _blocked_any(floor, a, [b] + others) or _blocked_any(floor, b, [a] + others):
                    continue
                if not (_touches(shell, a, [holding.region]) and _touches(shell, b, [holding.region])):
                    continue
                got = I.Room("cell", b)
                walls = I.wall_rects(floor, rooms + [got]) + I.lobby_wall(st)
                if not I.door_choices(floor, st, got, holding, I.HOLE_W, walls):
                    continue
                host.region = a
                rooms.append(got)
                return True
    return False


def _finish_holding(floor, rooms, entry_pt, rng):
    shell = floor.shell
    hosts = sorted((r for r in rooms if r.kind in
                    ("storage", "interview", "waiting", "locker_room", "booking", "evidence", "armory")),
                   key=lambda r: -_area(shell, r.region))
    for host in hosts:
        for ncell in (3, 4):
            corr, cells, _b = _subdivide_holding(floor, host.region, entry_pt, None, ncell, rng)
            if corr is not None:
                rooms.remove(host)
                rooms.append(corr)
                rooms.extend(cells)
                return True
    # reserve a fresh block across the spare rooms, whatever their current boundaries are
    if hosts:
        spare = I.reg_merge([r for h in hosts for r in h.region])
        corr, cells, _left = _holding_block(floor, spare, entry_pt, rng)
        if corr is not None:
            taken = I.reg_merge(corr.region + [r for c in cells for r in c.region])
            for host in list(hosts):
                rest = I.reg_sub(host.region, taken)
                comps = sorted(shell.components(rest), key=shell.reg_area, reverse=True)
                if not comps:
                    rooms.remove(host)
                else:
                    host.region = comps[0]
                    for extra in comps[1:]:
                        rooms.append(I.Room(host.kind, extra))
            rooms.append(corr)
            rooms.extend(cells)
            return True
    return False


def _semantic_fixes(floor, rooms, stair_room):
    """Corridor legs are not narrower than CW: a corridor's thin arm (no CW square fits) is
    handed to the neighbour it shares most wall with. (Booking/cells stranded away from the
    holding corridor by later shaves are left as they are: swapping kinds for them
    destabilised the counts on other seeds.)"""
    shell = floor.shell
    # shed thin arms of corridors, so legs measure full width afterwards
    for room in list(rooms):
        if room.kind not in ("corridor", "holding_corridor"):
            continue
        for part in shell.components(I.thin_parts(room.region, CW - 0.02)):
            if _area(shell, part) < 0.4 or _area(shell, room.region) - _area(shell, part) < 4.3:
                continue
            best, best_touch = None, 0.9
            for o in rooms + [stair_room]:
                if o is room or o.kind in ("stair", "cell", "booking"):
                    continue
                t = I.touch_length(shell, part, o.region)
                if t > best_touch:
                    best, best_touch = o, t
            if best is not None:
                rest_room = I.reg_sub(room.region, part)
                grown = I.reg_merge(best.region + part)
                # the new walls (part|room and room|grown) must not stand across an opening,
                # or repair would fold the corridor away entirely
                if _blocked(floor, part, rest_room) or _blocked(floor, rest_room, grown):
                    continue
                best.region = grown
                room.region = rest_room


def _fix_holding_adjacency(floor, rooms):
    """Every cell and booking opens off the holding corridor by a door-sized wall run.

    Later shaves can leave an existing booking or an end cell beside the wrong room when the
    holding block is rebuilt elsewhere.  The geometry is already settled, so swap the kind with a
    safe room that does touch the corridor (preferring storage, and rooms also off the public
    corridor); all counts stay intact and the walls/doors are unchanged."""
    shell = floor.shell
    holdings = [r for r in rooms if r.kind == "holding_corridor" and _area(shell, r.region) >= 4.3]
    if not holdings:
        return False
    hregs = [h.region for h in holdings]
    if not any(r.kind == "booking" and _area(shell, r.region) >= 4.3 for r in rooms):
        cells = [r for r in rooms if r.kind == "cell" and _area(shell, r.region) >= 4.3]
        if len(cells) > 3:
            ok_cells = [r for r in cells if
                        any(I.usable_segments(shell, r.region, h, DOOR_TOUCH) for h in hregs)]
            if ok_cells:
                ok_cells.sort(key=lambda r: (I.reg_bbox(r.region), -_area(shell, r.region)))
                ok_cells[0].kind = "booking"
                return True
    targets = [r for r in rooms if r.kind in ("booking", "cell") and
               not any(I.usable_segments(shell, r.region, h, DOOR_TOUCH) for h in hregs)]
    if not targets:
        return False
    changed = False
    targets.sort(key=lambda r: (r.kind != "booking", I.reg_bbox(r.region), r.kind))
    for target in targets:
        if target not in rooms:
            continue
        if _area(shell, target.region) < 4.3:
            target.kind = "storage"
            changed = True
            continue
        main_corr = [r.region for r in rooms if r.kind in ("corridor", "reception") and r is not target]
        donors = []
        for r in rooms:
            if r is target or r.kind not in _SAFE_DONORS or _area(shell, r.region) < 4.3:
                continue
            if not any(I.usable_segments(shell, r.region, h, DOOR_TOUCH) for h in hregs):
                continue
            off_corr = any(I.usable_segments(shell, r.region, c, DOOR_TOUCH) for c in main_corr)
            donors.append((r.kind != "storage", not off_corr, r.kind, -_area(shell, r.region),
                           I.reg_bbox(r.region), r))
        if donors:
            donors.sort(key=lambda t: t[:5])
            donor = donors[0][5]
            donor.kind, target.kind = target.kind, donor.kind
            changed = True
            continue
        if target.kind == "booking":
            # the corridor only borders cells (a block across the back wall): give one end cell
            # to booking when the cell program can spare it
            cells = [r for r in rooms if r.kind == "cell" and _area(shell, r.region) >= 4.3]
            if len(cells) > 3:
                ok_cells = [r for r in cells if r is not target and
                            any(I.usable_segments(shell, r.region, h, DOOR_TOUCH) for h in hregs)]
                if ok_cells:
                    ok_cells.sort(key=lambda r: (I.reg_bbox(r.region), -_area(shell, r.region)))
                    ok_cells[0].kind = "booking"
                    target.kind = "storage"
                    changed = True
                    continue
        if target.kind == "cell":
            cells = [r for r in rooms if r.kind == "cell" and _area(shell, r.region) >= 4.3]
            if len(cells) > 3:
                target.kind = "storage"
                changed = True
                continue
        # last resort: let the missing-room pass recarve it off the corridor
        target.kind = "storage"
        changed = True
    return changed


def _finish(floor, rooms, st, stair_room, rng, entry, level, spec, free):
    """Run the rooms through interior's own repair/shave/connect, fold what cannot be reached,
    and carve back any required room that did not survive, until the program holds (a few rounds)."""
    shell = floor.shell
    entry_pt = I.inner_point(spec, entry, 0.5, 0.35) if (level == 0 and entry) else None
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
        I.repair(floor, all_rooms)   # shave can leave a wall across an opening; repair again
        I.shave(floor, all_rooms)
        I.repair(floor, all_rooms)
        stairs = [r for r in all_rooms if r.kind == "stair"]
        if len(stairs) > 1:
            stair_room.region = I.reg_merge([r for s in stairs for r in s.region])
            all_rooms = [r for r in all_rooms if r.kind != "stair" or r is stair_room]
        rooms = [r for r in all_rooms if r.kind != "stair"]
        if level == 0 and entry is not None:
            at = I.room_at(shell, all_rooms, I.inner_point(spec, entry))
            starts = [at if at is not None else 0]
        else:
            starts = [0]
        # fold unreachable rooms into their best neighbour, as interior.plan_floor does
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
            all_rooms[j].region = I.reg_merge(all_rooms[j].region + all_rooms[i].region)
            gone = all_rooms.pop(i)
            starts = [s - 1 if s > i else s for s in starts]
            if gone in rooms:
                rooms.remove(gone)
            if all_rooms[j].kind == "stair" and all_rooms[j] is not stair_room:
                stair_room.region = all_rooms[j].region
        if level == 0:
            _semantic_fixes(floor, rooms, stair_room)
            if _fix_holding_adjacency(floor, rooms):
                folded_any = True
        missing = _missing(rooms, level, shell)
        if level == 0 and entry_pt is not None:
            at = I.room_at(shell, rooms, entry_pt)
            if at is None or rooms[at].kind != "reception":
                if all(k != "reception" for k, _n in missing):
                    missing.append(("reception", 1))
        if not missing and not folded_any:
            break
        if not missing:
            continue
        progress = False
        kinds = {k for k, _n in missing}
        if level == 0 and ("holding_corridor" in kinds or "cell" in kinds):
            if "cell" in kinds and "holding_corridor" not in kinds:
                holding_now = next((r for r in rooms if r.kind == "holding_corridor"), None)
                if holding_now is not None:
                    got_cell = _ensure(floor, rooms, "cell", 2.6, 2.5, [holding_now.region],
                                       ("holding_corridor",), rng=rng, entry_pt=entry_pt, st=st,
                                       require_touch=True, extra_regions=[stair_room.region])
                    progress = (got_cell is not None) or progress
                missing = _missing(rooms, level, shell)
                kinds = {k for k, _n in missing}
            if "cell" in kinds and "holding_corridor" not in kinds:
                progress = _split_cell(floor, rooms, st, stair_room.region) or progress
                missing = _missing(rooms, level, shell)
                kinds = {k for k, _n in missing}
            if "holding_corridor" in kinds or "cell" in kinds:
                progress = _finish_holding(floor, rooms, entry_pt, rng) or progress
                missing = _missing(rooms, level, shell)
                kinds = {k for k, _n in missing}
        circ = [r.region for r in rooms if r.kind in ("corridor", "reception", "bullpen", "holding_corridor")]
        holding = next((r.region for r in rooms if r.kind == "holding_corridor"), None)
        hosts = (("storage", "waiting", "interview", "locker_room", "booking", "evidence", "armory",
                  "reception", "corridor", "cell")
                 if level == 0 else ("bullpen", "storage", "records", "briefing", "break_room",
                                     "chief_office", "radio_room", "toilet"))
        for kind, deficit in missing:
            for _ in range(deficit):
                if kind == "reception":
                    progress = _ensure_reception(floor, rooms, st, entry_pt, rng, stair_room.region) or progress
                elif kind in _SIZES:
                    w, d = _SIZES[kind]
                    touch = ([holding] if holding else circ) if kind == "booking" else circ
                    got = _ensure(floor, rooms, kind, w, d, touch, hosts, rng=rng,
                                  entry_pt=entry_pt, st=st, require_touch=(kind == "booking" and holding is not None),
                                  preserve=("cell", 3) if level == 0 else None,
                                  extra_regions=[stair_room.region])
                    progress = (got is not None) or progress
        if not progress:
            break
    return rooms


# ------------------------------------------------------------------ entry point

def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    if level == 0:
        rooms = _ground(floor, free, st, stair_room, rng, entry)
    else:
        rooms = _upper(floor, free, st, stair_room, rng)
    return _finish(floor, rooms, st, stair_room, rng, entry, level, spec, free)
