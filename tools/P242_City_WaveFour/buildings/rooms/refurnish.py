"""Furnishes the built library again from the room dictionaries, without rebuilding a building (P373).

    python tools/P242_City_WaveFour/buildings/rooms/refurnish.py [--check] [lib_143 ...]

Only the "furniture" of models/library/<id>.json changes: the same call library.py's `sidecars` makes, from the spec the
sidecar holds. --check writes nothing and says which sidecars would change. Then tools/unreal/city_library.py's data
asset needs writing again (MA_CITYLIB_DATA_ONLY=1)."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True

import city_layout as CL  # noqa: E402
import populate  # noqa: E402

LIBRARY = HERE.parents[3] / "models" / "library"


def furnish(eid, write):
    path = LIBRARY / f"{eid}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    spec = doc["spec"]
    city = {"seed": spec.get("seed", 0), "floor_y": CL.FLOOR_Y, "archetypes": [spec],
            "buildings": [{"id": eid, "archetype": eid, "spec": spec}]}
    furniture = json.loads(json.dumps(populate.populate_city(city), default=str))
    old = doc["furniture"]
    if furniture != old and write:
        doc["furniture"] = furniture
        path.write_text(json.dumps(doc, separators=(",", ":"), default=str), encoding="utf-8")
    return eid, len(old), len(furniture), furniture != old


def main(argv):
    write = "--check" not in argv
    ids = [a for a in argv if a != "--check"]
    ids = ids or [e["id"] for e in json.loads((LIBRARY / "library.json").read_text(encoding="utf-8"))["entries"]]
    with ProcessPoolExecutor(8) as pool:
        rows = list(pool.map(furnish, ids, [write] * len(ids)))
    changed = [r for r in rows if r[3]]
    for eid, before, after, _ in changed:
        print(f"{eid}: {before} -> {after} pieces")
    print(f"refurnish: {len(rows)} sidecars, {len(changed)} {'changed' if write else 'would change'}, "
          f"{sum(r[1] for r in rows)} -> {sum(r[2] for r in rows)} pieces")


if __name__ == "__main__":
    main(sys.argv[1:])
