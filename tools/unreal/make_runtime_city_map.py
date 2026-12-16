"""Unreal editor (commandlet): the seeded city's maps, /Game/Maps/Menu and /Game/Maps/RuntimeCity (the empty map New
Game loads). tools\\city.ps1 runs it.

    UnrealEditor-Cmd MakeAlive.uproject -run=pythonscript -script="tools/unreal/make_runtime_city_map.py"

Safe to run again: an existing RuntimeCity map is loaded and re-dressed, never duplicated.
The map holds no buildings: P292's UMACityLoaderSubsystem generates and spawns the whole city
in it at New Game. What the map itself carries, as the baked Street map does: nothing until the
loader runs, plus this dressing -

- the lighting rig (unreal.MALightingRig at the origin, its own sun, sky and exposure, like
  tools/P245_Lighting_WaveOne/S089/place.py puts into Street): empty windows/buildings/lamp_posts, because the
  runtime city places its own lamps and the rig's lamp lights follow the baked map's posts;
- its game mode, /Script/MakeAlive.MACityRuntimeMode (the street mode that holds its BeginPlay
  until the loader finishes building the city), from the GameModeMapPrefixes line for
  RuntimeCity in DefaultEngine.ini, the same mechanism the Menu map uses.

It also copies the runtime generator's inputs into unreal/Content/Authored/CityGen
(world_rules.json, models/library/library.json and its *.json sidecars): the package stages
that folder as UFS (DefaultGame.ini) and the loader reads world_rules.json/library.json from
there when they exist, else the repository defaults. Re-run this after the library changes so
the staged copies stay current.
"""
import shutil
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

MAP = "/Game/Maps/RuntimeCity"
GAME_MODE = "/Script/MakeAlive.MACityRuntimeMode"


def stage_citygen_inputs():
    """world_rules.json + library.json and sidecars into Content/Authored/CityGen (see the docstring)."""
    dest = ROOT / "unreal" / "Content" / "Authored" / "CityGen"
    dest.mkdir(parents=True, exist_ok=True)
    copied = 0
    for src in [ROOT / "tools" / "P242_City_WaveFour" / "world" / "world_rules.json", *sorted((ROOT / "models" / "library").glob("*.json"))]:
        if not src.exists():
            raise RuntimeError(f"missing generator input: {src}")
        shutil.copy2(src, dest / src.name)
        copied += 1
    unreal.log(f"RUNTIMECITYMAP citygen inputs: {copied} files into {dest}")
    return copied


def main():
    # The rig's materials live in the MALighting plugin (tools/P245_Lighting_WaveOne/S089/materials.py made them
    # for the Street map). Load them when the plugin content is mounted; with this map's empty
    # windows/buildings/lamp_posts the rig draws no panes or lamp posts, so a missing material
    # leaves the property at its default instead of failing the map.
    assets0 = unreal.EditorAssetLibrary
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/MALighting/Materials"], True)
    made = {key: assets0.load_asset(f"/MALighting/Materials/{name}") for key, name in
            (("window", "M_MAWindow"), ("lamp", "M_MALampGlass"), ("pole", "M_MAPole"))}
    if not all(made.values()):
        unreal.log_warning(f"RUNTIMECITYMAP lighting materials not loaded (rig keeps defaults): {made}")
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    assets = unreal.EditorAssetLibrary
    menu = "/Game/Maps/Menu"  # empty: the menu draws itself (AMenuMode)
    if not assets.does_asset_exist(menu):
        if not level.new_level(menu) or not level.save_current_level():
            raise RuntimeError("could not make the menu level")
    if (ROOT / "unreal/Content/Maps/RuntimeCity.umap").is_file() or assets.does_asset_exist(MAP):
        if not level.load_level(MAP):
            raise RuntimeError(f"could not load {MAP}")
    elif not level.new_level(MAP):
        raise RuntimeError(f"could not make {MAP}")

    # The rig brings its own sun, sky and exposure; an old rig (or a stray sky actor) is replaced.
    gone = (unreal.DirectionalLight, unreal.SkyLight, unreal.SkyAtmosphere, unreal.PostProcessVolume,
            unreal.ExponentialHeightFog, unreal.MALightingRig)
    for actor in actors.get_all_level_actors():
        if isinstance(actor, gone):
            actors.destroy_actor(actor)

    rig = actors.spawn_actor_from_class(unreal.MALightingRig, unreal.Vector())
    rig.set_actor_label("Lighting")
    rig.set_folder_path("Sky")
    rig.set_editor_property("windows", [])
    rig.set_editor_property("buildings", [])
    rig.set_editor_property("lamp_posts", [])
    if made["window"]:
        rig.set_editor_property("window_material", made["window"])
    if made["lamp"]:
        rig.set_editor_property("lamp_glow_material", made["lamp"])
    if made["pole"]:
        rig.set_editor_property("pole_material", made["pole"])

    mode = unreal.load_class(None, GAME_MODE)
    if mode is None:
        raise RuntimeError(f"could not load game mode class {GAME_MODE} (compile first)")
    # The map's game mode comes from the GameModeMapPrefixes line for RuntimeCity in
    # DefaultEngine.ini (the same mechanism the Menu map uses); UE 5.8's python exposes no
    # WorldSettings setter to override it per map.
    unreal.log(f"RUNTIMECITYMAP game mode class loads: {mode.get_name()}")

    copied = stage_citygen_inputs()
    level.save_current_level()
    unreal.log(f"RUNTIMECITYMAP done: {MAP} rig=yes gamemode={mode.get_name()} citygen_files={copied}")


main()
