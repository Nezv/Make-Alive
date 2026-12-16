"""Check editor Content or a UE -ListContainer CSV against the current city library."""
import argparse
import ast
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "models/library"
CONTENT = ROOT / "unreal/Content"


def pair(model):
    if model.endswith("_closed"):
        return model[:-7] + "_open"
    if model.endswith("_full"):
        return model[:-5] + "_empty"
    return model + "_open"


def audit_play(path):
    """Check a -MAProbeNewGame -MACityProbe run after streaming has drained."""
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()

    def last(marker):
        return next((s for s in reversed(lines) if marker in s), "")

    def numbers(marker):
        # The parenthesized door breakdown reuses "library" for door slots.
        line = re.sub(r"\([^)]*\)", "", last(marker))
        return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", line)}

    world = numbers("CITYRUNTIME summary")
    gameplay = numbers("CITYGAMEPLAY summary")
    done = numbers("CITYGAMEPLAY stream done:")
    seed = world.get("seed")
    count = world.get("buildings")
    # Initial placed includes the searchable items in the first streaming burst.
    placed = gameplay.get("placed", 0) - gameplay.get("searchable", 0) + done.get("containers", 0)
    checks = {
        "menu seed": seed and f"runtime city (city seed {seed})" in last("DICE start:")
                     and gameplay.get("seed") == seed,
        "ground": "ground_hit=yes" in last("CITYPROBE spawn:"),
        "buildings": count and count == world.get("library_mesh") == world.get("collision_mesh")
                     == gameplay.get("library") == done.get("buildings"),
        "fallbacks": world.get("grey_box") == world.get("tree_fallback") == 0,
        "props": placed > 0 and placed == gameplay.get("furniture")
                 and gameplay.get("pair_missing") == gameplay.get("mesh_missing") == 0,
        "stream": "0 buildings left" in last("CITYPROBE end:") and bool(done),
    }
    errors = [key for key, passed in checks.items() if not passed]
    print(f"{path.name} seed {seed}, {count} buildings, {placed} props, failures {errors}")
    return bool(errors)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--container", type=Path)
    cli.add_argument("--play", type=Path, action="append", default=[])
    args = cli.parse_args()
    if args.container:
        with args.container.open(encoding="utf-8-sig", newline="") as f:
            files = {row["Filename"].split("MakeAlive/Content/")[-1].lower()
                     for row in csv.DictReader(f, skipinitialspace=True)}
    else:
        files = {p.relative_to(CONTENT).as_posix().lower() for p in CONTENT.rglob("*") if p.is_file()}
    entries = json.loads((LIB / "library.json").read_bytes())["entries"]
    ids = [e["id"] for e in entries]
    furniture = [f for name in ids for f in json.loads((LIB / (name + ".json")).read_bytes())["furniture"]]
    models = {f["model"] for f in furniture}
    pairs = {pair(f["model"]) for f in furniture if f.get("loot")}
    print(f"{len(ids)} archetypes, {len(furniture)} placements")
    trees = json.loads((ROOT / "assets/trees/trees.json").read_bytes())
    cover = json.loads((ROOT / "assets/props/street_cover/street_cover.json").read_bytes())
    heroes = ["MHC_HeroFemale", "MHC_HeroMale"]
    placer = ast.parse((ROOT / "tools/unreal/place_barricades.py").read_text(encoding="utf-8"))
    kinds = next(ast.literal_eval(n.value) for n in placer.body
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "KIND_GREY")
    vehicles = [e["id"] for p in sorted((ROOT / "assets/vehicles").glob("*.json"))
                for e in json.loads(p.read_bytes())["entries"]]
    hair = CONTENT / "Authored/Characters/Hair/Roster"
    checks = {
        "maps": ["Maps/Menu.umap", "Maps/RuntimeCity.umap"],
        "trees": [f"CityKit/Trees/{s['id']}/{s['id']}.uasset" for s in trees],
        "cover": [f"CityKit/Cover/{s['id']}/{s['id']}.uasset" for s in cover],
        "barricade materials": [f"CityKit/Materials/M_Barricade_{k}.uasset" for k in kinds],
        "water": ["CityKit/Materials/M_CityWater.uasset"],
        "ground surfaces": [f"CityKit/Materials/MI_City{s}.uasset" for s in
                            "Grass Lawn Asphalt Dirt Pavement Plaza Lot Crop CropRow Pasture Concrete Bed".split()],
        "survivors": [f"Survivors/SK_{sex}_{part}.uasset" for sex in ("male", "female")
                      for part in ("body", "head")],
        "hero blueprints": [f"Characters/Hero/MetaHumans/{h}/BP_{h}.uasset" for h in heroes],
        "MetaHuman faces": [f"Characters/Hero/MetaHumans/{h}/Face/SKM_{h}_FaceMesh.uasset"
                            for h in heroes],
        "Wave 2 bodies": [f"Authored/Characters/BodyWave2/SKM_W2_{sex}.uasset"
                          for sex in ("Male", "Female")],
        "survivor presets": [f"Authored/Data/Survivors/DA_Survivor_{sex}.uasset"
                             for sex in ("Male", "Female")],
        "hair meshes": sorted(p.relative_to(CONTENT).as_posix() for p in hair.rglob("SKM_Hair_*.uasset")),
        "vehicles": [f"Vehicles/{v}.uasset" for v in vehicles],
        "library": ["CityLib/CityLibrary.uasset"],
        "buildings": [f"CityLib/{n}/{n}.uasset" for n in ids],
        "collision": [f"CityLib/{n}/{n}_col.uasset" for n in ids],
        "props": sorted(f"Props/{n}/{n}.uasset" for n in models),
        "loot pairs": sorted(f"Props/{n}/{n}.uasset" for n in pairs),
    }
    failed = False
    for label, paths in checks.items():
        missing = [p for p in paths if p.lower() not in files]
        failed |= not paths or bool(missing)
        print(f"{label}: {len(paths)-len(missing)}/{len(paths)}", *missing[:3])
    if not args.container:
        lighting = ROOT / "unreal/Plugins/MALighting/Content/Materials"
        for name in ("M_MAWindow", "M_MALampGlass", "M_MAPole", "M_MAGlass", "M_MABuilding"):
            if not (lighting / f"{name}.uasset").is_file():
                print("Missing lighting material", name)
                failed = True
        for name in ids + ["library"]:
            path = CONTENT / "Authored/CityGen" / (name + ".json")
            if not path.exists() or path.read_bytes() != (LIB / path.name).read_bytes():
                print("Missing or stale", path)
                failed = True
    for path in args.play:
        failed |= audit_play(path)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
