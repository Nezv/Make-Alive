"""Hospital floor plans (P278, Nez 12-14): a seeded room program per floor.

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Same arguments and return as interior.py's shop_floor / office_floor / home_floor (see topology/__init__.py):
`floor` the Floor, `free` the region left after the stair core, `rng` the building's seeded random.Random,
`entry` the street door on level 0 (else None), `level` the floor, `spec` the building spec. The returned
rooms' `kind` names are the hospital program below; interior.py then repairs, shaves and links them (doors
from the street door, every room reachable) exactly as for any building. Walls are only ever placed with
interior.Floor.find_cut / settle / split_rooms, so no wall stands across a window or a door opening.

Room program (target sizes in the code; the test, topology/test_hospital.py, checks these ranges):

  ground (level 0)  emergency entrance: waiting, triage, reception and a security office at the street door,
                    3-6 exam rooms, one imaging (x-ray) room, one pharmacy (dispensary), toilets (bathroom),
                    records, and at the back a morgue (cold room), loading/storage and the generator (plant)
  surgical (level 1) 1-2 operating rooms, each with a scrub room beside it, a recovery room, ICU rooms, a
                    nurse station, single patient rooms, staff rest, linen, toilets/showers (bathroom), storage
  ward (middle floors) 2-3 wards of 30-60 m2 (4-8 beds) and single patient rooms off the corridor, one
                    nurse station on every ward floor, staff rest, linen/supply, toilets/showers (bathroom)
                    (a separate storage room when the floor has area for it)
  admin (top floor) offices, records, a generator/plant room, staff rest, toilets (bathroom), linen/supply storage
  Floors == 2: level 1 is surgical + admin combined. Floors >= 3: surgical, ward..., admin.

Every floor is planned the same way, whatever footprint or shape the archetype rolled: a straight corridor
spine past the stair core's door (at least 1.65 m wide here, over the 1.57 m of SPECS 6.15 / interior.CW),
on the ground a spur from the street door to that spine, then the rest cut into room-sized parts
(interior.split_rooms, cuts that keep windows) and kinds assigned from the program by size, light, corridor
touch and distance from the entry (back rooms farthest from the street door), merging neighbouring parts
where a room needs more area. Same seed, same plan: only the given `rng` is used, never global random, and
no decision hinges on set/dict iteration order (ties break on part index).

interior.plan_rooms keys programmed floors by level (P278 cache fix), so the level-aware plan_floor here
gives every upper floor its own surgical / ward / admin program through the normal building output as
well as through a direct interior.plan_floor call. On the smallest archetype plates (a U with a quarter
notched away, down to ~176 m2) the part split and room targets scale with the free floor area and the
required rooms are ensured before optional ones, so the full program still fits; the hard size bands
(wards 30-60 m2, operating rooms 24-62 m2, corridors >= 1.57 m) hold there too.

test_hospital.py checks all of this on the actual per-floor plan_rooms output, compares it with direct
floor plans, and checks deterministic replay and seed-to-seed variation.
"""
import math

import interior as I

CORR_MIN = 1.57          # SPECS 6.15: corridors 12% over 1.4 m (interior.CW); we build wider
PLACEHOLDER = ""


def _floor_type(level, floors):
    if level == 0:
        return "ground"
    if floors <= 2:
        return "surgical_admin"
    if level == 1:
        return "surgical"
    if level == floors - 1:
        return "admin"
    return "ward"


# ------------------------------------------------------------------ corridor spine
# Adapted from interior.corridor_for (same search past the core's door face) with two changes: the width
# is drawn over CORR_MIN, and a full-span strip (wall to wall, so every room fronts the corridor) is tried
# before corridor_for's ends-short strip.

def _corridor(floor, free, st, stair_room, rng):
    shell = floor.shell
    core = I.reg_bbox(stair_room.region)
    k = 1 if st["axis"] == "y" else 0          # corridor runs across the stair's axis
    along = 1 - k
    face = core[k] if st["end"] == "lo" else core[k + 2]
    sign = -1 if st["end"] == "lo" else 1
    bb = I.reg_bbox(free)
    widths = [rng.uniform(1.68, 1.95), rng.uniform(1.62, 1.78)]
    stops = (rng.uniform(3.2, 4.6), rng.uniform(3.2, 4.6))
    inset = rng.uniform(1.9, 2.7)   # extended span: stop short of the end walls, clear of their windows' keep boxes

    def strip(a, b, c0, c1):
        return (a, c0, b, c1) if k == 1 else (c0, a, c1, b)

    axis = "x" if along == 0 else "y"
    for width in widths:
        cands = [(face + sign * i * 0.05, face + sign * i * 0.05 + sign * width) for i in range(70)]
        cands += [(bb[k] + width, bb[k]), (bb[k + 2] - width, bb[k + 2])]   # flush with a wall, last resort
        for near, far in cands:
            c0, c1 = sorted((near, far))
            if c0 < bb[k] - 0.01 or c1 > bb[k + 2] + 0.01:
                continue
            before, after = c0 - bb[k], bb[k + 2] - c1
            if 0.4 < before < 2.4 or 0.4 < after < 2.4:
                continue   # a strip flush with the wall (before ~0) leaves no sliver room, so it stands
            spans = []
            if bb[along] + inset < bb[along + 2] - inset:
                spans.append((bb[along] + inset, bb[along + 2] - inset))
            spans.append((bb[along], bb[along + 2]))
            got0 = shell.tidy(I.reg_inter(free, strip(bb[along], bb[along + 2], c0, c1))) or free
            a = floor.find_cut(got0, axis, bb[along] + stops[0], bb[along] + 2.4, core[along + 2] - 1.3, reach=2.0)
            b = floor.find_cut(got0, axis, bb[along + 2] - stops[1], core[along] + 1.3, bb[along + 2] - 2.4, reach=2.0)
            spans.append((core[along] if a is None else a, core[along + 2] if b is None else b))
            for lo_s, hi_s in spans:
                got = shell.tidy(I.reg_inter(free, strip(lo_s, hi_s, c0, c1)))
                if not got:
                    continue
                rest = I.reg_sub(free, got)
                if any(floor.blocks(s) for s in shell.shared(got, rest)):
                    continue
                if abs(near - face) > 1e-9:
                    n0, n1 = sorted((near, face))
                    neck = I.reg_inter(free, strip(core[along], core[along + 2], n0, n1))
                    got = I.reg_merge(got + I.reg_sub(neck, got))
                got = max(shell.components(got), key=shell.reg_area)
                if reg_cross(I.reg_bbox(got), k) < 1.6 or _min_width(got) < 1.6:
                    continue
                if not I.usable_segments(shell, stair_room.region, got, 1.2):
                    continue
                rest = I.reg_sub(free, got)
                if any(floor.blocks(s) for s in shell.shared(got, rest)):
                    continue
                return got
    return None


def reg_cross(bbox, k):
    return bbox[k + 2] - bbox[k]


def _min_width(region):
    """Narrowest sampled width of a corridor region along its long axis (test_hospital measures the
    same way): a strip 1.7 m wide on paper can neck down to under a metre where the core or a notch
    clips it, and such candidates are passed over."""
    region = [r for r in region if (r[2] - r[0]) * (r[3] - r[1]) >= 1.5]
    if not region:
        return 0.0
    bb = I.reg_bbox(region)
    along = 0 if (bb[2] - bb[0]) >= (bb[3] - bb[1]) else 1
    k = 1 - along
    best = None
    for i in range(12):
        t = bb[along] + (bb[along + 2] - bb[along]) * (0.03 + 0.94 * i / 11)
        spans = sorted((r[k], r[k + 2]) for r in region if r[along] - 1e-9 <= t <= r[along + 2] + 1e-9)
        merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1] + 1e-9:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        if merged:
            w = sum(b - a for a, b in merged)
            best = w if best is None else min(best, w)
    return best or 0.0


def _thin_fast(region, least=0.9):
    """interior.thin_parts' result with bitmask row union (same cells, much faster for planning loops)."""
    if len(region) == 1:
        r = region[0]
        return [] if min(r[2] - r[0], r[3] - r[1]) >= least - 1e-3 else [tuple(r)]
    xs = sorted({v for r in region for v in (r[0], r[2])})
    ys = sorted({v for r in region for v in (r[1], r[3])})
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx <= 0 or ny <= 0:
        return []
    xi = {v: i for i, v in enumerate(xs)}
    yi = {v: j for j, v in enumerate(ys)}
    have = [[False] * nx for _ in range(ny)]
    for r in region:
        i0, i1 = xi[r[0]], xi[r[2]]
        j0, j1 = yi[r[1]], yi[r[3]]
        for j in range(j0, j1):
            row = have[j]
            for i in range(i0, i1):
                row[i] = True
    rowmask = []
    for row in have:
        m = 0
        for i, v in enumerate(row):
            if v:
                m |= 1 << i
        rowmask.append(m)
    wide = [0] * ny
    tol = least - 1e-3
    for j0 in range(ny):
        mask = rowmask[j0]
        for j1 in range(j0 + 1, ny + 1):
            if j1 > j0 + 1:
                mask &= rowmask[j1 - 1]
            if not mask:
                break
            if ys[j1] - ys[j0] < tol:
                continue
            wmask = 0
            m = mask
            while m:
                low = m & -m
                i0 = low.bit_length() - 1
                mm = m >> i0
                run = ((mm ^ (mm + 1)).bit_length() - 1)
                if xs[i0 + run] - xs[i0] >= tol:
                    wmask |= ((1 << run) - 1) << i0
                m &= ~(((1 << run) - 1) << i0)
            if wmask:
                for j in range(j0, j1):
                    wide[j] |= wmask
    thin = []
    for j in range(ny):
        rem = rowmask[j] & ~wide[j]
        while rem:
            low = rem & -rem
            i = low.bit_length() - 1
            thin.append((xs[i], ys[j], xs[i + 1], ys[j + 1]))
            rem ^= low
    return I.reg_merge(thin) if thin else []


def _hall(floor, region, start, goal, width=1.78, push=2.5):
    """One or two straight legs from start to goal (interior.hall_path, wider than CW)."""
    shell = floor.shell
    best = None
    for corner in ((start[0], goal[1]), (goal[0], start[1])):
        got = []
        for a, b in ((start, corner), (corner, goal)):
            x0, x1 = sorted((a[0], b[0]))
            y0, y1 = sorted((a[1], b[1]))
            rect = floor.settle(region, (x0 - width / 2, y0 - width / 2, x1 + width / 2, y1 + width / 2), push=push)
            got += I.reg_sub(I.reg_inter(region, rect), got)
        if not got:
            continue
        comps = shell.components(I.reg_merge(got))
        main = max(comps, key=lambda c: (shell.has(c, start) + shell.has(c, goal), shell.reg_area(c)))
        score = (2 - shell.has(main, start) - shell.has(main, goal), shell.reg_area(main))
        if best is None or score < best[0]:
            best = (score, I.reg_merge(main))
    return best[1] if best else []


def _fallback_hall(floor, free, st, stair_room):
    """No straight strip past the core would stand clear (an L's inner corner, say): a bent hall from
    the core's door to the far corner of the floor, at least 1.6 m wide where sampled."""
    shell = floor.shell
    step, _wall = I.doorstep(floor, st, stair_room, free)
    if step is None:
        return None
    bb = I.reg_bbox(free)
    goals = []
    for cx, cy in ((bb[0] + 1.2, bb[1] + 1.2), (bb[2] - 1.2, bb[1] + 1.2), (bb[0] + 1.2, bb[3] - 1.2),
                   (bb[2] - 1.2, bb[3] - 1.2), ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)):
        cand = [(min(max(cx, r[0] + 0.3), r[2] - 0.3), min(max(cy, r[1] + 0.3), r[3] - 0.3)) for r in free]
        if cand:
            goals.append(min(cand, key=lambda p: math.dist(p, (cx, cy))))
    goals.sort(key=lambda p: math.dist(p, step))   # nearest first: a hall to the far corner can eat the floor
    for goal in goals:
        for push in (1.2, 2.5):
            hall = _hall(floor, free, step, goal, 1.78, push=push)
            if not hall:
                continue
            rest = I.reg_sub(free, hall)
            if rest and any(floor.blocks(s) for s in shell.shared(hall, rest)):
                continue
            if _min_width(hall) < 1.6:
                continue
            if not I.usable_segments(shell, stair_room.region, hall, 1.2):
                continue
            return hall
    return None


# ------------------------------------------------------------------ splitting the rest into parts
# interior.split_rooms, with one addition: when its cut search (marks only within 1.2 m of the wanted
# line, then 0.05 steps) finds nothing -- on a ribbon/curtain facade the piers between windows can be
# thinner than a partition, so a wall must stand exactly on a mullion line the steps step over -- every
# mullion and hard line in range is tried, nearest first. Everything else mirrors split_rooms.

def _find_any(floor, comp, axis, want, lo, hi, boxes=False):
    c = floor.find_cut(comp, axis, want, lo, hi)
    if c is not None:
        return c
    shell = floor.shell
    bb = I.reg_bbox(comp)
    k = 0 if axis == "x" else 1
    seen = set()
    edges = set(floor.marks[axis]) | set(floor.hard[axis])
    if boxes:
        bi = 0 if axis == "x" else 1
        for _q, b in getattr(floor, "boxes", ()):
            edges.add(b[bi])
            edges.add(b[bi + 2])
    lines = [h for h in sorted(edges) if lo - 1e-9 <= h <= hi + 1e-9]
    lines.sort(key=lambda h: (abs(h - want), h))
    tries = []
    for h in lines + [want] + [want + s * 0.1 * i for i in range(1, 31) for s in (1, -1)]:
        c = floor.snap(axis, h)
        if c in seen or not (lo - 1e-9 <= c <= hi + 1e-9):
            continue
        seen.add(c)
        tries.append(c)
    for c in tries:
        if not (bb[k] + 0.2 < c < bb[k + 2] - 0.2) or floor.sliver(axis, c, bb):
            continue
        a, b = floor.halves(comp, axis, c)
        if not a or not b:
            continue
        if any(floor.blocks(s) for s in shell.shared(a, b)):
            continue
        return c
    return None


def _split(floor, region, max_area, min_side, rng, depth=0):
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
        for need_light in (True, False):   # a dark part is better than no cut at all (assign finds it a dark use)
            for share in ((parts_n // 2) / parts_n, 0.5, 0.38, 0.62, 0.28, 0.72):
                for axis in order:
                    k = 0 if axis == "x" else 1
                    size = bb[k + 2] - bb[k]
                    if size < 2 * min_side:
                        continue
                    want = bb[k] + size * share * rng.uniform(0.92, 1.08)
                    c = _find_any(floor, comp, axis, want, bb[k] + min_side, bb[k + 2] - min_side)
                    if c is None:
                        continue
                    a, b = floor.halves(comp, axis, c)
                    if need_light and not all(I.lit(floor, p) or shell.reg_area(p) <= 8.5 for p in (a, b)):
                        continue
                    found = (a, b)
                    break
                if found:
                    break
            if found:
                break
        if found:
            for part in found:
                out += _split(floor, part, max_area, min_side, rng, depth + 1)
        else:
            out.append(comp)
    return out


# ------------------------------------------------------------------ part metrics

class _M:
    """Per-part measurements, recomputed after every merge (parts are few)."""

    def __init__(self, floor, ways, entry_pt, core_centre, rng=None):
        self.floor, self.shell, self.ways = floor, floor.shell, ways
        self.entry_pt, self.core_centre, self.rng = entry_pt, core_centre, rng
        self._area_cache = {}
        self._thin_cache = {}

    def thin(self, region):
        key = tuple(region)
        got = self._thin_cache.get(key)
        if got is None:
            got = _thin_fast(region, 0.9)
            self._thin_cache[key] = got
        return got

    def eff_area(self, region):
        """Area a room keeps after interior.shave: thin arms (< 0.9 m) are handed to neighbours."""
        key = tuple(region)
        got = self._area_cache.get(key)
        if got is None:
            thin = self.thin(region)
            got = self.shell.reg_area(I.reg_sub(region, thin)) if thin else self.shell.reg_area(region)
            self._area_cache[key] = got
        return got

    def area(self, p):
        return self.shell.reg_area(p.region)

    def keep(self, p):
        return self.eff_area(p.region)

    def shape_ok(self, p, kind=None):
        """No fold-away room and no thin arm for interior.shave to move into a neighbour."""
        bb = I.reg_bbox(p.region)
        if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.1:
            return False
        if self.thin(p.region):
            return False
        need = 2.7 if kind in ("bathroom", "storage") else 4.1
        return self.eff_area(p.region) >= need

    def lit(self, p):
        return I.lit(self.floor, p.region)

    def touches(self, p):
        return bool(I.usable_segments(self.shell, self.ways, p.region, 1.25))

    def centre(self, p):
        bb = I.reg_bbox(p.region)
        return ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)

    def d_entry(self, p):
        return math.dist(self.centre(p), self.entry_pt)

    def d_core(self, p):
        return math.dist(self.centre(p), self.core_centre)


def _merge_into(parts, keep, gone):
    keep.region = I.reg_merge(keep.region + gone.region)
    if gone in parts:      # a corridor-band piece may not be in the list yet
        parts.remove(gone)


def _neighbours(m, parts, used, p, min_touch=0.4):
    out = []
    for q in parts:
        if q is p or id(q) in used:
            continue
        t = I.touch_length(m.shell, p.region, q.region)
        if t >= min_touch:
            out.append((t, q))
    return out


def _cut_to_fit(m, parts, host, lo, hi):
    """Trim an oversized part to at most `hi` m2 at a clear wall line; the piece cut off goes back
    into the pool as an unassigned part (a wrap-around end room is often two rooms' worth)."""
    shell = m.shell
    area = m.area(host)
    bb = I.reg_bbox(host.region)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    fracs = [hi * 0.94 / area]
    for target in (lo * 1.04, (lo + hi) / 2, lo + (hi - lo) * 0.25, lo + (hi - lo) * 0.75):
        fracs.append(target / area)
    fracs += [0.36, 0.42, 0.48, 0.54, 0.6, 0.66, 0.72]
    seen = []
    for f in fracs:
        if 0.05 < f < 0.95 and all(abs(f - s) > 0.01 for s in seen):
            seen.append(f)
    axes = ("x", "y") if w >= h else ("y", "x")

    def try_cuts(axis, cuts, clean_new):
        k = 0 if axis == "x" else 1
        for c in cuts:
            if c is None:
                continue
            a, b = m.floor.halves(host.region, axis, c)
            if not a or not b:
                continue
            for orient in (0, 1):
                keep, new = (a, b) if orient == 0 else (b, a)
                if len(shell.components(keep)) != 1 or len(shell.components(new)) != 1:
                    continue
                if not (lo <= m.eff_area(keep) <= hi) or m.eff_area(new) < 4.5:
                    continue
                if m.thin(keep) or (clean_new and m.thin(new)):
                    continue
                kb, nb = I.reg_bbox(keep), I.reg_bbox(new)
                if min(kb[2] - kb[0], kb[3] - kb[1]) < 1.4 or min(nb[2] - nb[0], nb[3] - nb[1]) < 1.4:
                    continue
                if not I.usable_segments(shell, keep, new, 1.25):
                    continue
                if any(m.floor.blocks(s) for s in shell.shared(keep, new)):
                    continue
                host.region = I.reg_merge(keep)
                parts.append(I.Room(PLACEHOLDER, I.reg_merge(new)))
                return True
        return False

    for clean_new in (True, False):
        for axis in axes:
            k = 0 if axis == "x" else 1
            size = bb[k + 2] - bb[k]
            if size < 3.0:
                continue
            cuts = []
            for keep_frac in seen:
                for orient in (0, 1):
                    want = bb[k] + size * (keep_frac if orient == 0 else 1 - keep_frac)
                    c = _find_any(m.floor, host.region, axis, want, bb[k] + 1.2, bb[k + 2] - 1.2, boxes=True)
                    if c is not None and all(abs(c - s) > 1e-6 for s in cuts):
                        cuts.append(c)
            if cuts and try_cuts(axis, cuts, clean_new):
                return True
    return False


def _snapshot(parts):
    return [(q, list(q.region)) for q in parts]


def _restore(parts, snap):
    parts[:] = [q for q, _reg in snap]
    for q, reg in snap:
        q.region = list(reg)


def _fit_band(m, parts, used, p, lo, hi):
    """Grow/cut part `p` into [lo, hi] by its shave-surviving area; False when no fit is possible."""
    while m.keep(p) < lo:
        opts = []
        for t, q in _neighbours(m, parts, used, p):
            res = m.keep(p) + m.keep(q)
            opts.append((res > hi, res < lo, -res, -t, parts.index(q), q))
        opts.sort(key=lambda o: o[:5])
        done = False
        for o in opts:
            if o[0]:
                break
            q = o[5]
            if m.thin(I.reg_merge(p.region + q.region)):
                continue
            _merge_into(parts, p, q)
            done = True
            break
        if not done:
            break
    if m.keep(p) > hi:
        _cut_to_fit(m, parts, p, lo, hi)
    return lo - 1e-9 <= m.keep(p) <= hi + 1e-9 and not m.thin(p.region)


def _pick(m, parts, used, kind, lo, hi, score, corridor=True, lit_req=False, lit_hard=False):
    """Assign `kind` to the best unused part, merging neighbours in until it reaches `lo` m2.
    lit_hard (offices: interior.py renames a dark office to storage) never relaxes the light rule."""
    hard_band = kind in ("ward", "operating_room")
    parea = m.keep if hard_band else m.area
    pool = []
    relaxes = ((corridor, lit_req),) if lit_hard else ((corridor, lit_req), (corridor, False), (False, False))
    for relax in relaxes:
        pool = [p for p in parts if id(p) not in used and m.shape_ok(p, kind)
                and (not relax[0] or m.touches(p)) and (not relax[1] or m.lit(p))]
        if pool:
            break
    if not pool:
        return None
    inrange = [p for p in pool if lo <= parea(p) <= hi]
    ordered = sorted(inrange or pool, key=lambda q: (score(q), parts.index(q)))
    if hard_band:
        for p in ordered:
            if id(p) in used:
                continue
            snap = _snapshot(parts)
            if _fit_band(m, parts, used, p, lo, hi):
                p.kind = kind
                used.add(id(p))
                return p
            _restore(parts, snap)
        return None
    p = ordered[0]
    while parea(p) < lo:
        opts = []
        for t, q in _neighbours(m, parts, used, p):
            res = parea(p) + parea(q)
            opts.append(((not m.touches(q)) if corridor else False,
                         res > hi * 1.25, -t, parts.index(q), q))
        opts.sort(key=lambda o: o[:4])
        done = False
        for o in opts:
            q = o[4]
            if m.thin(I.reg_merge(p.region + q.region)):
                continue
            _merge_into(parts, p, q)
            done = True
            break
        if not done:
            break
    p.kind = kind
    used.add(id(p))
    return p


def _adjacent_pick(m, parts, used, anchors, kind, lo, hi):
    """The best unused part sharing a door-length wall with one of the anchor rooms (scrub by an OR)."""
    pool = []
    for p in parts:
        if id(p) in used:
            continue
        touch = max((I.touch_length(m.shell, p.region, a.region) for a in anchors), default=0.0)
        if touch >= 0.9 and m.area(p) >= 4.5 and m.shape_ok(p, kind):
            pool.append((touch, p))
    if not pool:
        return None
    inrange = [(t, p) for t, p in pool if lo <= m.area(p) <= hi]
    if not inrange:
        return None
    p = min(inrange, key=lambda tp: (abs(m.area(tp[1]) - (lo + hi) / 2), -tp[0], parts.index(tp[1])))[1]
    while m.area(p) < lo:
        opts = [(I.touch_length(m.shell, p.region, q.region), q) for q in parts
                if q is not p and id(q) not in used and I.touch_length(m.shell, p.region, q.region) >= 0.4]
        opts.sort(key=lambda o: (-o[0], parts.index(o[1])))
        done = False
        for _t, q in opts:
            if m.thin(I.reg_merge(p.region + q.region)):
                continue
            _merge_into(parts, p, q)
            done = True
            break
        if not done:
            break
    p.kind = kind
    used.add(id(p))
    return p


HOST_MIN = {"operating_room": 28, "ward": 32, "icu": 16, "imaging": 16, "waiting": 16, "loading": 12,
            "plant": 10, "morgue": 9, "recovery": 12, "nurse_station": 11, "office": 10, "single": 10,
            "exam": 9, "pharmacy": 11, "triage": 10, "reception": 9, "security": 7, "records": 8,
            "staff_rest": 10}


def _shell_walls(m, host):
    """Wall lines of the host that lie on the outer wall (carve sites along a facade)."""
    shell = m.shell
    out = []
    for r in host.region:
        sides = (("x", r[0], r[1], r[3], -1), ("x", r[2], r[1], r[3], 1),
                 ("y", r[1], r[0], r[2], -1), ("y", r[3], r[0], r[2], 1))
        for axis, c, lo_s, hi_s, out_sign in sides:
            if hi_s - lo_s < 1.0:
                continue
            ok = True
            for i in range(5):
                t = lo_s + (hi_s - lo_s) * (0.15 + 0.7 * i / 4)
                p = (c + out_sign * 0.12, t) if axis == "x" else (t, c + out_sign * 0.12)
                if I.inside(p, shell.poly):
                    ok = False
                    break
            if ok:
                out.append((axis, c, lo_s, hi_s, -out_sign))
    return out


def _carve_room(m, parts, used, kind, lo, hi, rest_min, hosts=None, allow_thin=False):
    """Cut a room of `kind` out of a host part, in from a wall (corridor walls first, as in
    interior.carve_bath). Hosts are tried unused first, then by how much room they can spare over their
    own kind's floor (HOST_MIN, so carving never shrinks an operating room or a ward out of range);
    the host must keep at least that many m2 in one usable piece. None when no host can spare it."""
    shell = m.shell
    if hosts is None:
        hosts = sorted(parts, key=lambda p: (id(p) in used, -(m.area(p) - HOST_MIN.get(p.kind, 12)),
                                             parts.index(p)))[:8]
    sizes = [(1.8, 2.2), (1.8, 2.5), (1.9, 2.4), (2.0, 2.3), (2.3, 2.0), (2.4, 1.9),
             (2.2, 2.6), (2.6, 3.0), (3.0, 3.4), (2.4, 3.8), (3.2, 3.2), (2.8, 1.8), (3.4, 2.0)]
    budget = 96 if allow_thin else 64
    takes = 0
    stop = False
    for host in hosts:
        if stop:
            break
        area = m.area(host)
        preferred = max(rest_min, HOST_MIN.get(host.kind, 12))
        if host.kind in ("operating_room", "ward"):
            floor_keep = 24.1 if host.kind == "operating_room" else 31.0
            need_rest = max(rest_min, floor_keep)
        else:
            need_rest = max(4.5, min(preferred, area - lo - 1.5))
        if area < need_rest + lo:
            continue
        bb = I.reg_bbox(host.region)
        walls = shell.shared(m.ways, host.region)
        for o in parts:
            if o is not host:
                walls += shell.shared(o.region, host.region)
        walls += _shell_walls(m, host)
        best_wall = {}
        for s in walls:
            key = (s[0], round(s[1], 4))
            if key not in best_wall or (s[3] - s[2]) > (best_wall[key][3] - best_wall[key][2]):
                best_wall[key] = s
        uniq = list(best_wall.values())
        for axis, c, lo_s, hi_s, _sign in uniq:
            if stop:
                break
            k = 0 if axis == "x" else 1
            sign = 1 if (bb[k] + bb[k + 2]) / 2 > c else -1
            fr = I.Frame((axis, c, lo_s, hi_s, sign))
            depth = fr.extent(bb)[2]
            for wdt, dep in sizes:
                if dep > depth - 1.2 or wdt > hi_s - lo_s - 0.3:
                    continue
                for u0 in (lo_s, (lo_s + hi_s - wdt) / 2, hi_s - wdt):
                    if takes >= budget:
                        stop = True
                        break
                    takes += 1
                    got, rest = I.take(m.floor, host.region, fr.rect(u0, u0 + wdt, -0.01, dep), kind)
                    if not got or not rest or not (lo <= m.area(got) <= hi):
                        continue
                    if not m.shape_ok(got, kind):
                        continue
                    if kind == "office" and not I.lit(m.floor, got.region):
                        continue
                    if m.eff_area(rest) < need_rest or len(shell.components(rest)) != 1:
                        continue
                    if not I.usable_segments(shell, rest, got.region, 1.25):
                        continue
                    if any(m.floor.blocks(s) for s in shell.shared(got.region, rest)):
                        continue   # settle keeps the wanted line when no clear line is within its push:
                                   # such a carve would be folded back into the host by repair
                    if not allow_thin and m.thin(rest):
                        continue
                    host.region = rest
                    got.kind = kind
                    parts.append(got)
                    used.add(id(got))
                    return got
    return None


def _carve_big(m, parts, used, kind, lo, hi, rest_min):
    """Carve a large room (ward/OR) as a settled rectangle from a big part when no cut line fits."""
    shell = m.shell
    hosts = sorted(parts, key=lambda p: (id(p) in used, -m.area(p), parts.index(p)))
    for host in hosts[:8]:
        area = m.area(host)
        if area < lo + 4.5:
            continue
        if host.kind in ("operating_room", "ward"):
            need_rest = max(rest_min, 31.0 if host.kind == "ward" else 24.1)
        else:
            need_rest = max(4.5, min(max(rest_min, HOST_MIN.get(host.kind, 12)), area - lo - 1.5))
        if area < need_rest + lo:
            continue
        bb = I.reg_bbox(host.region)
        walls = shell.shared(m.ways, host.region)
        for o in parts:
            if o is not host:
                walls += shell.shared(o.region, host.region)
        walls += _shell_walls(m, host)
        seen, uniq = set(), []
        for s in walls:
            if s[:4] not in seen:
                seen.add(s[:4])
                uniq.append(s)
        for axis, c, lo_s, hi_s, _sign in uniq:
            k = 0 if axis == "x" else 1
            sign = 1 if (bb[k] + bb[k + 2]) / 2 > c else -1
            fr = I.Frame((axis, c, lo_s, hi_s, sign))
            depth = fr.extent(bb)[2]
            max_dep = depth - 1.2
            max_wdt = hi_s - lo_s - 0.3
            if max_dep < 1.8 or max_wdt < 2.0:
                continue
            dims = set()
            for fd in (0.5, 0.7, 0.9, 1.0):
                dep = max_dep * fd
                if dep < 1.8:
                    continue
                for target in (lo * 1.04, (lo + hi) / 2, hi * 0.94):
                    wdt = target / dep
                    if 1.8 <= wdt <= max_wdt and lo <= wdt * dep <= hi:
                        dims.add((round(wdt, 3), round(dep, 3)))
            for fw in (0.25, 0.4, 0.55, 0.7):
                wdt = max_wdt * fw
                dep = min(max_dep, max(1.8, (lo * 1.05) / max(wdt, 0.1)))
                if 1.8 <= wdt <= max_wdt and 1.8 <= dep <= max_dep and lo <= wdt * dep <= hi:
                    dims.add((round(wdt, 3), round(dep, 3)))
            for wdt, dep in sorted(dims):
                for u0 in (lo_s, (lo_s + hi_s - wdt) / 2, hi_s - wdt):
                    got, rest = I.take(m.floor, host.region, fr.rect(u0, u0 + wdt, -0.01, dep), kind)
                    if not got or not rest or not (lo <= m.area(got) <= hi):
                        continue
                    if not m.shape_ok(got, kind) or m.thin(rest):
                        continue
                    if m.eff_area(rest) < need_rest or len(shell.components(rest)) != 1:
                        continue
                    if not I.usable_segments(shell, rest, got.region, 1.25):
                        continue
                    if any(m.floor.blocks(s) for s in shell.shared(got.region, rest)):
                        continue
                    host.region = rest
                    got.kind = kind
                    parts.append(got)
                    used.add(id(got))
                    return got
    return None


def _carve_scrub(floor, m, parts, used, host):
    """Cut a scrub room out of an operating room when no part beside it is free."""
    return _carve_room(m, parts, used, "scrub_room", 4.5, 12, 24.1, hosts=[host])


def _ensure(m, parts, used, kind, lo, hi, rest_min, count=1, hosts=None, prefer_split=False, assign_fallback=True):
    """Make sure the program has `count` rooms of `kind`: check a free part first, then carve or split
    one off a big part, and failing that give the kind to the best part still unassigned (presence
    first; merging neighbours reaches `lo` where it can). With prefer_split (a scrub room), splitting
    a host in `hosts` comes before taking an unrelated part, so the room stays beside its host."""
    for _ in range(max(0, count - sum(1 for p in parts if p.kind == kind))):
        if prefer_split and _split_off(m, parts, used, kind, lo, hosts=hosts):
            continue
        if prefer_split and not assign_fallback:
            if lo <= 20 and _carve_room(m, parts, used, kind, lo, hi, rest_min, hosts=hosts) is not None:
                continue
            return
        hard_band = kind in ("ward", "operating_room")
        parea = m.keep if hard_band else m.area
        inn = [p for p in parts if id(p) not in used and m.shape_ok(p, kind) and lo <= parea(p) <= hi]
        if kind == "office":
            inn = [p for p in inn if m.lit(p)]
        if inn:
            p = max(inn, key=lambda q: (parea(q), -parts.index(q)))
            p.kind = kind
            used.add(id(p))
            continue
        if lo <= 20 and _carve_room(m, parts, used, kind, lo, hi, rest_min, hosts=hosts) is not None:
            continue
        cand = [p for p in parts if id(p) not in used and m.shape_ok(p, kind)] if assign_fallback else []
        if kind == "office":
            cand = [p for p in cand if m.lit(p)]
        if cand:
            if hard_band:
                ordered = sorted(cand, key=lambda q: (abs(parea(q) - (lo + hi) / 2), parts.index(q)))
                fitted = False
                for p in ordered:
                    if id(p) in used:
                        continue
                    snap = _snapshot(parts)
                    if _fit_band(m, parts, used, p, lo, hi):
                        p.kind = kind
                        used.add(id(p))
                        fitted = True
                        break
                    _restore(parts, snap)
                if fitted:
                    continue
                if _carve_big(m, parts, used, kind, lo, hi, rest_min) is not None:
                    continue
            else:
                under = [p for p in cand if parea(p) < lo]
                over = [p for p in cand if parea(p) > hi]
                if under:
                    p = max(under, key=lambda q: (parea(q), -parts.index(q)))
                elif over:
                    p = min(over, key=lambda q: (parea(q), parts.index(q)))
                else:
                    p = max(cand, key=lambda q: (parea(q), -parts.index(q)))
                while parea(p) < lo:
                    opts = []
                    for t, q in _neighbours(m, parts, used, p):
                        res = parea(p) + parea(q)
                        opts.append((res > hi * 1.25, -t, parts.index(q), q))
                    opts.sort(key=lambda o: o[:3])
                    done = False
                    for o in opts:
                        q = o[3]
                        if m.thin(I.reg_merge(p.region + q.region)):
                            continue
                        _merge_into(parts, p, q)
                        done = True
                        break
                    if not done:
                        break
                p.kind = kind
                used.add(id(p))
                continue
        if not prefer_split and _split_off(m, parts, used, kind, lo, hosts=hosts):
            continue
        if _split_off(m, parts, used, kind, lo, hosts=hosts) or \
                _split_off(m, parts, used, kind, lo, hosts=hosts,
                           floor_map={"operating_room": 24.1, "ward": 31, "icu": 12, "waiting": 10, "imaging": 10}):
            continue
        if lo <= 20 and _carve_room(m, parts, used, kind, max(4.2, min(lo, 5.5)), hi,
                                    min(rest_min, 6.0), hosts=hosts, allow_thin=True) is not None:
            continue
        return


def _split_off(m, parts, used, kind, lo, hosts=None, floor_map=None):
    """Last resort for a missing kind: cut a part in two at a clear wall line, the host keeping its
    kind in a piece still over its floor and the new room taking the rest. Hosts are tried by how
    much area they can spare over that floor, so brief-sized rooms are touched last."""
    shell = m.shell
    if hosts is None:
        hosts = sorted(parts, key=lambda p: (-(m.area(p) - HOST_MIN.get(p.kind, 12)), parts.index(p)))
    for host in hosts:
        # a small floor trades size for presence, but the brief-sized rooms keep most of theirs
        if host.kind in ("operating_room", "ward"):
            host_min = {"operating_room": 24.5, "ward": 31.0}[host.kind]
        else:
            host_min = {"icu": 14, "waiting": 12, "imaging": 12}.get(host.kind) \
                or max(5.5, HOST_MIN.get(host.kind, 12) * 0.5)
        if floor_map is not None:
            host_min = floor_map.get(host.kind, min(host_min, 6.0))
        new_min = lo if kind in ("ward", "operating_room") else max(4.2, lo * 0.5)
        area = m.area(host)
        if area < host_min + new_min:
            continue
        bb = I.reg_bbox(host.region)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        for axis in (("x", "y") if w >= h else ("y", "x")):
            k = 0 if axis == "x" else 1
            size = bb[k + 2] - bb[k]
            if size < (3.0 if floor_map is not None else 3.6):
                continue
            for keep_frac in (host_min / area + 0.06, 0.62, 0.5):
                for orient in (0, 1):
                    want = bb[k] + size * (keep_frac if orient == 0 else 1 - keep_frac)
                    lo_cut = bb[k] + (1.05 if floor_map is not None else 1.2)
                    hi_cut = bb[k + 2] - (1.05 if floor_map is not None else 1.2)
                    c = _find_any(m.floor, host.region, axis, want, lo_cut, hi_cut)
                    if c is None:
                        continue
                    a, b = m.floor.halves(host.region, axis, c)
                    if not a or not b:
                        continue
                    keep, new = (a, b) if orient == 0 else (b, a)
                    if len(shell.components(keep)) != 1 or len(shell.components(new)) != 1:
                        continue
                    if m.eff_area(keep) < host_min or m.eff_area(new) < new_min:
                        continue
                    if kind == "office" and not I.lit(m.floor, new):
                        continue
                    kb, nb = I.reg_bbox(keep), I.reg_bbox(new)
                    least = 1.15 if floor_map is not None else 1.4
                    if min(kb[2] - kb[0], kb[3] - kb[1]) < least or min(nb[2] - nb[0], nb[3] - nb[1]) < least:
                        continue
                    if not I.usable_segments(shell, keep, new, 1.05 if floor_map is not None else 1.25):
                        continue
                    if m.thin(keep) or m.thin(new):
                        continue
                    host.region = I.reg_merge(keep)
                    got = I.Room(kind, I.reg_merge(new))
                    parts.append(got)
                    used.add(id(got))
                    return True
    return False


# ------------------------------------------------------------------ kind assignment

def _service_picks(m, parts, used, n_bath, staff=True, scale=1.0):
    if staff:
        _pick(m, parts, used, "staff_rest", 11 * scale, 28 * scale,
              lambda p: (abs(m.area(p) - 17 * scale), m.d_core(p)))
    for _ in range(n_bath):
        _pick(m, parts, used, "bathroom", 4.5, 10, lambda p: (abs(m.area(p) - 7), not m.lit(p)))
    _pick(m, parts, used, "linen", 4.5, 12, lambda p: (abs(m.area(p) - 8),))
    _pick(m, parts, used, "storage", 5, 28, lambda p: (not m.lit(p), abs(m.area(p) - 11)))


def _assign(m, parts, used, ftype, rng):
    """Give every part its kind from the program of this floor type.

    Counts are drawn first in a fixed order: the extra exam / operating / ICU / ward rooms only come on
    floors big enough to hold the whole program (the areas at the bottom of their ranges already sum to
    most of a typical floor). Scores put the right half of the floor first (entry kinds on the entry
    half, back kinds on the far half), then closeness to the target size.
    """
    total = sum(m.area(p) for p in parts) if parts else 0.0
    counts = {
        "exam": 3 + (total > 200 and rng.random() < 0.6) + (total > 225 and rng.random() < 0.4),
        "bath_ground": rng.randint(1, 2),
        "operating": 1 + (total > 232 and rng.random() < 0.7),
        "icu": 1 + (total > 212 and rng.random() < 0.6),
        "ward": 2 + (total > 205 and rng.random() < 0.7),
        "single": 2 + (rng.random() < 0.5),
        "office_top": rng.randint(2, 4),
    }
    med = sorted(m.d_entry(p) for p in parts)[len(parts) // 2] if parts else 0.0
    sc_u = min(1.05, max(0.82, total / 205.0)) if total else 1.0   # upper-floor scale (ward floors stay >= 30 m2)
    far = lambda p: (m.d_entry(p) < med, -m.d_entry(p))
    near = lambda p: (m.d_entry(p) > med, m.d_entry(p))
    if ftype == "ground":
        # the ground program is the most crowded: on a small floor (a U's notch can take a quarter of
        # it) every target shrinks together rather than whole rooms vanishing
        sc = min(1.05, max(0.72, total / 205.0)) if total else 1.0
        _pick(m, parts, used, "imaging", 22 * sc, 48 * sc, lambda p: (abs(m.area(p) - 32 * sc), not m.lit(p)))
        _pick(m, parts, used, "waiting", 24 * sc, 56 * sc, lambda p: (near(p), abs(m.area(p) - 36 * sc)), lit_req=True)
        _pick(m, parts, used, "triage", 11 * sc, 28 * sc, lambda p: (near(p), abs(m.area(p) - 17 * sc)))
        _pick(m, parts, used, "reception", 10 * sc, 24 * sc, lambda p: (near(p), abs(m.area(p) - 15 * sc)))
        for _ in range(counts["exam"]):
            _pick(m, parts, used, "exam", 11 * sc, 22 * sc, lambda p: (abs(m.area(p) - 15 * sc),), lit_req=True)
        _pick(m, parts, used, "pharmacy", 12 * sc, 28 * sc, lambda p: (abs(m.area(p) - 18 * sc), near(p)))
        _pick(m, parts, used, "security", 8 * sc, 18 * sc, lambda p: (near(p), abs(m.area(p) - 12 * sc)))
        _pick(m, parts, used, "morgue", 11 * sc, 26 * sc, lambda p: (far(p), abs(m.area(p) - 15 * sc), m.lit(p)))
        _pick(m, parts, used, "loading", 16 * sc, 40 * sc, lambda p: (far(p), abs(m.area(p) - 24 * sc)))
        # Required rooms before the optional back/records/linen rooms, so a tiny floor never loses a
        # required room (bathroom, exam, pharmacy, morgue...) to an optional one.
        for kind, lo, hi, rest_min in (("waiting", 20 * sc, 56 * sc, 16), ("imaging", 18 * sc, 48 * sc, 16)):
            _ensure(m, parts, used, kind, lo, hi, rest_min)
        _ensure(m, parts, used, "exam", 8 * sc, 20 * sc, 12, count=3)
        for kind, lo, hi, rest_min in (("triage", 10 * sc, 28 * sc, 10), ("reception", 9 * sc, 24 * sc, 9),
                                       ("pharmacy", 10 * sc, 28 * sc, 10), ("security", 7 * sc, 18 * sc, 8)):
            _ensure(m, parts, used, kind, lo, hi, rest_min)
        _ensure(m, parts, used, "bathroom", 4.5, 10, 10)
        for kind, lo, hi, rest_min in (("morgue", 10 * sc, 26 * sc, 10), ("loading", 14 * sc, 40 * sc, 12)):
            _ensure(m, parts, used, kind, lo, hi, rest_min)
        for _ in range(max(0, counts["bath_ground"] - sum(1 for p in parts if p.kind == "bathroom"))):
            _pick(m, parts, used, "bathroom", 4.5, 10, lambda p: (abs(m.area(p) - 7), not m.lit(p)))
        _pick(m, parts, used, "records", 8 * sc, 24 * sc, lambda p: (not m.lit(p), abs(m.area(p) - 13 * sc)))
        _pick(m, parts, used, "plant", 14 * sc, 36 * sc, lambda p: (far(p), abs(m.area(p) - 20 * sc), not m.lit(p)))
        _pick(m, parts, used, "linen", 4.5, 12, lambda p: (abs(m.area(p) - 8),))
        _pick(m, parts, used, "storage", 5, 28, lambda p: (not m.lit(p), abs(m.area(p) - 11)))
        _ensure(m, parts, used, "plant", 12 * sc, 36 * sc, 10)
        _ensure(m, parts, used, "linen", 4.5, 12, 9)
        _ensure(m, parts, used, "records", 7 * sc, 24 * sc, 8)
    elif ftype in ("surgical", "surgical_admin"):
        ors = []
        for _ in range(counts["operating"]):
            o = _pick(m, parts, used, "operating_room", max(26, 30 * sc_u), 56 * sc_u,
                      lambda p: (abs(m.area(p) - 42 * sc_u),))
            if o is not None:
                ors.append(o)
        _ensure(m, parts, used, "operating_room", max(26, 30 * sc_u), 56 * sc_u, 24)
        ors = [p for p in parts if p.kind == "operating_room"]
        scrubs = []
        for o in ors:
            s = _carve_scrub(m.floor, m, parts, used, o) if m.area(o) >= 28.5 else None
            if s is None:
                s = _adjacent_pick(m, parts, used, [o], "scrub_room", 5, 15) or \
                    _carve_scrub(m.floor, m, parts, used, o)
            if s is not None:
                scrubs.append(s)
        _ensure(m, parts, used, "scrub_room", 4.5, 12, 24.1, count=max(1, len(ors)),
                hosts=ors or None, prefer_split=True, assign_fallback=False)
        for _ in range(counts["icu"]):
            _pick(m, parts, used, "icu", 20 * sc_u, 42 * sc_u,
                  lambda p: (abs(m.area(p) - 28 * sc_u), not m.lit(p)), lit_req=True)
        _adjacent_pick(m, parts, used, scrubs + ors, "recovery", 16 * sc_u, 34 * sc_u) or \
            _pick(m, parts, used, "recovery", 16 * sc_u, 34 * sc_u, lambda p: (abs(m.area(p) - 24 * sc_u),))
        _pick(m, parts, used, "nurse_station", 13 * sc_u, 32 * sc_u,
              lambda p: (m.d_core(p), abs(m.area(p) - 20 * sc_u)))
        if ftype == "surgical_admin":
            _pick(m, parts, used, "plant", 14 * sc_u, 36 * sc_u,
                  lambda p: (far(p), abs(m.area(p) - 22 * sc_u), not m.lit(p)))
            _pick(m, parts, used, "records", 8 * sc_u, 24 * sc_u,
                  lambda p: (not m.lit(p), abs(m.area(p) - 13 * sc_u)))
        for _ in range(counts["single"] if ftype == "surgical" else 2):
            _pick(m, parts, used, "single", 10 * sc_u, 22 * sc_u, lambda p: (abs(m.area(p) - 14 * sc_u),),
                  lit_req=True)
        _service_picks(m, parts, used, 2, scale=sc_u)
        _ensure(m, parts, used, "scrub_room", 4.5, 12, 24.1, count=max(1, len(ors)),
                hosts=ors or None, prefer_split=True)
        _ensure(m, parts, used, "recovery", 14 * sc_u, 34 * sc_u, 12)
        _ensure(m, parts, used, "icu", 14 * sc_u, 42 * sc_u, 14)
        _ensure(m, parts, used, "nurse_station", 11 * sc_u, 32 * sc_u, 12)
        _ensure(m, parts, used, "single", 9 * sc_u, 22 * sc_u, 20, count=2 if ftype == "surgical" else 1)
        _ensure(m, parts, used, "staff_rest", 10 * sc_u, 28 * sc_u, 12)
        _ensure(m, parts, used, "bathroom", 4.5, 10, 10)
        _ensure(m, parts, used, "linen", 4.5, 12, 9)
        _ensure(m, parts, used, "storage", 5, 28, 10)
        _ensure(m, parts, used, "office", 9 * sc_u, 26 * sc_u, 12)
        if ftype == "surgical_admin":
            _ensure(m, parts, used, "plant", 12, 36, 16)
            _ensure(m, parts, used, "records", 7, 24, 16)
        for o in [p for p in parts if p.kind == "operating_room"]:
            if any(p.kind == "scrub_room" and I.touch_length(m.shell, p.region, o.region) >= 0.9
                   for p in parts):
                continue
            s = _carve_scrub(m.floor, m, parts, used, o)
            if s is None:
                s = _adjacent_pick(m, parts, used, [o], "scrub_room", 4.5, 15)
            if s is None:
                _split_off(m, parts, used, "scrub_room", 4.5, hosts=[o])
    elif ftype == "ward":
        for _ in range(counts["ward"]):
            _pick(m, parts, used, "ward", max(31, 32 * sc_u), 58.5, lambda p: (abs(m.area(p) - 42 * sc_u),),
                  lit_req=True)
        _ensure(m, parts, used, "ward", max(31, 32 * sc_u), 58.5, 24, count=2)
        for _ in range(counts["single"]):
            _pick(m, parts, used, "single", 10 * sc_u, 22 * sc_u, lambda p: (abs(m.area(p) - 14 * sc_u),),
                  lit_req=True)
        _pick(m, parts, used, "nurse_station", 13 * sc_u, 32 * sc_u,
              lambda p: (m.d_core(p), abs(m.area(p) - 20 * sc_u)))
        _service_picks(m, parts, used, 2, scale=sc_u)
        _ensure(m, parts, used, "single", 9 * sc_u, 22 * sc_u, 20, count=2)
        _ensure(m, parts, used, "nurse_station", 11 * sc_u, 32 * sc_u, 12)
        _ensure(m, parts, used, "staff_rest", 10 * sc_u, 28 * sc_u, 12)
        _ensure(m, parts, used, "bathroom", 4.5, 10, 10)
        _ensure(m, parts, used, "linen", 4.5, 12, 9)
        _ensure(m, parts, used, "storage", 5, 28, 10)
    else:  # admin
        _pick(m, parts, used, "plant", 14 * sc_u, 36 * sc_u,
              lambda p: (far(p), abs(m.area(p) - 22 * sc_u), not m.lit(p)))
        for _ in range(counts["office_top"]):
            _pick(m, parts, used, "office", 10 * sc_u, 28 * sc_u, lambda p: (abs(m.area(p) - 16 * sc_u),),
                  lit_req=True, lit_hard=True)
        _ensure(m, parts, used, "office", 9 * sc_u, 28 * sc_u, 12, count=2)
        for _ in range(2):
            _pick(m, parts, used, "records", 8 * sc_u, 24 * sc_u,
                  lambda p: (not m.lit(p), abs(m.area(p) - 13 * sc_u)))
        _service_picks(m, parts, used, 2, scale=sc_u)
        _ensure(m, parts, used, "plant", 12 * sc_u, 36 * sc_u, 16)
        _ensure(m, parts, used, "office", 9 * sc_u, 28 * sc_u, 16, count=2)
        _ensure(m, parts, used, "records", 7 * sc_u, 24 * sc_u, 16)
        _ensure(m, parts, used, "staff_rest", 10 * sc_u, 28 * sc_u, 12)
        _ensure(m, parts, used, "bathroom", 4.5, 10, 10)
        _ensure(m, parts, used, "linen", 4.5, 12, 9)
        _ensure(m, parts, used, "storage", 5, 28, 10)
    _leftover(m, parts, used, ftype)


def _leftover(m, parts, used, ftype):
    """Kinds for whatever the program picks did not take, capped so the counts above still hold."""
    have = {}
    for p in parts:
        if id(p) in used:
            have[p.kind] = have.get(p.kind, 0) + 1
    for p in list(parts):
        if id(p) in used:
            continue
        if m.thin(p.region):
            p.kind = "storage"   # never hand a shave-unstable part a required kind
            have[p.kind] = have.get(p.kind, 0) + 1
            used.add(id(p))
            continue
        a, lit = m.keep(p), m.lit(p)
        if ftype == "ground":
            if lit and 11 <= a <= 24 and have.get("exam", 0) < 6:
                p.kind = "exam"
            elif a >= 30 and have.get("plant", 0) == 0 and m.d_entry(p) > 8:
                p.kind = "plant"
            elif a <= 10.5:
                p.kind = "bathroom"
            elif a <= 14:
                p.kind = "linen"
            else:
                p.kind = "storage"
        elif ftype == "admin":
            if lit and a >= 11 and have.get("office", 0) < 5:
                p.kind = "office"
            elif a >= 10 and have.get("records", 0) < 3:
                p.kind = "records"
            elif a <= 10.5:
                p.kind = "bathroom"
            else:
                p.kind = "storage"
        else:
            if lit and m.shape_ok(p, "ward") and 31 <= a <= 58.5 and have.get("ward", 0) < 4 \
                    and ftype != "surgical":
                p.kind = "ward"
            elif lit and 11 <= a <= 26 and have.get("single", 0) < 5:
                p.kind = "single"
            elif a <= 10.5:
                p.kind = "bathroom"
            elif a <= 14:
                p.kind = "linen"
            else:
                p.kind = "storage"
        have[p.kind] = have.get(p.kind, 0) + 1
        used.add(id(p))


# ------------------------------------------------------------------ the floor

def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    shell = floor.shell
    ftype = _floor_type(level, spec["floors"])
    core_bb = I.reg_bbox(stair_room.region)
    core_centre = ((core_bb[0] + core_bb[2]) / 2, (core_bb[1] + core_bb[3]) / 2)
    entry_pt = I.inner_point(spec, entry, 0.5, 0.5) if entry is not None else core_centre

    corr = _corridor(floor, free, st, stair_room, rng)
    from_strip = corr is not None
    if not corr:
        corr = _fallback_hall(floor, free, st, stair_room)
    corr_room = None
    rest = free
    strip_bb = None
    if corr:
        main_strip = max(corr, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        strip_bb = (main_strip[0], main_strip[1], main_strip[2], main_strip[3])
    if corr:
        corr_room = I.Room("corridor", corr)
        rest = I.reg_sub(free, corr)
        if level == 0 and entry is not None and not shell.has(corr, entry_pt):
            targets = [(min(max(entry_pt[0], r[0] + 0.2), r[2] - 0.2),
                        min(max(entry_pt[1], r[1] + 0.2), r[3] - 0.2)) for r in corr]
            target = min(targets, key=lambda p: math.dist(p, entry_pt))
            spur = _hall(floor, rest, entry_pt, target)
            if spur:
                left = I.reg_sub(rest, spur)
                merged = I.reg_merge(corr_room.region + I.reg_sub(spur, corr_room.region))
                if left and not any(floor.blocks(s) for s in shell.shared(spur, left)) and _min_width(merged) >= 1.6:
                    corr_room.region = merged
                    rest = I.reg_sub(free, corr_room.region)

    split_area = {"ground": (13.0, 18.0), "ward": (20.0, 27.0), "surgical": (19.0, 25.0),
                  "surgical_admin": (19.0, 25.0), "admin": (15.0, 21.0)}[ftype]
    split_area = rng.uniform(*split_area)
    # Small plates (a U with a quarter notched away) need at least as many parts as the program has
    # rooms; otherwise every missing room has to be carved or split off an already tiny one and small
    # required rooms (toilets, exam rooms) can go missing. Only lower the part size, never raise it.
    target_parts = {"ground": 15, "ward": 10, "surgical": 13, "surgical_admin": 14, "admin": 10}[ftype]
    rest_area = shell.reg_area(rest) if rest else 0.0
    if rest_area > 0:
        split_area = min(split_area, rest_area / target_parts * rng.uniform(1.04, 1.16))
    # Cut the low and high zones beside the corridor separately: a cut through a zone only has to stand
    # clear of that side's windows, where one straight cut through both zones (the rest wraps the
    # corridor ends) must satisfy two facades at once. The pieces in the corridor's own band past its
    # ends join the zone part they share most wall with.
    parts = []
    if corr_room:
        k = 1 if st["axis"] == "y" else 0
        axis = "y" if k == 1 else "x"
        low, _ = floor.halves(rest, axis, strip_bb[k])
        _, high = floor.halves(rest, axis, strip_bb[k + 2])
        for zone in (low, high):
            for comp in shell.components(zone):
                parts += [I.Room(PLACEHOLDER, p) for p in _split(floor, comp, split_area, 2.2, rng)]
        for piece in [I.Room(PLACEHOLDER, p) for p in shell.components(I.reg_sub(rest, low + high))]:
            opts = [(I.touch_length(shell, piece.region, q.region), q) for q in parts]
            opts = [(t, q) for t, q in opts if t > 0.3]
            if not opts:
                parts.append(piece)
                continue
            opts.sort(key=lambda o: (-o[0], parts.index(o[1])))
            host = opts[0][1]
            _merge_into(parts, host, piece)
            # the piece's far edge is a new wall against the other touching parts; where that wall would
            # stand across a side window, the end room wraps round the corridor end instead (piece and
            # the part across it become one room), so repair has nothing to fold together later
            for _t, q in opts[1:]:
                if q in parts and any(floor.blocks(s) for s in shell.shared(host.region, q.region)):
                    _merge_into(parts, host, q)
    else:
        for comp in shell.components(rest):
            parts += [I.Room(PLACEHOLDER, p) for p in _split(floor, comp, split_area, 2.2, rng)]

    ways = I.reg_merge(corr_room.region + stair_room.region) if corr_room else list(stair_room.region)
    m = _M(floor, ways, entry_pt, core_centre, rng)

    # A narrow sliver or thin arm cannot hold a room: interior.repair folds a sliver away and
    # interior.shave moves thin arms after planning, which can merge two rooms through a blocked
    # wall. Fold such parts into the neighbour that makes the cleanest region before assignment.
    merged = True
    while merged:
        merged = False
        for p in list(parts):
            bb = I.reg_bbox(p.region)
            if min(bb[2] - bb[0], bb[3] - bb[1]) >= 1.12 and not m.thin(p.region):
                continue
            opts = [(I.touch_length(shell, p.region, q.region), q) for q in parts if q is not p]
            opts = [(t, q) for t, q in opts if t > 0.3]
            opts.sort(key=lambda o: (-o[0], parts.index(o[1])))
            clean = [(t, q) for t, q in opts if not m.thin(I.reg_merge(p.region + q.region))]
            if clean:
                touching = [(t, q) for t, q in clean if m.touches(q)]
                host = max(touching or clean, key=lambda o: (o[0], -parts.index(o[1])))[1]
                _merge_into(parts, host, p)
                merged = True
                break
            if corr_room is not None:
                grown = I.reg_merge(corr_room.region + p.region)
                if not m.thin(grown) and _min_width(grown) >= 1.6:
                    rest_parts = [q.region for q in parts if q is not p]
                    if not any(floor.blocks(s) for s in shell.shared(grown, [r for q in rest_parts for r in q])):
                        corr_room.region = grown
                        parts.remove(p)
                        m.ways = I.reg_merge(corr_room.region + stair_room.region)
                        merged = True
                        break
            if opts:
                host = max(opts, key=lambda o: (o[0], -parts.index(o[1])))[1]
                _merge_into(parts, host, p)
                merged = True
                break

    # a small part with no door-length wall on the corridor or the stair joins the neighbour it shares
    # most wall with (the pockets past the corridor ends), so small rooms front circulation; a large
    # part keeps its own door into its neighbour instead of being folded into it
    changed = True
    while changed:
        changed = False
        for p in list(parts):
            if m.touches(p) or m.area(p) > 32:
                continue
            opts = [(I.touch_length(shell, p.region, q.region), q) for q in parts if q is not p]
            opts = [(t, q) for t, q in opts if t > 0.5 and m.area(p) + m.area(q) <= 32.0]
            if not opts:
                continue
            touching = [(t, q) for t, q in opts if m.touches(q)]
            if not touching:
                continue   # a back pocket can keep its own door through a neighbour; don't merge a chain
            host = max(touching, key=lambda o: (o[0], -parts.index(o[1])))[1]
            _merge_into(parts, host, p)
            changed = True
            break

    used = set()
    if parts:
        _assign(m, parts, used, ftype, rng)
    rooms = ([corr_room] if corr_room else []) + parts
    return rooms
