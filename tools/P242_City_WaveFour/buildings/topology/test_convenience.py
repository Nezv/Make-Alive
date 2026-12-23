"""Checks for topology/convenience.py and rooms/convenience.json.

    python tools/P242_City_WaveFour/buildings/topology/test_convenience.py [--seeds 20] [--first 1] [--no-walk]

For every city seed the shop role (mixed shell) and the armory role (gas-station commercial shell)
are copied with spec["program"] = "convenience", then interior.plan_rooms plans the whole building
(the ground floor by topology/convenience.py; upper levels as before).  Checks per building:

  * check_interior.check_building accepts the plan (strict stair; first seed also grid-walked);
  * ground floor room program: sales_floor, checkout, coffee_station, cold_storage, stockroom,
    office, staff_room, restroom, stair (and seating when the plate has room);
  * the customer street door opens into sales_floor; in mixed-use buildings with a second
    street door, the side entrance is kept as a `hall` from that door to the stair core and graph
    links still reach every ground-floor room;
  * office is window-lit (interior turns a dark office back into storage);
  * sales_floor is the largest ground-floor room, rooms are not narrow fragments, and the
    service/customer and cold-storage zones share a wall with the sales floor / each other;
  * the same seed replays to the same plan (rooms, rects, links and doors).

Finally the room dictionary is validated: every ground kind the planner emits has an entry, every
model/clutter id exists in assets/props/props.json, counts are valid, every room has a `missing`
list (models tools/P168_Props_WaveThree/props does not make yet), and the required service rooms have `need` props.
"""
import argparse
import copy
import json
import sys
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

ROOMS_JSON = BUILDINGS / "rooms" / "convenience.json"
PROPS_JSON = ROOT / "assets" / "props" / "props.json"

REQUIRED = ("sales_floor", "checkout", "coffee_station", "cold_storage",
            "stockroom", "office", "staff_room", "restroom")
CUSTOMER_KINDS = ("sales_floor", "checkout", "coffee_station", "seating")
LOOT_IDS = {"Default", "Office", "Kitchen"}


def store_for(seed, role):
    """The shop or armory archetype of a city seed, copied with program convenience."""
    arch, roles, ops = C.make_archetypes(seed)
    oid = roles[role]
    spec = copy.deepcopy(next(a for a in arch if a["id"] == oid))
    spec["program"] = "convenience"
    return spec, ops[oid]


def street_entries(spec, openings):
    entries = [o for o in openings
               if o.get("floor", 0) == 0 and o["kind"] in ("door", "shopfront")
               and o["edge"] in spec["street_edges"]]
    if not entries:
        entries = [o for o in openings
                   if o.get("floor", 0) == 0 and o["kind"] in ("door", "shopfront", "garage")]
    return entries


def entry_roles(spec, openings):
    """(customer door, mixed side door or None), matching the planner's mixed-use rule."""
    entries = street_entries(spec, openings)
    if not entries:
        return None, None
    plain = [o for o in entries if o["kind"] == "door"]
    customer = (plain or entries)[0]
    side = None
    if spec.get("use") == "mixed" and plain and len(entries) > len(plain[:1]):
        side = plain[-1]
        others = [o for o in entries if o is not side]
        customer = others[0] if others else side
    return customer, side


def same_plan(a, b):
    ka = [(r["id"], r["kind"], r["floor"], tuple(tuple(x) for x in r["rects"])) for r in a["rooms"]]
    kb = [(r["id"], r["kind"], r["floor"], tuple(tuple(x) for x in r["rects"])) for r in b["rooms"]]
    la = sorted((tuple(x[:2]), x[2]) for x in a["links"])
    lb = sorted((tuple(x[:2]), x[2]) for x in b["links"])
    da = [(d["floor"], d["a"], d["b"], d["axis"], d["c"], d["u"]) for d in a["doors"]]
    db = [(d["floor"], d["a"], d["b"], d["axis"], d["c"], d["u"]) for d in b["doors"]]
    return ka == kb and la == lb and da == db and a.get("entry") == b.get("entry")


def check_building(seed, role, spec, openings, graph, walk, seen_kinds):
    fails = []
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    who = f"city {seed} {role}"
    res = CI.Result()
    CI.check_building(spec, openings, graph, res, who, True, walk)
    for rule, _w, what in res.fails:
        fails.append(f"check_interior [{rule}] {what}")

    rooms = {r["id"]: r for r in graph["rooms"]}
    ground = [r for r in graph["rooms"] if r["floor"] == 0]
    kinds = [r["kind"] for r in ground]
    counts = {k: kinds.count(k) for k in sorted(set(kinds))}
    seen_kinds.update(counts)
    for k in ("sales_floor",) + REQUIRED[1:] + ("stair",):
        if counts.get(k, 0) != 1:
            fails.append(f"ground {k} x{counts.get(k, 0)} (want 1)")
    if counts.get("seating", 0) > 1:
        fails.append(f"ground seating x{counts['seating']} (want 0-1)")

    regs = {r["kind"]: [tuple(x) for x in r["rects"]] for r in ground}
    by_id = rooms

    def area_of(kind):
        r = next((x for x in ground if x["kind"] == kind), None)
        return r["area"] if r else 0.0

    for r in ground:
        if r["kind"] == "stair":
            continue
        a = r["area"]
        if r["kind"] in REQUIRED and r["kind"] != "sales_floor" and not (4.0 <= a <= 30.0):
            fails.append(f"{r['kind']} area {a:.1f} m2 out of 4-30 m2")
        if r["kind"] in ("seating", "hall") and a < 4.0:
            fails.append(f"{r['kind']} area {a:.1f} m2 too small")
        if len(shell.components([tuple(x) for x in r["rects"]])) != 1:
            fails.append(f"{r['kind']} region is disconnected")

    sales_area = area_of("sales_floor")
    biggest = max((r["area"] for r in ground if r["kind"] not in ("stair", "sales_floor")), default=0.0)
    if sales_area < 14.0:
        fails.append(f"sales_floor only {sales_area:.1f} m2")
    if sales_area < biggest - 0.5:
        fails.append(f"sales_floor {sales_area:.1f} m2 is not the largest room ({biggest:.1f} m2)")

    # office must stay a real lit office after interior's dark-room rule
    off = next((x for x in ground if x["kind"] == "office"), None)
    if off is not None:
        oreg = [tuple(x) for x in off["rects"]]
        lit = any(o.get("floor", 0) == 0 and o["kind"] != "vent"
                  and shell.has(oreg, I.inner_point(spec, o)) for o in openings)
        if not lit:
            fails.append("office has no window")

    # entries, mixed side hall, and reachability
    customer, side = entry_roles(spec, openings)
    entry_room = by_id.get(graph["entry"])
    if side is not None:
        if counts.get("hall", 0) != 1:
            fails.append("mixed side entrance lost its hall")
        hall = next((x for x in ground if x["kind"] == "hall"), None)
        if hall is not None:
            hreg = [tuple(x) for x in hall["rects"]]
            if not shell.has(hreg, I.inner_point(spec, side)):
                fails.append("hall does not contain the side entrance")
            stair = next((x for x in ground if x["kind"] == "stair"), None)
            if stair is not None:
                sreg = [tuple(x) for x in stair["rects"]]
                if not I.usable_segments(shell, hreg, sreg, 1.2):
                    fails.append("hall does not reach the stair core")
                pair = {hall["id"], stair["id"]}
                if not any({a, b} == pair for a, b, _k in graph["links"]):
                    fails.append("hall and stair are not linked by a doorway")
            thin = I.thin_parts(hreg, I.CW - 0.02)
            if thin and shell.reg_area(thin) > max(1.0, 0.22 * hall["area"]):
                fails.append("side hall narrower than a corridor")
        if entry_room is None or entry_room["kind"] != "hall":
            fails.append(f"mixed entry room is {entry_room['kind'] if entry_room else None}, want hall")
    else:
        if counts.get("hall", 0):
            fails.append("hall on a building without a mixed side entrance")
        if entry_room is None or entry_room["kind"] != "sales_floor":
            fails.append(f"entry room is {entry_room['kind'] if entry_room else None}, want sales_floor")

    if customer is not None:
        cpt = I.inner_point(spec, customer)
        if not shell.has(regs.get("sales_floor", []), cpt):
            fails.append("customer entrance does not open into sales_floor")
    customer_facing = [tuple(regs[k]) for k in CUSTOMER_KINDS if k in regs]
    # In a mixed building the side hall can double as a shared lobby for a second shopfront;
    # it still has to be circulation that reaches the shop floor and stair.
    if side is not None and "hall" in regs:
        customer_facing.append(tuple(regs["hall"]))
    for o in street_entries(spec, openings):
        if side is not None and o is side:
            continue
        pt = I.inner_point(spec, o)
        if not any(shell.has(reg, pt) for reg in customer_facing):
            fails.append(f"customer opening {o.get('id')} does not open into a customer area")

    # graph reachability from the entry room to every ground room
    near = {rid: [] for rid in rooms}
    for a, b, _k in graph["links"]:
        if a in near and b in near:
            near[a].append(b)
            near[b].append(a)
    seen, todo = {graph["entry"]}, [graph["entry"]]
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    lost = [r["id"] for r in ground if r["id"] not in seen]
    if lost:
        fails.append(f"{len(lost)} ground rooms unreachable from entry: {', '.join(lost[:4])}")

    # functional adjacency: customer counters near the shop floor/each other, cold store by back storage
    def touch(k1, k2):
        if k1 not in regs or k2 not in regs:
            return False
        return I.touch_length(shell, regs[k1], regs[k2]) >= 1.0

    if not (touch("checkout", "sales_floor") or touch("checkout", "coffee_station")):
        fails.append("checkout shares no wall with sales_floor or coffee_station")
    if not (touch("coffee_station", "sales_floor") or touch("coffee_station", "checkout")
            or touch("coffee_station", "seating")):
        fails.append("coffee_station shares no wall with sales_floor, checkout or seating")
    if not (touch("cold_storage", "stockroom") or touch("cold_storage", "sales_floor")):
        fails.append("cold_storage shares no wall with stockroom or sales_floor")

    return fails, counts, side is not None


def check_dictionary(seen_kinds, fails):
    if not ROOMS_JSON.is_file():
        fails.append(f"missing dictionary {ROOMS_JSON}")
        return
    try:
        data = json.loads(ROOMS_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fails.append(f"rooms/convenience.json unreadable: {exc}")
        return
    props = json.loads(PROPS_JSON.read_text(encoding="utf-8"))
    ids = {x["id"] for x in props if isinstance(x, dict) and x.get("id")}
    if not isinstance(data, dict):
        fails.append("rooms/convenience.json is not a JSON object")
        return
    for kind in REQUIRED + ("stair",) + tuple(sorted(seen_kinds)):
        if kind not in data:
            fails.append(f"dictionary missing room kind {kind}")
    for kind, entry in data.items():
        if not isinstance(entry, dict):
            fails.append(f"dictionary {kind}: not an object")
            continue
        for key in ("props", "clutter", "missing"):
            if not isinstance(entry.get(key), list):
                fails.append(f"dictionary {kind}: missing list {key}")
        if "loot" in entry and entry["loot"] not in LOOT_IDS:
            fails.append(f"dictionary {kind}: unknown loot id {entry['loot']!r}")
        if kind in REQUIRED and not entry.get("props"):
            fails.append(f"dictionary {kind}: no props defined")
        if kind in REQUIRED and not any(p.get("need") for p in entry.get("props", ())):
            fails.append(f"dictionary {kind}: no required (need) prop")
        for idx, p in enumerate(entry.get("props", ())):
            if not isinstance(p, dict):
                fails.append(f"dictionary {kind} props[{idx}]: not an object")
                continue
            model = p.get("model")
            if model not in ids:
                fails.append(f"dictionary {kind} props[{idx}]: unknown model {model!r}")
            c = p.get("count")
            if not (isinstance(c, list) and len(c) == 2 and all(isinstance(v, int) for v in c)
                    and 0 <= c[0] <= c[1]):
                fails.append(f"dictionary {kind} {model}: bad count {c!r}")
            if "against" in p and p["against"] not in AGAINST:
                fails.append(f"dictionary {kind} {model}: bad against {p['against']!r}")
            if "need" in p and not isinstance(p["need"], bool):
                fails.append(f"dictionary {kind} {model}: need is not bool")
        for m in entry.get("clutter", ()):
            if m not in ids:
                fails.append(f"dictionary {kind} clutter: unknown model {m!r}")
        for m in entry.get("missing", ()):
            if not isinstance(m, str) or not m:
                fails.append(f"dictionary {kind}: bad missing entry {m!r}")
            elif m in ids and m not in NO_PLACE:
                fails.append(f"dictionary {kind}: missing lists existing model {m!r}")


def main(argv):
    ap = argparse.ArgumentParser(description="Check the convenience-store plan and dictionary")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--no-walk", action="store_true")
    a = ap.parse_args(argv)
    seeds = list(range(a.first, a.first + a.seeds))
    fails = []
    seen_kinds = set()
    plans = 0
    mixed_sides = 0
    fingerprints = set()
    print(f"convenience topology: {len(seeds)} city seeds x shop + armory shells")
    for n, seed in enumerate(seeds):
        for role in ("shop", "armory"):
            spec, openings = store_for(seed, role)
            graph = I.plan_rooms(spec, openings)
            who = f"city {seed} {role}"
            try:
                bad, counts, had_side = check_building(
                    seed, role, spec, openings, graph,
                    walk=(not a.no_walk and seed == seeds[0]), seen_kinds=seen_kinds)
            except Exception as exc:
                bad, counts, had_side = [f"check crashed: {type(exc).__name__}: {exc}"], {}, False
            fails += [f"{who}: {line}" for line in bad]
            mixed_sides += int(had_side)
            plans += 1
            if n < 3:
                again = I.plan_rooms(spec, openings)
                if not same_plan(graph, again):
                    fails.append(f"{who}: not repeatable (same seed gave two plans)")
            fps = tuple(sorted((r["kind"], round(r["area"], 1)) for r in graph["rooms"] if r["floor"] == 0))
            fingerprints.add(fps)
            g0 = [r for r in graph["rooms"] if r["floor"] == 0]
            sales = max((r["area"] for r in g0 if r["kind"] == "sales_floor"), default=0.0)
            print(f"  seed {seed:>2} {role:<6} {spec.get('shape'):<8} {spec['floors']} fl  "
                  f"sales {sales:5.1f}  " +
                  " ".join(f"{k}x{counts.get(k, 0)}" for k in REQUIRED) +
                  ("  hall" if had_side else "") +
                  ("  seating" if counts.get("seating") else ""))
            for line in bad:
                print(f"        FAIL {line}")
    check_dictionary(seen_kinds, fails)
    if len(seeds) > 1 and len(fingerprints) < 2:
        fails.append("every sampled building produced the same ground plan")
    if fails:
        print(f"FAIL: {len(fails)} problems")
        for line in fails[:60]:
            print(f"  {line}")
        return 1
    print(f"OK: {plans} convenience plans pass; mixed side halls {mixed_sides}; "
          f"dictionary {ROOMS_JSON.name} covers {len(seen_kinds)} ground kinds")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
