"""Unreal editor: every room prop the runtime city can place, imported into /Game/Props (P306).

    python tools/night/turn.py --ue --stall 40 -- <UnrealEditor-Cmd.exe> unreal/MakeAlive.uproject -run=pythonscript
        -script=tools/unreal/city_props.py -unattended -nosplash -nopause -NoSound -NullRHI

The runtime city (MACityGameplay.cpp) furnishes each library building from the furniture lists of the UMACityLibrary
data asset (tools/unreal/city_library.py, from models/library/<id>.json) and loads each piece's mesh from
/Game/Props/<model>/<model>; a searchable piece also needs its looted pair (MACityGameplay's PairModel: _closed ->
_open, _full -> _empty). tools/unreal/rooms.py only imports the props the baked street uses, so without this script
the runtime city skips every other model ("CITYGAMEPLAY furniture: N prop models missing under /Game/Props").

Wanted = every furniture model of every library sidecar, plus both pair names (the C++ rule and props.json's "pair"),
plus the baked street's manifest (unreal/Saved/CityFurniture.json) when it exists. Each is imported the way rooms.py
imports a prop (rooms.mesh_of: the P305 lean pipeline, LOD0 only and checked, Nanite off, simple collision, wave 2's
materials), from unreal/Source_models/props/<model>.glb (tools/unreal/props_join.py joins assets/props there).
A prop whose asset is newer than its source glb is kept (MA_PROPS_FRESH=1 imports all again).

Full detail at room distance: LOD0 comes from the glb (rooms.mesh_of raises otherwise). P373: the heavy models of
batches 62 on, and the few that stand in numbers (FAR_PROPS), get two lighter levels made by the engine's reducer,
taking over beyond arm's length (never nearer than 6 m). The furniture HISMs cull at 55 m.

P373: the city models of rooms/still.json (parked cars, the fire engine, a container) are copied to /Game/Props/<id>,
where the runtime city finds its pieces.

Last, every material the runtime city draws instanced gets bUsedWithInstancedStaticMeshes (instanced_usage below;
MA_CITYPROPS_USAGE_ONLY=1 does only that).

Ends with "CITYPROPS built: ..." (the proof tools/unreal.ps1 looks for) or raises.
"""
import json
import os
import sys
import time
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rooms  # noqa: E402  (its main() only runs as a script)

ROOT = rooms.ROOT
LIBRARY = ROOT / "models" / "library"
STILL = ROOT / "tools" / "P242_City_WaveFour" / "buildings" / "rooms" / "still.json"
sys.path.insert(0, str(ROOT / "tools" / "P168_Props_WaveThree" / "props"))
import batches  # noqa: E402  (plain data)

# P373: always given lighter levels; other models of batches 62 on get them from HEAVY triangles up
FAR_PROPS = {"cinema_seat", "hay_bale_indoors", "rebar_bundle", "cement_bags", "brick_pallet", "shoe_rack",
             "pill_bottle_shelf_closed", "hose_rack", "paint_can_shelf", "organ", "tractor", "cinema_screen"}
HEAVY = 9000
FAR_SHARE = (0.35, 0.15)     # triangles kept in LOD1 and LOD2
T0 = time.perf_counter()


def log(msg):
    unreal.log(f"CITYPROPS {msg}")


def pair_model(model):
    """MACityGameplay.cpp PairModel."""
    if model.endswith("_closed"):
        return model[:-7] + "_open"
    if model.endswith("_full"):
        return model[:-5] + "_empty"
    return model + "_open"


def wanted_models():
    used, searchable = {}, set()
    doc = json.loads((LIBRARY / "library.json").read_text(encoding="utf-8"))
    for entry in doc["entries"]:
        side = json.loads((LIBRARY / f"{entry['id']}.json").read_text(encoding="utf-8"))
        for item in side.get("furniture") or []:
            used[item["model"]] = used.get(item["model"], 0) + 1
            if item.get("loot"):
                searchable.add(item["model"])
    manifest = ROOT / "unreal" / "Saved" / "CityFurniture.json"
    baked = set()
    if manifest.exists():
        baked = {item["model"] for item in json.loads(manifest.read_text(encoding="utf-8"))}
    info = json.loads((ROOT / "assets" / "props" / "props.json").read_text(encoding="utf-8"))
    pairs = {e["id"]: e["pair"] for e in info if e.get("lootable") and e.get("pair")}
    names = set(used) | baked
    for name in list(names):
        names.add(pair_model(name))
        if name in pairs:
            names.add(pairs[name])
    return used, searchable, baked, names


def far_models():
    info = {e["id"]: e for e in json.loads((ROOT / "assets" / "props" / "props.json").read_text(encoding="utf-8"))}
    new = {n for b in range(62, max(batches.MORE) + 1) for n, _ in batches.pieces(b)}
    return FAR_PROPS | {i for i, e in info.items() if e["triangles"] > HEAVY
                        and (i in new or i.rsplit("_", 1)[0] in new)}


def add_far_levels(mesh, name):
    """Two reduced levels. A HISM changes level when the camera is about 1.778 R / screen size from the instance's
    bounding ball (90 degrees wide, 16:9; see city_library.py set_distances)."""
    sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if sms is None:
        raise RuntimeError("no mesh editor subsystem: run this in the full editor (live.py), not a commandlet")
    r = mesh.get_bounds().sphere_radius / 100.0
    near = max(6.0, 7.0 * r)
    sizes = [1.0] + [1.778 * r / metres for metres in (near, 2.0 * near + 2.0)]
    levels = [unreal.StaticMeshReductionSettings(percent_triangles=share, screen_size=size)
              for share, size in zip((1.0, *FAR_SHARE), sizes)]
    options = unreal.StaticMeshReductionOptions(auto_compute_lod_screen_size=False, reduction_settings=levels)
    if sms.set_lods(mesh, options) != len(levels):
        raise RuntimeError(f"{name}: the lighter levels were not made")
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    log(f"{name}: levels {[mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())]} beyond {near:.0f} m")


def still_copies(wanted):
    """rooms/still.json's city models as /Game/Props/<id>/<id>."""
    done = []
    for entry in json.loads(STILL.read_text(encoding="utf-8")):
        name = entry["id"]
        if name not in wanted:
            continue
        source = entry["asset"] if "/" in entry["asset"] else f"Vehicles/{entry['asset']}"
        source = f"/Game/{source}" if source.startswith("Vehicles/") else f"/Game/{source}/{source.rsplit('/', 1)[1]}"
        target = f"/Game/Props/{name}/{name}"
        if not unreal.EditorAssetLibrary.does_asset_exist(target):
            copy = unreal.EditorAssetLibrary.duplicate_asset(source, target)
            if not isinstance(copy, unreal.StaticMesh):
                raise RuntimeError(f"{name}: could not copy {source}")
            unreal.EditorAssetLibrary.save_loaded_asset(copy)
        done.append(name)
    log(f"still city models: {done}")
    return done


def is_current(name):
    """The asset on disk is newer than the joined glb it came from."""
    uasset = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "Props" / name / f"{name}.uasset"
    glb = rooms.MODELS / f"{name}.glb"
    return uasset.exists() and glb.exists() and uasset.stat().st_mtime > glb.stat().st_mtime


# Every mesh the runtime city places is an instance of a HierarchicalInstancedStaticMeshComponent (MACityRuntime.cpp
# MakeHism: buildings, trees, lamps; MACityGameplay.cpp: furniture, fire escapes; MACityBarricades.cpp). A material
# without bUsedWithInstancedStaticMeshes draws as the engine's default material in a game ("missing usage flag
# InstancedStaticMeshes! Default Material will be used in game": M_Building, M_Glass and NightGlass' window in P294's
# runs), and the editor only sets the flag on its own when it may save. Its creators (city_library.py, build_street.py,
# prop_materials.py, tools/P246_RainAndGlass_WaveOne/S092/build_assets.py) leave it off, so it is set here on what they made.
INSTANCED_FOLDERS = ["/Game/CityLib/Materials", "/Game/Props/Materials", "/Game/CityKit", "/Game/Street", "/Game/Vehicles",
                     "/NightGlass/Materials", "/Game/Authored/Environment/Vehicles"]   # P373: cars stand in rooms


def instanced_usage():
    fixed, seen = [], set()
    for folder in INSTANCED_FOLDERS:
        if not unreal.EditorAssetLibrary.does_directory_exist(folder):
            continue
        for path in unreal.EditorAssetLibrary.list_assets(folder, recursive=True):
            asset = unreal.EditorAssetLibrary.load_asset(path)
            if isinstance(asset, unreal.MaterialInstance):
                asset = asset.get_base_material()
            if not isinstance(asset, unreal.Material):
                continue
            key = asset.get_path_name()
            if key in seen:
                continue
            seen.add(key)
            if asset.get_editor_property("used_with_instanced_static_meshes"):
                continue
            if not asset.get_path_name().startswith(("/Game/", "/NightGlass/")):
                continue      # an engine plugin's own material: not ours to change
            asset.set_editor_property("used_with_instanced_static_meshes", True)
            try:
                unreal.MaterialEditingLibrary.recompile_material(asset)
            except RuntimeError as err:     # -NullRHI: the flag is saved, the game compiles the shaders when it loads it
                log(f"instanced usage: {key.split('.')[0]} not recompiled here ({str(err)[:80]})")
            unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False)
            fixed.append(key.split(".")[0])
    log(f"instanced usage: {len(seen)} materials checked, {len(fixed)} set {fixed[:12]}")
    return fixed


def main():
    if os.environ.get("MA_CITYPROPS_USAGE_ONLY") == "1":
        instanced_usage()
        log("built: usage flags only")
        return
    used, searchable, baked, names = wanted_models()
    fresh = os.environ.get("MA_PROPS_FRESH") == "1"
    log(f"library uses {len(used)} models ({sum(used.values())} pieces, {len(searchable)} searchable models), "
        f"baked street {len(baked)} models, {len(names)} names with pairs")
    imported, kept, no_glb, lods = [], [], [], {}
    still = set(still_copies(names))
    far = far_models()
    for name in sorted(names - still):
        if not (rooms.MODELS / f"{name}.glb").exists():
            no_glb.append(name)
            continue
        if not fresh and is_current(name):
            kept.append(name)
            continue
        t = time.perf_counter()
        old = f"/Game/Props/{name}/{name}"
        if name in far and unreal.EditorAssetLibrary.does_asset_exist(old):     # mesh_of wants a single level
            unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).remove_lods(unreal.load_asset(old))
        mesh = rooms.mesh_of(name)
        if name in far:
            add_far_levels(mesh, name)
        lods[name] = mesh.get_num_lods()
        imported.append(name)
        log(f"{name}: {time.perf_counter() - t:.1f} s, {lods[name]} LOD")
    # a model the library places with no glb is a real gap; a pair name with none is only a piece that cannot be looted
    missing_used = sorted(n for n in no_glb if n in used or n in baked)
    missing_pairs = sorted(n for n in no_glb if n not in used and n not in baked)
    if missing_used:
        unreal.log_warning(f"CITYPROPS no joined glb for {len(missing_used)} placed models: {missing_used[:20]}")
    if missing_pairs:
        log(f"no glb for {len(missing_pairs)} pair names (those pieces stay static): {missing_pairs[:20]}")
    absent = [n for n in used if not unreal.EditorAssetLibrary.does_asset_exist(f"/Game/Props/{n}/{n}")]
    instanced_usage()
    log(f"built: {len(imported)} imported, {len(kept)} kept, {len(missing_used)} placed models without a glb, "
        f"{len(absent)} library models absent from /Game/Props {absent[:10]}; {time.perf_counter() - T0:.0f} s")


main()
