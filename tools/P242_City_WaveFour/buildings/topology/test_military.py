"""Checks for topology/military.py (P280). Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/topology/test_military.py             20 city seeds, all three military archetypes, sheet
    python tools/P242_City_WaveFour/buildings/topology/test_military.py --no-sheet  checks only
    python tools/P242_City_WaveFour/buildings/topology/test_military.py --no-sheet --first 2611 --seeds 1  reference seed

For every seed: city_layout.make_archetypes(seed) -> the military_hq, barracks and armory specs
(spec["program"] == "military"), interior.plan_rooms(spec, openings), then per building:
  * the room program (table below): required rooms present and counts in their ranges, and no
    room kind outside the 21 documented names;
  * no non-stair room under 4.0 m2; every dormitory is at least 6.0 m2 and a long room
    (bounding-box aspect >= 1.25, instead of only one long dorm per floor);
  * the HQ room behind the street door is the guard_room, the armory weapons_vault is windowless
    whenever the floor has an unlit room, and lockable kinds are advertised by military.LOCKABLE_KINDS /
    ROOM_FLAGS (the plan keeps the existing kind names; doors come from check_interior);
  * every room reachable from the street door (links graph) and has at least one doorway link;
  * corridor width: no corridor room has more than max(0.35 m2, 3% of its area) in cells that cannot
    hold a 1.57 m square (interior.CW, SPECS 6.15), sampled with interior.thin_parts;
  * check_interior.check_building (strict stair), with a grid walk on the first seed's buildings;
  * the same seed plans twice to the same graph for EVERY seed, with a different global random state
    on the replay (the planner must use only the supplied rng);
  * plans vary by seed: every seed yields a distinct room signature per archetype (and the room-count
    mix varies too on multi-seed runs).
Writes work/gated/topology/military/plans_3x2.png: the first six seeds, all three military
buildings, every floor, rooms coloured and labelled by kind.
"""
import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDINGS = HERE.parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(BUILDINGS))
sys.dont_write_bytecode = True

import city_layout  # noqa: E402
import interior as I  # noqa: E402
import check_interior as C  # noqa: E402
from topology import military as M  # noqa: E402

SEEDS = list(range(1, 21))
OUT = ROOT / "work" / "gated" / "topology" / "military" / "plans_3x2.png"
KEYS = ("military_hq", "barracks", "armory")
MIN_ROOM = 4.0
DORM_MIN_AREA = 6.0
DORM_MIN_ASPECT = 1.25

# aggregate room ranges per building (kind: (min, max)); kinds not listed are not part of the program
PROGRAM = {
    "military_hq": {
        "guard_room": (1, 1), "operations_room": (1, 1), "briefing_room": (3, 3), "office": (5, 8),
        "radio_room": (2, 2), "medical_bay": (2, 2), "armory": (1, 1), "storage": (3, 18),
        "toilet": (3, 3), "corridor": (3, 3),
    },
    "barracks_1": {
        "dormitory": (2, 3), "shower_block": (1, 1), "mess_hall": (1, 1), "kitchen": (1, 1),
        "locker_room": (1, 1), "sergeant_room": (1, 1), "laundry": (1, 1), "corridor": (1, 2),
    },
    "barracks_2": {
        "dormitory": (2, 3), "shower_block": (2, 2), "mess_hall": (1, 1), "kitchen": (1, 1),
        "locker_room": (2, 2), "sergeant_room": (1, 1), "laundry": (1, 1), "storage": (0, 7),
        "corridor": (2, 3),
    },
    "armory_1": {
        "weapons_vault": (1, 1), "ammo_store": (1, 1), "issue_counter": (1, 1), "workshop": (1, 1),
        "office": (1, 1), "storage": (1, 4), "corridor": (1, 2),
    },
    "armory_2": {
        "weapons_vault": (1, 1), "ammo_store": (1, 1), "issue_counter": (1, 1), "workshop": (1, 1),
        "office": (1, 1), "storage": (4, 9), "toilet": (1, 1), "corridor": (2, 3),
    },
}

# per-floor required rooms (through plan_rooms floors): kind: (min, max)
FLOOR_PROGRAM = {
    ("military_hq", 0): {"guard_room": (1, 1), "operations_room": (1, 1), "briefing_room": (1, 1),
                         "office": (1, 2), "armory": (1, 1), "storage": (1, 7), "toilet": (1, 1),
                         "corridor": (1, 1)},
    ("military_hq", 1): {"briefing_room": (1, 1), "medical_bay": (1, 1), "office": (2, 3),
                         "radio_room": (1, 1), "storage": (1, 12), "toilet": (1, 1), "corridor": (1, 1)},
    ("military_hq", 2): {"briefing_room": (1, 1), "medical_bay": (1, 1), "office": (2, 3),
                         "radio_room": (1, 1), "storage": (1, 12), "toilet": (1, 1), "corridor": (1, 1)},
    ("barracks", 0): {"mess_hall": (1, 1), "kitchen": (1, 1), "shower_block": (1, 1), "locker_room": (1, 1),
                      "sergeant_room": (1, 1), "laundry": (1, 1), "corridor": (1, 2)},
    ("armory", 0): {"weapons_vault": (1, 1), "ammo_store": (1, 1), "issue_counter": (1, 1),
                    "office": (1, 1), "storage": (1, 4), "corridor": (1, 2)},
}


def counts(graph, floors=None, level=None):
    return Counter(r["kind"] for r in graph["rooms"]
                   if r["kind"] != "stair" and (level is None or r["floor"] == level)
                   and (floors is None or floors == 1 or r["floor"] < floors))


EXPECTED_KINDS = frozenset().union(*(set(v) for v in PROGRAM.values()))


def program_key(key, floors):
    return f"{key}_{floors}" if key in ("barracks", "armory") else key


def room_bbox(room):
    return I.reg_bbox([tuple(x) for x in room["rects"]])


def room_aspect(room):
    bb = room_bbox(room)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    return max(w, h) / max(min(w, h), 0.1)


def corridor_thin(shell, room):
    """Area of the corridor room that cannot hold a 1.57 m square (interior.thin_parts), and the share."""
    rects = [tuple(x) for x in room["rects"]]
    thin = I.thin_parts(rects, I.CW - 0.02)
    area = sum(shell.reg_area([t]) for t in thin)
    return area, (area / max(room["area"], 0.01))


def lit_room(spec, openings, room):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    here = sorted((o for o in openings if o["floor"] == room["floor"]), key=lambda o: (o["edge"], o["u"]))
    floor = I.Floor(spec, shell, here)
    return I.lit(floor, [tuple(x) for x in room["rects"]])


def check_building_program(spec, openings, graph, key, fails, who, stats):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    floors = spec["floors"]
    rooms = {r["id"]: r for r in graph["rooms"]}
    agg = counts(graph)
    req = PROGRAM[program_key(key, floors)]
    for kind, (lo, hi) in req.items():
        n = agg[kind]
        if not lo <= n <= hi:
            fails.append(f"{who}: {kind} x{n} (want {lo}..{hi})")
    for level in range(floors):
        cf = counts(graph, level=level)
        keyf = (key, level)
        if keyf in FLOOR_PROGRAM:
            for kind, (lo, hi) in FLOOR_PROGRAM[keyf].items():
                n = cf[kind]
                if not lo <= n <= hi:
                    fails.append(f"{who} floor {level}: {kind} x{n} (want {lo}..{hi})")
        if key == "barracks" and level == 1:
            for kind, lo, hi in (("dormitory", 2, 3), ("shower_block", 1, 1), ("locker_room", 1, 1),
                                 ("corridor", 1, 1), ("storage", 0, 4)):
                n = cf[kind]
                if not lo <= n <= hi:
                    fails.append(f"{who} floor {level}: {kind} x{n} (want {lo}..{hi})")
        if key == "armory" and floors == 1 and level == 0:
            if cf["workshop"] != 1:
                fails.append(f"{who} floor 0: workshop x{cf['workshop']} (want 1)")
        if key == "armory" and floors == 2 and level == 1:
            for kind, lo, hi in (("workshop", 1, 1), ("toilet", 1, 1), ("corridor", 1, 1),
                                 ("storage", 2, 5)):
                n = cf[kind]
                if not lo <= n <= hi:
                    fails.append(f"{who} floor {level}: {kind} x{n} (want {lo}..{hi})")
    # barracks: EVERY dormitory is a long, lit bunk room, sized for bunks (tiny plate down to 6 m2)
    if key == "barracks":
        for level in range(floors):
            dorms = [r for r in graph["rooms"] if r["floor"] == level and r["kind"] == "dormitory"]
            for r in dorms:
                aspect = room_aspect(r)
                stats["min_dorm_aspect"] = min(stats["min_dorm_aspect"], aspect)
                if r["area"] < DORM_MIN_AREA:
                    fails.append(f"{who} floor {level}: dormitory {r['id']} {r['area']:.2f} m2 "
                                 f"(want >= {DORM_MIN_AREA:.1f})")
                if aspect < DORM_MIN_ASPECT:
                    fails.append(f"{who} floor {level}: dormitory {r['id']} aspect {aspect:.2f} "
                                 f"(want >= {DORM_MIN_ASPECT:.2f})")
    # HQ: the room behind the street door is the guard room
    if key == "military_hq":
        entry = rooms.get(graph["entry"])
        if entry is None or entry["kind"] != "guard_room":
            fails.append(f"{who}: entry room is {entry['kind'] if entry else None}, want guard_room")
        for kind in ("guard_room", "armory"):
            if kind not in M.LOCKABLE_KINDS or not M.room_flags(kind).get("lockable"):
                fails.append(f"{who}: {kind} is not advertised in military.LOCKABLE_KINDS/ROOM_FLAGS")
            if kind in M.LOCKABLE_KINDS and agg[kind] < 1:
                fails.append(f"{who}: lockable {kind} missing")
    # windowless weapons vault when the shell offers a dark room on that floor
    if key == "armory":
        for kind in ("weapons_vault", "ammo_store"):
            if kind not in M.LOCKABLE_KINDS or not M.room_flags(kind).get("lockable"):
                fails.append(f"{who}: {kind} is not advertised in military.LOCKABLE_KINDS/ROOM_FLAGS")
            if kind in M.LOCKABLE_KINDS and agg[kind] < 1:
                fails.append(f"{who}: lockable {kind} missing")
        for v in (r for r in graph["rooms"] if r["kind"] == "weapons_vault"):
            others = [r for r in graph["rooms"] if r["floor"] == v["floor"] and r["id"] not in (v["id"],)
                      and r["kind"] != "stair"]
            if lit_room(spec, openings, v) and any(not lit_room(spec, openings, o) for o in others):
                fails.append(f"{who}: weapons_vault {v['id']} has a window while dark floor exists")
            stats["vault_unlit"] += 0 if lit_room(spec, openings, v) else 1
            stats["vault_n"] += 1
    # reachable from the street door, and every room has a doorway link
    near = {r: [] for r in rooms}
    degree = Counter()
    for a, b, kind in graph["links"]:
        near[a].append(b)
        near[b].append(a)
        if kind == "doorway":
            degree[a] += 1
            degree[b] += 1
    seen, todo = {graph["entry"]}, [graph["entry"]]
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    if len(seen) != len(rooms):
        fails.append(f"{who}: {len(rooms) - len(seen)} rooms unreachable from the street door")
    for r in graph["rooms"]:
        if r["floor"] < floors and r["kind"] != "stair" and degree[r["id"]] == 0:
            fails.append(f"{who} floor {r['floor']}: {r['kind']} {r['id']} has no doorway")
        if r["floor"] < floors and r["kind"] in M.LOCKABLE_KINDS:
            stats["lockable_n"] += 1
    # corridor width: cells narrower than 1.57 m must be a tiny share only
    for r in graph["rooms"]:
        if r["kind"] != "corridor" or r["floor"] >= floors:
            continue
        ta, share = corridor_thin(shell, r)
        stats["corr_thin_max"] = max(stats["corr_thin_max"], ta)
        stats["corr_share_max"] = max(stats["corr_share_max"], share)
        if ta > max(0.35, 0.03 * r["area"]):
            fails.append(f"{who} floor {r['floor']}: corridor {r['id']} has {ta:.2f} m2 narrower than {I.CW} m")
    # room sizes and kinds: no slivers (including storage) and only the documented kind names
    for r in graph["rooms"]:
        if r["floor"] >= floors or r["kind"] == "stair":
            continue
        stats["min_room"] = min(stats["min_room"], r["area"])
        stats["max_room"] = max(stats["max_room"], r["area"])
        if r["kind"] not in EXPECTED_KINDS:
            fails.append(f"{who} floor {r['floor']}: unexpected room kind {r['kind']!r} ({r['id']})")
        if r["area"] < MIN_ROOM:
            fails.append(f"{who} floor {r['floor']}: {r['kind']} {r['id']} is {r['area']:.2f} m2 "
                         f"(want >= {MIN_ROOM:.1f} m2)")


def program_table(spec, graph, key):
    floors = spec["floors"]
    agg = counts(graph)
    req = PROGRAM[program_key(key, floors)]
    return " ".join(f"{k}x{agg[k]}" for k in req)


def plan_digest(graph):
    """Canonical hash of a room graph (used for replay equality and cross-seed variation)."""
    blob = json.dumps(graph, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ the sheet

COLOURS = {
    "stair": (214, 205, 188), "corridor": (232, 226, 214), "guard_room": (250, 226, 170),
    "operations_room": (240, 200, 180), "briefing_room": (240, 232, 180), "radio_room": (206, 224, 242),
    "medical_bay": (208, 238, 216), "armory": (214, 198, 232), "storage": (234, 231, 227),
    "toilet": (196, 226, 246), "office": (224, 230, 242), "dormitory": (248, 216, 204),
    "shower_block": (200, 230, 232), "mess_hall": (246, 234, 200), "kitchen": (226, 240, 206),
    "locker_room": (226, 224, 240), "sergeant_room": (242, 224, 200), "laundry": (210, 228, 240),
    "weapons_vault": (206, 188, 222), "ammo_store": (228, 208, 196), "issue_counter": (242, 230, 196),
    "workshop": (222, 226, 206),
}


def font(size, bold=False):
    from PIL import ImageFont
    for name in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def fit_font(draw, text, max_w, bold=True):
    for size in (10, 9, 8, 7, 6, 5):
        f = font(size, bold)
        if draw.textlength(text, font=f) <= max_w:
            return f, size
    return font(5, bold), 5


def draw_floor(spec, shell, graph, openings, level, scale):
    from PIL import Image, ImageDraw
    xs = [p[0] for p in spec["footprint"]]
    ys = [p[1] for p in spec["footprint"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pad, head = 5, 15
    w, h = int((x1 - x0) * scale) + 2 * pad, int((y1 - y0) * scale) + 2 * pad + head
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)

    def px(p):
        return (pad + (p[0] - x0) * scale, pad + head + (y1 - p[1]) * scale)

    def rect(r, **kw):
        a, b = px((r[0], r[1])), px((r[2], r[3]))
        d.rectangle((a[0], b[1], b[0], a[1]), **kw)

    d.text((pad, 2), "ground" if level == 0 else f"floor {level}", font=font(9, True), fill=(30, 30, 30))
    d.polygon([px(p) for p in spec["footprint"]], fill=(90, 86, 82))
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
        c, u, half, t = door["c"], door["u"], door["hole_w"] / 2, door["t"] / 2 + 0.02
        gap = (c - t, u - half, c + t, u + half) if door["axis"] == "x" else (u - half, c - t, u + half, c + t)
        rect(gap, fill=(255, 255, 255))
        for end in (u - half, u + half):
            a, b = ((c - t, end), (c + t, end)) if door["axis"] == "x" else ((end, c - t), (end, c + t))
            d.line((px(a), px(b)), fill=(176, 108, 40), width=1)
    for op in openings:
        if op["floor"] != level:
            continue
        a, along, n = I.opening_frame(spec, op)
        pts = [(a[0] + along[0] * u + n[0] * v, a[1] + along[1] * u + n[1] * v)
               for u, v in ((op["u"], 0), (op["u"] + op["w"], 0),
                            (op["u"] + op["w"], spec["wall_t"]), (op["u"], spec["wall_t"]))]
        colour = (200, 120, 40) if op["kind"] in ("door", "shopfront") else (130, 184, 220)
        d.polygon([px(p) for p in pts], fill=colour)
    for room in rooms:
        if room["area"] < 3.5:
            continue
        best = max(room["rects"], key=lambda r: min(r[2] - r[0], r[3] - r[1]) * 3 + (r[2] - r[0]) * (r[3] - r[1]) * 0.1)
        spot = ((best[0] + best[2]) / 2, (best[1] + best[3]) / 2)
        room_w = max((best[2] - best[0]) * scale, (best[3] - best[1]) * scale * 0.75)
        f, sz = fit_font(d, room["kind"], max(24, room_w * 1.18))
        cx, cy = px(spot)
        d.text((cx, cy - 1), room["kind"], font=f, fill=(20, 20, 20), anchor="mm")
    return img


def make_sheet(cases, path):
    """cases: [(seed, {key: (spec, graph, openings)})] -> 3x2 sheet of seeds, three archetypes x every floor."""
    from PIL import Image, ImageDraw
    cells = []
    for seed, data in cases:
        shots = []
        for key in KEYS:
            spec, graph, openings = data[key]
            shell = I.Shell(spec["footprint"], spec["wall_t"])
            scale = 11
            floors = [draw_floor(spec, shell, graph, openings, lv, scale) for lv in range(spec["floors"])]
            row_w = 18 + sum(f.width for f in floors) + 6 * (len(floors) - 1)
            row_h = max(f.height for f in floors) + 4
            shots.append((key, spec, floors, row_w, row_h))
        cw = max(r[3] for r in shots) + 18
        ch = sum(r[4] for r in shots) + 12 * len(shots) + 24
        cell = Image.new("RGB", (cw, ch), (255, 255, 255))
        d = ImageDraw.Draw(cell)
        d.text((8, 5), f"seed {seed}", font=font(13, True), fill=(0, 0, 0))
        y = 22
        for key, spec, floors, row_w, row_h in shots:
            label = {"military_hq": "HQ", "barracks": "BAR", "armory": "ARM"}[key]
            d.text((8, y + 16), label, font=font(9, True), fill=(80, 40, 20))
            x = 42
            for f in floors:
                cell.paste(f, (x, y))
                x += f.width + 6
            y += row_h + 12
        cells.append(cell)
    cols, rows = 3, 2
    cw = max(c.width for c in cells)
    ch = max(c.height for c in cells)
    sheet = Image.new("RGB", (cols * cw + 20, rows * ch + 118), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((16, 10), "military post floor plans (P280): 6 seeds, HQ / barracks / armory, every floor",
           font=font(18, True), fill=(0, 0, 0))
    for i, cell in enumerate(cells):
        sheet.paste(cell, (10 + (i % cols) * cw, 40 + (i // cols) * ch))
        d.rectangle((10 + (i % cols) * cw, 40 + (i // cols) * ch,
                     10 + (i % cols) * cw + cell.width - 1, 40 + (i // cols) * ch + cell.height - 1),
                    outline=(185, 185, 185), width=2)
    ly = 40 + 2 * ch + 12
    d.text((16, ly), "kinds:", font=font(14, True), fill=(0, 0, 0))
    x = 90
    kinds = ["corridor", "guard_room", "operations_room", "briefing_room", "office", "radio_room",
             "medical_bay", "armory", "weapons_vault", "ammo_store", "issue_counter", "workshop",
             "dormitory", "shower_block", "mess_hall", "kitchen", "locker_room", "sergeant_room",
             "laundry", "toilet", "storage"]
    for kind in kinds:
        wlabel = d.textlength(kind, font=font(11, True))
        if x + 24 + wlabel > sheet.width - 10:
            x = 16
            ly += 24
        d.rectangle((x, ly, x + 16, ly + 14), fill=COLOURS.get(kind, (240, 240, 240)), outline=(52, 50, 48))
        d.text((x + 20, ly), kind, font=font(11, True), fill=(0, 0, 0))
        x += 32 + wlabel + 8
    d.text((16, ly + 28), "orange ticks = doorways · blue/white gaps in the outer wall = windows · orange blocks = street doors",
           font=font(11), fill=(70, 70, 70))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    print(f"wrote {path} ({sheet.width}x{sheet.height})")
    return path


# ------------------------------------------------------------------ main

def main(argv):
    ap = argparse.ArgumentParser(description="Check topology/military.py (P280)")
    ap.add_argument("--no-sheet", action="store_true")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--first", type=int, default=1)
    a = ap.parse_args(argv)
    seeds = list(range(a.first, a.first + a.seeds))
    fails = []
    cases = []
    stats = {"corr_thin_max": 0.0, "corr_share_max": 0.0, "vault_unlit": 0, "vault_n": 0,
             "min_room": 99.0, "max_room": 0.0, "min_dorm_aspect": 99.0, "lockable_n": 0}
    signatures = {key: {} for key in KEYS}
    count_mix = {key: set() for key in KEYS}
    for kind in M.LOCKABLE_KINDS:
        if kind not in EXPECTED_KINDS:
            fails.append(f"military.LOCKABLE_KINDS has unknown kind {kind!r}")
    for kind, flags in M.ROOM_FLAGS.items():
        if not flags.get("lockable"):
            fails.append(f"military.ROOM_FLAGS[{kind!r}] is not marked lockable")
    print(f"military topology: {len(seeds)} city seeds, 3 archetypes each")
    for seed in seeds:
        arcs, roles, ops = city_layout.make_archetypes(seed)
        data = {}
        for key in KEYS:
            aid = roles[key]
            spec = next(x for x in arcs if x["id"] == aid)
            openings = ops[aid]
            graph = I.plan_rooms(spec, openings)
            who = f"seed {seed} {key} ({spec['shape']}, {spec['floors']} fl)"
            check_building_program(spec, openings, graph, key, fails, who, stats)
            res = C.Result()
            C.check_building(spec, openings, graph, res, who, True, walk=(seed == seeds[0]))
            for rule, _w, what in res.fails:
                fails.append(f"{who}: check_interior [{rule}] {what}")
            # deterministic replay for every seed/archetype after perturbing global random state
            random.seed(seed * 131 + KEYS.index(key) * 977 + 5)
            replay = I.plan_rooms(spec, openings)
            digest = plan_digest(graph)
            if replay != graph or plan_digest(replay) != digest:
                fails.append(f"{who}: not repeatable (same seed, different plan)")
            # variation: every seed gets a distinct full-graph signature per archetype
            if digest in signatures[key]:
                fails.append(f"{who}: identical plan to seed {signatures[key][digest]}")
            else:
                signatures[key][digest] = seed
            count_mix[key].add(tuple(sorted(counts(graph).items())))
            data[key] = (spec, graph, openings)
            print(f"  seed {seed:>2} {key:11} {spec['shape']:<8} {spec['floors']} fl  {program_table(spec, graph, key)}")
        if len(cases) < 6:
            cases.append((seed, data))
    if len(seeds) >= 8:
        for key in KEYS:
            if len(count_mix[key]) < 2:
                fails.append(f"{key}: room-count mix never varies across {len(seeds)} seeds")
    for key in KEYS:
        if len(signatures[key]) < len(seeds):
            fails.append(f"{key}: only {len(signatures[key])} distinct plans across {len(seeds)} seeds")
    if not a.no_sheet:
        make_sheet(cases, OUT)
    unique_total = sum(len(signatures[key]) for key in KEYS)
    print(f"rooms {stats['min_room']:.2f}-{stats['max_room']:.1f} m2 · "
          f"min dorm aspect {stats['min_dorm_aspect']:.2f} · "
          f"corridor thin cells max {stats['corr_thin_max']:.2f} m2 ({stats['corr_share_max'] * 100:.1f}%) · "
          f"weapons vault unlit {stats['vault_unlit']}/{stats['vault_n']} · "
          f"lockable rooms {stats['lockable_n']} · distinct plans {unique_total}/{len(seeds) * len(KEYS)}")
    if fails:
        print(f"FAIL: {len(fails)} problems")
        for f in fails[:60]:
            print("  " + f)
        return 1
    print(f"OK: all {len(seeds)} seeds x 3 military archetypes hold the program, are reachable, "
          f"rooms >= {MIN_ROOM:.1f} m2, dorms long, corridors >= {I.CW} m, replay exactly, "
          f"vary by seed, and pass check_interior (seed {seeds[0]} walked on the grid)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
