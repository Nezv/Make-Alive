"""Checks the burger-restaurant topology and its room dictionary. Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/topology/test_burger.py                      12 city seeds (1..12)
    python tools/P242_City_WaveFour/buildings/topology/test_burger.py --seeds 20 --first 1
    python tools/P242_City_WaveFour/buildings/topology/test_burger.py --seeds 6 --first 2611
    python tools/P242_City_WaveFour/buildings/topology/test_burger.py --replay-all

For each city seed:
  * city_layout.make_archetypes(seed) is rolled and the shop archetype (role "shop") is copied with
    spec["program"] = "burger" (the real city assignment is handled by shared registration, not here);
  * interior.plan_rooms plans the whole building and check_interior.check_building must accept it
    (street entry, nothing before an opening, coverage, doorway sizes, every room reachable);
  * the ground-floor burger program is checked: required dining/counter/kitchen/storage/bathroom;
    optional office/cold_storage only on larger plates; kinds only from the dictionary; realistic
    area bands; dining is the largest room; the counter shares a usable wall with the kitchen;
    storage touches the service zone; bathroom/dining keep the street entries clear; a mixed-use
    side door (when the archetype has one) keeps its own `hall` containing that door;
  * deterministic replay: plan_rooms is run again for a sample of seeds (all with --replay-all),
    the complete room/door/link/wall signature must match and the global random state must not
    change.  A direct burger.plan_floor replay is also done for the first seed and any side-door
    seed.
  * variation: every seed produces a distinct plan and the optional room program varies.

The room dictionary tools/P242_City_WaveFour/buildings/rooms/burger.json is checked against the README schema and the
actual prop IDs in assets/props/props.json; every ground kind the planner emits must be in the
dictionary, every prop/clutter model must exist, and every room carries a `missing` list.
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
ROOT = BUILDINGS.parents[2]
sys.path.insert(0, str(BUILDINGS))
sys.dont_write_bytecode = True

import interior as I  # noqa: E402
import city_layout  # noqa: E402
import check_interior as C  # noqa: E402
import topology.burger as B  # noqa: E402

ROOM_JSON = BUILDINGS / "rooms" / "burger.json"
PROPS_JSON = ROOT / "assets" / "props" / "props.json"

REQUIRED = ("dining", "counter", "kitchen", "storage", "bathroom")
OPTIONAL = ("office", "cold_storage")
KNOWN = set(REQUIRED) | set(OPTIONAL) | {"hall", "stair", "corridor"}
CIRC = ("stair", "hall", "corridor")

AREA_BANDS = {
    "dining": (5.5, 140.0),
    "counter": (3.5, 20.0),
    "kitchen": (6.0, 36.0),
    "storage": (2.6, 18.0),
    "bathroom": (2.5, 8.5),
    "office": (3.8, 12.0),
    "cold_storage": (3.8, 13.0),
}


# ------------------------------------------------------------------ helpers

def shop_burger(seed):
    """The role-shop archetype copied with program='burger', openings included."""
    arch, roles, ops = city_layout.make_archetypes(seed)
    base = next(a for a in arch if a["id"] == roles["shop"])
    spec = copy.deepcopy(base)
    spec["program"] = "burger"
    return spec, ops[base["id"]]


def street_entries(spec, openings):
    entries = [o for o in openings
               if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
               and o["edge"] in spec["street_edges"]]
    if not entries:
        entries = [o for o in openings
                   if o["floor"] == 0 and o["kind"] in ("door", "shopfront", "garage")]
    plain = [o for o in entries if o["kind"] == "door"]
    main = (plain or entries)[0] if entries else None
    side = None
    if spec.get("use") == "mixed" and plain and len(entries) > len(plain[:1]):
        side = plain[-1]
        others = [o for o in entries if o is not side]
        main = others[0] if others else side
    return main, side, entries


def plan_signature(plan):
    rooms = tuple((r["id"], r["floor"], r["kind"], r["unit"],
                   tuple(tuple(x) for x in r["rects"]), r["area"],
                   tuple(tuple(p) for p in r.get("polygon", [])))
                  for r in plan["rooms"])
    links = tuple(tuple(x) for x in plan["links"])
    doors = tuple((d["floor"], d["a"], d["b"], d["axis"], d["c"], d["u"], d["hole_w"], d["hole_h"], d["w"], d["h"], d["t"])
                  for d in plan["doors"])
    walls = tuple(tuple(tuple(x) for x in fw) for fw in plan["walls"])
    return (plan.get("entry"), rooms, links, doors, walls, tuple(plan.get("warnings", [])))


def room_at(shell, rooms, p):
    for r in rooms:
        region = [tuple(x) for x in r["rects"]]
        if shell.has(region, p):
            return r
    return None


def direct_ground(spec, openings):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    st = I.stair_layout(spec, shell)
    here = sorted((o for o in openings if o["floor"] == 0), key=lambda o: (o["edge"], o["u"]))
    floor = I.Floor(spec, shell, here)
    core = I.core_room(floor, st)
    stair = I.Room("stair", I.reg_merge(shell.tidy(I.reg_inter(shell.region, core))))
    free = shell.tidy(I.reg_sub(shell.region, stair.region))
    main, side, _entries = street_entries(spec, openings)
    rng = random.Random(f"interior:{spec['seed']}:ground")
    state = random.getstate()
    rooms = B.plan_floor(floor, free, st, stair, rng, main, 0, spec)
    if random.getstate() != state:
        raise AssertionError("burger.plan_floor changed global random state")
    sig = tuple((r.kind, tuple(tuple(round(v, 4) for v in x) for x in r.region)) for r in rooms)
    rng2 = random.Random(f"interior:{spec['seed']}:ground")
    rooms2 = B.plan_floor(floor, free, st, stair, rng2, main, 0, spec)
    sig2 = tuple((r.kind, tuple(tuple(round(v, 4) for v in x) for x in r.region)) for r in rooms2)
    return sig, sig2, rooms


# ------------------------------------------------------------------ dictionary check

def check_dictionary(fails):
    try:
        data = json.loads(ROOM_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fails.append(f"dictionary: cannot read {ROOM_JSON}: {exc}")
        return {}
    props = json.loads(PROPS_JSON.read_text(encoding="utf-8"))
    catalog = {p["id"] for p in props if isinstance(p, dict) and "id" in p}
    if not isinstance(data, dict) or not data:
        fails.append("dictionary: not a non-empty object")
        return {}
    for kind in ("stair",) + REQUIRED + ("hall",):
        if kind not in data:
            fails.append(f"dictionary: missing room kind {kind}")
    for kind, entry in data.items():
        if not isinstance(entry, dict):
            fails.append(f"dictionary {kind}: not an object")
            continue
        for key in ("props", "clutter", "loot", "missing"):
            if key not in entry:
                fails.append(f"dictionary {kind}: no {key}")
        plist = entry.get("props")
        if not isinstance(plist, list):
            fails.append(f"dictionary {kind}: props is not a list")
            plist = []
        seen_models = set()
        need_count = 0
        for i, p in enumerate(plist):
            if not isinstance(p, dict) or not isinstance(p.get("model"), str):
                fails.append(f"dictionary {kind} prop {i}: bad shape")
                continue
            m = p["model"]
            if m not in catalog:
                fails.append(f"dictionary {kind}: unknown prop {m}")
            if m in seen_models:
                fails.append(f"dictionary {kind}: duplicate prop {m}")
            seen_models.add(m)
            cnt = p.get("count")
            if not (isinstance(cnt, list) and len(cnt) == 2 and all(isinstance(v, int) for v in cnt)
                    and 0 <= cnt[0] <= cnt[1]):
                fails.append(f"dictionary {kind} {m}: bad count {cnt!r}")
            if "against" in p and p["against"] not in ("wall", "floor"):
                fails.append(f"dictionary {kind} {m}: bad against {p['against']!r}")
            if "need" in p and not isinstance(p["need"], bool):
                fails.append(f"dictionary {kind} {m}: need is not bool")
            if p.get("need"):
                need_count += 1
        if kind not in ("stair", "hall", "corridor") and plist and need_count == 0:
            fails.append(f"dictionary {kind}: has props but none marked need")
        clutter = entry.get("clutter")
        if not isinstance(clutter, list):
            fails.append(f"dictionary {kind}: clutter is not a list")
        else:
            for m in clutter:
                if not isinstance(m, str) or m not in catalog:
                    fails.append(f"dictionary {kind}: unknown clutter {m!r}")
        loot = entry.get("loot")
        if not isinstance(loot, str) or not loot:
            fails.append(f"dictionary {kind}: bad loot {loot!r}")
        missing = entry.get("missing")
        if not isinstance(missing, list) or not all(isinstance(m, str) and m for m in missing):
            fails.append(f"dictionary {kind}: bad missing list {missing!r}")
        else:
            for m in missing:
                if m in catalog:
                    fails.append(f"dictionary {kind}: missing {m} is actually in props.json")
            if len(set(missing)) != len(missing):
                fails.append(f"dictionary {kind}: duplicate missing names")
        if kind in ("kitchen", "counter", "dining", "storage") and not entry.get("missing"):
            fails.append(f"dictionary {kind}: expected a missing list of burger-specific props")
    emitted = set()
    return {"data": data, "emitted": emitted}


# ------------------------------------------------------------------ per-seed checks

def check_seed(seed, spec, openings, graph, fails, stats):
    who = f"seed {seed} {spec['id']}"
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    res = C.Result()
    C.check_building(spec, openings, graph, res, who, True, False)
    for rule, _who, what in res.fails:
        fails.append(f"{who}: check_interior [{rule}] {what}")

    ground = [r for r in graph["rooms"] if r["floor"] == 0 and r["kind"] != "stair"]
    kinds = Counter(r["kind"] for r in ground)
    stats["kinds"].update(kinds)
    for r in ground:
        stats["emitted"].add(r["kind"])
        if r["kind"] not in KNOWN:
            fails.append(f"{who}: unexpected burger room kind {r['kind']}")
        band = AREA_BANDS.get(r["kind"])
        if band and not (band[0] <= r["area"] <= band[1]):
            fails.append(f"{who}: {r['kind']} {r['id']} area {r['area']:.2f} m2 outside {band}")
    for kind in REQUIRED:
        if kinds.get(kind, 0) < 1:
            fails.append(f"{who}: no {kind} on the ground floor")
    for kind in OPTIONAL:
        if kinds.get(kind, 0) > 1:
            fails.append(f"{who}: {kind} x{kinds[kind]} (want 0..1)")
    if kinds.get("kitchen", 0) > 1:
        fails.append(f"{who}: kitchen x{kinds['kitchen']} (want 1)")
    if kinds.get("counter", 0) > 1:
        fails.append(f"{who}: counter x{kinds['counter']} (want 1)")

    # dining must be the largest non-circulation room
    noncirc = [r for r in ground if r["kind"] not in CIRC]
    if noncirc:
        top = max(noncirc, key=lambda r: r["area"])
        if top["kind"] != "dining":
            fails.append(f"{who}: largest room is {top['kind']} {top['area']:.1f} m2, not dining")

    # service adjacency: counter faces kitchen; storage touches kitchen or counter
    def regions(kind):
        return [tuple(x) for r in ground if r["kind"] == kind for x in r["rects"]]

    counters, kitchens = regions("counter"), regions("kitchen")
    if counters and kitchens:
        touch = I.touch_length(shell, counters, kitchens)
        if touch < 1.20:
            fails.append(f"{who}: counter shares only {touch:.2f} m with kitchen, want >= 1.20")
    stores = regions("storage")
    if stores:
        service_regs = [regions(k) for k in ("kitchen", "counter", "office", "cold_storage", "bathroom")]
        service_regs = [r for r in service_regs if r]
        touch = max((I.touch_length(shell, stores, r) for r in service_regs), default=0.0)
        if touch < 1.15:
            fails.append(f"{who}: storage shares only {touch:.2f} m with a service room, want >= 1.15")

    # street entry / mixed side entrance
    main, side, entries = street_entries(spec, openings)
    main_pt = I.inner_point(spec, main) if main is not None else None
    side_pt = I.inner_point(spec, side) if side is not None else None
    if side is not None:
        stats["side"] += 1
        halls = [r for r in ground if r["kind"] == "hall"]
        if not halls:
            fails.append(f"{who}: mixed side door has no hall")
        elif not any(room_at(shell, [h], side_pt) for h in halls):
            fails.append(f"{who}: side door does not open into the hall")
        else:
            # the side hall should give access toward the stair core
            hall_reg = [tuple(x) for h in halls for x in h["rects"]]
            stair_reg = [tuple(x) for r in graph["rooms"] if r["floor"] == 0 and r["kind"] == "stair"
                         for x in r["rects"]]
            if not I.usable_segments(shell, hall_reg, stair_reg, 1.15):
                fails.append(f"{who}: side hall does not meet the stair core")
        if main_pt is not None:
            din = [r for r in ground if r["kind"] == "dining"]
            if not any(room_at(shell, [r], main_pt) for r in din):
                fails.append(f"{who}: customer entrance is not in a dining room")
    else:
        if main_pt is not None:
            din = [r for r in ground if r["kind"] == "dining"]
            if not any(room_at(shell, [r], main_pt) for r in din):
                fails.append(f"{who}: street entrance is not in a dining room")
        if any(r["kind"] == "hall" for r in ground):
            fails.append(f"{who}: hall on a single-entry shop")

    # no service/bathroom may swallow a street entry point
    protected = [I.inner_point(spec, o) for o in entries]
    for r in ground:
        if r["kind"] in ("kitchen", "counter", "storage", "bathroom", "office", "cold_storage"):
            region = [tuple(x) for x in r["rects"]]
            if any(shell.has(region, p) for p in protected):
                fails.append(f"{who}: {r['kind']} contains a street entry point")

    stats["has_office"] += kinds.get("office", 0)
    stats["has_cold"] += kinds.get("cold_storage", 0)
    stats["dining_count"].append(kinds.get("dining", 0))


def main(argv):
    ap = argparse.ArgumentParser(description="Check burger floor plans")
    ap.add_argument("--seeds", type=int, default=12, help="city seeds to check (FIRST..FIRST+N-1)")
    ap.add_argument("--first", type=int, default=1, help="first city seed (default 1; 2611 is the reference city)")
    ap.add_argument("--replay-all", action="store_true", help="replay plan_rooms for every seed")
    a = ap.parse_args(argv)

    fails = []
    stats = {"kinds": Counter(), "emitted": set(), "side": 0, "has_office": 0,
             "has_cold": 0, "dining_count": []}
    dict_info = check_dictionary(fails)
    layouts = {}
    replay_seeds = {a.first, a.first + a.seeds // 2, a.first + a.seeds - 1}
    if a.replay_all:
        replay_seeds = set(range(a.first, a.first + a.seeds))
    replays = 0
    direct_done = 0
    side_seeds = []
    for idx, seed in enumerate(range(a.first, a.first + a.seeds)):
        spec, openings = shop_burger(seed)
        graph = I.plan_rooms(spec, openings)
        check_seed(seed, spec, openings, graph, fails, stats)
        main, side, _entries = street_entries(spec, openings)
        if side is not None and seed not in side_seeds:
            side_seeds.append(seed)
        shell = I.Shell(spec["footprint"], spec["wall_t"])
        sig = plan_signature(graph)
        layouts[seed] = sig
        ground = [r for r in graph["rooms"] if r["floor"] == 0 and r["kind"] != "stair"]
        counts = Counter(r["kind"] for r in ground)
        print(f"seed {seed:4d} {spec['shape']:<8} shell {shell.area:5.1f} m2  " +
              ", ".join(f"{k} x{n} ({','.join(str(round(r['area'], 1)) for r in ground if r['kind'] == k)})"
                        for k, n in sorted(counts.items())))
        if seed in replay_seeds:
            state = random.getstate()
            again = I.plan_rooms(spec, openings)
            if random.getstate() != state:
                fails.append(f"seed {seed}: plan_rooms changed the global random state")
            if plan_signature(again) != sig:
                fails.append(f"seed {seed}: plan_rooms replay is not deterministic")
            replays += 1
        if (idx == 0 or (side is not None and direct_done < 2)) and direct_done < 3:
            try:
                direct_sig, direct_sig2, direct_rooms = direct_ground(spec, openings)
            except AssertionError as exc:
                fails.append(f"seed {seed}: {exc}")
            else:
                if direct_sig != direct_sig2:
                    fails.append(f"seed {seed}: direct burger.plan_floor replay is not deterministic")
                if set(r.kind for r in direct_rooms if r.kind != "stair") < set(REQUIRED):
                    fails.append(f"seed {seed}: direct burger.plan_floor is missing a required kind")
                direct_done += 1
    # dictionary must cover every ground kind emitted across the checked seeds
    if dict_info.get("data"):
        for kind in sorted(stats["emitted"]):
            if kind not in dict_info["data"]:
                fails.append(f"dictionary: emitted kind {kind} is not in burger.json")

    # variation and mixed side entrance coverage
    if len(layouts) >= 2:
        distinct = len(set(layouts.values()))
        if distinct != len(layouts):
            fails.append(f"variation: only {distinct} distinct plans over {len(layouts)} seeds")
    if 1 <= a.first <= 10 <= a.first + a.seeds - 1 and stats["side"] < 1:
        fails.append("side entrance: seed 10 should have a mixed side door")
    if len(layouts) >= 10 and stats["has_office"] + stats["has_cold"] == 0:
        fails.append("variation: no optional office/cold_storage appears on any larger seed")

    print(f"\ndictionary: {len(dict_info.get('data', {}))} rooms; emitted ground kinds: {sorted(stats['emitted'])}")
    print(f"side entrances: {stats['side']} seed(s) {side_seeds}; optional office {stats['has_office']}, "
          f"cold_storage {stats['has_cold']}; dining counts {sorted(set(stats['dining_count']))}")
    print(f"room counts: " + ", ".join(f"{k} {n}" for k, n in sorted(stats["kinds"].items())))
    print(f"deterministic replay: {replays} plan_rooms seed(s); direct plan_floor: {direct_done} seed(s)")
    if fails:
        print(f"FAIL: {len(fails)} problems")
        for f in fails[:80]:
            print("  " + f)
        return 1
    print(f"OK: {a.seeds} burger seeds through plan_rooms; check_interior, room program, adjacency, "
          f"side entrance, dictionary, deterministic replay and variation hold")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
