"""S022 · The street build's cache: a building is made again only when its spec, or the code that makes it, changed.
Plain Python, no bpy. tools/buildings.ps1 -Street runs it around Blender:

    plan    --street street.json --work DIR --blender EXE [--only ID|SEED] [--fresh]
            writes DIR/plan.json and DIR/todo.txt (the ids Blender has to build, comma separated; empty: none)
    finish  --work DIR --dest models/street
            takes what Blender exported into DIR, keeps it in the cache, and puts the street together in --dest

A building's key is a hash of its spec in street.json, of every module in tools/P242_City_WaveFour/buildings/ that can shape it
(all .py files but the checks, the sheets and this one) and of which Blender builds it. Entries are in
.ws/cache/street/<id>/<key>/ (ignored by git); the newest KEEP of each building stay."""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[2] / ".ws" / "cache" / "street"
KEEP = 3
# The whole game street, every building together (S013): what is drawn, and what the physics walks on.
BUDGET = {"triangles": 1_600_000, "collision": 400_000}
# The city (S132): models/city/city.json carries "archetypes", the unique buildings built once and instanced on its
# lots. The budget is on the unique archetypes; the instanced sum is printed beside it.
# 12-14: collision 400k -> 450k, the four businesses and the civic floor plans (P277-P280) add inner walls: 438k for
# seed 2611. Revisit with the city performance pass (gated until Nez asks).
CITY_BUDGET = {"triangles": 1_400_000, "collision": 450_000}


def modules() -> list[Path]:
    skip = ("check_", "street_cache", "street_plan", "city_")  # city_layout/city_plan write the specs, not meshes
    sources = list(HERE.glob("*.py")) + list((HERE / "topology").glob("*.py"))
    return [p for p in sorted(sources) if not p.name.startswith(skip + ("test_",)) and not p.stem.endswith("_sheet")]


def source_hash(blender: str) -> str:
    h = hashlib.sha256()
    for p in modules():
        h.update(p.relative_to(HERE).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    exe = Path(blender)
    h.update(f"{exe}|{exe.stat().st_size}".encode())
    return h.hexdigest()


def key(spec: dict, sources: str) -> str:
    return hashlib.sha256((sources + json.dumps(spec, sort_keys=True)).encode()).hexdigest()[:24]


def items(street: dict) -> list[dict]:
    """What is built: the city's archetypes, else the street's buildings."""
    return street.get("archetypes") or street["buildings"]


def spec_of(b: dict) -> dict:
    return b.get("spec", b)  # a street building holds its spec; a city archetype is one


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def cached(bid: str, k: str):
    folder = CACHE / bid / k
    try:
        record = read(folder / "entry.json")
    except (OSError, ValueError):
        return None
    glb = folder / record["entry"]["glb"]
    return folder if glb.is_file() and glb.stat().st_size == record["size"] else None


def plan(a) -> int:
    street = read(Path(a.street))
    buildings = items(street)
    if a.only:
        buildings = [b for b in buildings if a.only in (b["id"], str(b["seed"]))]
        if not buildings:
            print(f"!! no building '{a.only}' on this street: " + ", ".join(b["id"] for b in items(street)))
            return 1
    sources = source_hash(a.blender)
    keys = {b["id"]: key(spec_of(b), sources) for b in buildings}
    # one building asked for by name is always built
    todo = [i for i, k in keys.items() if a.fresh or a.only or not cached(i, k)]
    work = Path(a.work)
    (work / "plan.json").write_text(json.dumps({"street": str(Path(a.street).resolve()), "blender": a.blender,
                                                "sources": sources, "keys": keys, "todo": todo,
                                                "only": bool(a.only)}, indent=1), encoding="utf-8")
    (work / "todo.txt").write_text(",".join(todo), encoding="ascii")
    print(f"CACHE {len(keys) - len(todo)} of {len(keys)} buildings unchanged"
          + (f", to build: {', '.join(todo)}" if todo else ""))
    return 0


def store(bid: str, k: str, entry: dict, header: dict, glb: Path, mesh_hash) -> None:
    folder = CACHE / bid / k
    fresh = CACHE / bid / f"{k}.new"
    shutil.rmtree(fresh, ignore_errors=True)
    fresh.mkdir(parents=True)
    shutil.copyfile(glb, fresh / entry["glb"])
    (fresh / "entry.json").write_text(json.dumps({"entry": entry, "header": header, "size": glb.stat().st_size,
                                                  "mesh_hash": mesh_hash}), encoding="utf-8")
    shutil.rmtree(folder, ignore_errors=True)
    fresh.rename(folder)
    os.utime(folder)
    for old in sorted((p for p in folder.parent.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime,
                      reverse=True)[KEEP:]:
        shutil.rmtree(old, ignore_errors=True)


def finish(a) -> int:
    work = Path(a.work)
    p = read(work / "plan.json")
    made, header, hashes = {}, None, {}
    if p["todo"]:
        index = read(work / "street_build.json")
        header = {k: v for k, v in index.items() if k != "buildings"}
        made = {e["id"]: e for e in index["buildings"]}
        hashes = read(work / "hash.json")
        if set(made) != set(p["todo"]):
            print("!! Blender did not export what was asked for")
            return 1
    # code edited while Blender ran: use the result, but do not file it under a key it may not match
    steady = source_hash(p["blender"]) == p["sources"]
    if not steady:
        print("NOTE the building modules changed during the build: nothing new is kept in the cache")
    found = {}  # id -> (entry, glb file)
    for bid, k in p["keys"].items():
        if bid in made:
            glb = work / made[bid]["glb"]
            if steady:
                store(bid, k, made[bid], header, glb, hashes.get(bid))
            found[bid] = (made[bid], glb)
        else:
            folder = cached(bid, k)
            if folder is None:
                print(f"!! the cached {bid} is gone: run again")
                return 1
            record = read(folder / "entry.json")
            header = header or record["header"]
            found[bid] = (record["entry"], folder / record["entry"]["glb"])
            os.utime(folder)

    street = read(Path(p["street"]))
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    header["seed"] = street["seed"]
    entries = {i: e for i, (e, _) in found.items()}
    if p["only"]:  # the rest of the street stays as it was
        try:
            old = read(dest / "street_build.json")
            entries = {**{e["id"]: e for e in old["buildings"]}, **entries}
        except (OSError, ValueError):
            pass
    built = items(street)
    is_city = "archetypes" in street
    ordered = [entries[b["id"]] for b in built if b["id"] in entries]

    tris = sum(e["info"]["triangles"] for e in ordered)
    coll = sum(e["info"]["collision_triangles"] for e in ordered)
    budget = CITY_BUDGET if is_city else BUDGET
    over = tris > budget["triangles"] or coll > budget["collision"]
    if is_city:
        lots = [b for b in street["buildings"] if b.get("archetype") in entries]
        instanced = sum(entries[b["archetype"]]["info"]["triangles"] for b in lots)
        print(f"BUDGET city ({len(ordered)} of {len(built)} archetypes, {len(lots)} instanced lots): {tris} unique "
              f"tris of {budget['triangles']} ({instanced} instanced LOD0), {coll} unique collision tris of "
              f"{budget['collision']}: {'OVER' if over else 'within'}")
    else:
        print(f"BUDGET street ({len(ordered)} of {len(street['buildings'])} buildings): {tris} triangles of "
              f"{BUDGET['triangles']}, {coll} collision triangles of {BUDGET['collision']}: {'OVER' if over else 'within'}")
    if over:
        return 1

    for _, (entry, glb) in found.items():
        target = dest / entry["glb"]
        if not target.is_file() or target.read_bytes() != glb.read_bytes():
            shutil.copyfile(glb, target)
    if not p["only"]:
        wanted = {e["glb"] for e in ordered}
        for stray in dest.glob("*.glb"):
            if stray.name not in wanted:
                stray.unlink()
    text = json.dumps({**header, "buildings": ordered}, indent=1, default=str)
    (dest / "street_build.json").write_text(text, encoding="utf-8")
    return 0


def main(argv) -> int:
    ap = argparse.ArgumentParser(description="The street build's cache")
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("plan")
    a.add_argument("--street", required=True)
    a.add_argument("--work", required=True)
    a.add_argument("--blender", required=True)
    a.add_argument("--only")
    a.add_argument("--fresh", action="store_true")
    a = sub.add_parser("finish")
    a.add_argument("--work", required=True)
    a.add_argument("--dest", required=True)
    args = ap.parse_args(argv)
    return plan(args) if args.command == "plan" else finish(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
