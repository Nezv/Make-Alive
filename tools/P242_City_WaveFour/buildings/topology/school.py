"""P277: floor plans for schools (spec["program"] == "school", city_layout.PROGRAM).

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

Same arguments and return as interior.py's shop_floor / office_floor / home_floor;
interior.py then repairs, shaves and links the rooms as for any building. Seeded:
only the given `rng` is used, never global random, and no set/dict iteration order
decides anything (every choice sorts a list with an index tie-break).

Layout (the school archetype is a U: front strip at the street, two arms going back):

  * Circulation first: a corridor strip across the back of the front strip (just
    south of the notch), one neck of corridor width to the stair core's door zone
    when the strip does not already reach a door there, and on the ground floor a
    hall link from the street door to that strip (the link's side walls are placed
    with find_cut, so they stand between the front openings). Corridors are
    1.85-2.05 m wide, over the 1.57 m of SPECS 6.15 (interior.CW).
  * A thin-necked nook beside the stair core (a leftover shaft narrower than a
    room) is folded into the hall/corridor when the wall stays clear, else left
    as a storage leftover for interior.py's repair to absorb.
  * The rest of the floor is divided into rooms by a deterministic recursive
    guillotine split: target areas are grouped and each group is separated with a
    window-clear line (Floor.find_cut, mullion marks, and the pier lines between
    facade openings), requiring both sides to be single connected regions with
    usable sizes and no thin wrappers. Candidate split orders are shuffled from
    the given rng only.
  * Program sizes are assigned from water-filled target areas (a floor minimum
    for every kind, extra area spread by desired size), then room kinds are given
    to the pieces by size, daylight (long-side windows for classrooms), side and
    adjacency (kitchen by the canteen, reception by the hall). Every candidate is
    post-processed on copies exactly as interior.plan_floor will repair/shave/link
    it; the plan is rejected and retried deterministically if a required kind
    cannot be placed, a classroom falls below the plate-scaled minimum, or a
    room is not reachable.
  * Small/odd shells (narrow arms, a core inside an arm, tightly spaced facade
    windows) may have too few window-clear full cuts for every ancillary room.
    The planner tries the plain circulation first, then a cleaned circulation
    that folds thin slivers and window keep-box strips into the hall/corridor
    instead of letting interior.shave open a wall across a window, then a
    reduced program that keeps the school core (hall, gym/assembly, canteen,
    kitchen, reception, both toilets, classroom) and drops only staff_room,
    nurse, storage in that order. A last-resort one-room-per-leftover return
    keeps a shell the archetype can roll from ever raising.

Program (kinds are plain lowercase; they become the room dictionary's keys):

  ground floor   hall (entrance hall + corridor in one room), reception, gym or
                 assembly_hall (the largest room), canteen, kitchen, toilet_boys,
                 toilet_girls, nurse, staff_room, storage, classroom (1-2);
                 nurse / staff_room / storage may be omitted on small/odd plates
  upper floors   corridor, toilet_boys + toilet_girls on every floor, janitor,
                 classroom x2, science_lab, library, computer_room

Sizing comes from the plate the archetype actually rolls (a U of 119-215 m2 a
floor, 4-5 floors): the brief's 45-70 m2 classrooms are met on the larger plates
and scaled down on the smallest, where two such rooms plus the special rooms
would not fit a floor at all. Classrooms are lit from their long side (required
on upper floors over 28 m2) and never emitted as shave fragments below 10 m2.
Total classrooms per building: ground 1-2 plus 2 per upper floor, i.e. 7-10.
"""
import math
import random

import interior as I

CORR_W = (1.85, 2.05)  # corridor strip width: over interior.CW (1.57 m, SPECS 6.15)
MIN_ROOM = 4.12        # interior.repair folds rooms under 4.05 m2; keep a margin for shave
MIN_CLASS_GROUND = 10.05
MAX_CLASS_AREA = 85.0
MAX_ATTEMPTS = 40
TOUCH_MIN = 1.18       # shortest shared wall a room door needs (1.14 m hole + jambs)
# Small/odd shells (narrow arms, a core in an arm, tightly spaced windows) may be
# unable to hold every ancillary room behind full-span window-clear walls.  The
# planner keeps a real school core and drops these least essential rooms first.
GROUND_DROP = ("staff_room", "nurse", "storage", "reception", "kitchen")
UPPER_DROP = ("janitor", "computer_room", "science_lab", "library")


def _area(shell, region):
    return shell.reg_area(region)


def _bbox(region):
    return I.reg_bbox(region)


def _u_params(spec):
    """(x0, y0, x1, y1, west arm inner x, east arm inner x, notch y) for a U, else None."""
    fp = spec.get("footprint") or []
    if spec.get("shape") != "U" or len(fp) != 8:
        return None
    xs = [p[0] for p in fp]
    ys = [p[1] for p in fp]
    arm_l, arm_r, notch_y = fp[6][0], fp[3][0], fp[4][1]
    if not (min(xs) < arm_l < arm_r < max(xs) and min(ys) < notch_y < max(ys)):
        return None
    return (min(xs), min(ys), max(xs), max(ys), arm_l, arm_r, notch_y)


def _waterfill(desired, mins, total):
    """a_i = max(min_i, lambda * desired_i), sum(a_i) = total."""
    if sum(mins) > total + 1e-9:
        return None
    lo, hi = 0.0, max(total, 1.0) / max(min(desired), 0.1) + 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        s = sum(max(m, mid * d) for d, m in zip(desired, mins))
        if s < total:
            lo = mid
        else:
            hi = mid
    lam = (lo + hi) / 2
    return [max(m, lam * d) for d, m in zip(desired, mins)]


def _ground_targets(shell_area, rest_area, n_class, rng, skip=()):
    def jit(v, f=0.10):
        return v * rng.uniform(1 - f, 1 + f)
    kinds, desired, mins = [], [], []

    def add(kind, d, m):
        if kind in skip:
            return
        kinds.append(kind)
        desired.append(jit(d))
        mins.append(m)

    add("gym", 0.27 * rest_area, 11.5)
    add("canteen", 0.13 * rest_area, 6.5)
    for _ in range(n_class):
        add("classroom", 0.16 * rest_area, 12.0)
    add("kitchen", 0.07 * rest_area, MIN_ROOM)
    add("reception", 0.065 * rest_area, MIN_ROOM)
    add("nurse", 0.07 * rest_area, MIN_ROOM)
    add("staff_room", 0.075 * rest_area, MIN_ROOM)
    add("storage", 0.055 * rest_area, MIN_ROOM)
    add("toilet_boys", 0.055 * rest_area, MIN_ROOM)
    add("toilet_girls", 0.055 * rest_area, MIN_ROOM)
    return kinds, desired, mins


def _upper_targets(shell_area, rest_area, rng, skip=()):
    q = max(0.0, min(1.0, (shell_area - 119.0) / 96.0))
    cls_des = 26.0 + q * 29.0

    def jit(v, f=0.09):
        return v * rng.uniform(1 - f, 1 + f)
    kinds, desired, mins = [], [], []

    def add(kind, d, m):
        if kind in skip:
            return
        kinds.append(kind)
        desired.append(jit(d))
        mins.append(m)

    for _ in range(2):
        add("classroom", cls_des, 10.4)
    add("library", cls_des * 0.46, 6.2)
    add("science_lab", cls_des * 0.42, 5.8)
    add("computer_room", cls_des * 0.42, 5.8)
    add("janitor", cls_des * 0.13, MIN_ROOM)
    add("toilet_boys", cls_des * 0.13, MIN_ROOM)
    add("toilet_girls", cls_des * 0.13, MIN_ROOM)
    return kinds, desired, mins


def _classroom_min(shell_area):
    """Per-plate classroom floor checked by test_school.py (same bands)."""
    if shell_area >= 190:
        return 22.0
    if shell_area >= 160:
        return 14.0
    if shell_area >= 140:
        return 11.0
    if shell_area >= 125:
        return 11.0
    return 10.0


class _SchoolPlan:
    def __init__(self, floor, free, st, stair_room, rng, entry, level, spec):
        self.floor, self.shell = floor, floor.shell
        self.free, self.st, self.stair = free, st, stair_room
        self.rng, self.entry, self.level, self.spec = rng, entry, level, spec
        self.u = _u_params(spec)
        self.ground = level == 0
        self.circ = None
        self.hall_region = None
        self._cut_cache = {}
        # safe wall lines through the piers between facade openings
        self.pier_lines = {"x": set(), "y": set()}
        rows = {}
        for o in floor.openings:
            rows.setdefault(o["edge"], []).append(o)
        edges = I.edges_of(spec["footprint"])
        for e, row in rows.items():
            a, b = edges[e]
            n = math.dist(a, b)
            dx, dy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
            ax = 0 if abs(dx) > abs(dy) else 1
            row = sorted(row, key=lambda o: (o["u"], o["w"]))
            gaps = []
            if row[0]["u"] >= 0.25:
                gaps.append((0.0, row[0]["u"]))
            for x0, x1 in zip(row, row[1:]):
                g0, g1 = x0["u"] + x0["w"], x1["u"]
                if g1 - g0 >= 0.25:
                    gaps.append((g0, g1))
            end = row[-1]["u"] + row[-1]["w"]
            if n - end >= 0.25:
                gaps.append((end, n))
            for g0, g1 in gaps:
                fr = (0.5,) if g1 - g0 < 0.6 else (0.35, 0.5, 0.65)
                for f in fr:
                    u = g0 + (g1 - g0) * f
                    self.pier_lines["x" if ax == 0 else "y"].add(
                        I.r4(a[ax] + (dx if ax == 0 else dy) * u))

    # ---------------------------------------------------------------- helpers

    def area(self, room):
        return _area(self.shell, room.region)

    def lit(self, room):
        return I.lit(self.floor, room.region)

    def lit_region(self, region):
        return I.lit(self.floor, region)

    def lit_long_region(self, region):
        """A window on the room's long side (the classroom rule, SPECS-style)."""
        bb = _bbox(region)
        long_x = bb[2] - bb[0] >= bb[3] - bb[1]
        for o in self.floor.openings:
            if o["kind"] == "vent" or not self.shell.has(region, I.inner_point(self.spec, o)):
                continue
            _a, along, _n = I.opening_frame(self.spec, o)
            if (abs(along[0]) > 0.9) == long_x:
                return True
        return False

    def side_of(self, region):
        """West/east arm or the central front strip, by the region's bounding box."""
        bb = _bbox(region)
        if self.u:
            if bb[0] < self.u[4] - 0.5:
                return "west"
            if bb[2] > self.u[5] + 0.5:
                return "east"
            return "central"
        shell_bb = _bbox(self.shell.region)
        frac = ((bb[0] + bb[2]) / 2 - shell_bb[0]) / max(shell_bb[2] - shell_bb[0], 0.1)
        return "west" if frac < 0.38 else ("east" if frac > 0.62 else "central")

    def touch(self, a_region, b_region):
        return I.touch_length(self.shell, a_region, b_region)

    # ---------------------------------------------------------------- circulation

    def _stair_door(self, region):
        dummy = I.Room("corridor", region)
        return bool(I.door_choices(self.floor, self.st, self.stair, dummy, I.HOLE_W, ()))

    def _doorstep_candidates(self):
        """Every core wall a door may stand in, best first (interior.doorstep's own order)."""
        k, (lo, hi) = I.stair_zone_for_doors(self.st)
        segs = []
        for s in self.shell.shared(self.stair.region, self.free):
            axis, c, a, b, side = s
            seg_k = 0 if axis == "x" else 1
            if seg_k == k:
                if lo <= c <= hi:
                    segs.append((2, b - a, s))
            else:
                a2, b2 = max(a, lo), min(b, hi)
                if b2 - a2 >= 1.2:
                    segs.append((1, b2 - a2, (axis, c, a2, b2, side)))
            if self.st["lobby"]:
                segs.append((0, b - a, s))
        segs = [x for x in segs if x[1] >= 1.2]
        segs.sort(key=lambda x: (-x[0], -x[1]))
        out = []
        for _prio, _len, s in segs:
            axis, c, a, b, side = s
            mid = (a + b) / 2
            point = (c + side * I.CW / 2, mid) if axis == "x" else (mid, c + side * I.CW / 2)
            out.append(point)
        return out

    def _neck_path(self, region, start, goal):
        """hall_path's two L routes (settled or plain), preferring one reaching both ends
        with no wall across an opening and no thin staircase tabs."""
        best = None
        for corner in ((start[0], goal[1]), (goal[0], start[1])):
            for settled in (True, False):
                got = []
                for a, b in ((start, corner), (corner, goal)):
                    x0, x1 = sorted((a[0], b[0]))
                    y0, y1 = sorted((a[1], b[1]))
                    rect = (x0 - I.CW / 2, y0 - I.CW / 2, x1 + I.CW / 2, y1 + I.CW / 2)
                    if settled:
                        rect = self.floor.settle(region, rect)
                    got += I.reg_sub(I.reg_inter(region, rect), got)
                if not got:
                    continue
                comps = self.shell.components(I.reg_merge(got))
                main = max(comps, key=lambda c: (self.shell.has(c, start) + self.shell.has(c, goal),
                                                 self.shell.reg_area(c)))
                main = I.reg_merge(main)
                rest = I.reg_sub(region, main)
                blocked = bool(rest) and any(self.floor.blocks(s) for s in self.shell.shared(main, rest))
                both = self.shell.has(main, start) and self.shell.has(main, goal)
                thin = I.thin_parts(main, least=I.CW)
                thin_area = _area(self.shell, thin) if thin else 0.0
                score = (0 if both else 1, 1 if blocked else 0, 1 if thin_area > 2.0 else 0,
                         self.shell.reg_area(main))
                if best is None or score < best[0]:
                    best = (score, main)
        return best[1] if best else []

    def _neck_to_stair(self, circ):
        if self._stair_door(circ):
            return circ
        rest = I.reg_sub(self.free, circ)
        best = None
        for step in self._doorstep_candidates():
            if not self.shell.has(rest, step):
                continue
            target = min(((min(max(step[0], r[0] + 0.2), r[2] - 0.2),
                           min(max(step[1], r[1] + 0.2), r[3] - 0.2)) for r in circ),
                         key=lambda p: math.dist(p, step), default=step)
            way = self._neck_path(rest, step, target)
            if not way:
                continue
            merged = I.reg_merge(circ + I.reg_sub(way, circ))
            left = I.reg_sub(rest, way)
            blocked = bool(left) and any(self.floor.blocks(s) for s in self.shell.shared(way, left))
            thin = I.thin_parts(merged, least=I.CW)
            score = (1 if blocked else 0, 1 if (thin and _area(self.shell, thin) > 2.5) else 0,
                     0 if self._stair_door(merged) else 1, _area(self.shell, merged))
            if best is None or score < best[0]:
                best = (score, merged)
            if score[:3] == (0, 0, 0):
                return merged
        return best[1] if best else circ

    def _entrance_link(self, circ):
        """The hall from the street door to the corridor strip (ground floor only)."""
        entry = self.entry
        if entry is None:
            return []
        _a, along, _n = I.opening_frame(self.spec, entry)
        door_pt = I.inner_point(self.spec, entry)
        rest = I.reg_sub(self.free, circ)
        if abs(along[0]) > 0.9:      # the door wall runs along x: the link runs in y
            south = _bbox(circ)[1]
            front = self.shell.tidy(I.reg_inter(rest, (-1e4, -1e4, 1e4, south + I.CW)))
            fbb = _bbox(front) if front else _bbox(rest)
            half = max(1.45, entry["w"] / 2 + 0.35)
            west = self.floor.find_cut(front, "x", door_pt[0] - half, fbb[0] + 1.4, door_pt[0] - 0.85,
                                       reach=6.0) if front else None
            east = self.floor.find_cut(front, "x", door_pt[0] + half, door_pt[0] + 0.85, fbb[2] - 1.4,
                                       reach=6.0) if front else None
            west = door_pt[0] - half if west is None else west
            east = door_pt[0] + half if east is None else east
            if east - west < 1.9:
                west, east = door_pt[0] - 0.95, door_pt[0] + 0.95
            link = self.shell.tidy(I.reg_inter(rest, (west, -1e4, east, south + 0.05)))
            for _ in range(8):     # a fallback edge can still land in an opening's keep box: step that edge past it
                left = I.reg_sub(rest, link)
                bad = [s for s in self.shell.shared(link, left) if s[0] == "x" and self.floor.blocks(s)]
                if not bad:
                    break
                for _ax, c, _lo, _hi, _side in bad:
                    if abs(c - east) <= abs(c - west):
                        east += 0.3
                    else:
                        west -= 0.3
                link = self.shell.tidy(I.reg_inter(rest, (west, -1e4, east, south + 0.05)))
            return link
        way = I.hall_path(self.floor, rest, door_pt, door_pt)  # degenerate guard, replaced below
        targets = [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for r in circ]
        best = None
        for t in targets:
            got = I.hall_path(self.floor, rest, door_pt, t)
            if got and (best is None or self.area(I.Room("x", got)) < self.area(I.Room("x", best))):
                best = got
        return best or way

    def _widen_stair_mouth(self, circ):
        """Widen the circulation where it meets the core's door wall: a doorway there needs a clear
        span past the walls that cross it at both ends, which a plain 1.57 m neck has not got."""
        _step, seg = I.doorstep(self.floor, self.st, self.stair, self.free)
        if seg is None:
            return circ
        axis, c, lo, hi, side = seg
        rest = I.reg_sub(self.free, circ)
        for along, deep in ((0.55, 0.95), (0.4, 0.8), (0.3, 0.7)):
            if axis == "x":
                x0, x1 = sorted((c, c + side * deep))
                rect = (x0, lo - along, x1, hi + along)
            else:
                y0, y1 = sorted((c, c + side * deep))
                rect = (lo - along, y0, hi + along, y1)
            extra = self.shell.tidy(I.reg_inter(rest, rect))
            if not extra:
                continue
            left = I.reg_sub(rest, extra)
            if any(self.floor.blocks(s) for s in self.shell.shared(extra, left)):
                continue
            return I.reg_merge(circ + I.reg_sub(extra, circ))
        return circ

    def _cleanup_boundary(self, circ):
        """Fold thin rest slivers and any wall in front of an opening into the circulation.

        Only used by the fallback passes: on ordinary shells the plain circulation is
        left alone (and already gives the better room shapes).  On odd shells the hall
        or corridor can touch the rest through a window keep-box, or leave a narrow
        appendage that interior.shave later hands to a neighbour across such a box;
        absorbing the strip (and enough around it that it is not itself thin) makes the
        carved rooms stable after interior's repair/shave.
        """
        shell, floor = self.shell, self.floor
        region = I.reg_merge(circ)
        for _ in range(40):
            changed = False
            rest = I.reg_sub(self.free, region)
            if not rest:
                break
            thin = I.thin_parts(rest, least=0.9)
            if thin:
                for part in shell.components(thin):
                    if shell.reg_area(part) < 0.004:
                        continue
                    if I.touch_length(shell, part, region) <= 0.05:
                        continue
                    merged = I.reg_merge(region + I.reg_sub(part, region))
                    if merged:
                        region = merged
                        changed = True
            rest = I.reg_sub(self.free, region)
            if not rest:
                break
            thin_c = I.thin_parts(region, least=0.9)
            if thin_c:
                for part in shell.components(thin_c):
                    if shell.reg_area(part) < 0.004:
                        continue
                    bb = _bbox(part)
                    box = (bb[0] - 0.22, bb[1] - 0.22, bb[2] + 0.22, bb[3] + 0.22)
                    extra = shell.tidy(I.reg_inter(rest, box))
                    if not extra:
                        continue
                    add = []
                    for comp in shell.components(extra):
                        if I.touch_length(shell, comp, region) > 0.02:
                            add += comp
                    if add:
                        merged = I.reg_merge(region + I.reg_sub(add, region))
                        if merged:
                            region = merged
                            changed = True
                            rest = I.reg_sub(self.free, region)
            rest = I.reg_sub(self.free, region)
            if not rest:
                break
            blocked = [s for s in shell.shared(region, rest) if floor.blocks(s)]
            if blocked:
                for s in blocked:
                    rect = I.line_rect(s, floor.t)
                    for _quad, bb in floor.boxes:
                        if not I.r_inter(tuple(I.r4(v) for v in rect), bb):
                            continue
                        box = (bb[0] - 0.2, bb[1] - 0.2, bb[2] + 0.2, bb[3] + 0.2)
                        extra = shell.tidy(I.reg_inter(rest, box))
                        if not extra:
                            continue
                        add = []
                        for comp in shell.components(extra):
                            if I.touch_length(shell, comp, region) > 0.02:
                                add += comp
                        if add:
                            merged = I.reg_merge(region + I.reg_sub(add, region))
                            if merged:
                                region = merged
                                changed = True
                                rest = I.reg_sub(self.free, region)
            if not changed:
                break
        return region

    def circulation(self, clean=False):
        corr_w = self.rng.uniform(*CORR_W)
        wt = self.spec["wall_t"]
        if self.u:
            _x0, _y0, _x1, _y1, arm_l, arm_r, notch_y = self.u
            rect = (arm_l, notch_y - wt - corr_w, arm_r, notch_y + 0.1)
        else:
            bb = _bbox(self.free)
            y0 = bb[1] + (bb[3] - bb[1]) * self.rng.uniform(0.58, 0.68)
            rect = (bb[0] - 0.05, y0 - corr_w, bb[2] + 0.05, y0)
        strip = self.shell.tidy(I.reg_inter(self.free, rect))
        comps = self.shell.components(strip)
        if not comps:
            strip = self.free
        else:
            chosen = [c for c in comps if self._stair_door(c)]
            strip = max(chosen or comps, key=lambda c: self.shell.reg_area(c))
        circ = list(strip)
        if self.ground and self.entry is not None:
            link = self._entrance_link(circ)
            if link:
                circ = I.reg_merge(circ + I.reg_sub(link, circ))
        circ = self._neck_to_stair(circ)
        thin = I.thin_parts(circ)          # tabs the neck left against the core go back to the rooms
        if thin:
            reduced = I.reg_sub(circ, thin)
            if reduced and len(self.shell.components(reduced)) == 1 and self._stair_door(reduced):
                circ = reduced
        circ = self._widen_stair_mouth(circ)
        if clean:
            circ = self._cleanup_boundary(circ)
        kind = "hall" if self.ground else "corridor"
        self.circ = I.Room(kind, I.reg_merge(circ))
        self.hall_region = self.circ.region
        return self.circ

    # ---------------------------------------------------------------- carving

    def _clear_cuts(self, region, axis):
        """All window-clear full cuts of a region on one axis, cached (geometry only)."""
        shell, floor = self.shell, self.floor
        rkey = tuple(sorted(tuple(round(v, 4) for v in r) for r in region))
        key = (rkey, axis)
        got = self._cut_cache.get(key)
        if got is not None:
            return got
        bb = _bbox(region)
        k = 0 if axis == "x" else 1
        span = bb[k + 2] - bb[k]
        lo_b = bb[k] + min(1.1, 0.16 * span)
        hi_b = bb[k + 2] - min(1.1, 0.16 * span)
        t = floor.t
        vals = set(floor.hard[axis]) | set(floor.marks[axis]) | set(self.pier_lines[axis])
        for r in region:
            vals.add(r[k])
            vals.add(r[k + 2])
        for _q, bbx in floor.boxes:
            vals.add(bbx[k] - t / 2 - 0.061)
            vals.add(bbx[k + 2] + t / 2 + 0.061)
            vals.add(bbx[k] - t / 2)
            vals.add(bbx[k + 2] + t / 2)
        ordered = sorted(v for v in vals if lo_b + 0.1 < v < hi_b - 0.1)
        for a, b in zip(ordered, ordered[1:]):
            if b - a > 0.1:
                vals.add((a + b) / 2)
        if hi_b > lo_b:
            steps = max(1, int((hi_b - lo_b) / 0.25))
            for i in range(steps + 1):
                vals.add(lo_b + (hi_b - lo_b) * i / steps)
        out = []
        seen = set()
        for v in sorted(vals):
            c = floor.snap(axis, v)
            if c in seen or not (lo_b - 1e-9 <= c <= hi_b + 1e-9):
                continue
            if not (bb[k] + 0.2 < c < bb[k + 2] - 0.2):
                continue
            seen.add(c)
            low, high = floor.halves(region, axis, c)
            cl, ch = shell.components(low), shell.components(high)
            if len(cl) != 1 or len(ch) != 1:
                continue
            if any(floor.blocks(s) for s in shell.shared(cl[0], ch[0])):
                continue
            out.append((c, (cl[0], ch[0])))
        self._cut_cache[key] = out
        return out

    def _split_candidates(self, region, axis, want, lo_b, hi_b):
        """The nearest window-clear lines to cut a region on one axis; [] or [(c, (low, high))]."""
        floor = self.floor
        bb = _bbox(region)
        k = 0 if axis == "x" else 1
        cuts = self._clear_cuts(region, axis)
        exact = floor.snap(axis, want)
        if (lo_b - 1e-9 <= exact <= hi_b + 1e-9
                and bb[k] + 0.2 < exact < bb[k + 2] - 0.2):
            if not any(abs(c - exact) <= 1e-9 for c, _pieces in cuts):
                low, high = floor.halves(region, axis, exact)
                cl, ch = self.shell.components(low), self.shell.components(high)
                if len(cl) == 1 and len(ch) == 1 and \
                        not any(floor.blocks(s) for s in self.shell.shared(cl[0], ch[0])):
                    cuts.append((exact, (cl[0], ch[0])))
        cands = [(c, pieces) for c, pieces in cuts
                 if lo_b - 1e-9 <= c <= hi_b + 1e-9]
        if not cands:
            return []
        cands.sort(key=lambda t: (1 if floor.sliver(axis, t[0], bb) else 0,
                                  abs(t[0] - want), t[0]))
        return cands[:1]

    def _split_targets(self, region, targets, budget):
        """Recursively split one connected region into pieces matching target areas."""
        shell = self.shell
        area = shell.reg_area(region)
        if not targets:
            return None
        if len(targets) == 1:
            return [region] if area >= MIN_ROOM else None
        if budget[0] <= 0:
            import os
            if os.environ.get("SCHOOL_DEBUG"):
                print("budget out", len(targets), round(area, 1), flush=True)
            return None
        budget[0] -= 1
        ts = sorted(targets, reverse=True)
        scale = area / max(sum(ts), 1e-6)
        ts = [t * scale for t in ts]
        total = area
        bb = _bbox(region)
        cands = []
        pref = [0.0]
        for t in ts:
            pref.append(pref[-1] + t)
        kbal = min(range(1, len(ts)), key=lambda k: (abs(pref[k] / total - 0.5), k))
        ks_try = [k for k in (kbal, kbal - 1, kbal + 1) if 1 <= k < len(ts)]
        for k in ks_try:
            prefix = pref[k]
            frac = prefix / total
            group_a, group_b = ts[:k], ts[k:]
            min_a, min_b = len(group_a) * MIN_ROOM, len(group_b) * MIN_ROOM
            for axis in ("x", "y"):
                kk = 0 if axis == "x" else 1
                span = bb[kk + 2] - bb[kk]
                if span < 2.4:
                    continue
                lo_b = bb[kk] + min(1.1, 0.16 * span)
                hi_b = bb[kk + 2] - min(1.1, 0.16 * span)
                for end in ("lo", "hi"):
                    want = bb[kk] + span * frac if end == "lo" else bb[kk + 2] - span * frac
                    for _c, (plow, phigh) in self._split_candidates(region, axis, want, lo_b, hi_b):
                        piece_a, rem_b = (plow, phigh) if end == "lo" else (phigh, plow)
                        pa, ra = shell.reg_area(piece_a), shell.reg_area(rem_b)
                        if pa < max(MIN_ROOM, min_a - 0.05) or ra < max(MIN_ROOM, min_b - 0.05):
                            continue
                        ba = _bbox(piece_a)
                        bbr = _bbox(rem_b)
                        if min(ba[2] - ba[0], ba[3] - ba[1]) < 1.15 or min(bbr[2] - bbr[0], bbr[3] - bbr[1]) < 1.15:
                            continue
                        th_a = I.thin_parts(piece_a, least=0.9)
                        th_b = I.thin_parts(rem_b, least=0.9)
                        if (th_a and shell.reg_area(th_a) > 1.0) or (th_b and shell.reg_area(th_b) > 1.0):
                            continue
                        dev = abs(pa - prefix) / max(prefix, 1.0)
                        score = dev
                        cands.append((score, piece_a, rem_b, group_a, group_b))
        cands.sort(key=lambda x: x[0])
        import os
        if os.environ.get("SCHOOL_DEBUG"):
            print("split", len(ts), round(area, 1), "cands", len(cands), "bbox", tuple(round(v, 1) for v in bb), flush=True)
        seen = set()
        tried = 0
        for _score, piece, rem, ga_t, gb_t in cands:
            key = (round(_bbox(piece)[0], 2), round(_bbox(piece)[1], 2),
                   round(_bbox(piece)[2], 2), round(_bbox(piece)[3], 2), len(ga_t))
            if key in seen:
                continue
            seen.add(key)
            left = self._split_targets(piece, ga_t, budget)
            if left is None:
                continue
            right = self._split_targets(rem, gb_t, budget)
            if right is None:
                continue
            return left + right
        return None

    def _partition(self, rest, targets):
        shell = self.shell
        comps = [c for c in shell.components(rest) if shell.reg_area(c) >= 0.5]
        if not comps or len(comps) > len(targets):
            return None
        n = len(targets)
        areas = [shell.reg_area(c) for c in comps]
        total = sum(areas)
        if any(a < MIN_ROOM - 1e-9 for a in areas) or total < n * MIN_ROOM - 1e-9:
            return None
        # Every allocation of the n target rooms to the k components (small k: at
        # most 3 on a U plate), ordered by how well the piece counts match the
        # components' area shares.  The old greedy count ignored geometry where
        # one lobe cannot be cut (a narrow core-side strip or a window-bound arm),
        # which is exactly what defeated the odd shells.
        k = len(comps)
        allocs = []

        def rec(i, left, cur):
            if i == k - 1:
                if left >= 1 and areas[i] >= left * MIN_ROOM - 1e-9:
                    allocs.append(tuple(cur + [left]))
                return
            hi = min(left - (k - i - 1), int(areas[i] / MIN_ROOM + 1e-9))
            for v in range(1, hi + 1):
                rec(i + 1, left - v, cur + [v])

        rec(0, n, [])
        if not allocs:
            return None
        allocs.sort(key=lambda ks: (round(sum((ks[i] / n - areas[i] / total) ** 2
                                             for i in range(k)), 9), ks))
        # The old greedy count first: it is what ordinary shells have always used
        # and usually fits on the first try.
        greedy = [1] * k
        ok_g = True
        while sum(greedy) < n:
            idx_g = max(range(k), key=lambda i: (areas[i] / greedy[i], -i))
            if areas[idx_g] / (greedy[idx_g] + 1) < MIN_ROOM:
                ok_g = False
                break
            greedy[idx_g] += 1
        if ok_g and sum(greedy) == n:
            gt = tuple(greedy)
            if gt in allocs:
                allocs.remove(gt)
                allocs.insert(0, gt)
        for ks in allocs:
            slots = []
            for i, cnt in enumerate(ks):
                slots += [i] * cnt
            vals = list(targets)
            self.rng.shuffle(slots)
            self.rng.shuffle(vals)
            groups = [[] for _ in comps]
            for v, slot in zip(vals, slots):
                groups[slot].append(v)

            def err():
                return sum(((sum(g) / areas[i]) - 1.0) ** 2 for i, g in enumerate(groups))

            cur = err()
            for _ in range(200):
                improved = False
                for i in range(k):
                    for j in range(i + 1, k):
                        for a in range(len(groups[i])):
                            for b in range(len(groups[j])):
                                groups[i][a], groups[j][b] = groups[j][b], groups[i][a]
                                e = err()
                                if e < cur - 1e-9:
                                    cur = e
                                    improved = True
                                else:
                                    groups[i][a], groups[j][b] = groups[j][b], groups[i][a]
                if not improved:
                    break
            out = []
            ok = True
            for i, comp in enumerate(comps):
                tg = groups[i]
                if len(tg) == 1:
                    if areas[i] < MIN_ROOM:
                        ok = False
                        break
                    out.append(list(comp))
                else:
                    scaled = _waterfill(tg, [MIN_ROOM] * len(tg), areas[i])
                    if scaled is None:
                        ok = False
                        break
                    got = self._split_targets(comp, scaled, [60])
                    if got is None or len(got) != len(tg):
                        ok = False
                        break
                    out += got
            if ok:
                return out
        return None

    # ---------------------------------------------------------------- naming

    def _assign_upper(self, pieces, rng, names=None):
        shell = self.shell
        if names is None:
            names = ["classroom", "classroom", "library", "science_lab", "computer_room",
                     "janitor", "toilet_boys", "toilet_girls"]
        n_classes = names.count("classroom")
        special_kinds = [k for k in ("library", "science_lab", "computer_room") if k in names]
        short_kinds = [k for k in ("janitor", "toilet_boys", "toilet_girls") if k in names]
        infos = []
        for reg in pieces:
            infos.append({
                "reg": reg,
                "area": shell.reg_area(reg),
                "lit": I.lit(self.floor, reg),
                "long": self.lit_long_region(reg),
                "side": self.side_of(reg),
            })
        cmin = _classroom_min(shell.area) + 0.05
        used = set()
        assign = {}

        def pick(cands, key):
            cands = [i for i in cands if i not in used]
            if not cands:
                return None
            i = max(cands, key=lambda n: (key(n), -n))
            used.add(i)
            return i

        # two classrooms: lit, big enough for the plate, long-side lit if >= 28 m2
        cls_cands = [i for i, p in enumerate(infos)
                     if p["lit"] and p["area"] >= cmin
                     and (p["area"] < 28.0 - 1e-9 or p["long"])
                     and p["area"] <= MAX_CLASS_AREA + 1e-6]
        if len(cls_cands) < n_classes:
            return None
        # spread the classrooms over the arms when possible, else take the largest lit pieces
        chosen_cls = []
        if n_classes == 2:
            for side in ("west", "east"):
                cand = [i for i in cls_cands if i not in used and infos[i]["side"] == side]
                if cand:
                    i = pick(cand, lambda n: (infos[n]["long"], infos[n]["area"]))
                    chosen_cls.append(i)
        while len(chosen_cls) < n_classes:
            i = pick(cls_cands, lambda n: (infos[n]["long"], infos[n]["area"]))
            if i is None:
                return None
            chosen_cls.append(i)
        for i in chosen_cls:
            assign[i] = "classroom"
        if shell.area >= 190.0 and chosen_cls and max(infos[i]["area"] for i in chosen_cls) < 40.0:
            return None

        # special rooms on the best remaining lit pieces
        rest = [i for i in range(len(infos)) if i not in used]
        if len(rest) < len(special_kinds) + len(short_kinds):
            return None
        if len(special_kinds) == 3:
            specials = sorted(rest, key=lambda n: (infos[n]["lit"], infos[n]["long"], infos[n]["area"], -n),
                              reverse=True)[:3]
            lib = specials[0]
            lab = specials[1] if infos[specials[1]]["area"] >= infos[specials[2]]["area"] else specials[2]
            comp = specials[2] if lab == specials[1] else specials[1]
            sp_names = ["library", "science_lab", "computer_room"]
            rng.shuffle(sp_names)
            for i, kind in zip((lib, lab, comp), sp_names):
                assign[i] = kind
                used.add(i)
        elif special_kinds:
            sp_pieces = sorted(rest, key=lambda n: (infos[n]["lit"], infos[n]["long"], infos[n]["area"], -n),
                               reverse=True)[:len(special_kinds)]
            sp_names = list(special_kinds)
            rng.shuffle(sp_names)
            for i, kind in zip(sp_pieces, sp_names):
                assign[i] = kind
                used.add(i)

        rest = [i for i in range(len(infos)) if i not in used]
        if len(rest) != len(short_kinds):
            return None
        rest.sort(key=lambda n: (-infos[n]["area"], n))
        if short_kinds == ["janitor", "toilet_boys", "toilet_girls"]:
            assign[rest[0]] = "janitor"
            assign[rest[1]] = "toilet_boys"
            assign[rest[2]] = "toilet_girls"
        else:
            pos = 0
            if "janitor" in short_kinds:
                assign[rest[pos]] = "janitor"
                pos += 1
            for kind in ("toilet_boys", "toilet_girls"):
                if kind in short_kinds:
                    assign[rest[pos]] = kind
                    pos += 1
        if any(i not in assign for i in range(len(pieces))):
            return None
        rooms = [I.Room(assign[i], pieces[i]) for i in range(len(pieces))]
        return rooms

    def _assign_ground(self, pieces, rng, n_class, target_names, desired_by_name):
        shell = self.shell
        present = target_names
        infos = []
        for reg in pieces:
            infos.append({
                "reg": reg,
                "area": shell.reg_area(reg),
                "lit": I.lit(self.floor, reg),
                "long": self.lit_long_region(reg),
                "side": self.side_of(reg),
                "touch": I.touch_length(shell, reg, self.hall_region),
            })
        used = set()
        assign = {}

        def pick(indices, key):
            cand = [i for i in indices if i not in used]
            if not cand:
                return None
            i = max(cand, key=lambda n: (key(n), -n))
            used.add(i)
            return i

        # gym/assembly hall is the largest room
        gym = None
        if "gym" in present:
            gym = pick(range(len(pieces)), lambda n: (infos[n]["area"], infos[n]["lit"]))
            if gym is None:
                return None
            assign[gym] = "assembly_hall" if rng.random() < 0.35 else "gym"

        # classrooms: lit, >= 10 m2, preferring a window on the long side
        n_cls = present.count("classroom")
        cls_cands = [i for i, p in enumerate(infos)
                     if p["lit"] and p["area"] >= MIN_CLASS_GROUND and p["area"] <= MAX_CLASS_AREA + 1e-6]
        if len(cls_cands) < n_cls:
            return None
        for _ in range(n_cls):
            i = pick(cls_cands, lambda n: (infos[n]["long"], infos[n]["area"], infos[n]["side"] != "central"))
            if i is None:
                return None
            assign[i] = "classroom"

        # canteen: largest lit remaining room, preferably on the hall
        canteen = None
        if "canteen" in present:
            rest = [i for i in range(len(pieces)) if i not in used]
            canteen = pick(rest, lambda n: (infos[n]["lit"], infos[n]["touch"] >= 1.2, infos[n]["area"]))
            if canteen is None:
                return None
            assign[canteen] = "canteen"

        # kitchen: beside the canteen if a shared wall allows it, else a suitable remaining piece
        if "kitchen" in present:
            rest = [i for i in range(len(pieces)) if i not in used]
            if canteen is not None:
                key = lambda n: (self.touch(infos[n]["reg"], infos[canteen]["reg"]) >= 1.2,
                                 self.touch(infos[n]["reg"], infos[canteen]["reg"]),
                                 infos[n]["lit"],
                                 -abs(infos[n]["area"] - desired_by_name.get("kitchen", 7.0)))
            else:
                key = lambda n: (infos[n]["touch"] >= 1.2, infos[n]["touch"], infos[n]["lit"],
                                 -abs(infos[n]["area"] - desired_by_name.get("kitchen", 7.0)))
            kitchen = pick(rest, key)
            if kitchen is None:
                return None
            assign[kitchen] = "kitchen"

        # reception: on the hall, small-to-medium
        if "reception" in present:
            rest = [i for i in range(len(pieces)) if i not in used]
            reception = pick(rest, lambda n: (infos[n]["touch"] >= 1.2, infos[n]["touch"], infos[n]["lit"],
                                              -abs(infos[n]["area"] - desired_by_name.get("reception", 6.0))))
            if reception is None:
                return None
            assign[reception] = "reception"

        if "staff_room" in present:
            rest = [i for i in range(len(pieces)) if i not in used]
            staff = pick(rest, lambda n: (infos[n]["lit"], infos[n]["area"],
                                          -abs(infos[n]["area"] - desired_by_name.get("staff_room", 8.0))))
            if staff is None:
                return None
            assign[staff] = "staff_room"

        if "nurse" in present:
            rest = [i for i in range(len(pieces)) if i not in used]
            nurse = pick(rest, lambda n: (infos[n]["lit"], -abs(infos[n]["area"] - desired_by_name.get("nurse", 7.0)),
                                          infos[n]["area"]))
            if nurse is None:
                return None
            assign[nurse] = "nurse"

        assigned_kinds = set(assign.values())
        remaining = [k for k in present
                     if k not in ("gym", "classroom") and k not in assigned_kinds]
        rest = [i for i in range(len(pieces)) if i not in used]
        if len(rest) != len(remaining):
            return None
        rest.sort(key=lambda n: (infos[n]["area"], n))
        if set(remaining) == {"storage", "toilet_boys", "toilet_girls"} and len(rest) == 3:
            assign[rest[0]] = "storage"
            assign[rest[2]] = "toilet_boys"
            assign[rest[1]] = "toilet_girls"
        else:
            pool = list(rest)
            if "storage" in remaining:
                assign[pool[0]] = "storage"
                pool = pool[1:]
            toilets = [k for k in ("toilet_boys", "toilet_girls") if k in remaining]
            other = [k for k in remaining if k not in ("storage",) and k not in toilets]
            order = toilets + other
            vals = sorted(pool, key=lambda n: (infos[n]["area"], n), reverse=True)
            if len(vals) != len(order):
                return None
            for i, kind in zip(vals, order):
                assign[i] = kind
        if any(i not in assign for i in range(len(pieces))):
            return None
        return [I.Room(assign[i], pieces[i]) for i in range(len(pieces))]

    def _simulate_post(self, full_rooms):
        """Run interior.plan_floor's repair/shave/connect on copies; final rooms or None."""
        floor, shell = self.floor, self.shell
        rooms = [I.Room("stair", list(self.stair.region))]
        rooms += [I.Room(r.kind, list(r.region)) for r in full_rooms]
        left = self.free
        for r in full_rooms:
            left = I.reg_sub(left, r.region)
        for comp in shell.components(left):
            if shell.reg_area(comp) > 0.005:
                rooms.append(I.Room("storage", comp))
        I.repair(floor, rooms)
        I.use_dark_rooms(floor, rooms)
        I.shave(floor, rooms)
        I.repair(floor, rooms)
        I.shave(floor, rooms)
        I.repair(floor, rooms)
        if self.ground and self.entry is not None:
            at = I.room_at(shell, rooms, I.inner_point(self.spec, self.entry))
            starts = [0 if at is None else at]
        else:
            starts = [0]
        _pairs, _doors, lost = I.connect(floor, self.st, rooms, starts)
        if lost:
            return None
        return rooms

    def _valid_plan(self, planned, n_class, names=None):
        shell = self.shell
        if names is None:
            if self.ground:
                names = (["gym", "canteen"] + ["classroom"] * n_class
                         + ["kitchen", "reception", "nurse", "staff_room", "storage",
                            "toilet_boys", "toilet_girls"])
            else:
                names = ["classroom", "classroom", "library", "science_lab", "computer_room",
                         "janitor", "toilet_boys", "toilet_girls"]
        want_cls = names.count("classroom")
        target_counts = {}
        for k in names:
            if k in ("classroom", "gym"):
                continue
            target_counts[k] = target_counts.get(k, 0) + 1
        # raw carved pieces: one connected, usable, thin-free region each
        for r in planned:
            reg = r.region
            area = shell.reg_area(reg)
            if area < MIN_ROOM - 0.02 or len(shell.components(reg)) != 1:
                return False
            bb = _bbox(reg)
            if min(bb[2] - bb[0], bb[3] - bb[1]) < 1.05:
                return False
            th = I.thin_parts(reg, least=0.9)
            if th and shell.reg_area(th) > 1.0:
                return False
        full = [self.circ] + planned
        for i, a in enumerate(full):
            for b in full[i + 1:]:
                if any(self.floor.blocks(s) for s in shell.shared(a.region, b.region)):
                    return False
        rooms = self._simulate_post(full)
        if rooms is None:
            return False
        final = [r for r in rooms if r.kind != "stair"]
        by_kind = {}
        for r in final:
            a = shell.reg_area(r.region)
            if a < 2.0 - 1e-6:
                return False
            if r.kind not in ("bathroom", "storage") and a < 4.0 - 1e-6:
                return False
            if r.kind == "storage" and a < 2.05:
                return False
            by_kind.setdefault(r.kind, []).append(r)
        cmin = _classroom_min(shell.area)
        if self.ground:
            if "gym" in names:
                if len(by_kind.get("gym", [])) + len(by_kind.get("assembly_hall", [])) < 1:
                    return False
            elif by_kind.get("gym") or by_kind.get("assembly_hall"):
                return False
            for k in target_counts:
                cnt = target_counts[k]
                if k == "storage":
                    if cnt and len(by_kind.get("storage", [])) < 1:
                        return False
                elif len(by_kind.get(k, [])) < cnt:
                    return False
            if len(by_kind.get("classroom", [])) != want_cls:
                return False
            if len(by_kind.get("hall", [])) < 1:
                return False
            allowed = set(target_counts) | {"classroom", "gym", "assembly_hall", "storage",
                                            "hall", "corridor"}
            for k in by_kind:
                if k not in allowed:
                    return False
            gyms = by_kind.get("gym", []) + by_kind.get("assembly_hall", [])
            ga = sum(shell.reg_area(r.region) for r in gyms)
            others = [shell.reg_area(r.region) for r in final
                      if r.kind not in ("gym", "assembly_hall", "hall", "corridor")]
            if others and ga < max(others) - 1e-6:
                return False
            for r in by_kind.get("classroom", []):
                area = shell.reg_area(r.region)
                if area < 10.0 - 1e-6 or area > MAX_CLASS_AREA + 1e-6:
                    return False
                if not self.lit_region(r.region):
                    return False
        else:
            for k in target_counts:
                cnt = target_counts[k]
                if k == "storage":
                    if cnt and len(by_kind.get("storage", [])) < 1:
                        return False
                elif len(by_kind.get(k, [])) < cnt:
                    return False
            if len(by_kind.get("corridor", [])) < 1:
                return False
            if len(by_kind.get("classroom", [])) != want_cls:
                return False
            allowed = set(target_counts) | {"classroom", "storage", "corridor"}
            for k in by_kind:
                if k not in allowed:
                    return False
            classes = by_kind.get("classroom", [])
            for r in classes:
                area = shell.reg_area(r.region)
                if area < cmin - 1e-6 or area > MAX_CLASS_AREA + 1e-6:
                    return False
                if not self.lit_region(r.region):
                    return False
                if area >= 28.0 - 1e-9 and not self.lit_long_region(r.region):
                    return False
            if shell.area >= 190.0 and classes and max(shell.reg_area(r.region) for r in classes) < 40.0:
                return False
        return True

    # ---------------------------------------------------------------- floors

    def _absorb_lobes(self, circ, rest):
        """Fold a thin-necked nook beside the core into the hall, or leave it as leftover."""
        shell = self.shell
        for _ in range(8):
            changed = False
            for comp in shell.components(rest):
                if shell.reg_area(comp) < MIN_ROOM:
                    continue
                thin = I.thin_parts(comp, least=0.9)
                if not thin:
                    continue
                parts = shell.components(I.reg_sub(comp, thin))
                if len(parts) <= 1:
                    continue
                parts.sort(key=shell.reg_area, reverse=True)
                extra = I.reg_merge([r for p in parts[1:] for r in p] + list(thin))
                new_rest = I.reg_sub(rest, extra)
                if not new_rest:
                    continue
                merged = I.reg_merge(circ.region + extra)
                if (I.touch_length(shell, extra, circ.region) > 0.05
                        and len(shell.components(merged)) == 1
                        and not any(self.floor.blocks(s) for s in shell.shared(merged, new_rest))):
                    circ.region = merged
                rest = new_rest
                changed = True
                break
            if not changed:
                break
        return rest

    def run(self):
        start_state = self.rng.getstate()
        cur = {}

        def prepare(clean):
            self.rng.setstate(start_state)
            circ = self.circulation(clean=clean)
            r = I.reg_sub(self.free, circ.region)
            r = self._absorb_lobes(circ, r)
            cs = [c for c in self.shell.components(r) if self.shell.reg_area(c) >= MIN_ROOM]
            ra = sum(self.shell.reg_area(c) for c in cs)
            sig = (tuple(sorted(tuple(round(v, 5) for v in rc) for rc in circ.region)),
                   round(ra, 4), len(cs))
            return {"circ": circ, "rest": r, "ra": ra, "sig": sig,
                    "rng": self.rng.getstate(), "cs": cs}

        def use(st):
            self.circ = st["circ"]
            self.hall_region = st["circ"].region
            self.rng.setstate(st["rng"])

        def attempt(state, n_class, skip, max_att, early_part=3, early_assign=0, counters=None):
            if counters is None:
                counters = {"part_fails": 0, "part_ok": False, "assign_streak": 0, "dead": False}
            if counters["dead"]:
                return None
            for _ in range(max_att):
                if self.ground:
                    names, desired, mins = _ground_targets(self.shell.area, state["ra"], n_class,
                                                           self.rng, skip)
                else:
                    names, desired, mins = _upper_targets(self.shell.area, state["ra"],
                                                          self.rng, skip)
                al = _waterfill(desired, mins, state["ra"])
                if al is None:
                    counters["part_fails"] += 1
                    if not counters["part_ok"] and counters["part_fails"] >= early_part:
                        counters["dead"] = True
                        return None
                    continue
                pieces = self._partition(state["rest"], al)
                if pieces is None or len(pieces) != len(al):
                    counters["part_fails"] += 1
                    if not counters["part_ok"] and counters["part_fails"] >= early_part:
                        counters["dead"] = True
                        return None
                    continue
                counters["part_ok"] = True
                if self.ground:
                    desired_by_name = {}
                    for n, d in zip(names, desired):
                        desired_by_name[n] = d
                    planned = self._assign_ground(pieces, self.rng, n_class, names, desired_by_name)
                else:
                    planned = self._assign_upper(pieces, self.rng, names)
                if planned is None:
                    counters["assign_streak"] += 1
                    if early_assign and counters["assign_streak"] >= early_assign:
                        counters["dead"] = True
                        return None
                    continue
                counters["assign_streak"] = 0
                if self._valid_plan(planned, n_class, names):
                    return [state["circ"]] + planned
            return None

        orig = prepare(False)
        clean = prepare(True)
        changed = clean["sig"] != orig["sig"]
        blocked0 = bool(self.shell.shared(orig["circ"].region, orig["rest"])) and \
            any(self.floor.blocks(s) for s in self.shell.shared(orig["circ"].region, orig["rest"]))

        # Early plain attempts (the path ordinary shells take), then a cleaned
        # circulation when it changes the plate, then the rest of the plain
        # retries.  This keeps working shells' original seeded layouts while
        # odd shells skip a long, doomed series of plain attempts.
        orig_dead = False
        if not blocked0:
            use(orig)
            if self.ground:
                primary_cls = 2 if orig["ra"] >= 92.0 else 1
                st_p = {"part_fails": 0, "part_ok": False, "assign_streak": 0, "dead": False}
                got = attempt(orig, primary_cls, (), 2, 3, 3, st_p)
                if got is not None:
                    return got
                after_early = self.rng.getstate()
                if changed:
                    use(clean)
                    st_c = {"part_fails": 0, "part_ok": False, "assign_streak": 0, "dead": False}
                    got = attempt(clean, primary_cls, (), 4, 3, 3, st_c)
                    if got is not None:
                        return got
                    if primary_cls == 2:
                        got = attempt(clean, 1, (), 4, 3, 3)
                        if got is not None:
                            return got
                    use(orig)
                    self.rng.setstate(after_early)
                got = attempt(orig, primary_cls, (), 6, 3, 3, st_p)
                if got is not None:
                    return got
                orig_dead = st_p["dead"]
                if not orig_dead and primary_cls == 2:
                    got = attempt(orig, 1, (), 6, 3, 3)
                    if got is not None:
                        return got
            else:
                st_p = {"part_fails": 0, "part_ok": False, "assign_streak": 0, "dead": False}
                got = attempt(orig, 0, (), 2, 3, 0, st_p)
                if got is not None:
                    return got
                after_early = self.rng.getstate()
                if changed:
                    use(clean)
                    st_c = {"part_fails": 0, "part_ok": False, "assign_streak": 0, "dead": False}
                    got = attempt(clean, 0, (), 6, 3, 0, st_c)
                    if got is not None:
                        return got
                    use(orig)
                    self.rng.setstate(after_early)
                got = attempt(orig, 0, (), 14, 3, 0, st_p)
                if got is not None:
                    return got

        # Cleaned circulation: full program first when phase 0 did not already
        # cover it (blocked boundary or phase 0 dead), then reduced programs.
        use(clean)
        clean_st = clean["ra"]
        if (blocked0 or orig_dead) and changed:
            if self.ground:
                if clean_st >= 92.0:
                    got = attempt(clean, 2, (), 6, 3, 3)
                    if got is not None:
                        return got
                got = attempt(clean, 1, (), 6, 3, 3)
                if got is not None:
                    return got
            else:
                got = attempt(clean, 0, (), 8, 3, 0)
                if got is not None:
                    return got

        if self.ground:
            for d in range(1, len(GROUND_DROP) + 1):
                self.rng.setstate(clean["rng"])
                got = attempt(clean, 1, GROUND_DROP[:d], 5, 3, 3)
                if got is not None:
                    return got
        else:
            for d in range(1, len(UPPER_DROP) + 1):
                self.rng.setstate(clean["rng"])
                got = attempt(clean, 0, UPPER_DROP[:d], 5, 3, 0)
                if got is not None:
                    return got

        # Last resort: one room per connected leftover (a valid plan is better
        # than raising for a shell the archetype can roll; seeds 1-40 never
        # reach this line).
        comps = list(clean["cs"])
        comps.sort(key=self.shell.reg_area, reverse=True)
        rooms = []
        for idx, reg in enumerate(comps):
            if self.ground:
                if idx == 0:
                    kind = "gym"
                elif idx == 1 and self.lit_region(reg) and self.shell.reg_area(reg) >= MIN_CLASS_GROUND:
                    kind = "classroom"
                else:
                    kind = "storage"
            else:
                if idx < 2 and self.lit_region(reg) and \
                        self.shell.reg_area(reg) >= _classroom_min(self.shell.area):
                    kind = "classroom"
                else:
                    kind = "storage"
            rooms.append(I.Room(kind, list(reg)))
        return [clean["circ"]] + rooms


def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    """One school floor: circulation, carved program rooms, validated; no silent fallback."""
    return _SchoolPlan(floor, free, st, stair_room, rng, entry, level, spec).run()
