"""24/7 convenience-store floor plans (spec["program"] == "convenience").

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Called by interior.plan_floor for a ground floor whose `program` is "convenience" (city_layout
assigns it to the gas-station armory shell, or a shop front is converted to a 24/7 store).  The
signature and return value are the same as interior.shop_floor / office_floor / home_floor; the
caller repairs, shaves, links and doors the rooms.  Only the supplied `rng` is used, so the same
building seed always gives the same plan.

The store is laid out in functional zones rather than by renaming a generic shop:

  customer front   sales_floor (the street door opens into the retail floor: gondolas, wall
                   shelving, coolers and a window/endcap zone), checkout (the staffed counter
                   beside the entrance), coffee_station (self-serve coffee/hot-food counter
                   beside the checkout), and seating where the plate has room to spare.
  staff/service    stockroom (receiving and overstock at the back), cold_storage (walk-in
                   cooler / freezers beside the stockroom), office (manager's desk), staff_room
                   (break/lockers) and restroom.
  circulation      mixed-use shop buildings with a separate street door keep that side entrance
                   as a `hall` from the side door to the stair core; the customer shopfront then
                   opens into sales_floor.

Geometry uses interior.py's seeded split_rooms / floor.find_cut machinery (the same window-safe
cutting the generic shop_floor uses), then assigns the resulting pieces by function and merges
the remainder back into the sales floor.  Pieces are cut with find_cut only, so no wall stands
across a window or door keep-box, every room stays a single connected region, and every room
shares a wall run with a neighbour so interior.connect can hang doors on them.
"""
import math

import interior as I

DOOR_TOUCH = 1.25       # shortest shared wall run a doorway can use
MIN_ROOM = 4.15         # interior.repair folds non-storage rooms below 4.05 m2

REQUIRED = ("sales_floor", "checkout", "coffee_station", "cold_storage",
            "stockroom", "office", "staff_room", "restroom")

# kind, lo, hi, target share of free area, lit preference (+1 window, -1 dark, 0 any),
# entry direction (+1 near the street door, -1 far/back of house, 0 any), preferred neighbours
ROOMS = (
    ("stockroom", 4.8, 15.0, 0.105, -1, -1.0, ()),
    ("cold_storage", 4.15, 10.0, 0.062, -1, -0.7, ("stockroom",)),
    ("office", 4.15, 8.5, 0.055, 0, -0.6, ("stockroom", "cold_storage")),
    ("staff_room", 4.2, 9.5, 0.068, 1, -0.5, ("stockroom", "office")),
    ("restroom", 4.15, 6.5, 0.043, -1, -0.4, ("staff_room", "stockroom")),
    ("checkout", 4.15, 8.5, 0.058, 1, 1.0, ()),
    ("coffee_station", 4.15, 8.0, 0.052, 1, 0.8, ("checkout",)),
)


def _area(shell, region):
    return shell.reg_area(region) if region else 0.0


def _centre(region):
    bb = I.reg_bbox(region)
    return ((bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0)


def _street_entries(floor, spec):
    """Ground-floor street entries in the same order/filter interior.plan_floor uses."""
    entries = [o for o in floor.openings
               if o.get("floor", 0) == 0 and o["kind"] in ("door", "shopfront")
               and o["edge"] in spec["street_edges"]]
    if not entries:
        entries = [o for o in floor.openings
                   if o.get("floor", 0) == 0 and o["kind"] in ("door", "shopfront", "garage")]
    return entries


def _entry_roles(floor, spec, entry):
    """(customer entry, mixed side door or None).

    Mirrors interior.plan_floor's mixed-use rule: when the shop has a plain street door plus
    another frontage (shopfront or second door), the plain door is the residents' side way to
    the stair and the other frontage is the shop customer's entrance.
    """
    entries = _street_entries(floor, spec)
    if not entries:
        return entry, None
    plain = [o for o in entries if o["kind"] == "door"]
    customer = (plain or entries)[0]
    side = None
    if spec.get("use") == "mixed" and plain and len(entries) > len(plain[:1]):
        side = plain[-1]
        others = [o for o in entries if o is not side and o.get("id") != side.get("id")]
        customer = others[0] if others else side
    elif entry is not None:
        by_id = {o.get("id"): o for o in entries}
        customer = by_id.get(entry.get("id"), customer)
    return customer, side


def _protected_points(spec, entries):
    pts = []
    for o in entries:
        if o is None:
            continue
        try:
            pts.append(I.inner_point(spec, o, 0.5, 0.35))
            pts.append(I.inner_point(spec, o, 0.5, 0.05))
        except Exception:
            continue
    return pts


def _regions_touch(shell, a, b):
    return any(s[3] - s[2] >= 0.05 for s in shell.shared(a, b))


def _anchored(x, y, sx, sy, w, d):
    x0, x1 = sorted((x, x + sx * w))
    y0, y1 = sorted((y, y + sy * d))
    return (I.r4(x0), I.r4(y0), I.r4(x1), I.r4(y1))


def _overlap_metrics(region, rect):
    """Cheap overlap area and centroid of a candidate rect with a region."""
    x0, y0, x1, y1 = rect
    total = cx = cy = 0.0
    for r in region:
        ix0, ix1 = max(x0, r[0]), min(x1, r[2])
        iy0, iy1 = max(y0, r[1]), min(y1, r[3])
        if ix1 > ix0 + 1e-9 and iy1 > iy0 + 1e-9:
            a = (ix1 - ix0) * (iy1 - iy0)
            total += a
            cx += a * (ix0 + ix1) * 0.5
            cy += a * (iy0 + iy1) * 0.5
    if total <= 1e-9:
        return 0.0, ((x0 + x1) * 0.5, (y0 + y1) * 0.5)
    return total, (cx / total, cy / total)


def _rect_touches(rect, region, need=0.7):
    for r in region:
        if (abs(rect[2] - r[0]) < 0.06 or abs(rect[0] - r[2]) < 0.06) and \
                min(rect[3], r[3]) - max(rect[1], r[1]) >= need:
            return True
        if (abs(rect[3] - r[1]) < 0.06 or abs(rect[1] - r[3]) < 0.06) and \
                min(rect[2], r[2]) - max(rect[0], r[0]) >= need:
            return True
    return False


def _merge_small(shell, pieces, minimum):
    """Fold slivers under `minimum` into the neighbour sharing most wall with them."""
    pieces = [shell.tidy(p) for p in pieces if shell.tidy(p)]
    while len(pieces) > 1:
        pick = min(range(len(pieces)), key=lambda i: (shell.reg_area(pieces[i]), i))
        if shell.reg_area(pieces[pick]) >= minimum:
            break
        nbrs = []
        for j, other in enumerate(pieces):
            if j == pick:
                continue
            t = I.touch_length(shell, pieces[pick], other)
            if t > 0.05:
                nbrs.append((-t, j))
        if not nbrs:
            break
        nbrs.sort()
        j = nbrs[0][1]
        merged = I.reg_merge(pieces[pick] + pieces[j])
        kept = [p for n, p in enumerate(pieces) if n not in (pick, j)]
        kept.insert(min(j, len(kept)), merged)
        pieces = kept
    return pieces


class _StorePlan:
    def __init__(self, floor, free, st, stair_room, rng, entry, spec):
        self.floor, self.shell = floor, floor.shell
        self.free, self.st, self.stair = free, st, stair_room
        self.rng, self.spec, self.entry = rng, spec, entry
        self.entries = _street_entries(floor, spec)
        self.customer_entry, self.side_entry = _entry_roles(floor, spec, entry)
        self.entry_pt = I.inner_point(spec, self.customer_entry) if self.customer_entry is not None else None
        keep_entries = [o for o in self.entries
                        if not (self.side_entry is not None and o.get("id") == self.side_entry.get("id"))]
        self.protected = _protected_points(spec, keep_entries)
        self.bb = I.reg_bbox(free) if free else (0, 0, 1, 1)
        self.diag = max(math.dist((self.bb[0], self.bb[1]), (self.bb[2], self.bb[3])), 1.0)
        self.open_pts = [I.inner_point(spec, o, 0.5, 0.25) for o in floor.openings
                         if o.get("kind") != "vent" and o.get("floor", 0) == 0]
        self.multi_rest = False

    # ------------------------------------------------------------ side entrance / hall

    def mixed_hall(self):
        """Keep the mixed-use side entrance: a hall from the side door to the stair core.

        Both L-routes from hall_path's two corners are tried here, because the shorter corridor
        can cut the free floor into islands; a route that leaves one connected remainder wins.
        """
        if self.side_entry is None or self.st is None:
            return None
        shell = self.shell
        step, _wall = I.doorstep(self.floor, self.st, self.stair, self.free)
        if step is None:
            return None
        start = I.inner_point(self.spec, self.side_entry, 0.5, 0.5)
        if self.entry_pt is not None and math.dist(start, self.entry_pt) < 0.2:
            return None
        best = None
        for corner in ((start[0], step[1]), (step[0], start[1])):
            got = []
            for a, b in ((start, corner), (corner, step)):
                x0, x1 = sorted((a[0], b[0]))
                y0, y1 = sorted((a[1], b[1]))
                rect = self.floor.settle(self.free, (x0 - I.CW / 2, y0 - I.CW / 2,
                                                     x1 + I.CW / 2, y1 + I.CW / 2))
                got += I.reg_sub(I.reg_inter(self.free, rect), got)
            if not got:
                continue
            comps = shell.components(I.reg_merge(got))
            main = max(comps, key=lambda c: (shell.has(c, start) + shell.has(c, step), shell.reg_area(c)))
            if not (shell.has(main, start) and shell.has(main, step)):
                continue
            way = I.reg_merge(main)
            left = I.reg_sub(self.free, way)
            if not left or _area(shell, way) > 0.45 * _area(shell, self.free):
                continue
            if any(self.floor.blocks(s) for s in shell.shared(way, left)):
                continue
            if self.entry_pt is not None and shell.has(way, self.entry_pt):
                continue
            if not I.usable_segments(shell, self.stair.region, way, 1.22):
                continue
            # A route that leaves the rest of the floor in one piece is preferred; if none
            # exists (side door centred in front of the core), the hall may split the floor
            # and the planner will zone both sides.
            ncomp = len(shell.components(left))
            rank = (0 if ncomp == 1 else 1, _area(shell, way))
            if best is None or rank < best[0]:
                best = (rank, way, left)
        if best is None:
            return None
        return I.Room("hall", best[1]), best[2]

    # ------------------------------------------------------------ deterministic splitting/cutting

    def _snap(self, axis, v):
        near = [h for h in self.floor.hard[axis] if abs(v - h) < 0.012]
        if near:
            return min(near, key=lambda h: (abs(v - h), h))
        return I.r4(v)

    def _cut_line(self, region, axis, want, lo, hi, reach=3.0):
        """find_cut's window-safe wall scan, deterministic across hash seeds and without the
        sliver veto (a room split may need a line near an edge)."""
        shell = self.shell
        tries = []
        seen = set()
        for h in sorted(self.floor.hard[axis], key=lambda h: (abs(h - want), h)):
            if abs(h - want) <= 0.7:
                c = self._snap(axis, h)
                if c not in seen:
                    seen.add(c)
                    tries.append(c)
        for m in sorted(self.floor.marks[axis], key=lambda m: (abs(m - want), m)):
            if abs(m - want) <= 1.2:
                c = self._snap(axis, m)
                if c not in seen:
                    seen.add(c)
                    tries.append(c)
        steps = int(reach / 0.05) + 1
        for step in range(steps):
            for sign in ((1,) if step == 0 else (1, -1)):
                c = self._snap(axis, want + sign * step * 0.05)
                if c not in seen:
                    seen.add(c)
                    tries.append(c)
        for c in tries:
            if not (lo - 1e-9 <= c <= hi + 1e-9):
                continue
            a, b = self.floor.halves(region, axis, c)
            if not a or not b:
                continue
            if any(self.floor.blocks(s) for s in shell.shared(a, b)):
                continue
            return c
        return None

    def _split_pieces(self, region, max_area, min_side, depth=0):
        """interior.split_rooms' recursive window-safe split, with deterministic cut lines."""
        shell = self.shell
        out = []
        for comp in shell.components(region):
            area = _area(shell, comp)
            bb = I.reg_bbox(comp)
            w, h = bb[2] - bb[0], bb[3] - bb[1]
            long_thin = max(w, h) / max(min(w, h), 0.1) > 2.4 and max(w, h) >= 2 * min_side and area > 12
            if (area <= max_area and not long_thin) or depth > 6:
                out.append(I.reg_merge(comp))
                continue
            found = None
            order = ("x", "y") if w >= h else ("y", "x")
            parts_n = max(2, math.ceil(area / max_area))
            for share in ((parts_n // 2) / parts_n, 0.5, 0.38, 0.62, 0.28, 0.72):
                for axis in order:
                    k = 0 if axis == "x" else 1
                    size = bb[k + 2] - bb[k]
                    if size < 2 * min_side:
                        continue
                    want = bb[k] + size * share * self.rng.uniform(0.95, 1.05)
                    c = self._cut_line(comp, axis, want, bb[k] + min_side, bb[k + 2] - min_side, reach=3.0)
                    if c is None:
                        continue
                    a, b = self.floor.halves(comp, axis, c)
                    if not a or not b:
                        continue
                    found = (shell.tidy(a), shell.tidy(b))
                    break
                if found:
                    break
            if found:
                for part in found:
                    out += self._split_pieces(part, max_area, min_side, depth + 1)
            else:
                out.append(I.reg_merge(comp))
        return out

    def _clean(self, region):
        """A rectangular-ish region that interior.repair keeps and interior.shave leaves alone."""
        shell = self.shell
        bb = I.reg_bbox(region)
        if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.46:
            return False
        thin = I.thin_parts(region, 0.9)
        return not thin or _area(shell, thin) <= 0.02

    def _shape_ok(self, region, kind=None):
        """A shape interior.repair keeps (not a narrow strip) and interior.shave leaves usable.
        An office cannot lose an arm, because its window has to survive the shave."""
        shell = self.shell
        if self._clean(region):
            return True
        bb = I.reg_bbox(region)
        if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.46:
            return False
        thin = I.thin_parts(region, 0.9)
        if not thin or _area(shell, thin) <= 0.02:
            return True
        if kind == "office":
            return False
        comps = shell.components(I.reg_sub(region, thin))
        if not comps:
            return False
        main = max(comps, key=lambda c: (shell.reg_area(c), -len(c)))
        mb = I.reg_bbox(main)
        if min(mb[2] - mb[0], mb[3] - mb[1]) < 1.25:
            return False
        return _area(shell, main) >= 4.32

    def _fit_piece(self, region, lo, hi, target, kind=None):
        shell = self.shell
        area = _area(shell, region)
        if area <= hi:
            return region, []
        bb = I.reg_bbox(region)
        axes = ("y", "x") if bb[3] - bb[1] >= bb[2] - bb[0] else ("x", "y")
        share = min(0.85, max(0.18, target / max(area, 0.1)))
        for axis in axes:
            k = 0 if axis == "x" else 1
            span = bb[k + 2] - bb[k]
            if span < 3.0:
                continue
            for frac in (share, min(0.75, share * 1.25), max(0.2, share * 0.8)):
                for end_hi in (True, False):
                    want = bb[k] + span * frac if end_hi else bb[k + 2] - span * frac
                    c = self._cut_line(region, axis, want, bb[k] + 1.35, bb[k + 2] - 1.35, reach=2.5)
                    if c is None:
                        continue
                    low, high = self.floor.halves(region, axis, c)
                    if not low or not high:
                        continue
                    low, high = shell.tidy(low), shell.tidy(high)
                    if not low or not high:
                        continue
                    part, rem = (high, low) if end_hi else (low, high)
                    if len(shell.components(part)) != 1 or len(shell.components(rem)) != 1:
                        continue
                    pa, ra = _area(shell, part), _area(shell, rem)
                    if not (lo <= pa <= hi) or ra < 2.5:
                        continue
                    pb = I.reg_bbox(part)
                    if min(pb[2] - pb[0], pb[3] - pb[1]) < 1.46:
                        continue
                    if any(shell.has(part, p) for p in self.protected):
                        continue
                    if not self._shape_ok(part, kind):
                        continue
                    return I.reg_merge(part), shell.tidy(rem)
        if area <= hi * 1.14:
            return region, []
        return None, None

    def _rough_score(self, kind, area, centre, lit_ok, pref_touch, cfg):
        _lo, _hi, target, lit_pref, dir_pref, _prefers = cfg
        if area <= 0.1:
            return 1e9
        d = math.dist(centre, self.entry_pt) / self.diag if self.entry_pt is not None else 0.5
        cost = abs(area - target) / max(target, 1.0) * 0.9
        if dir_pref:
            cost += (-dir_pref) * d * 2.2
        if kind == "office" and not lit_ok:
            return 1e9
        if lit_pref > 0 and not lit_ok:
            cost += 1.35
        elif lit_pref < 0 and lit_ok:
            cost += 0.95
        if pref_touch:
            cost -= 1.15
        return cost + self.rng.uniform(0.0, 0.22)

    def _take_room(self, region, cfg, kind, placed, clean_left=False):
        """Carve a settled free-standing room rectangle out of a host piece (last resort when
        no window-safe full cut crosses an awkward facade piece covered by keep boxes)."""
        shell = self.shell
        lo, hi, target, lit_pref, dir_pref, prefers = cfg
        target = max(lo, min(hi, target))
        rects = []
        ordered = sorted(enumerate(region),
                         key=lambda t: (-(t[1][2] - t[1][0]) * (t[1][3] - t[1][1]), t[0]))
        for _i, (x0, y0, x1, y1) in ordered[:8]:
            for aspect in (1.0, 1.35, 0.74, 1.7, 0.6):
                area = target * self.rng.uniform(0.94, 1.06)
                w = math.sqrt(area * aspect)
                d = area / max(w, 0.1)
                for x, y, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1),
                                     (x0, y1, 1, -1), (x1, y1, -1, -1)):
                    rect = _anchored(x, y, sx, sy, w, d)
                    rects.append(rect)
        ranked = []
        seen = set()
        for rect in rects:
            key = (round(rect[0], 2), round(rect[1], 2), round(rect[2], 2), round(rect[3], 2))
            if key in seen:
                continue
            seen.add(key)
            if min(rect[2] - rect[0], rect[3] - rect[1]) < 1.45:
                continue
            ra, centre = _overlap_metrics(region, rect)
            if ra < lo * 0.75 or ra > hi * 1.4:
                continue
            lit_ok = any(rect[0] - 0.2 <= p[0] <= rect[2] + 0.2 and
                         rect[1] - 0.2 <= p[1] <= rect[3] + 0.2 for p in self.open_pts)
            pref_touch = any(_rect_touches(rect, q.region) for q in placed if q.kind in prefers)
            score = self._rough_score(kind, ra, centre, lit_ok, pref_touch, cfg)
            ranked.append((score, len(ranked), rect))
        ranked.sort(key=lambda x: (x[0], x[1]))
        for _score, _n, rect in ranked[:90]:
            got, left = I.take(self.floor, list(region), rect, kind)
            if not got or not left:
                continue
            got.region = shell.tidy(got.region)
            left = shell.tidy(left)
            if not got.region or not left:
                continue
            a = _area(shell, got.region)
            if not (lo <= a <= hi) or _area(shell, left) < 2.5:
                continue
            if len(shell.components(got.region)) != 1 or len(shell.components(left)) != 1:
                continue
            if not self._clean(got.region):
                continue
            if clean_left and not self._clean(left):
                continue
            if kind == "office" and not I.lit(self.floor, got.region):
                continue
            if any(shell.has(got.region, p) for p in self.protected):
                continue
            if self.entry_pt is not None and shell.has(got.region, self.entry_pt):
                continue
            if any(self.floor.blocks(s) for s in shell.shared(got.region, left)):
                continue
            if not I.usable_segments(shell, got.region, left, DOOR_TOUCH):
                continue
            return I.reg_merge(got.region), left
        return None, None

    # ------------------------------------------------------------ subdividing oversize pieces

    def _split_region(self, region, min_part=4.2):
        shell = self.shell
        bb = I.reg_bbox(region)
        axes = ("y", "x") if bb[3] - bb[1] >= bb[2] - bb[0] else ("x", "y")
        for axis in axes:
            k = 0 if axis == "x" else 1
            span = bb[k + 2] - bb[k]
            if span < 2.8:
                continue
            for frac in (0.5, 0.42, 0.58, 0.35, 0.65, 0.3, 0.7, 0.25, 0.75, 0.2, 0.8):
                want = bb[k] + span * frac
                c = self._cut_line(region, axis, want, bb[k] + 1.35, bb[k + 2] - 1.35, reach=1.8)
                if c is None:
                    continue
                low, high = self.floor.halves(region, axis, c)
                if not low or not high:
                    continue
                low, high = shell.tidy(low), shell.tidy(high)
                if not low or not high:
                    continue
                if len(shell.components(low)) != 1 or len(shell.components(high)) != 1:
                    continue
                if _area(shell, low) < min_part or _area(shell, high) < min_part:
                    continue
                lb, hb = I.reg_bbox(low), I.reg_bbox(high)
                if min(lb[2] - lb[0], lb[3] - lb[1]) < 1.55 or min(hb[2] - hb[0], hb[3] - hb[1]) < 1.55:
                    continue
                return I.reg_merge(low), I.reg_merge(high)
        return None

    def _split_large(self, pieces, max_piece, min_count):
        shell = self.shell
        pieces = [shell.tidy(p) for p in pieces]
        stuck = set()

        def reserved(p):
            return any(shell.has(p, pt) for pt in self.protected)

        for _ in range(80):
            areas = [_area(shell, p) for p in pieces]
            res = [reserved(p) for p in pieces]
            if len(pieces) < min_count:
                cand = [(res[i], areas[i], -i, i) for i in range(len(pieces))
                        if i not in stuck and areas[i] >= 2 * 4.2]
            else:
                cand = [(0, areas[i], -i, i) for i in range(len(pieces))
                        if i not in stuck and not res[i] and areas[i] > max_piece]
                if not cand:
                    cand = [(0, areas[i], -i, i) for i in range(len(pieces))
                            if i not in stuck and not res[i] and areas[i] >= 8.4
                            and not self._shape_ok(pieces[i])]
            if not cand:
                break
            _r, _a, _neg, idx = max(cand)
            split = self._split_region(pieces[idx], 4.2)
            if split is None:
                stuck.add(idx)
                continue
            low, high = split
            pieces = pieces[:idx] + [low, high] + pieces[idx + 1:]
            stuck = {s if s < idx else (s + 1 if s > idx else -1) for s in stuck if s != idx}
            stuck.discard(-1)
        return pieces

    # ------------------------------------------------------------ scoring and assignment

    def _regions_touch_quick(self, a, b):
        for ra in a:
            for rb in b:
                if (abs(ra[2] - rb[0]) < 0.04 or abs(ra[0] - rb[2]) < 0.04) and \
                        min(ra[3], rb[3]) - max(ra[1], rb[1]) >= 0.04:
                    return True
                if (abs(ra[3] - rb[1]) < 0.04 or abs(ra[1] - rb[3]) < 0.04) and \
                        min(ra[2], rb[2]) - max(ra[0], rb[0]) >= 0.04:
                    return True
        return False

    def _entry_component(self, regions):
        """Unused regions connected to the customer entrance piece (others become rooms/storage)."""
        if not regions:
            return None
        if self.entry_pt is None:
            start = 0
        else:
            start = next((i for i, r in enumerate(regions) if self.shell.has(r, self.entry_pt)), None)
            if start is None:
                return None
        seen = {start}
        todo = [start]
        while todo:
            i = todo.pop()
            for j in range(len(regions)):
                if j not in seen and self._regions_touch_quick(regions[i], regions[j]):
                    seen.add(j)
                    todo.append(j)
        return [regions[i] for i in sorted(seen)]

    def _sales_connected(self, regions, min_area=0.0, require_all=True):
        comp = self._entry_component(regions)
        if comp is None:
            return False
        if require_all and len(comp) != len(regions):
            return False
        return sum(_area(self.shell, r) for r in comp) >= min_area

    def _score(self, kind, region, cfg, placed, reserved, total_free, remaining_min, sales_min):
        shell = self.shell
        lo, hi, target, lit_pref, dir_pref, prefers = cfg
        area = _area(shell, region)
        if area < lo:
            return None
        if total_free - area < sales_min + remaining_min:
            return None
        c = _centre(region)
        d = math.dist(c, self.entry_pt) / self.diag if self.entry_pt is not None else 0.5
        cost = abs(area - target) / max(target, 1.0) * 0.9
        if dir_pref:
            cost += (-dir_pref) * d * 2.2
        lit = I.lit(self.floor, region)
        if kind == "office" and not lit:
            return None       # interior.plan_floor turns a dark office back into storage
        if lit_pref > 0 and not lit:
            cost += 1.35
        elif lit_pref < 0 and lit:
            cost += 0.95
        if prefers:
            if any(I.touch_length(shell, region, r.region) >= 0.7 for r in placed if r.kind in prefers):
                cost -= 1.15
        if area > hi * 1.14:
            cost += 0.9
        thin = I.thin_parts(region, 0.9)
        if thin and _area(shell, thin) > 0.02:
            cost += 1.4       # prefer clean pieces while any are left
        return cost + self.rng.uniform(0.0, 0.22)

    def _assign(self, kind, cfg, parts, placed, remaining_min, sales_min):
        shell = self.shell
        lo, hi, target, lit_pref, dir_pref, prefers = cfg
        def allowed(p):
            if p["used"] or _area(shell, p["region"]) < lo:
                return False
            if not p["reserved"]:
                return True
            if self.entry_pt is not None and shell.has(p["region"], self.entry_pt):
                return False
            # a second customer street opening in another rest component may become a
            # customer-facing room (checkout / coffee / seating), never a back room
            return kind in ("checkout", "coffee_station", "seating")

        usable = [p for p in parts if allowed(p)]
        if not usable:
            return False
        total_free = sum(_area(shell, p["region"]) for p in parts if not p["used"])
        ranked = []
        for n, p in enumerate(usable):
            score = self._score(kind, p["region"], cfg, placed, None, total_free, remaining_min, sales_min)
            if score is not None:
                if p["reserved"]:
                    score -= 5.0       # place the customer room on a second street opening first
                ranked.append((score, n, p))
        ranked.sort(key=lambda x: (x[0], x[1]))
        for _score, _n, p in ranked[:10]:
            if self.entry_pt is not None and shell.has(p["region"], self.entry_pt):
                continue
            region = p["region"]
            area = _area(shell, region)
            extra = None
            if area > hi:
                part, rem = self._fit_piece(region, lo, hi, target, kind)
                if part is None or not self._shape_ok(part, kind) or \
                        (kind == "office" and not I.lit(self.floor, part)):
                    part, rem = self._take_room(region, (lo, hi, target, lit_pref, dir_pref, prefers),
                                                kind, placed)
                if part is None:
                    # tolerate an oversized but usable room on an awkward facade piece
                    if area <= hi * 1.75 and self._shape_ok(region, kind) and \
                            (kind != "office" or I.lit(self.floor, region)):
                        part, rem = region, []
                    else:
                        continue
                region = part
                extra = rem
            if extra and not self._shape_ok(extra):
                continue
            if not self._shape_ok(region, kind):
                continue
            if kind == "office" and not I.lit(self.floor, region):
                continue
            rest_unused = [q["region"] for q in parts if not q["used"] and q is not p]
            if extra:
                rest_unused.append(extra)
            if not self._sales_connected(rest_unused, sales_min, require_all=not self.multi_rest):
                continue
            p["region"] = region
            p["used"] = True
            p["kind"] = kind
            if extra:
                parts.append({"region": extra, "used": False, "reserved": False})
            room = I.Room(kind, I.reg_merge(region))
            placed.append(room)
            return True
        return False

    # ------------------------------------------------------------ one partition attempt

    def attempt(self, max_area=None, relax=0.0):
        shell = self.shell
        rooms = []
        rest = self.free
        hall = self.mixed_hall()
        if hall is not None:
            rooms.append(hall[0])
            rest = hall[1]
        free_area = _area(shell, rest)
        if free_area < 28.0:
            return None
        self.multi_rest = len(shell.components(rest)) > 1
        if max_area is None:
            max_area = max(5.2, min(9.2, free_area / 11.0))
        min_side = 1.75 if free_area < 70.0 else 2.0
        raw = self._split_pieces(rest, max_area, min_side)
        pieces = _merge_small(shell, raw, max(4.85, MIN_ROOM + 0.2))
        max_piece = max(6.8, min(10.5, free_area / 9.0))
        pieces = self._split_large(pieces, max_piece, len(ROOMS) + 1)
        if len(pieces) < len(ROOMS) + 1:
            return None
        parts = []
        for region in pieces:
            reserved = any(shell.has(region, p) for p in self.protected)
            parts.append({"region": shell.tidy(region), "used": False, "reserved": reserved})
        sales_min = max(15.0, 0.19 * free_area - relax)
        placed = []
        jobs = list(ROOMS)
        min_areas = {k: lo for k, lo, *_ in jobs}
        for n, (kind, lo, hi, share, lit_pref, dir_pref, prefers) in enumerate(jobs):
            target = max(lo, min(hi, free_area * share))
            cfg = (lo, hi, target, lit_pref, dir_pref, prefers)
            remaining_min = sum(min_areas[k] for k, *_ in jobs[n + 1:])
            if not self._assign(kind, cfg, parts, placed, remaining_min, sales_min):
                return None
        # optional customer seating on generous plates
        if free_area >= 100.0:
            target = max(4.8, min(8.0, free_area * 0.055))
            cfg = (4.3, 9.0, target, 1, 0.5, ("coffee_station", "checkout"))
            total_left = sum(_area(shell, p["region"]) for p in parts if not p["used"])
            seat_min = max(24.0, 0.24 * free_area)
            if total_left - target >= seat_min:
                self._assign("seating", cfg, parts, placed, 0.0, seat_min)
        # remaining pieces form the sales floor; start at the customer entrance
        unused = [p for p in parts if not p["used"]]
        if not unused:
            return None
        entry_part = None
        if self.entry_pt is not None:
            entry_part = next((p for p in unused if shell.has(p["region"], self.entry_pt)), None)
            if entry_part is None:
                return None
        else:
            entry_part = max(unused, key=lambda p: _area(shell, p["region"]))
        sales_parts = [entry_part]
        changed = True
        while changed:
            changed = False
            for p in unused:
                if p in sales_parts:
                    continue
                if any(_regions_touch(shell, p["region"], q["region"]) for q in sales_parts):
                    sales_parts.append(p)
                    changed = True
        # unused pieces in another rest component (e.g. the far side of a mixed side hall)
        # become back storage if no required room claimed them; a street opening there may not
        # be swallowed by storage.
        left_parts = [p for p in unused if p not in sales_parts]
        extra_rooms = []
        while left_parts:
            seed = left_parts.pop(0)
            cluster = [seed]
            changed = True
            while changed:
                changed = False
                for q in list(left_parts):
                    if any(_regions_touch(shell, q["region"], c["region"]) for c in cluster):
                        cluster.append(q)
                        left_parts.remove(q)
                        changed = True
            reg = I.reg_merge([rect for c in cluster for rect in c["region"]])
            if any(shell.has(reg, pt) for pt in self.protected):
                return None
            if _area(shell, reg) >= 2.6 and self._shape_ok(reg):
                extra_rooms.append(I.Room("storage", reg))
            else:
                ok = True
                for c in cluster:
                    if _area(shell, c["region"]) < 2.6 or not self._shape_ok(c["region"]):
                        ok = False
                        break
                    extra_rooms.append(I.Room("storage", I.reg_merge(c["region"])))
                if not ok:
                    return None
        sales_reg = I.reg_merge([rect for p in sales_parts for rect in p["region"]])
        sales = I.Room("sales_floor", sales_reg)
        if self.entry_pt is not None and not shell.has(sales_reg, self.entry_pt):
            return None
        sales_area = _area(shell, sales_reg)
        if sales_area < sales_min:
            return None
        if sales_area < max((_area(shell, r.region) for r in placed + extra_rooms), default=0.0) - 0.5:
            return None
        rooms.extend(placed)
        rooms.extend(extra_rooms)
        rooms.append(sales)
        # sanity: all rooms are one connected region and share a wall with at least one other room
        stair_room_reg = self.stair.region if self.stair is not None else []
        for r in rooms:
            if len(shell.components(r.region)) != 1:
                return None
            if not any(o is not r and I.usable_segments(shell, r.region, o.region, 1.0)
                       for o in rooms if o is not r) and \
                    not I.usable_segments(shell, r.region, stair_room_reg, 1.0):
                return None
        # Dry-run interior's repair/shave so the returned rooms are what the caller will keep
        # (no thin arm may trim a room to a fragment and cause repair to merge it away).
        return self._validate_final(rooms)

    def _validate_final(self, rooms):
        shell = self.shell
        stair_reg = self.stair.region if self.stair is not None else []
        test = [I.Room("stair", stair_reg)] + [I.Room(r.kind, r.region, r.unit) for r in rooms]
        I.repair(self.floor, test)
        I.shave(self.floor, test)
        I.repair(self.floor, test)
        final = [r for r in test if r.kind != "stair"]
        for kind in REQUIRED:
            if sum(1 for r in final if r.kind == kind) != 1:
                return None
        if any(r.kind not in REQUIRED and r.kind not in ("hall", "seating", "storage") for r in final):
            return None
        if any(_area(shell, r.region) < 4.05 for r in final if r.kind in REQUIRED):
            return None
        off = next(r for r in final if r.kind == "office")
        if not I.lit(self.floor, off.region):
            return None
        sal = next((r for r in final if r.kind == "sales_floor"), None)
        if sal is None:
            return None
        if self.entry_pt is not None and not shell.has(sal.region, self.entry_pt):
            return None
        if _area(shell, sal.region) < max((_area(shell, r.region) for r in final if r is not sal), default=0.0) - 0.5:
            return None
        if any(len(shell.components(r.region)) != 1 for r in final):
            return None
        regs = {}
        for r in final:
            regs.setdefault(r.kind, []).append(r.region)

        def touch(k1, k2):
            if k1 not in regs or k2 not in regs:
                return False
            return any(I.touch_length(shell, a, b) >= 0.8 for a in regs[k1] for b in regs[k2])

        if not (touch("checkout", "sales_floor") or touch("checkout", "coffee_station")
                or touch("checkout", "seating")):
            return None
        if not (touch("coffee_station", "sales_floor") or touch("coffee_station", "checkout")
                or touch("coffee_station", "seating")):
            return None
        if not (touch("cold_storage", "stockroom") or touch("cold_storage", "sales_floor")):
            return None
        return final

    def fallback_shop_floor(self):
        """Use interior.shop_floor for the proven front/back split, then zone it into the store
        program (never just rename a generic shop)."""
        shell = self.shell
        try:
            base = I.shop_floor(self.floor, self.free, self.st, self.stair, self.rng,
                                self.entry, self.side_entry)
        except Exception:
            return None
        if not base:
            return None

        def mapped():
            rooms, shops, seen_stock = [], [], False
            for r in base:
                if r.kind == "shop":
                    shops.append(r)
                elif r.kind == "back_room":
                    rooms.append(I.Room("stockroom", r.region, r.unit))
                    seen_stock = True
                elif r.kind == "storage":
                    rooms.append(I.Room("stockroom" if not seen_stock else "storage", r.region, r.unit))
                    seen_stock = True
                elif r.kind == "bathroom":
                    rooms.append(I.Room("restroom", r.region, r.unit))
                else:
                    rooms.append(I.Room(r.kind, r.region, r.unit))
            if not shops:
                return None
            shops.sort(key=lambda r: -_area(shell, r.region))
            sales = I.Room("sales_floor", shops[0].region, shops[0].unit)
            rooms.append(sales)
            for extra in shops[1:]:
                rooms.append(I.Room("storage", extra.region, extra.unit))
            # a lit existing back room is already a valid manager's office: keep it
            if not any(r.kind == "office" for r in rooms):
                lit_hosts = [r for r in rooms if r.kind in ("stockroom", "storage")
                             and I.lit(self.floor, r.region) and self._clean(r.region)
                             and _area(shell, r.region) >= 4.5]
                if lit_hosts:
                    lit_hosts.sort(key=lambda r: (-_area(shell, r.region),))
                    lit_hosts[0].kind = "office"
            return rooms

        free_area = _area(shell, self.free)
        base_order = [k for k, *_ in ROOMS if k not in ("stockroom", "cold_storage",
                                                       "office", "staff_room", "restroom")]
        orders = [
            [k for k, *_ in ROOMS],
            ("checkout", "coffee_station", "stockroom", "cold_storage", "office",
             "staff_room", "restroom"),
            tuple(reversed([k for k, *_ in ROOMS])),
            tuple(reversed(base_order)) + ("restroom", "staff_room", "cold_storage",
                                           "office", "stockroom"),
        ]
        # BOH rooms first, customer counters last so they stay on the sales floor; a few
        # deterministic carving orders cover awkward garage/facade shells.
        for perm in (
            ("cold_storage", "office", "staff_room", "restroom"),
            ("restroom", "staff_room", "office", "cold_storage"),
            ("restroom", "staff_room", "cold_storage", "office"),
            ("office", "staff_room", "restroom", "cold_storage"),
            ("cold_storage", "restroom", "staff_room", "office"),
            ("staff_room", "restroom", "cold_storage", "office"),
            ("restroom", "cold_storage", "office", "staff_room"),
            ("office", "cold_storage", "restroom", "staff_room"),
        ):
            orders.append(("stockroom",) + perm + ("checkout", "coffee_station"))
            orders.append(("stockroom",) + perm + ("coffee_station", "checkout"))
        rec = {k: (lo, hi, share, lp, dp, pr) for k, lo, hi, share, lp, dp, pr in ROOMS}
        for order in orders:
            rooms = mapped()
            if rooms is None:
                return None
            for kind in order:
                if any(r.kind == kind for r in rooms):
                    continue
                lo, hi, share, lp, dp, pr = rec[kind]
                target = max(lo, min(hi, free_area * share))
                cfg = (lo, hi, target, lp, dp, pr)
                if kind in ("checkout", "coffee_station"):
                    # customer counters belong on the shop floor side, next to the entrance/aisles
                    hosts = [r for r in rooms if r.kind == "sales_floor"]
                else:
                    hosts = sorted(
                        [r for r in rooms if r.kind not in ("stair", "hall")],
                        key=lambda r: (r.kind != "sales_floor", r.kind in REQUIRED,
                                       -_area(shell, r.region)))
                for host in hosts:
                    if _area(shell, host.region) < lo + 3.0:
                        continue
                    part, left = self._take_room(host.region, cfg, kind,
                                                 [r for r in rooms if r is not host], clean_left=True)
                    if part is None or left is None:
                        continue
                    if not self._clean(left) or not self._clean(part):
                        continue
                    if host.kind == "sales_floor":
                        if self.entry_pt is not None and not shell.has(left, self.entry_pt):
                            continue
                        if _area(shell, left) < max(15.0, 0.19 * free_area):
                            continue
                    elif host.kind in REQUIRED and _area(shell, left) < 4.2:
                        continue
                    host.region = left
                    rooms.append(I.Room(kind, part))
                    break
            if all(any(r.kind == k for r in rooms) for k in REQUIRED):
                got = self._validate_final(rooms)
                if got is not None:
                    return got
        return None

    def run(self):
        free_area = _area(self.shell, self.free)
        attempts = [
            (None, 0.0),
            (max(4.8, min(7.8, free_area / 14.0)), 1.5),
        ]
        for max_area, relax in attempts:
            got = self.attempt(max_area, relax)
            if got is not None:
                return got
        got = self.fallback_shop_floor()
        if got is not None:
            return got
        return [I.Room("sales_floor", I.reg_merge(self.free))]


def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    """Ground-floor convenience store plan (see module docstring)."""
    if level != 0 or not free:
        return []
    return _StorePlan(floor, free, st, stair_room, rng, entry, spec).run()
