"""Unreal editor: put the lighting into /Game/Maps/Street. Safe to run again.

Needs the street built (tools/unreal.ps1 -Build) and the MALighting plugin compiled. MA_STREET names
models/street; without it, <project>/../models/street.
"""
import importlib
import json
import os
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "unreal"))  # tools/unreal: the buildings' materials (F006)
import materials  # noqa: E402
import street_data  # noqa: E402
import world_materials  # noqa: E402

importlib.reload(materials)
importlib.reload(street_data)
importlib.reload(world_materials)

assets = unreal.EditorAssetLibrary


def vector(p):
    return unreal.Vector(p[0], p[1], p[2])


def street_folder():
    if os.environ.get("MA_STREET"):
        return Path(os.environ["MA_STREET"])
    return Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent / "models/street"


def dress_walls(master):
    """The grey slabs that close the street (its ends and behind the lots) in concrete."""
    wall = world_materials.flat_instance(master, "MI_StreetWall", "concrete", "9a948a", age=0.6, seed=3.0)
    done = 0
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if actor.get_actor_label().startswith("Wall_") and isinstance(actor, unreal.StaticMeshActor):
            actor.static_mesh_component.set_material(0, wall)
            done += 1
    return done


def dress_buildings(glass, specs):
    """The drawn building meshes: every slot in the stuff its name, sector and seed give it (F006), see-through
    glass (daylight indoors) and finer data for Lumen, which has to light rooms inside one big mesh."""
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    master = world_materials.master()
    done = 0
    for path in assets.list_assets("/Game/Street/Buildings", recursive=True):
        mesh = assets.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh) or mesh.get_name().endswith("_col"):
            continue
        spec = specs.get(mesh.get_name())
        made = world_materials.building_set(master, spec)[0] if spec else {}
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name")).lower()
            if "glass" in name:
                mesh.set_material(i, glass)
            elif name in made:
                mesh.set_material(i, made[name])
        build = meshes.get_lod_build_settings(mesh, 0)
        build.set_editor_property("distance_field_resolution_scale", 2.0)
        build.set_editor_property("max_lumen_mesh_cards", 96)
        meshes.set_lod_build_settings(mesh, 0, build)
        assets.save_loaded_asset(mesh)
        done += 1
    return done


def main():
    made = materials.make()
    data = street_data.read(street_folder())
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    specs = {b["id"]: b["spec"] for b in json.loads((street_folder() / "street.json").read_text())["buildings"]}
    dressed = dress_buildings(made["glass"], specs)
    level.load_level("/Game/Maps/Street")
    walls = dress_walls(assets.load_asset(f"{world_materials.DIR}/M_MABuilding"))
    # The rig brings its own sun, sky and exposure; an old rig is replaced.
    gone = (unreal.DirectionalLight, unreal.SkyLight, unreal.SkyAtmosphere, unreal.PostProcessVolume,
            unreal.ExponentialHeightFog, unreal.MALightingRig)
    for actor in actors.get_all_level_actors():
        if isinstance(actor, gone):
            actors.destroy_actor(actor)

    rig = actors.spawn_actor_from_class(unreal.MALightingRig, unreal.Vector())
    rig.set_actor_label("Lighting")
    rig.set_folder_path("Sky")
    panes = []
    for w in data["windows"]:
        s = unreal.MAWindow()
        s.set_editor_property("tris", [vector(p) for p in w["tris"]])
        s.set_editor_property("centre", vector(w["centre"]))
        s.set_editor_property("out", vector(w["out"]))
        s.set_editor_property("floor", w["floor"])
        s.set_editor_property("seed", w["seed"])
        panes.append(s)
    houses = []
    for b in data["buildings"]:
        s = unreal.MABuilding()
        s.set_editor_property("footprint", [unreal.Vector2D(x, y) for x, y in b["footprint"]])
        s.set_editor_property("bottom", b["bottom"])
        s.set_editor_property("top", b["top"])
        houses.append(s)
    rig.set_editor_property("windows", panes)
    rig.set_editor_property("buildings", houses)
    rig.set_editor_property("lamp_posts", [
        unreal.Transform(location=vector(at), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
        for at, yaw in data["lamps"]])
    rig.set_editor_property("window_material", made["window"])
    rig.set_editor_property("lamp_glow_material", made["lamp"])
    rig.set_editor_property("pole_material", made["pole"])
    level.save_current_level()
    unreal.log(f"MAPLACE done: {len(panes)} windows, {len(houses)} buildings, {len(data['lamps'])} lamps, "
               f"{dressed} meshes dressed, {walls} wall slabs")


main()
