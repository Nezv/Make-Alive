"""Checks the hospital topology (P278). Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/topology/test_hospital.py              20 city seeds (2611..2630), sheet of 6
    python tools/P242_City_WaveFour/buildings/topology/test_hospital.py --seeds 5 --no-sheet
    python tools/P242_City_WaveFour/buildings/topology/test_hospital.py --first 1    seeds 1..20 instead (small U/L plates)
    python tools/P242_City_WaveFour/buildings/topology/test_hospital.py --seeds 20 --first 1 --no-sheet

The default seeds are the reference city seed's range (2611 is city_layout's own example seed). Seeds
1..20 roll the very smallest U/L hospitals (shells down to ~176 m2); the program must hold there too.

For every seed (`city_layout.make_archetypes` then `interior.plan_rooms`) it checks, per hospital
building: check_interior.check_building accepts the plan (reachable from the street door, no wall across
an opening, floors covered once, doorway sizes), and the program of EVERY floor against its level type:
ground (waiting, triage, reception, security, 3-6 exam rooms, imaging, pharmacy, bathroom, morgue,
loading), surgical floor 1 (1-2 operating rooms, each beside a scrub room, recovery, ICU, nurse station,
singles, staff rest, linen, bathroom, storage), ward floors (2-5 wards of exactly 30-60 m2, singles,
nurse station, staff rest, bathroom, linen/supply), admin top floor (2-6 offices, records, plant,
bathroom, staff rest, storage), and surgical_admin for 2-floor cases. Every corridor is at least
1.57 m wide (SPECS 6.15).

`interior.plan_rooms` keys programmed floors by level (hospital.py's plan_floor is level-aware), so
the per-floor program above is checked on the actual city output. It also plans the first 6 seeds
floor by floor through interior.plan_floor directly, checks those plans match plan_rooms floor by
floor, and checks their reachability/corridor widths too (bypassing any cache in plan_rooms).

Deterministic replay is checked by planning the same seed through plan_rooms twice (including seed
2611 when in range; --replay-all replays every seed), comparing the full room/door/link/wall plan and
checking the planner leaves the global random state untouched. Variation across seeds is checked on
plan signatures, ground exam counts, ward counts/sizes and operating-room counts.

The sheet work/gated/topology/hospital/plans_3x2.png draws those direct plans: 6 seeds (3x2),
every floor, rooms coloured and labelled by kind.

Room sizes beyond the brief's hard bands (wards 30-60 m2, operating rooms 24-62 m2, corridors >= 1.57
m) are checked loosely on the smallest floors, where the program only fits with its targets scaled
down together; presence and counts are always hard checks (see the program table in hospital.py's
docstring).
"""
import argparse
import math
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDINGS = HERE.parent
sys.path.insert(0, str(BUILDINGS))

import interior as I  # noqa: E402
import city_layout  # noqa: E402
import check_interior as C  # noqa: E402

OUT = HERE.parents[3] / "work" / "gated" / "topology" / "hospital"
CW_MIN = 1.57


# ------------------------------------------------------------------ corridor width

def corridor_width(rects):
    """The narrowest width of a corridor room, sampled across its runs: at each station along the
    corridor's long axis, the total cross extent of the room there (a spur or neck only widens it).
    Rectangles under 1.5 m2 are repair fragments at a corridor's end, not the passage itself."""
    rects = [r for r in rects if (r[2] - r[0]) * (r[3] - r[1]) >= 1.5]
    if not rects:
        return 0.0
    bb = I.reg_bbox([tuple(r) for r in rects])
    along = 0 if (bb[2] - bb[0]) >= (bb[3] - bb[1]) else 1
    k = 1 - along
    widths = []
    for i in range(12):
        t = bb[along] + (bb[along + 2] - bb[along]) * (0.03 + 0.94 * i / 11)
        spans = sorted((r[k], r[k + 2]) for r in rects if r[along] - 1e-9 <= t <= r[along + 2] + 1e-9)
        merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1] + 1e-9:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        if merged:
            widths.append(sum(b - a for a, b in merged))
    return min(widths) if widths else 0.0


# ------------------------------------------------------------------ direct per-floor plans

def direct_plans(spec, openings):
    """[(level, plan_dict)] through interior.plan_floor per floor (no plan_rooms cache)."""
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    st = I.stair_layout(spec, shell)
    out = []
    for level in range(spec["floors"]):
        here = sorted((o for o in openings if o["floor"] == level), key=lambda o: (o["edge"], o["u"]))
        # the same per-level rng seed interior.plan_rooms uses now that programmed floors key on level
        rng = random.Random(f"interior:{spec['seed']}:{'ground' if level == 0 else 'upper'}")
        warnings = []
        plan = I.plan_floor(spec, shell, st, here, level, rng, warnings)
        plan["warnings"] = warnings
        plan["openings"] = here
        plan["entry_pt"] = I.inner_point(spec, plan["entry"]) if level == 0 and plan["entry"] else None
        out.append((level, plan))
    return shell, st, out


def floor_type(level, floors):
    if level == 0:
        return "ground"
    if floors <= 2:
        return "surgical_admin"
    if level == 1:
        return "surgical"
    if level == floors - 1:
        return "admin"
    return "ward"


GROUND_REQUIRED = ("waiting", "triage", "reception", "security", "pharmacy", "imaging", "morgue", "loading", "bathroom")
OR_AREA = (24.0, 62.0)
WARD_AREA = (30.0, 60.0)


def check_program(fails, who, floor_label, kinds, areas, ftype):
    def need(kind, lo=1, hi=99):
        n = kinds.get(kind, 0)
        if not lo <= n <= hi:
            fails.append(f"{who} {floor_label}: {kind} x{n}, want {lo}..{hi}")
    if ftype == "ground":
        for kind in GROUND_REQUIRED:
            need(kind)
        need("exam", 3, 6)
        need("corridor")
    elif ftype == "surgical":
        need("operating_room", 1, 2)
        n_or = kinds.get("operating_room", 0)
        need("scrub_room", max(1, n_or))
        for kind in ("recovery", "icu", "nurse_station", "single", "staff_rest", "bathroom", "linen", "storage"):
            need(kind)
        need("corridor")
    elif ftype == "ward":
        need("ward", 2, 5)
        # the brief/docstring put staff rest and linen/supply storage on every upper floor; separate
        # storage is a surgical-floor requirement, linen covers the ward supply room
        for kind in ("single", "nurse_station", "staff_rest", "bathroom", "linen"):
            need(kind)
        need("corridor")
    elif ftype == "admin":
        need("office", 2, 6)
        for kind in ("records", "plant", "bathroom", "staff_rest", "storage"):
            need(kind)
        need("corridor")
    else:  # surgical_admin (floors <= 2; the archetype rolls 6-7, kept for completeness)
        need("operating_room", 1, 2)
        n_or = kinds.get("operating_room", 0)
        need("scrub_room", max(1, n_or))
        for kind in ("recovery", "icu", "nurse_station", "single", "staff_rest", "plant", "records",
                     "bathroom", "linen", "storage", "office"):
            need(kind)
        need("corridor")
    for a in areas.get("operating_room", []):
        if not OR_AREA[0] <= a <= OR_AREA[1]:
            fails.append(f"{who} {floor_label}: operating room of {a:.1f} m2, "
                         f"want {OR_AREA[0]:.0f}..{OR_AREA[1]:.0f}")
    for a in areas.get("ward", []):
        if not WARD_AREA[0] <= a <= WARD_AREA[1]:
            fails.append(f"{who} {floor_label}: ward of {a:.1f} m2, "
                         f"want {WARD_AREA[0]:.0f}..{WARD_AREA[1]:.0f}")


def _room_kind_region(r):
    if isinstance(r, dict):
        return r["kind"], [tuple(x) for x in r["rects"]]
    return r.kind, [tuple(x) for x in r.region]


def check_scrub_adjacency(fails, who, floor_label, shell, rooms, min_touch=0.9):
    """Every operating room needs a scrub room sharing a wall of door length with it."""
    ors, scrubs = [], []
    for r in rooms:
        kind, region = _room_kind_region(r)
        if kind == "operating_room":
            ors.append(region)
        elif kind == "scrub_room":
            scrubs.append(region)
    for i, oreg in enumerate(ors, 1):
        if not any(I.touch_length(shell, oreg, sreg) >= min_touch - 1e-9 for sreg in scrubs):
            fails.append(f"{who} {floor_label}: operating room {i} has no scrub room beside it")


def plan_signature(plan):
    """Full comparable plan content (rooms, links, doors, walls, entry, warnings), for replay/variation."""
    rooms = tuple((r["id"], r["floor"], r["kind"], r["unit"],
                   tuple(tuple(x) for x in r["rects"]), r["area"],
                   tuple(tuple(p) for p in r.get("polygon", [])))
                  for r in plan["rooms"])
    links = tuple(tuple(x) for x in plan["links"])
    doors = tuple((d["floor"], d["a"], d["b"], d["axis"], d["c"], d["u"], d["hole_w"], d["hole_h"], d["w"], d["h"], d["t"])
                  for d in plan["doors"])
    walls = tuple(tuple(tuple(x) for x in fw) for fw in plan["walls"])
    return (plan.get("entry"), rooms, links, doors, walls, tuple(plan.get("warnings", [])))


def floor_matches_direct(plan, graph, level, shell):
    """Compare the actual plan_rooms floor record with a direct interior.plan_floor plan for that level."""
    recs = [r for r in graph["rooms"] if r["floor"] == level]
    if len(recs) != len(plan["rooms"]):
        return False, f"room count {len(recs)} vs direct {len(plan['rooms'])}"
    grooms = sorted((r["kind"], round(r["area"], 3),
                     tuple(sorted(tuple(round(v, 6) for v in x) for x in r["rects"]))) for r in recs)
    drooms = sorted((r.kind, round(shell.reg_area(r.region), 3),
                     tuple(sorted(tuple(round(v, 6) for v in x) for x in r.region))) for r in plan["rooms"])
    if grooms != drooms:
        return False, "room kinds/rects/areas differ"
    ids = {r["id"] for r in recs}
    glinks = sum(1 for a, b, k in graph["links"] if a in ids and b in ids and k == "doorway")
    if glinks != len(plan["pairs"]):
        return False, f"doorway links {glinks} vs direct {len(plan['pairs'])}"
    gdoors = sum(1 for d in graph["doors"] if d["floor"] == level)
    if gdoors != len(plan["doors"]):
        return False, f"door records {gdoors} vs direct {len(plan['doors'])}"
    return True, ""


def check_reachable(fails, who, floor_label, plan, shell, spec):
    rooms = plan["rooms"]
    near = [[] for _ in rooms]
    for i, j in plan["pairs"]:
        near[i].append(j)
        near[j].append(i)
    stair_i = next(i for i, r in enumerate(rooms) if r.kind == "stair")
    if plan["entry_pt"] is not None:
        at = I.room_at(shell, rooms, plan["entry_pt"])
        starts = [stair_i if at is None else at]
    else:
        starts = [stair_i]
    seen, todo = set(starts), list(starts)
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    if len(seen) != len(rooms):
        fails.append(f"{who} {floor_label}: {len(rooms) - len(seen)} rooms unreachable")
    if plan["warnings"]:
        fails.append(f"{who} {floor_label}: planner warnings {plan['warnings']}")


# ------------------------------------------------------------------ sheet

TINT = {
    "corridor": (235, 228, 210), "stair": (205, 198, 180), "waiting": (246, 205, 190), "triage": (248, 220, 170),
    "reception": (250, 238, 175), "exam": (205, 235, 205), "imaging": (215, 200, 240), "pharmacy": (175, 225, 215),
    "security": (185, 200, 230), "bathroom": (195, 225, 245), "morgue": (200, 195, 215), "loading": (225, 205, 180),
    "plant": (190, 190, 190), "records": (240, 225, 195), "ward": (248, 210, 210), "single": (250, 225, 225),
    "nurse_station": (250, 190, 170), "operating_room": (240, 150, 150), "scrub_room": (250, 185, 160),
    "recovery": (190, 240, 210), "icu": (205, 195, 245), "staff_rest": (210, 235, 200), "linen": (250, 240, 195),
    "storage": (230, 225, 215), "office": (210, 225, 240),
}


def font(size, bold=False):
    from PIL import ImageFont
    for name in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_floor(spec, shell, plan, level, scale):
    from PIL import Image, ImageDraw
    xs, ys = [p[0] for p in spec["footprint"]], [p[1] for p in spec["footprint"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pad, head = 8, 22
    w, h = int((x1 - x0) * scale) + 2 * pad, int((y1 - y0) * scale) + 2 * pad + head
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)

    def px(p):
        return (pad + (p[0] - x0) * scale, pad + head + (y1 - p[1]) * scale)

    def rect(r, **kw):
        a, b = px((r[0], r[1])), px((r[2], r[3]))
        d.rectangle((a[0], b[1], b[0], a[1]), **kw)

    name = "ground" if level == 0 else f"floor {level} ({floor_type(level, spec['floors'])})"
    d.text((pad, 4), name, font=font(13, True), fill=(0, 0, 0))
    d.polygon([px(p) for p in spec["footprint"]], fill=(92, 88, 84))
    d.polygon([px(p) for p in shell.poly], fill=(255, 255, 255))
    for room in plan["rooms"]:
        for r in room.region:
            for poly in shell.pieces(tuple(r)):
                d.polygon([px(p) for p in poly], fill=TINT.get(room.kind, (240, 240, 240)))
    for wall in plan["walls"]:
        for poly in shell.pieces(tuple(wall)):
            d.polygon([px(p) for p in poly], fill=(52, 50, 48))
    for door in plan["doors"]:
        c, u, half, t = door["c"], door["u"], door["hole_w"] / 2, door["t"] / 2 + 0.01
        gap = (c - t, u - half, c + t, u + half) if door["axis"] == "x" else (u - half, c - t, u + half, c + t)
        rect(gap, fill=(255, 255, 255))
    for op in plan["openings"]:
        a, along, n = I.opening_frame(spec, op)
        pts = [(a[0] + along[0] * u + n[0] * v, a[1] + along[1] * u + n[1] * v)
               for u, v in ((op["u"], 0), (op["u"] + op["w"], 0), (op["u"] + op["w"], spec["wall_t"]),
                            (op["u"], spec["wall_t"]))]
        colour = {"window": (130, 184, 220), "door": (200, 120, 40), "shopfront": (80, 160, 170)}.get(
            op["kind"], (170, 170, 170))
        d.polygon([px(p) for p in pts], fill=colour)
    for room in plan["rooms"]:
        area = shell.reg_area(room.region)
        if area < 4.0:
            continue
        best = max(room.region, key=lambda r: min(r[2] - r[0], r[3] - r[1]))
        cx, cy = (best[0] + best[2]) / 2, (best[1] + best[3]) / 2
        d.text(px((cx, cy - 0.25)), room.kind, font=font(10, True), fill=(20, 20, 20), anchor="mm")
        d.text(px((cx, cy + 0.25)), f"{area:.0f}", font=font(9), fill=(70, 70, 70), anchor="mm")
    return img


def make_sheet(cases):
    """cases: [(seed, spec, shell, direct_plans)] -> plans_3x2.png (3 cols x 2 rows of seeds)."""
    from PIL import Image, ImageDraw
    cells = []
    for seed, spec, shell, plans in cases:
        scale = 11
        floors = []
        for level, plan in plans:
            floors.append(draw_floor(spec, shell, plan, level, scale))
        cw = sum(f.width for f in floors) + 10 * (len(floors) + 1)
        ch = max(f.height for f in floors) + 34
        cell = Image.new("RGB", (cw, ch), (255, 255, 255))
        d = ImageDraw.Draw(cell)
        d.text((10, 8), f"seed {seed}  {spec['id']}  {spec['shape']}, {spec['floors']} floors", font=font(15, True),
               fill=(0, 0, 0))
        x = 10
        for f in floors:
            cell.paste(f, (x, 30))
            x += f.width + 10
        cells.append(cell)
    cols, rows = 3, 2
    cw = max(c.width for c in cells)
    ch = max(c.height for c in cells)
    sheet = Image.new("RGB", (cols * cw + 20, rows * ch + 60), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((16, 12), "hospital floor plans by program (P278): 6 seeds, every floor, direct per-level plans "
                     "(interior.plan_rooms reuses one upper plan; see test_hospital.py)", font=font(16, True), fill=(0, 0, 0))
    for i, cell in enumerate(cells):
        sheet.paste(cell, (10 + (i % cols) * cw, 44 + (i // cols) * ch))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "plans_3x2.png"
    sheet.save(path)
    print(f"wrote {path} ({sheet.width}x{sheet.height})")
    return path


# ------------------------------------------------------------------ main

def main(argv):
    ap = argparse.ArgumentParser(description="Check hospital floor plans (P278)")
    ap.add_argument("--seeds", type=int, default=20, help="city seeds through plan_rooms (FIRST..FIRST+N-1)")
    ap.add_argument("--first", type=int, default=2611, help="first city seed (default 2611, the reference city)")
    ap.add_argument("--sheet-seeds", type=int, default=6, help="first N seeds also planned direct, per level")
    ap.add_argument("--no-sheet", action="store_true")
    ap.add_argument("--replay-all", action="store_true", help="replay plan_rooms for every seed, not a sample")
    a = ap.parse_args(argv)
    fails = []
    cases = []
    min_corr = 99.0
    layouts = {}
    ground_exams, ward_areas, ward_counts, or_counts = [], [], [], []
    replay_seeds = {a.first, a.first + a.seeds // 2, a.first + a.seeds - 1}
    for special in (2611, 1, 18):
        if a.first <= special < a.first + a.seeds:
            replay_seeds.add(special)
    if a.replay_all:
        replay_seeds = set(range(a.first, a.first + a.seeds))
    replays_run = 0
    for idx, seed in enumerate(range(a.first, a.first + a.seeds)):
        arch, _roles, ops = city_layout.make_archetypes(seed)
        spec = next(x for x in arch if x.get("program") == "hospital")
        openings = ops[spec["id"]]
        who = f"seed {seed} {spec['id']} ({spec['shape']}, {spec['floors']} fl)"
        res = C.Result()
        graph = C.run(spec, openings, res, who, True, False)
        for rule, _who, what in res.fails:
            fails.append(f"{who}: check_interior [{rule}] {what}")
        if graph is None:
            continue
        shell = I.Shell(spec["footprint"], spec["wall_t"])
        sig = plan_signature(graph)
        layouts[seed] = sig
        # the actual plan_rooms output is checked floor by floor for its own level program
        for level in range(spec["floors"]):
            here = [r for r in graph["rooms"] if r["floor"] == level and r["kind"] != "stair"]
            kinds = Counter(r["kind"] for r in here)
            areas = {}
            for r in here:
                areas.setdefault(r["kind"], []).append(r["area"])
            ftype = floor_type(level, spec["floors"])
            check_program(fails, who, f"floor {level} ({ftype})", kinds, areas, ftype)
            if ftype == "ground":
                ground_exams.append(kinds.get("exam", 0))
            if ftype == "ward":
                ward_counts.append(kinds.get("ward", 0))
            if ftype in ("surgical", "surgical_admin"):
                or_counts.append(kinds.get("operating_room", 0))
                check_scrub_adjacency(fails, who, f"floor {level} ({ftype})", shell, here)
            ward_areas.extend(areas.get("ward", []))
            # corridor width of the corridor system on this floor (repair may split one corridor
            # into several room records at a spur elbow): union of its rects, plus the largest piece
            corrs = [r for r in here if r["kind"] == "corridor"]
            if corrs:
                rects = [rect for r in corrs for rect in r["rects"]]
                w = corridor_width([tuple(x) for x in rects])
                min_corr = min(min_corr, w)
                if w < CW_MIN - 1e-6:
                    fails.append(f"{who} floor {level}: corridor {w:.2f} m wide, want >= {CW_MIN}")
                biggest = max(corrs, key=lambda r: r["area"])
                w = corridor_width([tuple(x) for x in biggest["rects"]])
                if w < CW_MIN - 1e-6:
                    fails.append(f"{who} floor {level}: main corridor {w:.2f} m wide, want >= {CW_MIN}")
        if seed in replay_seeds:
            state = random.getstate()
            again = I.plan_rooms(spec, openings)
            if random.getstate() != state:
                fails.append(f"{who}: plan_rooms changed the global random state")
            if plan_signature(again) != sig:
                fails.append(f"{who}: plan_rooms replay is not deterministic")
            replays_run += 1
        print(f"seed {seed:>2} {spec['shape']:<8} {spec['floors']} floors  rooms={len(graph['rooms'])}  "
              f"ground={dict(Counter(r['kind'] for r in graph['rooms'] if r['floor'] == 0 and r['kind'] != 'stair'))}")
        if idx < a.sheet_seeds:
            dshell, _st, plans = direct_plans(spec, openings)
            cases.append((seed, spec, dshell, plans))
            for level, plan in plans:
                ftype = floor_type(level, spec["floors"])
                kinds = Counter(r.kind for r in plan["rooms"] if r.kind != "stair")
                areas = {}
                for r in plan["rooms"]:
                    if r.kind != "stair":
                        areas.setdefault(r.kind, []).append(dshell.reg_area(r.region))
                check_program(fails, who, f"floor {level} ({ftype}, direct)", kinds, areas, ftype)
                check_reachable(fails, who, f"floor {level} ({ftype}, direct)", plan, dshell, spec)
                if ftype in ("surgical", "surgical_admin"):
                    check_scrub_adjacency(fails, who, f"floor {level} ({ftype}, direct)", dshell, plan["rooms"])
                ok, why = floor_matches_direct(plan, graph, level, dshell)
                if not ok:
                    fails.append(f"{who} floor {level}: plan_rooms differs from direct plan_floor ({why})")
                corrs = [r for r in plan["rooms"] if r.kind == "corridor"]
                if corrs:
                    rects = [rect for r in corrs for rect in r.region]
                    w = corridor_width([tuple(x) for x in rects])
                    min_corr = min(min_corr, w)
                    if w < CW_MIN - 1e-6:
                        fails.append(f"{who} floor {level}: corridor {w:.2f} m wide, want >= {CW_MIN}")
                    biggest = max(corrs, key=lambda r: dshell.reg_area(r.region))
                    w = corridor_width([tuple(x) for x in biggest.region])
                    if w < CW_MIN - 1e-6:
                        fails.append(f"{who} floor {level}: main corridor {w:.2f} m wide, want >= {CW_MIN}")
    if len(layouts) >= 2:
        distinct = len(set(layouts.values()))
        if distinct != len(layouts):
            fails.append(f"variation: only {distinct} distinct plans over {len(layouts)} seeds")
        if len(layouts) >= 5 and len(set(ground_exams)) < 2:
            fails.append(f"variation: ground exam count never varies over {len(layouts)} seeds: {sorted(set(ground_exams))}")
        if len(layouts) >= 5 and ward_areas and max(ward_areas) - min(ward_areas) < 2.0:
            fails.append(f"variation: ward sizes do not vary (spread < 2 m2)")
        if len(layouts) >= 10 and len(set(ward_counts)) < 2:
            fails.append(f"variation: ward count never varies over {len(layouts)} seeds: {sorted(set(ward_counts))}")
        if len(layouts) >= 10 and len(set(or_counts)) < 2:
            fails.append(f"variation: operating-room count never varies over {len(layouts)} seeds: {sorted(set(or_counts))}")
    if cases and not a.no_sheet:
        make_sheet(cases)
    print(f"\nnarrowest corridor sampled: {min_corr:.2f} m (limit {CW_MIN})")
    if layouts:
        ward_range = f"{min(ward_areas):.1f}..{max(ward_areas):.1f} m2" if ward_areas else "none"
        print(f"variation: {len(set(layouts.values()))}/{len(layouts)} distinct plans; "
              f"ground exam counts {sorted(set(ground_exams))}; ward counts {sorted(set(ward_counts))}; "
              f"ward sizes {ward_range}; operating-room counts {sorted(set(or_counts))}")
    print(f"deterministic replay: {replays_run} seed(s); direct per-level checks: {len(cases)} seed(s)")
    if fails:
        print(f"FAIL: {len(fails)} problems")
        for f in fails[:60]:
            print("  " + f)
        return 1
    print(f"OK: {a.seeds} seeds through plan_rooms + {len(cases)} seeds direct per level; "
          f"check_interior, per-floor program, scrub adjacency, reachability, corridor widths, "
          f"deterministic replay and variation hold")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
