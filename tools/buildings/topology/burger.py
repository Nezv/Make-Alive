"""Seeded burger-restaurant floor plan (ground floor only).

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Same arguments and return as interior.py's shop_floor / office_floor / home_floor.  Only the ground
floor (level 0) is planned here; the shared registration and upper floors belong to interior.py.
The returned Rooms are ordinary interior.Room objects, so interior.py repairs, shaves and links them
(door tree from the street door) exactly as for any other building.  Only the supplied `rng` is
used; every candidate list is ordered deterministically before scoring.

Program and layout
------------------
The plan is a real burger shop rather than a renamed generic shop:

  * interior.shop_floor is used first as the practical base: it detects/cuts the mixed-use side
    entrance hall to the stair core and gives a valid first split of the floor.  The side hall is
    kept as its own room (`hall`) so the residential entrance stays separate from the shop.
  * The rest of the floor is divided with window-safe `interior.take` pockets (settle + find_cut,
    so no wall crosses an opening):
      kitchen    a work room at the back, away from the customer entrance (grill/prep)
      counter    the ordering/pickup counter on the customer side of the kitchen wall, in front of
                 the kitchen so staff pass orders through a doorway between the two
      storage    dry store / stockroom beside the service zone
      bathroom   small staff/customer toilet, kept clear of the entry
      dining     all remaining customer floor in front of the counter (the largest room, with the
                 street entry and shop windows)
      office     optional manager's office on larger plates
      cold_storage optional walk-in/chiller on the largest plates
  * Required rooms are kitchen, counter, storage, bathroom and dining; hall is present whenever
    the mixed archetype has a separate secondary door (including a wall-clear apron fallback when
    a wide side door defeats the generic hall path); office/cold_storage appear when the plate
    can hold them without squeezing the dining area.  On tight or side-split plates `_against`
    carves service rooms across their neighbours' shared wall, and `_strip_carve` finds a small
    full-thickness pocket for the toilet in awkward ring-shaped leftovers, so the required program
    still holds.  A side hall that splits the shop floor leaves its other frontage as an annex
    dining room linked through the hall.

Walls are only ever added through interior.take (floor.settle), and every carved pocket is checked
against floor.blocks on all its shared walls before it is accepted, so no wall lands in front of a
window or door.  Rooms are at least 2.7 m2 (bathroom) / ~4.05 m2 (service and customer rooms) and
have a usable door-length wall to the adjacent space, keeping the graph reachable through
interior.connect.
"""
import math

import interior as I

DOOR_TOUCH = 1.34          # usable shared wall for a 1.14 m door hole + jambs + partition thickness
ROOM_MIN = 4.05            # other rooms must clear repair's 4.05 m2 threshold


# ------------------------------------------------------------------ small helpers

def _area(shell, region):
    return shell.reg_area(region) if region else 0.0


def _centroid(region):
    tot = cx = cy = 0.0
    for r in region:
        w = max(r[2] - r[0], 0.0) * max(r[3] - r[1], 0.0)
        if w <= 0:
            continue
        tot += w
        cx += w * (r[0] + r[2]) / 2
        cy += w * (r[1] + r[3]) / 2
    if tot <= 0:
        bb = I.reg_bbox(region)
        return ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
    return (cx / tot, cy / tot)


def _bbox_side(region):
    bb = I.reg_bbox(region)
    return min(bb[2] - bb[0], bb[3] - bb[1])


def _mixed_doors(floor, passed_entry, spec):
    """Split the street entries into the customer entry and the mixed-use side door.

    Mirrors interior.plan_floor's mixed-use rule (a plain door beside shopfronts, or the second of
    two plain doors, is the residential side entrance).  Returns (main_entry, side_door).
    """
    entries = [o for o in floor.openings
               if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
               and o["edge"] in spec["street_edges"]]
    if not entries:
        entries = [o for o in floor.openings
                   if o["floor"] == 0 and o["kind"] in ("door", "shopfront", "garage")]
    if not entries:
        return passed_entry, None
    plain = [o for o in entries if o["kind"] == "door"]
    main = (plain or entries)[0]
    side = None
    if spec.get("use") == "mixed" and plain and len(entries) > len(plain[:1]):
        side = plain[-1]
        others = [o for o in entries if o is not side]
        main = others[0] if others else side
    if passed_entry is not None and passed_entry is not side and passed_entry["kind"] != "door":
        main = passed_entry
    return main, side


def _protect_points(spec, openings):
    pts = []
    for o in openings:
        if o["floor"] != 0 or o["kind"] not in ("door", "shopfront"):
            continue
        pts.append(I.inner_point(spec, o))
    return pts


def _has_protected(shell, region, pts):
    return any(shell.has(region, p) for p in pts)


def _clear_of(floor, got, others):
    shell = floor.shell
    for oreg in others:
        if not oreg:
            continue
        if any(floor.blocks(s) for s in shell.shared(got.region, oreg)):
            return False
    return True


def _touches(shell, region, others, need=DOOR_TOUCH):
    return any(I.usable_segments(shell, region, o, need) for o in others if o)


def _max_touch(shell, region, others):
    best = 0.0
    for o in others:
        if o:
            best = max(best, I.touch_length(shell, region, o))
    return best


def _candidate_rects(region, extra_rects, sizes):
    """Deterministic candidate pocket rectangles inside/near `region`.

    Positions come from the corners and centre alignments of every rectangle in the region, the
    region's bounding box, and optional hint rectangles, for each (w, d) size.  Duplicates are
    kept in a stable order with a set-free key.
    """
    bbs = [I.reg_bbox(region)]
    for r in list(region) + list(extra_rects)[:3]:
        bbs.append((r[0], r[1], r[2], r[3]))
    out, seen = [], set()
    for w, d in sizes:
        if w <= 0.2 or d <= 0.2:
            continue
        for x0, y0, x1, y1 in bbs:
            xs = (x0, x1 - w, (x0 + x1 - w) / 2)
            ys = (y0, y1 - d, (y0 + y1 - d) / 2)
            for x in xs:
                for y in ys:
                    rect = (I.r4(x), I.r4(y), I.r4(x + w), I.r4(y + d))
                    key = tuple(round(v, 3) for v in rect)
                    if key not in seen:
                        seen.add(key)
                        out.append(rect)
    return out


def _thin_area(region, least=0.9):
    if not region:
        return 0.0
    parts = I.thin_parts(region, least)
    return sum((r[2] - r[0]) * (r[3] - r[1]) for r in parts) if parts else 0.0


def _take_checked(floor, region, rect, kind, others, protected, cur_pt, min_area, max_area,
                  min_side=1.25, min_left=0.0, touch_targets=None, thin_slack=0.12):
    """interior.take with the checks that keep a room usable and its walls clear."""
    shell = floor.shell
    if shell.reg_area(I.reg_inter(region, rect)) < min_area * 0.78:
        return None
    base_thin = _thin_area(region)
    got, left = I.take(floor, region, rect, kind)
    if got is None or not left:
        return None
    size = shell.reg_area(got.region)
    if not (min_area <= size <= max_area):
        return None
    if _bbox_side(got.region) < min_side:
        return None
    if len(shell.components(got.region)) != 1:
        return None
    if shell.reg_area(left) < min_left:
        return None
    if len(shell.components(left)) != 1:
        return None
    if _has_protected(shell, got.region, protected):
        return None
    # Keep both the new room and the remaining floor free of new sub-0.9 m arms: shave() would
    # otherwise move such an arm later, possibly creating a wall in front of a window.  Thin
    # geometry already present in the untouched region (e.g. an existing corner pocket) is not
    # a reason to reject the carve.
    if _thin_area(got.region) > 0.004:
        return None
    if _thin_area(left) > base_thin + thin_slack:
        return None
    if not _clear_of(floor, got, list(others) + [left]):
        return None
    if touch_targets is not None and not _touches(shell, got.region, touch_targets):
        return None
    return got, left, size


def _sizes(target, rng, aspects, lo_w=1.4, hi_w=4.8):
    out = []
    for a in aspects:
        w = math.sqrt(target * a) * rng.uniform(0.94, 1.06)
        w = max(lo_w, min(hi_w, w))
        d = max(1.25, target / w) * rng.uniform(0.94, 1.06)
        out.append((I.r4(w), I.r4(d)))
    return out


def _pocket(floor, region, kind, target, sizes, others, protected, anchor_pt, hint_rects,
            min_area, max_area, min_side=1.25, min_left=0.0, touch_targets=None,
            prefer_far=True, hint_bonus=0.0, hint_regions=()):
    """Pick the best valid pocket of `kind` out of `region` (returns (room, left) or (None, region))."""
    shell = floor.shell
    rects = _candidate_rects(region, hint_rects, sizes)
    best = None
    for idx, rect in enumerate(rects):
        res = _take_checked(floor, region, rect, kind, others, protected, anchor_pt, min_area, max_area,
                            min_side=min_side, min_left=min_left, touch_targets=touch_targets)
        if res is None:
            continue
        got, left, size = res
        if kind == "office" and not I.lit(floor, got.region):
            continue
        c = _centroid(got.region)
        dist = math.dist(c, anchor_pt) if anchor_pt is not None else 0.0
        hint = 0.0
        if hint_regions:
            for hr in hint_regions:
                if shell.has(hr, c):
                    hint = hint_bonus
                    break
        # prefer compact pockets near the target size, farther from the entry for service rooms
        score = ((dist if prefer_far else -dist), hint - abs(size - target) * 0.05, -idx)
        if best is None or score > best[0]:
            best = (score, got, left)
    if best is None:
        return None, region
    return best[1], best[2]


def _against(floor, region, kind, target, aspects, targets, others, protected, anchor_pt, rng,
             min_area, max_area, min_side=1.25, min_left=0.0, hint_bonus=0.0, hint_regions=(),
             prefer_far=True):
    """Carve a pocket of `kind` from `region` across a shared wall of one of `targets`.

    Unlike _candidate_rects' free-standing grid this aligns the new room to the full shared wall
    (or a partial span of it) so storage/counter rooms hug the service rooms without leaving thin
    slivers between the two walls.
    """
    shell = floor.shell
    best = None
    si_global = 0
    for ti, treg in enumerate(targets):
        segs = sorted(shell.shared(treg, region), key=lambda s: (-(s[3] - s[2]), s[0], s[1], s[2]))
        for seg in segs:
            seg_len = seg[3] - seg[2]
            if seg_len < 1.35:
                si_global += 1
                continue
            fr = I.Frame(seg)
            bb = I.reg_bbox(region)
            if fr.axis == "y":
                max_v = (bb[3] - fr.c) if fr.sign > 0 else (fr.c - bb[1])
            else:
                max_v = (bb[2] - fr.c) if fr.sign > 0 else (fr.c - bb[0])
            geo_depths = [max_v]
            if max_v - 0.90 >= 1.25:
                geo_depths.append(max_v - 0.90)
            if max_v - 0.95 >= 1.25:
                geo_depths.append(max_v - 0.95)
            if max_v - 1.02 >= 1.25:
                geo_depths.append(max_v - 1.02)
            for a in aspects:
                w0 = math.sqrt(max(target, 1.0) * a)
                widths = [w0 * rng.uniform(0.94, 1.06), seg_len, min(seg_len, w0 * 1.25),
                          max(1.30, seg_len - 0.9), seg_len * 0.86]
                cws = []
                for cw0 in widths:
                    cw = min(max(1.25, cw0), seg_len)
                    if not any(abs(cw - seen) < 0.04 for seen in cws):
                        cws.append(cw)
                for cw in cws:
                    d0 = max(1.25, target / max(cw, 0.1)) * rng.uniform(0.94, 1.06)
                    depths = [d0, d0 * 1.1, d0 * 0.94, d0 * 0.86, d0 * 0.78,
                              target / max(cw, 0.1)] + geo_depths
                    cds = []
                    for cd in depths:
                        if cd < 1.25 or cd > max_v + 0.35:
                            continue
                        if not any(abs(cd - seen) < 0.025 for seen in cds):
                            cds.append(cd)
                    for cd in cds:
                        positions = [0.0] if cw >= seg_len - 0.1 else [0.0, 0.5, 1.0, 0.25, 0.75]
                        for frac in positions:
                            u0 = seg[2] + (seg_len - cw) * frac
                            u1 = min(seg[3], u0 + cw)
                            rect = fr.rect(u0, u1, 0.0, cd)
                            res = _take_checked(floor, region, rect, kind, others, protected, anchor_pt,
                                                min_area, max_area, min_side=min_side, min_left=min_left,
                                                touch_targets=targets)
                            if res is None:
                                continue
                            got, left, size = res
                            if kind == "office" and not I.lit(floor, got.region):
                                continue
                            c = _centroid(got.region)
                            dist = math.dist(c, anchor_pt) if anchor_pt is not None else 0.0
                            hint = 0.0
                            if hint_regions:
                                for hr in hint_regions:
                                    if shell.has(hr, c):
                                        hint = hint_bonus
                                        break
                            tl = _max_touch(shell, got.region, targets)
                            score = (round(min(tl, 3.0), 2), dist if prefer_far else -dist,
                                     hint - abs(size - target) * 0.05, -si_global)
                            if best is None or score > best[0]:
                                best = (score, got, left)
            si_global += 1
    if best is None:
        return None, region
    return best[1], best[2]


def _side_hall(floor, free, st, stair_room, side, main_entry):
    """Fallback mixed-use side hall when interior.shop_floor could not carve one.

    A narrow hall path can leave a wall inside the side door's keep box (a door wider than CW);
    adding the door's apron rectangle and retrying start points gives a wall-clear hall that
    still meets the stair core without swallowing the customer entrance.
    """
    shell, spec = floor.shell, floor.spec
    step, _wall = I.doorstep(floor, st, stair_room, free)
    if side is None or step is None:
        return None
    q = I.keep_box(spec, side)
    kx0, ky0 = min(p[0] for p in q), min(p[1] for p in q)
    kx1, ky1 = max(p[0] for p in q), max(p[1] for p in q)
    side_pt = I.inner_point(spec, side, 0.5, 0.08)
    main_pt = I.inner_point(spec, main_entry) if main_entry is not None else None
    free_area = shell.reg_area(free)
    for frac in (0.5, 0.35, 0.65, 0.2, 0.8):
        start = I.inner_point(spec, side, frac, 0.5)
        way = I.hall_path(floor, free, start, step)
        if not way:
            continue
        for pad in (None, 0.10, 0.16, 0.24, 0.32, 0.42):
            if pad is None:
                cand_reg = way
            else:
                apron = shell.tidy(I.reg_inter(free, (kx0 - pad, ky0 - pad, kx1 + pad, ky1 + pad)))
                if not apron:
                    continue
                cand_reg = I.reg_merge(way + I.reg_sub(apron, way))
            inside = shell.tidy(cand_reg)
            if not inside:
                continue
            comps = shell.components(inside)
            comp = next((c for c in comps if shell.has(c, side_pt)), None)
            if comp is None:
                continue
            cand = I.reg_merge(comp)
            if main_pt is not None and shell.has(cand, main_pt):
                continue
            if shell.reg_area(cand) > 0.45 * free_area:
                continue
            if not I.usable_segments(shell, cand, stair_room.region, 1.15):
                continue
            left = shell.tidy(I.reg_sub(free, cand))
            if not left:
                continue
            if any(floor.blocks(s) for s in shell.shared(cand, left)):
                continue
            return cand
    return None


def _strip_carve(floor, region, kind, target, min_area, max_area, others, protected, anchor_pt,
                 min_left=0.0, min_side=1.25):
    """Fallback pocket that spans the full short side of one rectangle of `region`.

    On tiny, irregular side-hall floors the remaining customer floor can be a ring of narrow
    strips; a rectangle that leaves a sub-0.9 m leftover strip would be shaved away.  Spanning
    one strip's full thickness (a 1.55 m strip holding a 1.8 x 1.55 m toilet, say) avoids that.
    """
    shell = floor.shell
    best = None
    idx = 0
    for r in sorted(region, key=lambda x: (-(x[2] - x[0]) * (x[3] - x[1]), x)):
        x0, y0, x1, y1 = r
        w, h = x1 - x0, y1 - y0
        for long_x in (True, False):
            length, thick = (w, h) if long_x else (h, w)
            if thick < min_side - 1e-6 or thick > 2.75 or length < 1.30:
                continue
            cross = target / thick
            widths = [cross * 0.95, cross, cross * 1.1, 1.55, 1.9, min(length, 2.4)]
            for cw in widths:
                cw = max(1.30, min(length, cw))
                for frac in (0.0, 1.0, 0.5):
                    pos = (length - cw) * frac
                    if long_x:
                        rect = (I.r4(x0 + pos), I.r4(y0), I.r4(x0 + pos + cw), I.r4(y1))
                    else:
                        rect = (I.r4(x0), I.r4(y0 + pos), I.r4(x1), I.r4(y0 + pos + cw))
                    res = _take_checked(floor, region, rect, kind, others, protected, anchor_pt,
                                        min_area, max_area, min_side=min_side, min_left=min_left,
                                        thin_slack=0.85)
                    if res is None:
                        continue
                    got, left, size = res
                    c = _centroid(got.region)
                    dist = math.dist(c, anchor_pt) if anchor_pt is not None else 0.0
                    score = (dist, -abs(size - target) * 0.05, -idx)
                    idx += 1
                    if best is None or score > best[0]:
                        best = (score, got, left)
    if best is None:
        return None, region
    return best[1], best[2]


# ------------------------------------------------------------------ the burger plan

def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    shell = floor.shell
    if not free:
        return []
    # Only the ground floor is planned here; the caller keeps upper floors on its own program.
    if level != 0:
        return [I.Room("shop", c) for c in shell.components(free)]

    main_entry, side_door = _mixed_doors(floor, entry, spec)
    # 1. Practical base: interior.shop_floor gives the mixed side-entrance hall (and a safe first split).
    base = I.shop_floor(floor, free, st, stair_room, rng, main_entry, side_door)
    rooms = [r for r in base if r.kind == "hall"]
    if side_door is not None and not rooms:
        hall_reg = _side_hall(floor, free, st, stair_room, side_door, main_entry)
        if hall_reg:
            rooms = [I.Room("hall", hall_reg)]
    rest = free
    for r in rooms:
        rest = I.reg_sub(rest, r.region)
    rest = shell.tidy(rest)
    if not rest:
        return rooms
    # The side hall can split the customer floor into two pieces (e.g. a shopfront either side).
    # Zone the largest piece and keep the other piece(s) as annex dining rooms holding their own
    # street frontage/entry; the graph links them through the side hall.
    protect = _protect_points(spec, floor.openings)
    entry_pt = I.inner_point(spec, main_entry) if main_entry is not None else _centroid(rest)
    comps = shell.components(rest)
    main_comp = max(comps, key=lambda c: (round(shell.reg_area(c), 4), I.reg_bbox(c)))
    extras = [c for c in comps if c is not main_comp]
    rest = main_comp
    for c in extras:
        size_c = shell.reg_area(c)
        rooms.append(I.Room("dining" if size_c >= ROOM_MIN else "storage", c))

    base_service = [r.region for r in base if r.kind in ("back_room", "storage", "bathroom")]
    hint_rects = [I.reg_bbox(reg) for reg in base_service if reg]
    total = shell.reg_area(rest)
    rc = _centroid(rest)

    def carve(kind, target, sizes, min_area, max_area, min_side=1.25, min_left=0.0,
              touched=None, prefer_far=True, hint_bonus=0.0, region=None):
        nonlocal rest
        region = rest if region is None else region
        others = [r.region for r in rooms]
        got, left = _pocket(floor, region, kind, target, sizes, others, protect, entry_pt if prefer_far else rc,
                            hint_rects, min_area, max_area, min_side=min_side, min_left=min_left,
                            touch_targets=touched, prefer_far=prefer_far, hint_bonus=hint_bonus,
                            hint_regions=base_service if hint_bonus else ())
        if got is None:
            return None
        rest = left
        rooms.append(got)
        return got

    # 2. Kitchen at the back, away from the customer entrance.
    kitchen_target = max(9.2, min(24.0, total * rng.uniform(0.16, 0.23)))
    kitchen_sizes = _sizes(kitchen_target, rng, (1.25, 0.75, 1.75), lo_w=2.4, hi_w=4.8)
    dining_min = max(10.0, total * 0.25)
    kitchen = carve("kitchen", kitchen_target, kitchen_sizes, 7.8, kitchen_target * 1.85 + 4.0,
                    min_side=1.8, min_left=dining_min + 14.0, hint_bonus=0.8)
    if kitchen is None:
        kitchen = carve("kitchen", kitchen_target, kitchen_sizes, 6.8, 38.0,
                        min_side=1.6, min_left=dining_min + 10.0)

    # 3. Counter on the customer side of the kitchen wall, directly facing the service door.
    counter = None
    if kitchen is not None:
        counter_target = max(4.2, min(11.5, total * rng.uniform(0.055, 0.085)))
        got, left = _against(floor, rest, "counter", counter_target, (1.0, 0.7, 1.4),
                             [kitchen.region], [r.region for r in rooms], protect, entry_pt, rng,
                             4.051, max(15.0, counter_target * 1.7), min_side=1.20,
                             min_left=dining_min + 8.0, prefer_far=False)
        if got is not None:
            counter = got
            rest = left
            rooms.append(counter)

    # 4. Dry storage and toilet off the remaining space; keep every new wall clear and the rest whole.
    storage = None
    svc_touch = [r.region for r in rooms if r.kind in ("kitchen", "counter")]
    storage_target = max(4.4, min(9.5, total * rng.uniform(0.055, 0.095)))
    storage_sizes = _sizes(storage_target, rng, (1.15, 0.75, 1.55), lo_w=1.9, hi_w=3.4)
    if svc_touch:
        got, left = _against(floor, rest, "storage", storage_target, (1.15, 0.8, 1.5), svc_touch,
                             [r.region for r in rooms], protect, entry_pt, rng, 4.0, 13.0,
                             min_side=1.3, min_left=dining_min + 3.2,
                             hint_bonus=0.5, hint_regions=base_service)
        if got is not None:
            storage = got
            rest = left
            rooms.append(storage)
    if storage is None:
        for touched in (svc_touch or None, None):
            storage = carve("storage", storage_target, storage_sizes, 4.0, 13.0,
                            min_side=1.3, min_left=dining_min + 3.2, touched=touched,
                            hint_bonus=0.5 if touched else 0.0)
            if storage is not None:
                break

    bath_target = rng.uniform(3.0, 4.5)
    bath_sizes = _sizes(bath_target, rng, (1.0, 0.8, 1.3), lo_w=1.45, hi_w=2.3)
    bath = carve("bathroom", bath_target, bath_sizes, 2.75, 5.6, min_side=1.3,
                 min_left=dining_min, touched=None)
    if bath is None:
        got, left = _strip_carve(floor, rest, "bathroom", min(3.1, bath_target), 2.72, 5.6,
                                 [r.region for r in rooms], protect, entry_pt,
                                 min_left=dining_min, min_side=1.25)
        if got is not None:
            bath = got
            rest = left
            rooms.append(bath)

    # 5. Optional rooms only where the dining floor still has generous room.
    if shell.reg_area(rest) > max(46.0, total * 0.44):
        office_target = rng.uniform(4.8, 7.2)
        office_sizes = _sizes(office_target, rng, (1.05, 0.75, 1.4), lo_w=2.0, hi_w=3.2)
        for touched in (svc_touch or None, None):
            if carve("office", office_target, office_sizes, 4.15, 9.5, min_side=1.4,
                     min_left=max(34.0, dining_min + 16.0), touched=touched,
                     hint_bonus=0.3 if touched else 0.0) is not None:
                break
    if shell.reg_area(rest) > max(56.0, total * 0.52):
        cold_target = rng.uniform(4.8, 7.8)
        cold_sizes = _sizes(cold_target, rng, (1.0, 0.75, 1.35), lo_w=2.0, hi_w=3.3)
        for touched in (svc_touch or None, None):
            if carve("cold_storage", cold_target, cold_sizes, 4.15, 10.0, min_side=1.4,
                     min_left=max(32.0, dining_min + 12.0), touched=touched,
                     hint_bonus=0.3 if touched else 0.0) is not None:
                break

    # 6. Whatever remains is the customer dining floor (largest room, holds the street frontage).
    dining = I.Room("dining", rest)
    rooms.append(dining)
    return rooms
