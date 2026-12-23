"""Checks for topology/supermarket.py (P281). Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/topology/test_supermarket.py            20 city seeds, program + interior checks
    python tools/P242_City_WaveFour/buildings/topology/test_supermarket.py --no-sheet checks only (no sheet is written either way)
    python tools/P242_City_WaveFour/buildings/topology/test_supermarket.py --seeds 5 --first 1

For each city seed: city_layout.make_archetypes(seed) -> the supermarket archetype, copied with
spec["program"] = "supermarket" (city assignment is owned elsewhere), interior.plan_rooms(spec, openings),
then
  * check_interior.check_building (strict stair; grid walk on the first seed): reachability from the
    street door, no wall across an opening, coverage, doorway sizes, upper floors (office_floor);
  * the supermarket ground-floor program: entrance, checkout, produce, sales_floor, customer_service,
    storage, cold_storage, staff_room, bathroom, and one office/manager_office; optional deli/bakery;
    storage 1-4, no unknown ground kinds;
  * the entry room behind the street door is the entrance, the sales_floor is the largest non-stair
    room on the ground floor, and every ground room is at least 4.0 m2 (check_interior's floor);
  * every room in the link graph is reachable from the entry, every ground room has a doorway link;
  * the room dictionary tools/P242_City_WaveFour/buildings/rooms/supermarket.json: every emitted kind has a definition,
    every prop/clutter model is in assets/props/props.json, counts/against/need are well-formed, loot
    is a real table, and each room has a non-empty missing list of models not made yet;
  * deterministic replay for every seed with the global random state changed between runs; the planner
    must use only the supplied rng, and the global random state is not touched;
  * plans vary by seed (distinct ground-room signatures);
  * mixed side entrance: a mixed-use copy with a second plain street door keeps a hall room from that
    side door to the stair and still passes check_interior.
"""
import argparse
import copy
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDINGS = HERE.parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(BUILDINGS))
sys.dont_write_bytecode = True

import city_layout as C  # noqa: E402
import interior as I  # noqa: E402
from topology.test_dictionary import AGAINST, NO_PLACE  # noqa: E402
import check_interior as CI  # noqa: E402

ROOMS_JSON = BUILDINGS / "rooms" / "supermarket.json"
PROPS_JSON = ROOT / "assets" / "props" / "props.json"

GROUND_REQ = (("entrance", 1, 1), ("checkout", 1, 1), ("produce", 1, 1), ("sales_floor", 1, 1),
              ("customer_service", 1, 1), ("storage", 1, 4), ("cold_storage", 1, 1),
              ("staff_room", 1, 1), ("bathroom", 1, 1))
GROUND_OPTIONAL = (("deli", 0, 1), ("bakery", 0, 1), ("hall", 0, 1))
GROUND_KINDS = frozenset(["entrance", "checkout", "produce", "sales_floor", "customer_service",
                          "storage", "cold_storage", "staff_room", "bathroom", "office",
                          "manager_office", "deli", "bakery", "hall"])
ALLOWED_LOOT = frozenset(["Default", "Kitchen", "Office", "Living", "Bedroom"])
MIN_ROOM = 4.0


def make_case(city_seed):
    arcs, roles, ops = C.make_archetypes(city_seed)
    base = next(a for a in arcs if a["id"] == roles["supermarket"])
    spec = copy.deepcopy(base)
    spec["program"] = "supermarket"
    return spec, ops[spec["id"]]


def ground_rooms(graph):
    return [r for r in graph["rooms"] if r["floor"] == 0 and r["kind"] != "stair"]


def lit_in_floor(spec, openings, room):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    here = sorted((o for o in openings if o["floor"] == room["floor"]), key=lambda o: (o["edge"], o["u"]))
    floor = I.Floor(spec, shell, here)
    return I.lit(floor, [tuple(x) for x in room["rects"]])


def check_program(city_seed, spec, openings, graph):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    bad = []
    who = f"city {city_seed} {spec['id']}"
    rooms = graph["rooms"]
    ground = ground_rooms(graph)
    counts = Counter(r["kind"] for r in ground)
    for kind, lo, hi in GROUND_REQ + GROUND_OPTIONAL:
        n = counts[kind]
        if not lo <= n <= hi:
            bad.append(f"{who}: ground {kind} x{n} (want {lo}..{hi})")
    n_office = counts["office"] + counts["manager_office"]
    if n_office != 1:
        bad.append(f"{who}: ground office/manager_office x{n_office} (want 1)")
    # only one customer service / entrance / checkout / produce / sales floor
    for kind in ("entrance", "checkout", "produce", "sales_floor", "customer_service",
                 "cold_storage", "staff_room", "bathroom"):
        if counts[kind] != 1:
            bad.append(f"{who}: ground {kind} x{counts[kind]} (want 1)")
    unknown = sorted(set(counts) - GROUND_KINDS)
    if unknown:
        bad.append(f"{who}: unknown ground kinds {unknown}")
    # entry room is the entrance and contains the street door
    entry = next((r for r in rooms if r["id"] == graph["entry"]), None)
    if entry is None or entry["kind"] != "entrance":
        bad.append(f"{who}: entry is {entry['kind'] if entry else None}, want entrance")
    street = [o for o in openings if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
              and o["edge"] in spec["street_edges"]]
    if entry is None or not any(shell.has([tuple(x) for x in entry["rects"]], I.inner_point(spec, o))
                                for o in street):
        bad.append(f"{who}: entrance room does not hold a street door")
    # sales floor is the largest ground room
    sales = [r for r in ground if r["kind"] == "sales_floor"]
    if sales:
        other = [r for r in ground if r["kind"] != "sales_floor"]
        if other and sales[0]["area"] < max(r["area"] for r in other) - 0.05:
            top = max(other, key=lambda r: r["area"])
            bad.append(f"{who}: sales_floor {sales[0]['area']:.1f} m2 is not largest "
                       f"({top['kind']} {top['area']:.1f} m2)")
    # room size floor (check_interior also enforces its own 4.0 / small-kind rule)
    for r in ground:
        if r["area"] < MIN_ROOM - 1e-6:
            bad.append(f"{who}: {r['kind']} {r['id']} is {r['area']:.2f} m2 (< {MIN_ROOM:.1f})")
    # graph reachability explicitly from the entry
    by_id = {r["id"]: r for r in rooms}
    near = {rid: [] for rid in by_id}
    for a, b, _kind in graph["links"]:
        near[a].append(b)
        near[b].append(a)
    seen, todo = {graph["entry"]}, [graph["entry"]]
    while todo:
        for nxt in near[todo.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    if len(seen) != len(by_id):
        bad.append(f"{who}: {len(by_id) - len(seen)} rooms unreachable from the street door")
    for r in ground:
        if not near[r["id"]]:
            bad.append(f"{who}: {r['kind']} {r['id']} has no doorway link")
    # customer food areas: produce and checkout should exist with useful size
    for kind, minimum in (("sales_floor", 10.0), ("entrance", 4.0), ("checkout", 4.0),
                          ("produce", 4.0), ("customer_service", 4.0)):
        got = [r for r in ground if r["kind"] == kind]
        if not got or got[0]["area"] < minimum:
            bad.append(f"{who}: {kind} below {minimum} m2")
    # service rooms are in the back half (at least cold storage / storage not the entry room)
    for kind in ("storage", "cold_storage", "staff_room", "bathroom"):
        if counts[kind] and not any(r["kind"] == kind for r in ground if r["area"] >= MIN_ROOM):
            bad.append(f"{who}: no usable {kind}")
    return bad


def check_dictionary(emitted_kinds):
    bad = []
    if not ROOMS_JSON.is_file():
        return [f"missing dictionary {ROOMS_JSON}"]
    try:
        data = json.loads(ROOMS_JSON.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"dictionary JSON error: {exc}"]
    catalog = {x["id"]: x for x in json.loads(PROPS_JSON.read_text(encoding="utf-8"))}
    required_keys = {"stair", "hall", "corridor", "entrance", "checkout", "sales_floor", "produce",
                     "deli", "bakery", "customer_service", "storage", "cold_storage", "staff_room",
                     "office", "manager_office", "bathroom", "office_open", "meeting"}
    for key in sorted(required_keys - set(data)):
        bad.append(f"dictionary missing room key {key}")
    for kind in sorted(emitted_kinds - set(data)):
        bad.append(f"dictionary missing emitted kind {kind}")
    for kind, entry in data.items():
        if not isinstance(entry, dict):
            bad.append(f"dictionary {kind}: not an object")
            continue
        for field in ("props", "clutter", "loot", "missing"):
            if field not in entry:
                bad.append(f"dictionary {kind}: no {field}")
        if not isinstance(entry.get("props"), list):
            bad.append(f"dictionary {kind}: props not a list")
            continue
        for prop in entry["props"]:
            model = prop.get("model")
            if model not in catalog:
                bad.append(f"dictionary {kind}: unknown prop model {model!r}")
            count = prop.get("count")
            if not (isinstance(count, list) and len(count) == 2 and
                    all(isinstance(v, int) for v in count) and 0 <= count[0] <= count[1]):
                bad.append(f"dictionary {kind}: bad count for {model}: {count!r}")
            if "against" in prop and prop["against"] not in AGAINST:
                bad.append(f"dictionary {kind}: bad against {prop['against']!r} for {model}")
            if "need" in prop and not isinstance(prop["need"], bool):
                bad.append(f"dictionary {kind}: need not bool for {model}")
        clutter = entry.get("clutter", [])
        if not isinstance(clutter, list):
            bad.append(f"dictionary {kind}: clutter not a list")
        else:
            for item in clutter:
                model = item if isinstance(item, str) else item.get("model") if isinstance(item, dict) else None
                if model not in catalog:
                    bad.append(f"dictionary {kind}: unknown clutter model {item!r}")
        loot = entry.get("loot")
        if not isinstance(loot, str) or loot not in ALLOWED_LOOT:
            bad.append(f"dictionary {kind}: bad loot {loot!r}")
        missing = entry.get("missing")
        if not isinstance(missing, list) or not all(isinstance(m, str) and m for m in missing):
            bad.append(f"dictionary {kind}: missing must be a list of names")
        else:
            for name in missing:
                if name in catalog and name not in NO_PLACE:
                    bad.append(f"dictionary {kind}: missing name {name!r} is actually a prop model")
    return bad


def check_mixed_side_entrance():
    """A mixed-use supermarket with a second plain street door keeps a hall at that door."""
    bad = []
    found = None
    for city_seed in (4, 6, 10, 1, 2, 3, 5, 7, 8, 9):
        spec, openings = make_case(city_seed)
        base_doors = [o for o in openings if o["floor"] == 0 and o["kind"] == "door"]
        edges = {o["edge"] for o in base_doors}
        if len(base_doors) >= 2 and any(e not in spec["street_edges"] for e in edges):
            found = (city_seed, spec, openings, base_doors, edges)
            break
    if found is None:
        return ["mixed side entrance: no supermarket seed with a second plain door found"]
    city_seed, base_spec, openings, base_doors, door_edges = found
    spec = copy.deepcopy(base_spec)
    spec["use"] = "mixed"
    spec["street_edges"] = sorted(set(spec["street_edges"]) | {o["edge"] for o in base_doors})
    graph = I.plan_rooms(spec, openings)
    res = CI.Result()
    CI.check_building(spec, openings, graph, res, f"mixed city {city_seed}", True, False)
    bad += [f"mixed [{rule}] {what}" for rule, _who, what in res.fails]
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    entry = next((r for r in graph["rooms"] if r["id"] == graph["entry"]), None)
    side = next((o for o in base_doors if entry is None or
                 not shell.has([tuple(x) for x in entry["rects"]], I.inner_point(spec, o))), None)
    if side is None:
        bad.append(f"mixed seed {city_seed}: could not identify side door")
    else:
        pt = I.inner_point(spec, side, 0.5, 0.25)
        halls = [r for r in graph["rooms"] if r["floor"] == 0 and r["kind"] == "hall"]
        if not halls:
            bad.append(f"mixed seed {city_seed}: no hall for the side entrance")
        elif not any(shell.has([tuple(x) for x in h["rects"]], pt) for h in halls):
            bad.append(f"mixed seed {city_seed}: side door is not in the hall")
        # side hall must connect to the stair through the link graph
        near = {r["id"]: [] for r in graph["rooms"]}
        for a, b, _k in graph["links"]:
            near[a].append(b)
            near[b].append(a)
        if halls:
            hid = halls[0]["id"]
            seen, todo = {hid}, [hid]
            while todo:
                for nxt in near[todo.pop()]:
                    if nxt not in seen:
                        seen.add(nxt)
                        todo.append(nxt)
            stairs = {r["id"] for r in graph["rooms"] if r["kind"] == "stair"}
            if not stairs & seen:
                bad.append(f"mixed seed {city_seed}: side hall does not reach a stair")
    return bad


def check_lit_metrics(city_seed, spec, openings, graph):
    """Report (not fail) how many customer rooms are daylit; the plan prefers facade light."""
    ground = ground_rooms(graph)
    lit = Counter()
    total = Counter()
    for r in ground:
        if r["kind"] in ("entrance", "checkout", "produce", "sales_floor", "customer_service"):
            total[r["kind"]] += 1
            if lit_in_floor(spec, openings, r):
                lit[r["kind"]] += 1
    return lit, total


def main(argv):
    ap = argparse.ArgumentParser(description="Check topology/supermarket.py")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--no-sheet", action="store_true", help="accepted for consistency; no sheet is written")
    args = ap.parse_args(argv)
    seeds = list(range(args.first, args.first + args.seeds))
    fails = []
    emitted = set()
    signatures = []
    print(f"supermarket topology: {len(seeds)} city seeds")
    for n, city_seed in enumerate(seeds):
        spec, openings = make_case(city_seed)
        who = f"seed {city_seed} ({spec['id']}, {spec.get('shape')}, {spec['floors']} floors)"
        graph = I.plan_rooms(spec, openings)
        ground = ground_rooms(graph)
        emitted |= {r["kind"] for r in ground}
        bad = check_program(city_seed, spec, openings, graph)
        fails += bad
        res = CI.Result()
        CI.check_building(spec, openings, graph, res, who, True, n == 0)
        for rule, _who, what in res.fails:
            fails.append(f"{who}: check_interior [{rule}] {what}")
        # deterministic replay with a different global random state, all seeds
        random.seed(9000 + city_seed)
        before = random.getstate()
        graph2 = I.plan_rooms(spec, openings)
        if random.getstate() != before:
            fails.append(f"{who}: planner touched the global random state")
        if graph2 != graph:
            fails.append(f"{who}: not repeatable (same seed, different plan)")
        sig = json.dumps([[r["kind"], r["floor"], r["rects"]] for r in graph["rooms"]], sort_keys=True)
        signatures.append(sig)
        counts = Counter(r["kind"] for r in ground)
        sales = next((r["area"] for r in ground if r["kind"] == "sales_floor"), 0.0)
        lit, total = check_lit_metrics(city_seed, spec, openings, graph)
        print(f"  seed {city_seed:>4} {spec.get('shape'):<8} {spec['floors']} fl  "
              f"sales {sales:4.1f} m2  " + " ".join(f"{k}×{counts[k]}" for k in sorted(counts)))
        if n == 0:
            print(f"        daylit customer rooms: " +
                  ", ".join(f"{k} {lit[k]}/{total[k]}" for k in sorted(total)))
    # the dictionary must cover every kind actually emitted, with real prop ids
    fails += check_dictionary(emitted)
    if len(seeds) >= 5 and len(set(signatures)) < max(1, len(seeds) - 1):
        fails.append(f"plans vary too little: {len(set(signatures))} signatures across {len(seeds)} seeds")
    fails += check_mixed_side_entrance()
    if fails:
        print(f"FAIL: {len(fails)} problems")
        for line in fails[:60]:
            print(f"  {line}")
        return 1
    print(f"OK: {len(seeds)} supermarket ground floors hold the customer/service program, "
          f"are reachable, have clear walls, sales_floor largest, deterministic replay, varied seeds, "
          f"and rooms/supermarket.json covers every emitted kind")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
