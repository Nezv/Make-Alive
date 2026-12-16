"""Military post floor plans (P280, Nez 12-14). Plain Python, no bpy.

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Called by interior.plan_floor for spec["program"] == "military" (city_layout.PROGRAM). Three
archetypes share the program:

  military_hq  size 2, 3 floors, commercial/industrial (front room behind the street door is the guard_room)
  barracks     size 1, 1-2 floors, residential/industrial
  armory       size 1, 1-2 floors, commercial/industrial

Archetype decision: an explicit spec["archetype"]/["role"] wins; then the c<seed>_aNN id is looked up in
city_layout.ARCHETYPES (the NN is the archetype index there); otherwise spec["use"] == "residential" is
barracks and size >= 2 / floors >= 3 is military_hq (else armory).

Room program (kinds are plain lowercase; the counts checked by test_military.py):

  HQ ground   guard_room (at the street door), operations_room, briefing_room, office x1-2, armory,
              storage, toilet, corridor
  HQ upper    office x2-3, briefing_room, radio_room, medical_bay, storage, toilet, corridor
  Barracks    dormitory x2-4 (long rooms sized for 8-16 bunks, lit when a window part is free),
              shower_block (showers + toilets),
              mess_hall, kitchen (beside the mess hall), locker_room, sergeant_room, laundry, corridor;
              1-floor posts carry them all on the ground floor; 2-floor posts carry the common block on
              the ground floor and the dormitories + shower_block + locker_room upstairs.
  Armory      1-floor: weapons_vault (lockable, dark when the shell has a dark part), ammo_store,
              issue_counter, workshop, office, storage, corridor
              2-floor: ground weapons_vault, ammo_store, issue_counter, office, storage, corridor;
              upstairs workshop, storage, toilet, corridor.

The plan data keeps those plain lowercase kind names (downstream loot/furnishing code keys on them).
`LOCKABLE_KINDS` records which kinds are lockable/reinforced-door rooms for that later layer; the
topology itself only guarantees their presence, area, enclosure and (for weapons_vault) darkness.

Every floor gets a straight corridor spine past the stair core's door, 1.62-1.95 m wide (over the
1.57 m of SPECS 6.15 / interior.CW), on the ground linked to the street door (the link is the guard_room
for the HQ and joins the corridor for the barracks/armory). The rest of the plate is split into
window-safe parts (find_cut and the window-safe split helper below) and named from the program; missing
rooms are carved/split back in, and leftovers become storage. Same seed, same plan: only `rng` is used,
never global random, and no choice depends on set/dict iteration order (ties break on part index).
"""
import math
import re

import interior as I

CW = I.CW                       # 1.57 m (SPECS 6.15)
TOUCH_DOOR = 1.32               # a shared wall run a doorway can fit in
LONG_ASPECT = 1.25              # a bunk room is at least this much longer than wide

# Downstream loot/door layers key off the existing room kinds (no kinds are renamed). These flags
# are the topology module's contract for rooms that need a lock / reinforced leaf in the mesh pass.
# They are exposed here because interior.Room carries only kind/region/unit and graph doors carry
# no security field yet; the layout itself stays schema-compatible with every other building program.
LOCKABLE_KINDS = frozenset(("guard_room", "armory", "weapons_vault", "ammo_store"))
REINFORCED_DOOR_KINDS = frozenset(("armory", "weapons_vault", "ammo_store"))
ROOM_FLAGS = {
    "guard_room": {"lockable": True, "reinforced_door": False},
    "armory": {"lockable": True, "reinforced_door": True},
    "weapons_vault": {"lockable": True, "reinforced_door": True, "windowless": True},
    "ammo_store": {"lockable": True, "reinforced_door": True},
}


def room_flags(kind):
    """Security metadata for a room kind (empty for ordinary rooms)."""
    return dict(ROOM_FLAGS.get(kind, {}))


# ------------------------------------------------------------------ small helpers

def _archetype(spec):
    for key in ("archetype", "program_role", "archetype_key"):
        val = spec.get(key)
        if val in ("military_hq", "barracks", "armory"):
            return val
    m = re.search(r"_a(\d+)$", str(spec.get("id", "")))
    if m:
        idx = int(m.group(1)) - 1
        try:
            import city_layout
            if 0 <= idx < len(city_layout.ARCHETYPES):
                key = city_layout.ARCHETYPES[idx][0]
                if key in ("military_hq", "barracks", "armory"):
                    return key
        except Exception:
            pass
    if spec.get("use") == "residential":
        return "barracks"
    if spec.get("size", 1) >= 2 or spec.get("floors", 1) >= 3:
        return "military_hq"
    return "armory"


def _area(shell, region):
    return shell.reg_area(region) if region else 0.0


def _centre(region):
    bb = I.reg_bbox(region)
    return ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)


def _corners(bb):
    return [(bb[0], bb[1], 1, 1), (bb[2], bb[1], -1, 1), (bb[0], bb[3], 1, -1), (bb[2], bb[3], -1, -1)]


def _anchored(x, y, sx, sy, w, d):
    x0, x1 = sorted((x, x + sx * w))
    y0, y1 = sorted((y, y + sy * d))
    return (x0, y0, x1, y1)


# ------------------------------------------------------------------ corridor spine

def _min_width(region):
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


def _hall(floor, region, start, goal, width=1.78, push=1.2):
    """One or two straight legs from start to goal (interior.hall_path, wider, gentler settle)."""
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
        if not comps:
            continue
        main = max(comps, key=lambda c: (shell.has(c, start) + shell.has(c, goal), shell.reg_area(c)))
        score = (2 - shell.has(main, start) - shell.has(main, goal), shell.reg_area(main))
        if best is None or score < best[0]:
            best = (score, I.reg_merge(main))
    return best[1] if best else []


def _corridor_ok(floor, got, rest, stair_room, avoid_pt, free_area, free=None):
    shell = floor.shell
    if not got or not rest:
        return False
    if avoid_pt is not None and shell.has(got, avoid_pt):
        return False
    if any(floor.blocks(s) for s in shell.shared(got, rest)):
        return False
    if _area(shell, got) > 0.46 * free_area:
        return False
    if _area(shell, got) < min(14.0, max(4.2, 0.10 * free_area)):
        return False
    if _min_width(got) < CW + 0.04:
        return False
    thin = I.thin_parts(got, CW - 0.02)
    if thin and _area(shell, thin) > max(0.12, 0.025 * _area(shell, got)):
        return False
    if _has_thin(rest):
        return False
    if not I.usable_segments(shell, stair_room.region, got, 1.42):
        return False
    return True


def _corridor(floor, free, st, stair_room, rng, avoid_pt=None):
    shell = floor.shell
    core = I.reg_bbox(stair_room.region)
    k = 1 if st["axis"] == "y" else 0
    along = 1 - k
    face = core[k] if st["end"] == "lo" else core[k + 2]
    sign = -1 if st["end"] == "lo" else 1
    bb = I.reg_bbox(free)
    free_area = _area(shell, free)
    widths = [rng.uniform(1.72, 1.94), rng.uniform(1.64, 1.78)]
    stop_a = rng.uniform(2.6, 3.8)
    stop_b = rng.uniform(2.6, 3.8)
    inset = rng.uniform(1.7, 2.5)

    def strip(a, b, c0, c1):
        return (a, c0, b, c1) if k == 1 else (c0, a, c1, b)

    axis = "x" if along == 0 else "y"
    near_end = max(1.08, inset - 0.6)

    def candidates_once(width, i, mode, simple_only=False):
        near = face + sign * i * 0.05
        far = near + sign * width
        c0, c1 = sorted((near, far))
        if c0 < bb[k] + 0.9 or c1 > bb[k + 2] - 0.9:
            return
        before, after = c0 - bb[k], bb[k + 2] - c1
        if 0.05 < before < 1.15 or 0.05 < after < 1.15:
            return
        if mode == 0:
            cand_spans = [(bb[along], bb[along + 2])]
        elif mode == 1:
            cand_spans = [
                (bb[along] + inset, bb[along + 2] - inset),
                (bb[along] + near_end, bb[along + 2] - inset),
                (bb[along] + inset, bb[along + 2] - near_end),
                (bb[along] + 0.95, bb[along + 2] - inset),
                (bb[along] + inset, bb[along + 2] - 0.95),
                (bb[along] + 0.95, bb[along + 2] - 0.95),
                (bb[along] + 1.1, bb[along + 2] - 1.1),
            ]
        else:
            seed_strip = shell.tidy(I.reg_inter(free, strip(bb[along], bb[along + 2], c0, c1))) or free
            span = bb[along + 2] - bb[along]
            a = floor.find_cut(seed_strip, axis, bb[along] + stop_a,
                               bb[along] + 0.8, bb[along] + min(3.4, max(1.0, span * 0.35)), reach=2.0)
            b = floor.find_cut(seed_strip, axis, bb[along + 2] - stop_b,
                               bb[along + 2] - min(3.4, max(1.0, span * 0.35)), bb[along + 2] - 0.8, reach=2.0)
            cand_spans = [
                (bb[along] + inset, bb[along + 2] - inset),
                (bb[along] + near_end, bb[along + 2] - inset),
                (bb[along] + inset, bb[along + 2] - near_end),
                (bb[along] + 0.95, bb[along + 2] - 0.95),
                (bb[along] + 0.95, bb[along + 2] - inset),
                (bb[along] + inset, bb[along + 2] - 0.95),
                (bb[along] + max(1.1, inset - 0.7) if a is None else a,
                 bb[along + 2] - max(1.1, inset - 0.7) if b is None else b),
                (core[along], core[along + 2]),
            ]
        spans = []
        for lo_s, hi_s in cand_spans:
            lo_s, hi_s = max(lo_s, bb[along]), min(hi_s, bb[along + 2])
            if hi_s - lo_s > 1.2:
                key = (round(lo_s, 3), round(hi_s, 3))
                if key not in [(round(p, 3), round(q, 3)) for p, q in spans]:
                    spans.append((lo_s, hi_s))
        for lo_s, hi_s in spans:
            got = shell.tidy(I.reg_inter(free, strip(lo_s, hi_s, c0, c1)))
            if not got:
                continue
            if i:
                n0, n1 = sorted((near, face))
                ov0, ov1 = max(lo_s, core[along]), min(hi_s, core[along + 2])
                if ov1 - ov0 < 1.0:
                    continue
                neck = I.reg_inter(free, strip(ov0, ov1, n0, n1))
                got = I.reg_merge(got + I.reg_sub(neck, got))
            comps = shell.components(got)
            if not comps:
                continue
            got = max(comps, key=shell.reg_area)
            if simple_only and len(got) > 1:
                continue
            if not I.usable_segments(shell, stair_room.region, got, 1.2):
                continue
            rest = I.reg_sub(free, got)
            if _corridor_ok(floor, got, rest, stair_room, avoid_pt, free_area, free):
                return got
        return None

    # prefer a single-rectangle corridor across the stair's axis; if no window-free line exists, run
    # one out from the core's face along the stair's axis to the outer wall; only then accept a necked one
    for simple in (True, False):
        for mode in (0, 1, 2):
            for width in widths:
                for i in range(70):
                    got = candidates_once(width, i, mode, simple)
                    if got:
                        return got
        if simple:
            got = _corridor_along(floor, free, st, stair_room, rng, avoid_pt, free_area)
            if got and len(got) <= 1:
                return got
    return None


def _corridor_along(floor, free, st, stair_room, rng, avoid_pt, free_area):
    """A corridor strip from the core's door face to the outer wall along the stair's axis."""
    shell = floor.shell
    core = I.reg_bbox(stair_room.region)
    axis_k = 1 if st["axis"] == "y" else 0        # along this axis the corridor runs
    cross_k = 1 - axis_k                          # and this is its width
    face = core[axis_k] if st["end"] == "lo" else core[axis_k + 2]
    sign = -1 if st["end"] == "lo" else 1
    bb = I.reg_bbox(free)
    if sign < 0:
        lo_s, hi_s = bb[axis_k], face
    else:
        lo_s, hi_s = face, bb[axis_k + 2]
    if hi_s - lo_s < 1.4:
        return None
    widths = [rng.uniform(1.72, 1.94), rng.uniform(1.64, 1.78)]
    for width in widths:
        span_lo = core[cross_k]
        span_hi = core[cross_k + 2]
        if span_hi - span_lo < width - 1e-6:
            base = (span_lo + span_hi - width) / 2
            positions = [base]
        else:
            mid = (span_lo + span_hi - width) / 2
            positions = sorted({round(mid + s * k * 0.05, 4)
                                for k in range(0, 16) for s in ((1,) if k == 0 else (1, -1))
                                if span_lo - 1e-6 <= mid + s * k * 0.05 <= span_hi - width + 1e-6})
        for c0 in positions:
            c1 = c0 + width
            rect = (c0, lo_s, c1, hi_s) if axis_k == 1 else (lo_s, c0, hi_s, c1)
            got = shell.tidy(I.reg_inter(free, rect))
            if not got:
                continue
            comps = shell.components(got)
            if not comps:
                continue
            got = max(comps, key=shell.reg_area)
            if not I.usable_segments(shell, stair_room.region, got, 1.2):
                continue
            rest = I.reg_sub(free, got)
            if _corridor_ok(floor, got, rest, stair_room, avoid_pt, free_area, free):
                return got
    return None


def _fallback_corridor(floor, free, st, stair_room, rng, avoid_pt=None):
    shell = floor.shell
    step, _wall = I.doorstep(floor, st, stair_room, free)
    free_area = _area(shell, free)
    if step is None:
        return None
    bb = I.reg_bbox(free)
    goals = []
    for cx, cy in ((bb[0] + 1.1, bb[1] + 1.1), (bb[2] - 1.1, bb[1] + 1.1),
                   (bb[0] + 1.1, bb[3] - 1.1), (bb[2] - 1.1, bb[3] - 1.1),
                   ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)):
        cand = [(min(max(cx, r[0] + 0.3), r[2] - 0.3), min(max(cy, r[1] + 0.3), r[3] - 0.3)) for r in free]
        if cand:
            goals.append(min(cand, key=lambda p: math.dist(p, (cx, cy))))
    goals.sort(key=lambda p: math.dist(p, step))
    for goal in goals:
        for width in (1.78, 1.86):
            hall = _hall(floor, free, step, goal, width)
            if not hall:
                continue
            rest = I.reg_sub(free, hall)
            if _corridor_ok(floor, hall, rest, stair_room, avoid_pt, free_area):
                return hall
    return None


# ------------------------------------------------------------------ splitting the rest into parts

def _find_any(floor, comp, axis, want, lo, hi):
    """find_cut, then every mullion/hard line and fine step in range (as hospital.py's _find_any)."""
    c = floor.find_cut(comp, axis, want, lo, hi)
    if c is not None:
        return c
    shell = floor.shell
    bb = I.reg_bbox(comp)
    k = 0 if axis == "x" else 1
    lines = [h for h in sorted(floor.marks[axis] | floor.hard[axis]) if lo - 1e-9 <= h <= hi + 1e-9]
    lines.sort(key=lambda h: (abs(h - want), h))
    seen = set()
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


def _has_thin(region, least=0.9):
    """Would interior.shave move part of this region? Any thin arm is avoided up front."""
    if not region:
        return False
    if len(region) == 1:
        r = region[0]
        return min(r[2] - r[0], r[3] - r[1]) < least - 0.001
    return bool(I.thin_parts(region, least))


def _thin_bad(shell, region):
    """Kept as the strict predicate used by assignment/carving: shave must have nothing to move."""
    return _has_thin(region)


def _thin_area(shell, region):
    thin = I.thin_parts(region)
    return shell.reg_area(thin) if thin else 0.0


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
        for need_light in (True, False):
            for share in ((parts_n // 2) / parts_n, 0.5, 0.38, 0.62, 0.28, 0.72, 0.44, 0.56, 0.34, 0.66):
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
                    if not a or not b:
                        continue
                    if shell.reg_area(a) < 4.2 or shell.reg_area(b) < 4.2:
                        continue
                    if _has_thin(a) or _has_thin(b):
                        continue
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


def _split_one(floor, region, rng, min_piece=4.2):
    """Split one clean part into two clean rooms when the floor needs another part for its program."""
    shell = floor.shell
    bb = I.reg_bbox(region)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    for axis in (("x", "y") if w >= h else ("y", "x")):
        k = 0 if axis == "x" else 1
        size = bb[k + 2] - bb[k]
        if size < 2.9:
            continue
        mid = (bb[k] + bb[k + 2]) / 2
        lo_c, hi_c = bb[k] + 1.35, bb[k + 2] - 1.35
        tries = [sorted(floor.hard[axis] | floor.marks[axis], key=lambda h: (abs(h - mid), h))]
        grid = sorted({round(mid + s * 0.05 * i, 4) for i in range(0, 61) for s in ((1,) if i == 0 else (1, -1))
                       if lo_c - 1e-9 <= mid + s * 0.05 * i <= hi_c + 1e-9},
                      key=lambda h: (abs(h - mid), h))
        seen = set()
        for group in (tries[0], grid):
            for h in group:
                c = floor.snap(axis, h)
                if c in seen or not (lo_c - 1e-9 <= c <= hi_c + 1e-9):
                    continue
                seen.add(c)
                a, b = floor.halves(region, axis, c)
                if not a or not b or len(shell.components(a)) != 1 or len(shell.components(b)) != 1:
                    continue
                if shell.reg_area(a) < min_piece or shell.reg_area(b) < min_piece:
                    continue
                if _has_thin(a) or _has_thin(b):
                    continue
                if any(floor.blocks(s) for s in shell.shared(a, b)):
                    continue
                if not I.usable_segments(shell, a, b, 1.1):
                    continue
                return a, b
    return None


# ------------------------------------------------------------------ part metrics and assignment

class _M:
    def __init__(self, floor, ways, entry_pt, core_centre):
        self.floor, self.shell, self.ways = floor, floor.shell, ways
        self.entry_pt, self.core_centre = entry_pt, core_centre

    def area(self, p):
        return self.shell.reg_area(p.region)

    def thin(self, region):
        return _has_thin(region)

    def eff_area(self, region):
        thin = I.thin_parts(region)
        return self.shell.reg_area(I.reg_sub(region, thin)) if thin else self.shell.reg_area(region)

    def shape_ok(self, p, kind=None):
        bb = I.reg_bbox(p.region)
        if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.1:
            return False
        if self.thin(p.region):
            return False
        need = 6.0 if kind == "dormitory" else 4.1
        return self.area(p) >= need

    def lit(self, p):
        return I.lit(self.floor, p.region)

    def touches(self, p):
        return bool(I.usable_segments(self.shell, self.ways, p.region, 1.25))

    def centre(self, p):
        return _centre(p.region)

    def d_entry(self, p):
        return math.dist(self.centre(p), self.entry_pt) if self.entry_pt else 0.0

    def aspect(self, p):
        bb = I.reg_bbox(p.region)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        return max(w, h) / max(min(w, h), 0.1)

    def touch(self, a, b):
        return I.touch_length(self.shell, a.region, b.region)


def _merge_into(parts, keep, gone):
    keep.region = I.reg_merge(keep.region + gone.region)
    if gone in parts:
        parts.remove(gone)


def _neighbours(m, parts, used, p, min_touch=0.4):
    out = []
    for q in parts:
        if q is p or id(q) in used:
            continue
        t = m.touch(p, q)
        if t >= min_touch:
            out.append((t, q))
    return out


HOST_MIN = {
    "operations_room": 9.0, "briefing_room": 8.0, "medical_bay": 7.0, "radio_room": 6.0,
    "mess_hall": 9.0, "workshop": 8.0, "weapons_vault": 5.5, "ammo_store": 5.2,
    "issue_counter": 5.2, "dormitory": 10.0, "office": 4.9, "guard_room": 4.6,
}
CUT_KINDS = ("dormitory", "operations_room", "briefing_room", "mess_hall", "workshop", "medical_bay",
             "weapons_vault", "ammo_store", "issue_counter", "office", "radio_room", "armory", "storage",
             "toilet", "locker_room", "sergeant_room", "laundry", "shower_block")


def _long_ok(shell, region):
    """A bunk room: clearly longer than wide, with no thin arm that interior.shave would move."""
    if not region or _aspect_of(region) < LONG_ASPECT:
        return False
    return not _has_thin(region)


def _cut_to_fit(m, parts, host, lo, hi, long_only=False):
    shell = m.shell
    area = m.area(host)
    bb = I.reg_bbox(host.region)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    for axis in (("x", "y") if w >= h else ("y", "x")):
        k = 0 if axis == "x" else 1
        size = bb[k + 2] - bb[k]
        if size < 3.0:
            continue
        for keep_frac in (hi * 0.94 / area, 0.72, 0.6, 0.5, 0.42):
            for orient in (0, 1):
                want = bb[k] + size * (keep_frac if orient == 0 else 1 - keep_frac)
                c = _find_any(m.floor, host.region, axis, want, bb[k] + 1.15, bb[k + 2] - 1.15)
                if c is None:
                    continue
                a, b = m.floor.halves(host.region, axis, c)
                if not a or not b:
                    continue
                keep, new = (a, b) if orient == 0 else (b, a)
                if len(shell.components(keep)) != 1 or len(shell.components(new)) != 1:
                    continue
                if not (lo <= shell.reg_area(keep) <= hi) or shell.reg_area(new) < 4.4:
                    continue
                kb, nb = I.reg_bbox(keep), I.reg_bbox(new)
                if min(kb[2] - kb[0], kb[3] - kb[1]) < 1.15 or min(nb[2] - nb[0], nb[3] - nb[1]) < 1.15:
                    continue
                if (long_only or getattr(host, "long", False)) and not _long_ok(shell, keep):
                    continue
                if not I.usable_segments(shell, keep, new, 1.25):
                    continue
                if not _lit_ok(m, host, keep):
                    continue
                if _has_thin(keep) or _has_thin(new):
                    continue
                host.region = I.reg_merge(keep)
                left = I.Room("", I.reg_merge(new))
                parts.append(left)
                return True
    return False


def _mark(room, slot):
    prefs = slot.get("prefs") or {}
    room.req_lit = bool(prefs.get("lit_req"))
    room.req_unlit = bool(prefs.get("unlit_req"))
    room.long = bool(prefs.get("long"))
    room.slot_range = (slot["lo"], slot["hi"], slot["target"])
    return room


def _lit_ok(m, old_room, new_region):
    if getattr(old_room, "req_lit", False) and m.lit(old_room) and not m.lit(I.Room(old_room.kind, new_region)):
        return False
    if getattr(old_room, "req_unlit", False) and not m.lit(old_room) and m.lit(I.Room(old_room.kind, new_region)):
        return False
    return True


def _score(m, p, slot, anchor):
    prefs = slot.get("prefs") or {}
    target = slot["target"]
    a = m.area(p)
    extra = []
    if prefs.get("near_entry"):
        extra.append(m.d_entry(p))
    if prefs.get("far_entry"):
        extra.append(-m.d_entry(p))
    if prefs.get("lit_pref"):
        extra.append(0 if m.lit(p) else 1)
    if prefs.get("unlit_pref"):
        extra.append(1 if m.lit(p) else 0)
    if prefs.get("near_core"):
        extra.append(math.dist(m.centre(p), m.core_centre))
    if anchor is not None:
        extra.append(-m.touch(anchor, p))
    if prefs.get("long"):
        asp = m.aspect(p)
        base = (0 if _long_ok(m.shell, p.region) else 1, abs(a - target), -asp, len(p.region))
    else:
        base = (abs(a - target),)
    return tuple(extra) + base


def _pick(m, parts, used, slot, anchor=None, strict_light=False):
    prefs = slot.get("prefs") or {}
    mode = "lit" if prefs.get("lit_req") else ("unlit" if prefs.get("unlit_req") else None)
    if prefs.get("long"):
        if mode == "lit":
            relax = [(False, "lit")] + ([] if strict_light else [(False, None)])
        elif mode == "unlit":
            relax = [(False, "unlit")] + ([] if strict_light else [(False, None)])
        else:
            relax = [(False, None)]
    elif mode == "lit":
        relax = [(True, "lit"), (False, "lit")]
    elif mode == "unlit":
        relax = [(True, "unlit"), (False, "unlit")]
        if not strict_light:
            relax += [(True, None), (False, None)]
    else:
        relax = [(True, None), (False, None)]
    pool = []
    for corr_req, flag in relax:
        pool = []
        for p in parts:
            if id(p) in used:
                continue
            if not m.shape_ok(p):
                continue
            if corr_req and not m.touches(p):
                continue
            if flag == "lit" and not m.lit(p):
                continue
            if flag == "unlit" and m.lit(p):
                continue
            pool.append(p)
        if pool:
            break
    if not pool:
        return None
    lo, hi = slot["lo"], slot["hi"]
    inrange = [p for p in pool if lo <= m.area(p) <= hi]
    cand = inrange or pool
    p = min(cand, key=lambda q: (_score(m, q, slot, anchor), parts.index(q)))
    while m.area(p) < lo:
        opts = []
        for t, q in _neighbours(m, parts, used, p):
            merged_reg = I.reg_merge(p.region + q.region)
            if _has_thin(merged_reg):
                continue
            if prefs.get("unlit_req") and m.lit(I.Room("", merged_reg)):
                continue
            merged_aspect = _aspect_of(merged_reg)
            lit_pen = 1 if (prefs.get("unlit_req") and m.lit(I.Room("", merged_reg))) else 0
            if prefs.get("long"):
                opts.append((lit_pen, 0 if _long_ok(m.shell, merged_reg) else 1,
                             0 if m.touches(q) else 1,
                             1 if m.area(p) + m.area(q) > hi * 1.25 else 0,
                             -round(merged_aspect, 2), parts.index(q), q))
            else:
                opts.append((lit_pen, 0 if m.touches(q) else 1,
                             1 if m.area(p) + m.area(q) > hi * 1.25 else 0,
                             -t, parts.index(q), q))
        if not opts:
            break
        _merge_into(parts, p, min(opts, key=lambda o: o[:-1])[-1])
    if prefs.get("long"):
        # a dormitory is a long room: if the split left it square, grow it along its long side
        while not _long_ok(m.shell, p.region) and m.area(p) < hi * 1.25 - 4.0:
            cur_asp = _aspect_of(p.region)
            opts = []
            for t, q in _neighbours(m, parts, used, p):
                merged = I.reg_merge(p.region + q.region)
                ma = m.shell.reg_area(merged)
                if ma > max(hi * 1.35, 54.0) or ma > hi * 1.35 + 8.0:
                    continue
                if _has_thin(merged):
                    continue
                if prefs.get("unlit_req") and m.lit(I.Room("", merged)):
                    continue
                asp = _aspect_of(merged)
                merged_ok = _long_ok(m.shell, merged)
                if not merged_ok and asp < cur_asp + 0.05:
                    continue
                lit_pen = 1 if (prefs.get("unlit_req") and m.lit(I.Room("", merged))) else 0
                opts.append((lit_pen, 0 if merged_ok else 1, 0 if m.touches(q) else 1,
                             -round(asp, 2), abs(ma - slot["target"]), parts.index(q), q))
            if not opts:
                break
            _merge_into(parts, p, min(opts, key=lambda o: o[:6])[6])
    if not m.shape_ok(p, slot["kind"]) or m.area(p) < 4.35:
        return None
    if prefs.get("long") and m.area(p) < 6.0:
        return None
    p.kind = slot["kind"]
    _mark(p, slot)
    if prefs.get("long") and not _long_ok(m.shell, p.region) and m.area(p) > lo * 1.12:
        cap = max(lo * 1.3, min(hi, slot["target"] * 1.25))
        _cut_to_fit(m, parts, p, lo, cap, long_only=True)
    if slot["kind"] in CUT_KINDS and m.area(p) > hi * 1.12:
        _cut_to_fit(m, parts, p, lo, hi, long_only=bool(prefs.get("long")))
        if prefs.get("long") and not _long_ok(m.shell, p.region) and m.area(p) > lo * 1.12:
            cap = max(lo * 1.3, min(hi, slot["target"] * 1.25))
            _cut_to_fit(m, parts, p, lo, cap, long_only=True)
    if prefs.get("long") and (m.area(p) < 6.0 or not _long_ok(m.shell, p.region)):
        p.kind = ""
        p.long = False
        p.req_lit = False
        p.req_unlit = False
        return None
    used.add(id(p))
    return p


def _aspect_of(region):
    bb = I.reg_bbox(region)
    return max(bb[2] - bb[0], bb[3] - bb[1]) / max(min(bb[2] - bb[0], bb[3] - bb[1]), 0.1)


def _shell_walls(m, host):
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


def _carve_room(m, parts, used, slot, hosts=None):
    shell = m.shell
    kind, lo, hi = slot["kind"], slot["lo"], slot["hi"]
    if hosts is None:
        hosts = sorted(parts,
                       key=lambda p: (id(p) in used, getattr(p, "long", False),
                                      -(m.area(p) - HOST_MIN.get(p.kind, 4.6)), parts.index(p)))[:10]
    sizes = [(1.8, 2.2), (2.2, 2.6), (2.6, 3.0), (3.0, 3.4), (2.4, 3.8), (3.2, 3.2),
             (2.8, 1.8), (3.4, 2.0), (2.0, 3.0), (2.4, 2.4)]
    for host in hosts:
        need_rest = max(4.6, HOST_MIN.get(host.kind, 4.6))
        if m.area(host) < need_rest + max(4.4, lo * 0.5):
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
            for wdt, dep in sizes:
                if dep > depth - 1.15 or wdt > hi_s - lo_s - 0.3:
                    continue
                for u0 in (lo_s, (lo_s + hi_s - wdt) / 2, hi_s - wdt):
                    got, rest = I.take(m.floor, host.region, fr.rect(u0, u0 + wdt, -0.01, dep), kind)
                    if not got or not rest or not (lo <= m.area(got) <= hi):
                        continue
                    gb = I.reg_bbox(got.region)
                    if min(gb[2] - gb[0], gb[3] - gb[1]) < 1.15:
                        continue
                    if not m.shape_ok(got, kind):
                        continue
                    sprefs = slot.get("prefs") or {}
                    if sprefs.get("lit_req") and not m.lit(got):
                        continue
                    if sprefs.get("unlit_req") and m.lit(got):
                        continue
                    if sprefs.get("long") and (m.area(got) < 6.0 or not _long_ok(shell, got.region)):
                        continue
                    if m.area(I.Room(host.kind, rest)) < need_rest or len(shell.components(rest)) != 1:
                        continue
                    if getattr(host, "long", False) and not _long_ok(shell, rest):
                        continue
                    if not _lit_ok(m, host, rest):
                        continue
                    if _has_thin(rest):
                        continue
                    if any(m.floor.blocks(s) for s in shell.shared(got.region, rest)):
                        continue
                    if not I.usable_segments(shell, rest, got.region, 1.25):
                        continue
                    host.region = rest
                    got.kind = kind
                    _mark(got, slot)
                    parts.append(got)
                    used.add(id(got))
                    return got
    return None


def _carve_direct(m, parts, used, slot):
    """Carve a windowless vault (unlit_req) directly in from a host wall without settle expansion.

    floor.settle pushes a small rectangle out to the host's full wall line, which on a small L plate
    can turn every candidate lit; this tries the raw rectangle and checks the same wall/shape contract."""
    shell = m.shell
    prefs = slot.get("prefs") or {}
    kind, lo, hi = slot["kind"], slot["lo"], slot["hi"]
    sizes = [(1.8, 2.2), (2.2, 2.6), (2.6, 3.0), (3.0, 3.4), (2.4, 3.8), (3.2, 3.2), (2.8, 1.8),
             (3.4, 2.0), (2.0, 3.0), (2.4, 2.4), (2.0, 2.0), (2.2, 2.0), (2.0, 2.2), (2.0, 2.4),
             (2.2, 2.2), (2.4, 2.0), (2.0, 1.8), (1.8, 2.0)]
    hosts = sorted(parts, key=lambda p: (id(p) in used, getattr(p, "long", False),
                                         -(m.area(p) - HOST_MIN.get(p.kind, 4.6)), parts.index(p)))[:12]
    for host in hosts:
        need_rest = max(4.6, HOST_MIN.get(host.kind, 4.6))
        if host.kind == "dormitory" or getattr(host, "long", False):
            need_rest = max(need_rest, 6.0)
        if m.area(host) < need_rest + max(4.2, min(lo, 5.5)):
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
            for wdt, dep in sizes:
                if dep > depth - 0.02 or wdt > hi_s - lo_s + 0.02:
                    continue
                positions = [lo_s, (lo_s + hi_s - wdt) / 2, hi_s - wdt]
                positions += [lo_s + (hi_s - lo_s - wdt) * f for f in (0.25, 0.75)]
                for u0 in positions:
                    rect = fr.rect(u0, u0 + wdt, -0.01, dep)
                    greg = shell.tidy(I.reg_inter(host.region, rect))
                    if not greg:
                        continue
                    comps = shell.components(greg)
                    if len(comps) != 1:
                        continue
                    got = I.Room(kind, I.reg_merge(comps[0]))
                    rest = I.reg_sub(host.region, got.region)
                    if not rest or not (lo <= m.area(got) <= hi):
                        continue
                    gb = I.reg_bbox(got.region)
                    if min(gb[2] - gb[0], gb[3] - gb[1]) < 1.15:
                        continue
                    if not m.shape_ok(got, kind):
                        continue
                    if prefs.get("lit_req") and not m.lit(got):
                        continue
                    if prefs.get("unlit_req") and m.lit(got):
                        continue
                    if prefs.get("long") and (m.area(got) < 6.0 or not _long_ok(shell, got.region)):
                        continue
                    if len(shell.components(rest)) != 1 or shell.reg_area(rest) < need_rest:
                        continue
                    rb = I.reg_bbox(rest)
                    if min(rb[2] - rb[0], rb[3] - rb[1]) < 1.12 or _has_thin(rest):
                        continue
                    if getattr(host, "long", False) and not _long_ok(shell, rest):
                        continue
                    if not _lit_ok(m, host, rest):
                        continue
                    if any(m.floor.blocks(s) for s in shell.shared(got.region, rest)):
                        continue
                    if not I.usable_segments(shell, rest, got.region, 1.25):
                        continue
                    host.region = rest
                    _mark(got, slot)
                    parts.append(got)
                    used.add(id(got))
                    return got
    return None


def _split_off(m, parts, used, slot):
    shell = m.shell
    kind, lo, hi = slot["kind"], slot["lo"], slot["hi"]
    prefs = slot.get("prefs") or {}
    new_min = max(4.15, min(5.6, lo * 0.5))
    hosts = sorted((p for p in parts if id(p) in used and p.kind != "guard_room"),
                   key=lambda p: (getattr(p, "long", False),
                                  -(m.area(p) - HOST_MIN.get(p.kind, 4.6)), parts.index(p)))
    if prefs.get("long"):
        new_min = max(new_min, 6.0)
    for strict in (True, False):
        for host in hosts:
            if strict:
                host_min = max(4.6, HOST_MIN.get(host.kind, 4.6))
            else:
                host_min = 4.15
            if host.kind == "dormitory" or getattr(host, "long", False):
                host_min = max(host_min, 6.0)
            area = m.area(host)
            if area < host_min + new_min:
                continue
            bb = I.reg_bbox(host.region)
            w, h = bb[2] - bb[0], bb[3] - bb[1]
            for axis in (("x", "y") if w >= h else ("y", "x")):
                k = 0 if axis == "x" else 1
                size = bb[k + 2] - bb[k]
                if size < 2.15:
                    continue
                lo_c, hi_c = bb[k] + 1.05, bb[k + 2] - 1.05
                if lo_c >= hi_c:
                    continue
                cands = set()
                for h in m.floor.hard[axis] | m.floor.marks[axis]:
                    if lo_c - 1e-9 <= h <= hi_c + 1e-9:
                        cands.add(m.floor.snap(axis, h))
                steps = max(1, int((hi_c - lo_c) / 0.1))
                for i in range(steps + 1):
                    cands.add(m.floor.snap(axis, lo_c + (hi_c - lo_c) * i / steps))
                cands = sorted(cands)
                for keep_frac in (host_min / area + 0.07, 0.62, 0.5, 0.42, 0.35, 0.7):
                    want = bb[k] + size * keep_frac
                    ordered = sorted(cands, key=lambda c: (abs(c - want), c))
                    for c in ordered:
                        if not (lo_c - 1e-9 <= c <= hi_c + 1e-9):
                            continue
                        a, b = m.floor.halves(host.region, axis, c)
                        if not a or not b:
                            continue
                        for keep, new in ((a, b), (b, a)):
                            if len(shell.components(keep)) != 1 or len(shell.components(new)) != 1:
                                continue
                            ka, na = shell.reg_area(keep), shell.reg_area(new)
                            if ka < host_min or na < new_min or na > hi * 1.8:
                                continue
                            kb, nb = I.reg_bbox(keep), I.reg_bbox(new)
                            if min(kb[2] - kb[0], kb[3] - kb[1]) < 1.1 or min(nb[2] - nb[0], nb[3] - nb[1]) < 1.1:
                                continue
                            if not I.usable_segments(shell, keep, new, 1.25):
                                continue
                            if any(m.floor.blocks(s) for s in shell.shared(keep, new)):
                                continue
                            if _has_thin(keep) or _has_thin(new):
                                continue
                            new_room = I.Room(kind, I.reg_merge(new))
                            if prefs.get("lit_req") and not m.lit(new_room):
                                continue
                            if prefs.get("unlit_req") and m.lit(new_room):
                                continue
                            if getattr(host, "long", False) and not _long_ok(shell, keep):
                                continue
                            if not _lit_ok(m, host, keep):
                                continue
                            if prefs.get("long") and (m.area(new_room) < 6.0 or not _long_ok(shell, new)):
                                continue
                            host.region = I.reg_merge(keep)
                            _mark(new_room, slot)
                            parts.append(new_room)
                            used.add(id(new_room))
                            return new_room
    return None


def _ensure_slot(m, parts, used, slot, anchor=None):
    prefs = slot.get("prefs") or {}
    strict = bool(prefs.get("lit_req") or prefs.get("unlit_req"))
    got = _pick(m, parts, used, slot, anchor, strict_light=strict)
    if got is not None:
        return got
    if strict:
        got = _carve_room(m, parts, used, slot)
        if got is not None:
            return got
        got = _split_off(m, parts, used, slot)
        if got is not None:
            return got
        got = _carve_direct(m, parts, used, slot)
        if got is not None:
            return got
        if slot["kind"] == "office":
            return None          # interior.py renames a dark office to storage; skip rather than lose the count
        if slot["kind"] == "dormitory" and sum(1 for p in parts if p.kind == "dormitory") >= 2:
            return None
        got = _pick(m, parts, used, slot, anchor, strict_light=False)
        if got is not None:
            return got
    else:
        got = _carve_room(m, parts, used, slot)
        if got is not None:
            return got
        got = _split_off(m, parts, used, slot)
        if got is not None:
            return got
    # last resort: give the slot to an unused part that fits its light preference if one exists
    cand = [p for p in parts if id(p) not in used and m.shape_ok(p, slot["kind"])]
    if prefs.get("long"):
        cand = [p for p in cand if m.area(p) >= 6.0 and _long_ok(m.shell, p.region)]
    if pref := ("lit" if prefs.get("lit_req") else ("unlit" if prefs.get("unlit_req") else None)):
        fit = [p for p in cand if (m.lit(p) if pref == "lit" else not m.lit(p))]
        if fit:
            cand = fit
    if cand:
        p = max(cand, key=lambda q: (m.area(q), -parts.index(q)))
        p.kind = slot["kind"]
        _mark(p, slot)
        used.add(id(p))
        return p
    return None


# ------------------------------------------------------------------ room program

def _slot(kind, lo, hi, target, **prefs):
    return {"kind": kind, "lo": lo, "hi": hi, "target": target, "prefs": prefs}


def _program(arch, level, floors, rest_area, rng):
    """Draw the floor's room slots (counts always drawn in the same order for the same seed)."""
    if rest_area < 110:
        sc = max(0.72, rest_area / 100.0)
    elif rest_area < 180:
        sc = 0.9
    else:
        sc = 1.05
    if rest_area <= 60:
        sc = max(0.66, rest_area / 85.0)
    # tiny posts still need two bunk rooms plus the common rooms; cap the dormitory minimum by
    # the plate left after the stair/corridor so the program fits (down to the 6 m2 test floor)
    dorm_min = max(6.0, min(12.5, rest_area / 7.0))

    def scaled(lo, hi, tgt, floor_min=4.6):
        return (max(floor_min, round(lo * sc, 2)), max(max(floor_min + 1.0, lo * sc + 2.0), round(hi * sc, 2)),
                max(floor_min + 0.5, round(tgt * sc, 2)))

    slots = []
    if arch == "military_hq":
        n_office = rng.randint(1, 2) if level == 0 else rng.randint(2, 3)
        if level == 0:
            slots.append(_slot("operations_room", *scaled(10, 34, 17), lit_pref=True, lit_req=True))
            slots.append(_slot("briefing_room", *scaled(9, 30, 15), lit_pref=True, lit_req=True))
            for _ in range(n_office):
                slots.append(_slot("office", *scaled(5.2, 20, 9), lit_pref=True, lit_req=True))
            slots.append(_slot("armory", *scaled(5.5, 18, 8), unlit_pref=True, far_entry=True))
            slots.append(_slot("storage", *scaled(4.6, 14, 6.5), unlit_pref=True))
            slots.append(_slot("toilet", *scaled(4.6, 12, 5.5)))
        else:
            slots.append(_slot("briefing_room", *scaled(9, 30, 15), lit_pref=True, lit_req=True))
            slots.append(_slot("medical_bay", *scaled(7, 22, 12), lit_pref=True, lit_req=True))
            for _ in range(n_office):
                slots.append(_slot("office", *scaled(5.2, 20, 9), lit_pref=True, lit_req=True))
            slots.append(_slot("radio_room", *scaled(6, 20, 10), unlit_pref=True))
            slots.append(_slot("storage", *scaled(4.6, 14, 6.5), unlit_pref=True))
            slots.append(_slot("toilet", *scaled(4.6, 12, 5.5)))
    elif arch == "barracks":
        if level == 0 and floors == 1:
            n_dorm = 2 if rest_area < 95 else rng.randint(2, 3)
            slots.append(_slot("mess_hall", *scaled(10, 38, 18), lit_pref=True, lit_req=True))
            for _ in range(n_dorm):
                slots.append(_slot("dormitory", *scaled(14, 48, 22, dorm_min),
                                   lit_pref=True, lit_req=True, long=True))
            slots.append(_slot("kitchen", *scaled(5, 15, 7.5), lit_pref=True))
            slots.append(_slot("shower_block", *scaled(5, 17, 8), unlit_pref=True))
            slots.append(_slot("locker_room", *scaled(5, 18, 7.5)))
            slots.append(_slot("sergeant_room", *scaled(4.6, 15, 6.5), lit_pref=True))
            slots.append(_slot("laundry", *scaled(4.6, 15, 6.5), unlit_pref=True))
        elif level == 0:
            slots.append(_slot("mess_hall", *scaled(10, 40, 20), lit_pref=True, lit_req=True))
            slots.append(_slot("kitchen", *scaled(5, 16, 8), lit_pref=True))
            slots.append(_slot("shower_block", *scaled(5, 18, 9), unlit_pref=True))
            slots.append(_slot("locker_room", *scaled(5, 20, 8)))
            slots.append(_slot("sergeant_room", *scaled(4.6, 16, 7), lit_pref=True))
            slots.append(_slot("laundry", *scaled(4.6, 16, 7)))
        else:
            n_dorm = 2 if rest_area < 125 else rng.randint(2, 3)
            for _ in range(n_dorm):
                slots.append(_slot("dormitory", *scaled(14, 48, 22, dorm_min),
                                   lit_pref=True, lit_req=True, long=True))
            slots.append(_slot("shower_block", *scaled(5, 18, 9), unlit_pref=True))
            slots.append(_slot("locker_room", *scaled(5, 20, 8)))
    else:  # armory
        if level == 0 and floors == 1:
            slots.append(_slot("workshop", *scaled(8, 30, 14), lit_pref=True, lit_req=True))
            slots.append(_slot("weapons_vault", *scaled(6, 26, 11), unlit_req=True, far_entry=True))
            slots.append(_slot("ammo_store", *scaled(5.5, 22, 9), unlit_pref=True, far_entry=True))
            slots.append(_slot("issue_counter", *scaled(5.5, 20, 9), near_entry=True))
            slots.append(_slot("office", *scaled(5.2, 18, 8), lit_pref=True, lit_req=True))
            slots.append(_slot("storage", *scaled(4.6, 14, 6.5), unlit_pref=True))
        elif level == 0:
            slots.append(_slot("weapons_vault", *scaled(6, 28, 12), unlit_req=True, far_entry=True))
            slots.append(_slot("ammo_store", *scaled(5.5, 24, 10), unlit_pref=True, far_entry=True))
            slots.append(_slot("issue_counter", *scaled(5.5, 22, 10), near_entry=True))
            slots.append(_slot("office", *scaled(5.2, 18, 8), lit_pref=True, lit_req=True))
            slots.append(_slot("storage", *scaled(4.6, 14, 6.5), unlit_pref=True))
        else:
            slots.append(_slot("workshop", *scaled(8, 34, 16), lit_pref=True, lit_req=True))
            slots.append(_slot("storage", *scaled(4.6, 14, 6.5), unlit_pref=True))
            slots.append(_slot("toilet", *scaled(4.6, 12, 5.5)))
    return slots


# ------------------------------------------------------------------ floor assembly

def _split_guard(floor, corr, entry, entry_pt, rng):
    """HQ fallback when the street door already stands in the corridor: slice off a guard_room at the door."""
    shell = floor.shell
    _a, _d, n = I.opening_frame(floor.spec, entry)
    axis = 0 if abs(n[0]) >= abs(n[1]) else 1
    sign = 1 if n[axis] > 0 else -1
    big = 1e4
    base = rng.uniform(3.0, 4.4)
    for depth in (base, max(2.6, base - 1.0), 3.2, base + 1.2):
        line = entry_pt[axis] + sign * depth
        if axis == 0:
            half = (-big, -big, line, big) if sign > 0 else (line, -big, big, big)
        else:
            half = (-big, -big, big, line) if sign > 0 else (-big, line, big, big)
        guard = shell.tidy(I.reg_inter(corr, half))
        rest = I.reg_sub(corr, guard)
        if not guard or not rest or not shell.has(guard, entry_pt):
            continue
        if len(shell.components(guard)) != 1 or len(shell.components(rest)) != 1:
            continue
        if not (4.4 <= _area(shell, guard) <= 24.0) or _area(shell, rest) < 5.0:
            continue
        if any(floor.blocks(s) for s in shell.shared(guard, rest)):
            continue
        if not I.usable_segments(shell, guard, rest, 1.25):
            continue
        return I.reg_merge(guard), I.reg_merge(rest)
    return None, None


def _cap_storage(m, parts, cap):
    """Fold surplus leftover storage parts into adjacent rooms so the program's storage cap holds."""
    shell = m.shell
    for _round in range(80):
        stores = [p for p in parts if p.kind == "storage"]
        if len(stores) <= cap:
            break
        best = None
        for p in stores:
            for q in parts:
                if q is p or q.kind == "corridor":
                    continue
                t = I.touch_length(shell, p.region, q.region)
                if t < 0.2:
                    continue
                merged = I.reg_merge(p.region + q.region)
                if len(shell.components(merged)) != 1:
                    continue
                if _has_thin(merged):
                    continue
                if getattr(q, "long", False) and not _long_ok(shell, merged):
                    continue
                if not _lit_ok(m, q, merged):
                    continue
                score = (0 if q.kind == "storage" else 1, 0 if q.kind != "guard_room" else 1,
                         0 if not getattr(q, "long", False) else 1, -round(t, 2),
                         parts.index(q), parts.index(p))
                if best is None or score < best[0]:
                    best = (score, p, q, merged)
        if best is None:
            break
        _score, p, q, merged = best
        q.region = merged
        parts.remove(p)


def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    shell = floor.shell
    arch = _archetype(spec)
    floors = spec["floors"]
    core_bb = I.reg_bbox(stair_room.region)
    core_centre = ((core_bb[0] + core_bb[2]) / 2, (core_bb[1] + core_bb[3]) / 2)
    entry_pt = I.inner_point(spec, entry, 0.5, 0.35) if (level == 0 and entry is not None) else None
    avoid = entry_pt if (level == 0 and arch == "military_hq") else None

    corr = _corridor(floor, free, st, stair_room, rng, avoid)
    if not corr:
        corr = _fallback_corridor(floor, free, st, stair_room, rng, avoid)
    if not corr:
        corr = _corridor(floor, free, st, stair_room, rng, None) or _fallback_corridor(
            floor, free, st, stair_room, rng, None)
    if not corr:
        corr = free
    band = I.reg_bbox(corr)
    corr_room = I.Room("corridor", I.reg_merge(corr))
    rest = I.reg_sub(free, corr)
    rooms = [corr_room]

    # the way in from the street door (ground floor)
    if level == 0 and entry is not None and entry_pt is not None:
        if not shell.has(corr, entry_pt):
            targets = [(min(max(entry_pt[0], r[0] + 0.25), r[2] - 0.25),
                        min(max(entry_pt[1], r[1] + 0.25), r[3] - 0.25)) for r in corr]
            target = min(targets, key=lambda p: math.dist(p, entry_pt))
            link = None
            left = None
            for width in (1.78, 1.68, 1.88):
                cand = _hall(floor, rest, entry_pt, target, width)
                if not cand or not shell.has(cand, entry_pt):
                    continue
                lft = I.reg_sub(rest, cand)
                if not lft:
                    continue
                if any(floor.blocks(s) for s in shell.shared(cand, lft)):
                    continue
                thin = I.thin_parts(cand, CW - 0.02)
                if thin and _area(shell, thin) > max(0.35, 0.08 * _area(shell, cand)):
                    continue
                cb = I.reg_bbox(cand)
                cside = min(cb[2] - cb[0], cb[3] - cb[1])
                if arch == "military_hq":
                    if not (4.4 <= _area(shell, cand) <= 36.0) or cside < 1.15 or _has_thin(cand):
                        continue
                else:
                    if _area(shell, cand) < 4.2 or cside < 1.1:
                        continue
                link, left = cand, lft
                break
            if link is not None:
                if arch == "military_hq":
                    rooms.append(I.Room("guard_room", I.reg_merge(link)))
                    rest = left
                else:
                    rooms.append(I.Room("corridor", I.reg_merge(link)))
                    rest = left
        elif arch == "military_hq":
            guard_reg, corr_reg = _split_guard(floor, corr, entry, entry_pt, rng)
            if guard_reg is not None:
                rooms.append(I.Room("guard_room", guard_reg))
                corr_room.region = corr_reg
                rest = I.reg_sub(free, I.reg_merge(guard_reg + corr_reg))

    # partition the rest into parts, cutting on both sides of the corridor band
    rest_area = _area(shell, rest)
    slots = _program(arch, level, floors, rest_area, rng)
    nslots = max(1, len(slots))
    split_area = max(6.5, min(32.0, rest_area / nslots)) * rng.uniform(0.92, 1.08)
    min_side = 1.52 if rest_area < 95 else 1.72
    parts = []
    if rest_area > 0.1:
        for comp in shell.components(rest):
            parts += [I.Room("", p) for p in _split(floor, comp, split_area, min_side, rng)]

    def _bad_part(region):
        if _area(shell, region) < 4.4:
            return True
        bb = I.reg_bbox(region)
        if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.12:
            return True
        return _has_thin(region)

    ways = I.reg_merge(corr_room.region + stair_room.region
                       + [seg for r in rooms if r is not corr_room for seg in r.region])
    m = _M(floor, ways, entry_pt, core_centre)

    # absorb slivers and thin arms into the neighbour they share most wall with, preferring a fold that
    # leaves a clean room shape (otherwise interior.repair/shave merge rooms through blocked walls later)
    changed = True
    guard = 0
    while changed and parts and guard < 200:
        changed = False
        guard += 1
        for p in sorted(parts, key=lambda q: (_area(shell, q.region), parts.index(q))):
            if not _bad_part(p.region) or len(parts) < 2:
                continue
            opts = [(I.touch_length(shell, p.region, q.region), q) for q in parts if q is not p]
            opts = [(t, q) for t, q in opts if t > 0.1]
            if not opts:
                continue
            clean = [(t, q) for t, q in opts if not _has_thin(I.reg_merge(p.region + q.region))]
            touching = [(t, q) for t, q in (clean or opts) if m.touches(q)]
            host = max(touching or clean or opts, key=lambda o: (o[0], -parts.index(o[1])))[1]
            _merge_into(parts, host, p)
            changed = True
            break

    # a small part with no door-length wall on the corridor/stair joins the neighbour it shares most wall
    # with, but only when that neighbour already fronts circulation (never chain-merge back pockets away)
    changed = True
    guard = 0
    while changed and parts and guard < 200:
        changed = False
        guard += 1
        for p in list(parts):
            if m.touches(p) or m.area(p) > 32:
                continue
            opts = [(I.touch_length(shell, p.region, q.region), q) for q in parts if q is not p]
            opts = [(t, q) for t, q in opts if t > 0.5 and m.area(p) + m.area(q) <= 32.0]
            touching = [(t, q) for t, q in opts if m.touches(q)]
            if not touching:
                continue
            clean = [(t, q) for t, q in touching if not _has_thin(I.reg_merge(p.region + q.region))]
            host = max(clean or touching, key=lambda o: (o[0], -parts.index(o[1])))[1]
            _merge_into(parts, host, p)
            changed = True
            break

    # enough clean parts for every program slot (plus the reserved HQ guard room); top up by
    # splitting the largest clean part where the first pass left too few usable pieces
    need_guard_part = (arch == "military_hq" and level == 0 and entry_pt is not None and
                       not any(r.kind == "guard_room" for r in rooms))
    long_slots = sum(1 for s in slots if (s.get("prefs") or {}).get("long"))
    target_parts = nslots + max(2, long_slots) + (1 if need_guard_part else 0)
    top_guard = 0
    while len(parts) < target_parts and top_guard < 30:
        top_guard += 1
        progressed = False
        for p in sorted(parts, key=lambda q: (-m.area(q), parts.index(q))):
            pair = _split_one(floor, p.region, rng)
            if pair is None:
                continue
            p.region = I.reg_merge(pair[0])
            parts.append(I.Room("", I.reg_merge(pair[1])))
            progressed = True
            break
        if not progressed:
            break

    # HQ ground: the room behind the street door is always the guard_room; reserve that part up front so
    # no program slot (and never the corridor) gets renamed away later
    if arch == "military_hq" and level == 0 and entry_pt is not None and \
            not any(r.kind == "guard_room" for r in rooms):
        gp = next((p for p in parts if shell.has(p.region, entry_pt)), None)
        tries = 0
        while gp is not None and tries < 20 and len(parts) > 1:
            tries += 1
            gb = I.reg_bbox(gp.region)
            if m.area(gp) >= 4.4 and min(gb[2] - gb[0], gb[3] - gb[1]) >= 1.12 and not _has_thin(gp.region):
                break
            opts = [(I.touch_length(shell, gp.region, q.region), q) for q in parts if q is not gp]
            opts = [(t, q) for t, q in opts if t > 0.3]
            if not opts:
                break
            clean = [(t, q) for t, q in opts if not _has_thin(I.reg_merge(gp.region + q.region))]
            host = max(clean or opts, key=lambda o: (o[0], -parts.index(o[1])))[1]
            _merge_into(parts, gp, host)
        if gp is not None:
            gb = I.reg_bbox(gp.region)
            if m.area(gp) >= 4.4 and min(gb[2] - gb[0], gb[3] - gb[1]) >= 1.12 and not _has_thin(gp.region):
                gp.kind = "guard_room"
                _mark(gp, _slot("guard_room", 4.4, 36.0, 10.0))
                gp.long = False
                parts.remove(gp)
                rooms.append(gp)
                m.ways = I.reg_merge(m.ways + gp.region)
                ways = m.ways

    used = set()
    anchors = {}
    order = sorted(range(len(slots)), key=lambda i: (
        0 if slots[i]["kind"] == "office" else (1 if (slots[i].get("prefs") or {}).get("lit_req") else 2), i))
    for i in order:
        slot = slots[i]
        kind = slot["kind"]
        anchor = None
        if kind == "kitchen":
            anchor = anchors.get("mess_hall")
        got = _ensure_slot(m, parts, used, slot, anchor)
        if got is not None and kind not in anchors:
            anchors[kind] = got

    # a dormitory still square may take over a leftover piece beside it to become a long room
    for p in list(parts):
        if id(p) not in used or not getattr(p, "long", False) or _long_ok(m.shell, p.region):
            continue
        cur_asp = _aspect_of(p.region)
        cur_thin = _thin_area(m.shell, p.region)
        opts = []
        for q in list(parts):
            if id(q) in used or q is p:
                continue
            if m.touch(p, q) < 0.4:
                continue
            merged = I.reg_merge(p.region + q.region)
            ma = m.shell.reg_area(merged)
            asp = _aspect_of(merged)
            if ma > 58.0 or not _long_ok(m.shell, merged):
                continue
            if asp < cur_asp + 0.08 and _thin_area(m.shell, merged) >= cur_thin - 0.03:
                continue
            merged_room = I.Room(p.kind, merged)
            if any(m.floor.blocks(s) for o in parts if o is not p and o is not q
                   for s in m.shell.shared(merged_room.region, o.region)):
                continue
            if _thin_bad(m.shell, merged):
                continue
            opts.append((-round(asp, 2), abs(ma - 40.0), parts.index(q), q))
        if opts:
            q = min(opts, key=lambda o: o[:3])[3]
            p.region = I.reg_merge(p.region + q.region)
            if q in parts:
                parts.remove(q)
            used.discard(id(q))

    # a long room that still is not long enough (an awkward wrap-around plate) trims a long rectangle
    # out of itself; the leftover becomes a normal unused part (storage)
    for p in list(parts):
        if id(p) not in used or not getattr(p, "long", False) or _long_ok(m.shell, p.region):
            continue
        rng_slot = getattr(p, "slot_range", None)
        if rng_slot is None:
            continue
        lo, hi, target = rng_slot
        if m.area(p) > lo * 1.12:
            cap = max(lo * 1.3, min(hi, target * 1.25))
            _cut_to_fit(m, parts, p, lo, cap, long_only=True)

    # leftovers become storage
    for p in list(parts):
        if id(p) not in used:
            p.kind = "storage"
            used.add(id(p))

    if arch == "military_hq":
        ground_cap = 3
        upper_cap = max(1, (15 - ground_cap) // max(1, floors - 1))
        storage_cap = ground_cap if level == 0 else upper_cap
    elif arch == "armory":
        storage_cap = 4 if level == 0 else 5
    else:
        storage_cap = 4 if level > 0 else 3
    _cap_storage(m, parts, storage_cap)

    # HQ: the room behind the street door must be guard_room (defensive swap keeps every kind/count)
    if level == 0 and arch == "military_hq" and entry_pt is not None:
        allr = rooms + parts
        at = I.room_at(shell, allr, entry_pt)
        if at is not None and allr[at].kind != "guard_room":
            target = allr[at]
            gr = next((r for r in allr if r.kind == "guard_room" and r is not target), None)
            if gr is not None and target.kind in ("corridor", "storage"):
                target.kind, gr.kind = "guard_room", target.kind
            elif gr is None and target.kind in ("corridor", "storage"):
                target.kind = "guard_room"

    return rooms + parts
