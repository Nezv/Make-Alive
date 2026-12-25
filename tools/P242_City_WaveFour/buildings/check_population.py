"""Validate generated room coverage and the furniture manifest before an Unreal import."""
import argparse
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from pathlib import Path

import interior
import openings
import populate

HERE = Path(__file__).resolve().parent


def generate(city, workers):
    """Share expensive floor plans across instances, then restore original lot order."""
    groups = {}
    for building in city["buildings"]:
        groups.setdefault(building["archetype"], []).append(building)
    if workers <= 1:
        return populate.populate_city(city)
    plans = city.get("exported_plans", {})
    batches = [{"buildings": lots, "floor_y": city.get("floor_y"),
                "exported_plans": {lots[0]["archetype"]: plans[lots[0]["archetype"]]} if plans else {}}
               for lots in sorted(groups.values(), key=len, reverse=True)]
    by_lot = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for rows in pool.map(populate.populate_city, batches):
            for item in rows:
                by_lot.setdefault(item["building"], []).append(item)
    return [item for b in city["buildings"] for item in by_lot.get(b["id"], [])]


def check(city, items, built=None):
    catalog = {p["id"] for p in json.loads((HERE.parents[2] / "assets/props/props.json").read_text(encoding="utf8"))}
    catalog |= {p["id"] for p in json.loads((HERE / "rooms/still.json").read_text(encoding="utf8"))}
    tables = {p.stem: json.loads(p.read_text(encoding="utf-8-sig")) for p in (HERE / "rooms").glob("*.json")}
    issues = set()
    for use, table in tables.items():
        for kind, entry in table.items():
            if not isinstance(entry.get("missing"), list):
                issues.add(f"{use}/{kind}: missing model list absent")
            for prop in entry.get("props", []):
                if prop["model"] not in catalog:
                    issues.add(f"{use}/{kind}: unknown model {prop['model']}")
                lo, hi = prop["count"]
                if not (0 <= lo <= hi):
                    issues.add(f"{use}/{kind}: invalid count")

    room_maps = {}
    meshes = {b["id"]: b for b in built["buildings"]} if built is not None else {}
    for spec in city["archetypes"]:
        mesh = meshes.get(spec["id"])
        if built is not None and (not mesh or mesh["spec"] != spec):
            issues.add(f"{spec['id']}: exported floor plan changed. Rebuild this city's models first.")
        graph = mesh["rooms"] if mesh else interior.plan_rooms(spec, openings.plan_openings(spec))
        room_maps[spec["id"]] = {room["id"]: room for room in graph["rooms"]}
    buildings = {b["id"]: b for b in city["buildings"]}
    by_building = Counter()
    for b in buildings.values():
        for room in room_maps[b["archetype"]].values():
            names = populate._dictionary_names(b["spec"], room, b)
            if not any(room["kind"] in tables.get(name, {}) for name in names):
                issues.add(f"{names[0]}: no entry for {room['kind']}")
    for item in items:
        bid = item["building"]
        b = buildings[bid]
        room = room_maps[b["archetype"]].get(item["room"])
        if room is None or room["kind"] == "stair":
            issues.add(f"{bid}: bad room {item['room']}")
        if item["model"] not in catalog or not all(map(math.isfinite, [*item["at"], item["yaw"]])):
            issues.add(f"{bid}: invalid item {item}")
        by_building[bid] += 1
    for bid in buildings.keys() - by_building.keys():
        issues.add(f"{bid} ({buildings[bid]['role']}): empty building")
    print(f"{len(items)} props, {len(by_building)}/{len(buildings)} buildings, {len(tables)} dictionaries")
    return sorted(issues)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--generate", action="store_true", help="Create a checked manifest")
    parser.add_argument("--built", type=Path, help="Compare room geometry against Blender's street_build.json")
    parser.add_argument("--workers", type=int, default=min(6, os.cpu_count() or 1))
    args = parser.parse_args()
    city = json.loads(args.city.read_text(encoding="utf8"))
    built = json.loads(args.built.read_text(encoding="utf8")) if args.built else None
    if built:
        city["exported_plans"] = {b["id"]: b for b in built["buildings"]}
        for spec in city["archetypes"]:
            if city["exported_plans"].get(spec["id"], {}).get("spec") != spec:
                parser.error(f"{spec['id']}: city and exported model differ, rebuild the models first")
    items = generate(city, args.workers) if args.generate else json.loads(args.manifest.read_text(encoding="utf8"))
    problems = check(city, items, built)
    if args.replay and items != populate.populate_city(city):
        problems.append("Repeated placement differed")
    for message in problems:
        print(message)
    if args.generate and not problems:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(items, separators=(",", ":")), encoding="utf8")
    raise SystemExit(int(bool(problems)))
