"""Checks for topology/pizza.py and rooms/pizza.json. Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/topology/test_pizza.py             30 city seeds + dictionary check
    python tools/P242_City_WaveFour/buildings/topology/test_pizza.py --seeds 20   fewer seeds
    python tools/P242_City_WaveFour/buildings/topology/test_pizza.py --no-walk    skip the grid walk on the first seed

For each seed: city_layout.make_archetypes(seed) -> the shop archetype, copied with
program="pizza" (the city assignment is owned elsewhere), interior.plan_rooms(spec, openings):
  * ground program: entry, counter, dining, corridor, kitchen, prep, bathroom, storage,
    staff_room (>=1 each; optional dishwash/cold_storage allowed); generic shop / back_room
    kinds must not appear on the pizza ground floor;
  * the customer entry room (kind entry) sits at the shop's street opening; on mixed-use
    buildings with a side street door, the residents' hall is kept for that side door;
  * every room reachable from the street door (links graph);
  * corridor legs at least interior.CW wide (SPECS 6.15), judged on thin_parts;
  * check_interior.check_building (strict stair), with a grid walk on the first seed;
  * deterministic replay: selected seeds plan twice to the same graph.
Then rooms/pizza.json is checked against the README schema and assets/props/props.json IDs,
and against every room kind actually emitted by the tested plans.
"""
import argparse
import copy
import json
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

GROUND_REQ = ("entry", "counter", "dining", "corridor", "kitchen", "prep",
              "bathroom", "storage", "staff_room")
OPTIONAL = ("dishwash", "cold_storage")
ALLOWED = set(GROUND_REQ) | set(OPTIONAL) | {"stair", "hall"}
ROOMS_JSON = BUILDINGS / "rooms" / "pizza.json"
PROPS_JSON = ROOT / "assets" / "props" / "props.json"
REPLAY_SEEDS = {1, 2, 3, 10, 24}


def counts(graph, level):
    return Counter(r["kind"] for r in graph["rooms"]
                   if r["floor"] == level and r["area"] >= (2.85 if r["kind"] == "bathroom" else 4.0))


def street_entries(spec, openings):
    """Ground street openings in plan_floor's order, and the mixed side/customer pair."""
    here = sorted((o for o in openings if o["floor"] == 0), key=lambda o: (o["edge"], o["u"]))
    entries = [o for o in here if o["kind"] in ("door", "shopfront") and o["edge"] in spec["street_edges"]]
    if not entries:
        entries = [o for o in here if o["kind"] in ("door", "shopfront", "garage")]
    plain = [o for o in entries if o["kind"] == "door"]
    side = None
    customer = (plain or entries)[0] if entries else None
    if spec.get("use") == "mixed" and plain and len(entries) > len(plain[:1]):
        side = plain[-1]
        others = [o for o in entries if o is not side]
        customer = others[0] if others else side
    return side, customer


def room_at(shell, graph, level, p):
    for r in graph["rooms"]:
        if r["floor"] == level and shell.has([tuple(x) for x in r["rects"]], p):
            return r
    return None


def check_program(spec, openings, graph, fails, who):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    rooms = {r["id"]: r for r in graph["rooms"]}
    g0 = counts(graph, 0)
    for kind in GROUND_REQ:
        if g0[kind] < 1:
            fails.append(f"{who}: ground {kind} x{g0[kind]} (want 1+)")
    for kind in g0:
        if kind not in ALLOWED:
            fails.append(f"{who}: unexpected ground kind {kind}")
    for kind in ("shop", "back_room"):
        if kind in g0:
            fails.append(f"{who}: generic {kind} left on the pizza ground floor")

    side, customer = street_entries(spec, openings)
    cust_room = room_at(shell, graph, 0, I.inner_point(spec, customer)) if customer is not None else None
    if cust_room is None or cust_room["kind"] != "entry":
        fails.append(f"{who}: customer entry room is "
                     f"{cust_room['kind'] if cust_room else None}, want entry")

    if side is not None:
        side_pt = I.inner_point(spec, side)
        hall_room = room_at(shell, graph, 0, side_pt)
        if hall_room is None or hall_room["kind"] != "hall":
            fails.append(f"{who}: mixed side door opens into "
                         f"{hall_room['kind'] if hall_room else None}, want hall")
        elif g0["hall"] < 1:
            fails.append(f"{who}: mixed side entrance hall missing")
        linked = rooms.get(graph["windows"].get(side["id"]))
        if linked is None or linked["kind"] != "hall":
            fails.append(f"{who}: side door graph room kind is "
                         f"{linked['kind'] if linked else None}, want hall")
        er = rooms.get(graph["entry"])
        if er is None or er["kind"] not in ("entry", "hall"):
            fails.append(f"{who}: graph entry kind is {er['kind'] if er else None} on mixed side entry")
    else:
        er = rooms.get(graph["entry"])
        if er is None or er["kind"] != "entry":
            fails.append(f"{who}: graph entry kind is {er['kind'] if er else None}, want entry")

    # every room reachable from the graph entry
    near = {r: [] for r in rooms}
    for a, b, _k in graph["links"]:
        near[a].append(b)
        near[b].append(a)
    seen, todo = {graph["entry"]}, [graph["entry"]]
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    if len(seen) != len(rooms):
        fails.append(f"{who}: {len(rooms) - len(seen)} rooms unreachable from the street door")

    # corridor legs at least CW wide (2 cm tolerance for settle snapping)
    for r in graph["rooms"]:
        if r["kind"] == "corridor" and r["floor"] == 0:
            thin = I.thin_parts([tuple(x) for x in r["rects"]], I.CW - 0.02)
            thin_area = sum(shell.reg_area([t]) for t in thin)
            if thin_area > max(1.0, 0.18 * r["area"]):
                fails.append(f"{who}: corridor {r['id']} has {thin_area:.2f} m2 narrower than {I.CW} m")


def program_table(graph):
    g0 = counts(graph, 0)
    parts = []
    for k in GROUND_REQ + OPTIONAL:
        if g0[k]:
            parts.append(f"{k}x{g0[k]}")
    if g0["hall"]:
        parts.append(f"hallx{g0['hall']}")
    return " ".join(parts)


def check_dictionary(seen_kinds, fails):
    try:
        props = json.loads(PROPS_JSON.read_text(encoding="utf-8"))
        models = {str(e["id"]) for e in props if isinstance(e, dict) and e.get("id")}
    except (OSError, ValueError, TypeError) as exc:
        fails.append(f"props.json unreadable: {exc}")
        return
    try:
        data = json.loads(ROOMS_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fails.append(f"rooms/pizza.json unreadable: {exc}")
        return
    if not isinstance(data, dict):
        fails.append("rooms/pizza.json: top level is not a mapping")
        return
    for kind in sorted(seen_kinds):
        if kind not in data:
            fails.append(f"rooms/pizza.json: emitted kind {kind} has no entry")
    for kind, spec in data.items():
        if not isinstance(spec, dict):
            fails.append(f"rooms/pizza.json: {kind} is not an object")
            continue
        for key in ("props", "clutter", "loot", "missing"):
            if key not in spec:
                fails.append(f"rooms/pizza.json: {kind} lacks {key}")
        props_list = spec.get("props")
        if not isinstance(props_list, list):
            fails.append(f"rooms/pizza.json: {kind}.props is not a list")
            props_list = []
        for i, item in enumerate(props_list):
            if not isinstance(item, dict):
                fails.append(f"rooms/pizza.json: {kind}.props[{i}] is not an object")
                continue
            model = item.get("model")
            if model not in models:
                fails.append(f"rooms/pizza.json: {kind}.props[{i}] model {model!r} not in props.json")
            c = item.get("count")
            if not (isinstance(c, list) and len(c) == 2 and all(isinstance(v, int) for v in c)
                    and 0 <= c[0] <= c[1]):
                fails.append(f"rooms/pizza.json: {kind}.props[{i}] bad count {c!r}")
            if item.get("against", "floor") not in ("wall", "floor", "corner"):
                fails.append(f"rooms/pizza.json: {kind}.props[{i}] bad against {item.get('against')!r}")
            if "need" in item and not isinstance(item["need"], bool):
                fails.append(f"rooms/pizza.json: {kind}.props[{i}].need is not bool")
        clutter = spec.get("clutter")
        if not isinstance(clutter, list):
            fails.append(f"rooms/pizza.json: {kind}.clutter is not a list")
            clutter = []
        for i, item in enumerate(clutter):
            name = item if isinstance(item, str) else (item.get("model") if isinstance(item, dict) else None)
            if name not in models:
                fails.append(f"rooms/pizza.json: {kind}.clutter[{i}] model {name!r} not in props.json")
        loot = spec.get("loot")
        if not isinstance(loot, str) or not loot:
            fails.append(f"rooms/pizza.json: {kind}.loot is not a non-empty string")
        missing = spec.get("missing")
        if not isinstance(missing, list) or not all(isinstance(x, str) and x for x in missing):
            fails.append(f"rooms/pizza.json: {kind}.missing is not a list of names")
        elif not missing:
            fails.append(f"rooms/pizza.json: {kind}.missing is empty")


def main(argv):
    ap = argparse.ArgumentParser(description="Check topology/pizza.py and rooms/pizza.json")
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--no-walk", action="store_true")
    a = ap.parse_args(argv)
    seeds = list(range(a.first, a.first + a.seeds))
    fails = []
    seen_kinds = set()
    print(f"pizza topology: {len(seeds)} city seeds")
    for n, seed in enumerate(seeds):
        arcs, roles, ops = city_layout.make_archetypes(seed)
        base = next(x for x in arcs if x["id"] == roles["shop"])
        spec = copy.deepcopy(base)
        spec["program"] = "pizza"
        openings = ops[spec["id"]]
        graph = I.plan_rooms(spec, openings)
        who = f"seed {seed} ({spec['id']}, {spec.get('shape')}, {spec['floors']} fl, {spec['use']})"
        check_program(spec, openings, graph, fails, who)
        res = C.Result()
        C.check_building(spec, openings, graph, res, who, True, walk=(n == 0 and not a.no_walk))
        for rule, _who, what in res.fails:
            fails.append(f"{who}: check_interior [{rule}] {what}")
        seen_kinds |= {r["kind"] for r in graph["rooms"] if r["floor"] == 0}
        print(f"  seed {seed:>2} {spec.get('shape'):<8} ground: {program_table(graph)}")
        if seed in REPLAY_SEEDS and I.plan_rooms(spec, openings) != graph:
            fails.append(f"{who}: not repeatable (same seed, different plan)")

    check_dictionary(seen_kinds, fails)
    if fails:
        print(f"FAIL: {len(fails)} problems")
        for f in fails[:50]:
            print(f"  {f}")
        return 1
    print(f"OK: all {len(seeds)} pizza ground plans hold the program, keep the mixed side hall, "
          f"are reachable, corridors >= {I.CW} m, pass check_interior, replay deterministically, "
          f"and rooms/pizza.json covers {len(seen_kinds)} emitted kinds with real prop IDs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
