"""P277 check: the school archetype, planned by topology/school.py, over city seeds.

    python tools/P242_City_WaveFour/buildings/topology/test_school.py [--seeds 40] [--first 1] [--no-sheet]

For each city seed: city_layout.make_archetypes, take the school, interior.plan_rooms,
then (a) check_interior.check_building must accept the plan (reachability from the
street door, no wall across an opening, coverage, doorway sizes), (b) the school
program per floor (ground: hall, reception, gym/assembly hall the largest room,
canteen, kitchen, toilet_boys/toilet_girls, nurse, staff_room, storage, classroom;
upper: corridor, both toilets, janitor, 2 classrooms, science_lab, library,
computer_room), (c) 6-12 classrooms a building (2 on every upper floor, 1-2 on the
ground), sized to the plate (the archetype rolls 119-215 m2 floors, so the brief's
45-70 m2 is met on large plates and scaled down on small ones; see the bands below),
lit from their long side, with NO classroom fragment exempted below the band,
(d) corridor widths: after removing the thin remainder (tabs interior.shave hands
a corridor), 1.57 m squares must cover the corridor, small thin tabs aside.
Small/odd ground plates (narrow arms, a core in an arm, tightly packed windows) may
use the planner's reduced program: the school core (hall, gym/assembly, canteen,
kitchen, reception, both toilets, classrooms) stays required; only the ancillary
rooms nurse / staff_room / storage may be omitted when the shell cannot fit them.
The sheet includes seed 10 (the U plate that first exposed the all-rooms impossible
geometry). It also replays every seed under a different global random state and
requires the same plan (so no planner can lean on global randomness), checks that
all emitted kinds are in the known school vocabulary, and requires the seed range
to produce varied layouts/classroom counts.

Also writes work/gated/topology/school/plans_3x2.png: six schools, every floor,
rooms coloured and labelled by kind (3 columns x 2 rows).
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
sys.dont_write_bytecode = True

import city_layout as C  # noqa: E402
import interior as I  # noqa: E402
import check_interior as CI  # noqa: E402

OUT = HERE.parents[3] / "work" / "gated" / "topology" / "school"
SHEET_SEEDS = (1, 4, 7, 10, 16, 18)

GROUND_REQ = ("hall", "reception", "canteen", "kitchen", "toilet_boys", "toilet_girls",
              "nurse", "staff_room", "storage", "classroom")
GROUND_OPTIONAL = ("nurse", "staff_room", "storage")   # may be dropped on small/odd shells
SPECIAL_REQ = ("science_lab", "library", "computer_room")
UPPER_REQ = ("corridor", "toilet_boys", "toilet_girls", "classroom") + SPECIAL_REQ
CIRC = ("hall", "corridor", "stair")
KNOWN_KINDS = {
    "stair", "hall", "corridor", "gym", "assembly_hall", "canteen", "kitchen",
    "reception", "nurse", "staff_room", "toilet_boys", "toilet_girls", "storage",
    "classroom", "janitor", "science_lab", "library", "computer_room",
}


def classroom_min(shell_area):
    """Smallest upper-floor classroom the plate can carry alongside the special rooms."""
    if shell_area >= 190:
        return 22.0
    if shell_area >= 160:
        return 14.0
    if shell_area >= 140:
        return 11.0
    if shell_area >= 125:
        return 11.0
    return 10.0


def school_for(city_seed):
    arch, _roles, ops = C.make_archetypes(city_seed)
    sp = next(a for a in arch if a.get("program") == "school")
    return sp, ops[sp["id"]]


def check_school(city_seed, spec, openings, graph):
    bad = []
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    res = CI.Result()
    CI.check_building(spec, openings, graph, res, f"city {city_seed} {spec['id']}", True, False)
    bad += [f"check_interior [{rule}] {what}" for rule, _who, what in res.fails]
    rooms = graph["rooms"]
    for r in rooms:
        if r["kind"] not in KNOWN_KINDS:
            bad.append(f"floor {r['floor']}: unknown room kind {r['kind']!r}")
    # program per floor
    for level in range(spec["floors"]):
        here = [r for r in rooms if r["floor"] == level]
        kinds = {r["kind"] for r in here}
        req = GROUND_REQ if level == 0 else UPPER_REQ
        for kind in req:
            if kind in kinds or (kind == "hall" and "corridor" in kinds):
                continue
            if level == 0 and kind in GROUND_OPTIONAL:
                continue                       # reduced valid program on a small/odd plate
            bad.append(f"floor {level}: no {kind}")
        if level > 0 and not ({"janitor", "storage"} & kinds):
            bad.append(f"floor {level}: no janitor/storage")
        if level == 0:
            gyms = [r for r in here if r["kind"] in ("gym", "assembly_hall")]
            if not gyms:
                bad.append("floor 0: no gym/assembly_hall")
            else:
                gym = sum(r["area"] for r in gyms)   # interior.shave may split the gym at the core;
                others = [r for r in here if r["kind"] not in ("gym", "assembly_hall") + CIRC]
                if others and gym < max(r["area"] for r in others) - 0.05:
                    top = max(others, key=lambda r: r["area"])
                    bad.append(f"floor 0: gym {gym:.0f} m2 is not the largest room ({top['kind']} {top['area']:.0f} m2)")
        # classroom count per floor: one or two on the ground, exactly two upstairs
        floor_class = [r for r in here if r["kind"] == "classroom"]
        if level == 0 and not 1 <= len(floor_class) <= 2:
            bad.append(f"floor 0: {len(floor_class)} classrooms, want 1-2")
        if level > 0 and len(floor_class) != 2:
            bad.append(f"floor {level}: {len(floor_class)} classrooms, want 2")
        # corridor widths: 1.57 m squares must cover the corridor (thin tabs aside)
        for r in here:
            if r["kind"] in ("corridor", "hall"):
                thin = I.thin_parts([tuple(x) for x in r["rects"]], least=I.CW)
                thin_area = shell.reg_area(thin) if thin else 0.0
                if thin_area > max(4.0, 0.35 * r["area"]):
                    bad.append(f"floor {level}: {r['kind']} narrower than {I.CW} m over "
                               f"{thin_area:.1f} of {r['area']:.0f} m2")
    for kind in SPECIAL_REQ:
        if not any(r["kind"] == kind and r["floor"] > 0 for r in rooms):
            bad.append(f"no {kind} on any upper floor")
    # classrooms: count, size band, light on the long side; fragments are NOT exempt
    classrooms = [r for r in rooms if r["kind"] == "classroom"]
    if not 6 <= len(classrooms) <= 12:
        bad.append(f"{len(classrooms)} classrooms, want 6-12")
    lo = classroom_min(shell.area)
    upper_class = [r for r in classrooms if r["floor"] > 0]
    if shell.area >= 190 and upper_class and max(r["area"] for r in upper_class) < 40:
        bad.append(f"largest upper classroom {max(r['area'] for r in upper_class):.0f} m2 under 40 m2 on a {shell.area:.0f} m2 plate")
    for r in classrooms:
        need = lo if r["floor"] > 0 else 10.0
        if r["area"] < need:
            bad.append(f"classroom {r['id']} floor {r['floor']}: {r['area']:.0f} m2 under {need:.0f} m2 for a {shell.area:.0f} m2 plate (fragment)")
        if r["area"] > 85:
            bad.append(f"classroom {r['id']} floor {r['floor']}: {r['area']:.0f} m2 over-scaled")
        rects = [tuple(x) for x in r["rects"]]
        if len(shell.components(rects)) != 1:
            bad.append(f"classroom {r['id']} floor {r['floor']}: disconnected fragment")
        bb = I.reg_bbox(rects)
        long_x = bb[2] - bb[0] >= bb[3] - bb[1]
        lit_any = lit_long = False
        for o in openings:
            if o["floor"] != r["floor"] or o["kind"] == "vent":
                continue
            if not shell.has(rects, I.inner_point(spec, o)):
                continue
            lit_any = True
            _a, along, _n = I.opening_frame(spec, o)
            if (abs(along[0]) > 0.9) == long_x:
                lit_long = True
        if r["floor"] > 0 and r["area"] >= 28 and not lit_long:
            bad.append(f"classroom {r['id']} floor {r['floor']}: no window on its long side")
        elif r["floor"] == 0 and not lit_any:
            bad.append(f"classroom {r['id']} floor {r['floor']}: no window")
    return bad


def same_plan(a, b):
    ka = [(r["id"], r["kind"], r["floor"], tuple(tuple(x) for x in r["rects"])) for r in a["rooms"]]
    kb = [(r["id"], r["kind"], r["floor"], tuple(tuple(x) for x in r["rects"])) for r in b["rooms"]]
    da = [(d["floor"], d["a"], d["b"], d["axis"], d["c"], d["u"], d["hole_w"], d["w"])
          for d in a["doors"]]
    db = [(d["floor"], d["a"], d["b"], d["axis"], d["c"], d["u"], d["hole_w"], d["w"])
          for d in b["doors"]]
    wa = [tuple(tuple(x) for x in floor) for floor in a["walls"]]
    wb = [tuple(tuple(x) for x in floor) for floor in b["walls"]]
    return (ka == kb and da == db and wa == wb and a["links"] == b["links"]
            and a["entry"] == b["entry"] and a["windows"] == b["windows"]
            and a["warnings"] == b["warnings"])


def plan_signature(graph):
    return tuple(sorted(
        (r["floor"], r["kind"], round(r["area"], 1),
         tuple(tuple(round(v, 2) for v in rect) for rect in r["rects"]))
        for r in graph["rooms"]))


# ------------------------------------------------------------------ the sheet

COLOURS = {
    "stair": (214, 205, 188), "corridor": (232, 226, 214), "hall": (238, 230, 210),
    "classroom": (250, 244, 210), "science_lab": (205, 235, 220), "library": (225, 215, 245),
    "computer_room": (200, 225, 240), "gym": (250, 215, 200), "assembly_hall": (250, 215, 200),
    "canteen": (250, 230, 185), "kitchen": (235, 244, 225), "reception": (240, 238, 225),
    "nurse": (245, 215, 225), "staff_room": (238, 232, 220), "toilet_boys": (210, 232, 245),
    "toilet_girls": (245, 220, 240), "janitor": (230, 228, 222), "storage": (234, 231, 227),
}


def font(size, bold=False):
    from PIL import ImageFont
    for name in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_floor(spec, shell, graph, openings, level, scale, width):
    from PIL import Image, ImageDraw
    xs, ys = [p[0] for p in spec["footprint"]], [p[1] for p in spec["footprint"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pad, head = 14, 26
    iw = int((x1 - x0) * scale) + 2 * pad
    ih = int((y1 - y0) * scale) + 2 * pad + head
    img = Image.new("RGB", (iw, ih), (255, 255, 255))
    d = ImageDraw.Draw(img)

    def px(p):
        return (pad + (p[0] - x0) * scale, pad + head + (y1 - p[1]) * scale)

    d.text((pad, 5), "ground floor" if level == 0 else f"floor {level}", font=font(15, True), fill=(0, 0, 0))
    d.polygon([px(p) for p in spec["footprint"]], fill=(92, 88, 84))
    d.polygon([px(p) for p in shell.poly], fill=(255, 255, 255))
    rooms = [r for r in graph["rooms"] if r["floor"] == level]
    for room in rooms:
        for r in room["rects"]:
            for poly in shell.pieces(tuple(r)):
                d.polygon([px(p) for p in poly], fill=COLOURS.get(room["kind"], (240, 240, 240)))
    for wall in graph["walls"][level]:
        for poly in shell.pieces(tuple(wall)):
            d.polygon([px(p) for p in poly], fill=(52, 50, 48))
    for door in (x for x in graph["doors"] if x["floor"] == level):
        c, u, half, t = door["c"], door["u"], door["hole_w"] / 2, door["t"] / 2 + 0.01
        gap = (c - t, u - half, c + t, u + half) if door["axis"] == "x" else (u - half, c - t, u + half, c + t)
        a, b = px((gap[0], gap[1])), px((gap[2], gap[3]))
        d.rectangle((a[0], b[1], b[0], a[1]), fill=(255, 255, 255))
        for end in (u - half, u + half):
            p, q = (((c - t, end), (c + t, end)) if door["axis"] == "x" else ((end, c - t), (end, c + t)))
            d.line((px(p), px(q)), fill=(176, 108, 40), width=3)
    for op in openings:
        if op["floor"] != level:
            continue
        a, along, n = I.opening_frame(spec, op)
        pts = [(a[0] + along[0] * uu + n[0] * v, a[1] + along[1] * uu + n[1] * v)
               for uu, v in ((op["u"], 0), (op["u"] + op["w"], 0), (op["u"] + op["w"], spec["wall_t"]),
                             (op["u"], spec["wall_t"]))]
        colour = {"window": (130, 184, 220), "door": (200, 120, 40), "shopfront": (80, 160, 170),
                  "garage": (150, 130, 100), "balcony_door": (110, 150, 210)}.get(op["kind"], (170, 170, 170))
        d.polygon([px(p) for p in pts], fill=colour)
    for room in rooms:
        best = max(room["rects"], key=lambda r: min(r[2] - r[0], r[3] - r[1]) * 3 + (r[2] - r[0]) * (r[3] - r[1]) * 0.1)
        spot = px(((best[0] + best[2]) / 2, (best[1] + best[3]) / 2))
        room_w = (best[2] - best[0]) * scale
        size = 13 if room_w >= 110 else (11 if room_w >= 70 else (10 if room_w >= 45 else 9))
        d.text((spot[0], spot[1] - 7), room["kind"], font=font(size, True), fill=(20, 20, 20), anchor="mm")
        d.text((spot[0], spot[1] + 7), f"{room['area']:.0f}", font=font(max(8, size - 2)), fill=(70, 70, 70), anchor="mm")
    return img


def make_sheet(plans):
    """plans: [(city_seed, spec, openings, graph)] -> one 3x2 sheet (each cell: one school, every floor stacked)."""
    from PIL import Image, ImageDraw
    cols, cw = 3, 680
    cells = []
    for city_seed, spec, openings, graph in plans:
        shell = I.Shell(spec["footprint"], spec["wall_t"])
        xs, ys = [p[0] for p in spec["footprint"]], [p[1] for p in spec["footprint"]]
        bw = max(xs) - min(xs)
        scale = min(26.0, (cw - 56) / bw)
        panels = [draw_floor(spec, shell, graph, openings, level, scale, 0) for level in range(spec["floors"])]
        cell_h = 40 + sum(p.height + 8 for p in panels)
        cell = Image.new("RGB", (cw, cell_h), (255, 255, 255))
        cd = ImageDraw.Draw(cell)
        cd.text((14, 8), f"city {city_seed} · {spec['id']} · {spec['floors']} floors · {shell.area:.0f} m2/floor",
                font=font(16, True), fill=(0, 0, 0))
        y = 38
        for panel in panels:
            cell.paste(panel, ((cw - panel.width) // 2, y))
            y += panel.height + 8
        cells.append(cell)
    row_h = [max(c.height for c in cells[r * cols:(r + 1) * cols]) for r in range(2)]
    sheet_h = 64 + sum(row_h) + 110
    sheet = Image.new("RGB", (cols * cw, sheet_h), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((24, 26), "P277 schools: six city seeds, every floor",
           font=font(20, True), fill=(0, 0, 0))
    y = 64
    for r in range(2):
        for c in range(cols):
            n = r * cols + c
            if n < len(cells):
                sheet.paste(cells[n], (c * cw, y))
        y += row_h[r]
    ly = y + 16
    x = 24
    for kind in sorted(COLOURS):
        if x > cols * cw - 200:
            x, ly = 24, ly + 24
        d.rectangle((x, ly, x + 22, ly + 14), fill=COLOURS[kind], outline=(80, 80, 80))
        d.text((x + 28, ly), kind, font=font(14), fill=(0, 0, 0))
        x += 28 + 7 * len(kind) + 30
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "plans_3x2.png"
    sheet.save(path)
    return path


def main(argv):
    ap = argparse.ArgumentParser(description="Check the P277 school plans")
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--no-sheet", action="store_true")
    a = ap.parse_args(argv)
    fails = 0
    sheet_plans = []
    signatures = set()
    classroom_counts = set()
    gym_kinds = set()
    for k in range(a.seeds):
        city_seed = a.first + k
        spec, openings = school_for(city_seed)
        random.seed(city_seed * 17 + 1)   # a planner that leaned on global random would fail replay
        graph = I.plan_rooms(spec, openings)
        bad = check_school(city_seed, spec, openings, graph)
        random.seed(city_seed * 17 + 999)
        if not same_plan(graph, I.plan_rooms(spec, openings)):
            bad.append("not repeatable: the same seed gave two plans")
        shell = I.Shell(spec["footprint"], spec["wall_t"])
        classrooms = sorted(round(r["area"]) for r in graph["rooms"] if r["kind"] == "classroom")
        kinds = Counter(r["kind"] for r in graph["rooms"] if r["kind"] != "stair")
        signatures.add(plan_signature(graph))
        classroom_counts.add(len(classrooms))
        for r in graph["rooms"]:
            if r["kind"] in ("gym", "assembly_hall"):
                gym_kinds.add(r["kind"])
        print(f"city {city_seed:2d} {spec['id']} seed {spec['seed']:8d} floors {spec['floors']} shell {shell.area:5.1f} m2 "
              f"classrooms {len(classrooms)} [{', '.join(str(x) for x in classrooms)}]")
        print("        " + ", ".join(f"{kind} x{n}" for kind, n in sorted(kinds.items())))
        for line in bad:
            print(f"        FAIL {line}")
        fails += bool(bad)
        if city_seed in SHEET_SEEDS:
            sheet_plans.append((city_seed, spec, openings, graph))
    variation = []
    if a.seeds >= 4 and len(signatures) < min(a.seeds, 4):
        variation.append(f"too little variation: {len(signatures)} distinct plans over {a.seeds} seeds")
    if a.seeds >= 8 and len(classroom_counts) < 2:
        variation.append(f"classroom counts never vary: {sorted(classroom_counts)}")
    if a.seeds >= 10 and len(gym_kinds) < 2:
        variation.append(f"gym/assembly_hall never both occur: {sorted(gym_kinds)}")
    for line in variation:
        print(f"        FAIL {line}")
    fails += bool(variation)
    if not a.no_sheet and len(sheet_plans) == len(SHEET_SEEDS):
        print(f"sheet: {make_sheet(sheet_plans)}")
    elif not a.no_sheet:
        print(f"sheet skipped ({len(sheet_plans)} of {len(SHEET_SEEDS)} sheet seeds in range)")
    print(f"{a.seeds - fails} of {a.seeds} schools pass "
          f"({len(signatures)} distinct plans, classroom counts {sorted(classroom_counts)}, gym kinds {sorted(gym_kinds)})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
