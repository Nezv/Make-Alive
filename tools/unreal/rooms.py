"""Import and place seeded city room contents, or the original demonstration flat."""
import os
from pathlib import Path

import json

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
MODELS = ROOT / "unreal/Source_models/props"
MAP = "/Game/Maps/Street"
TAG = "MARooms"
FLOOR = 4.96
# model, street x, street z, yaw[, how far above the floor]. A model's front looks along street +z at yaw 0; 90 turns
# it to -x, -90 to +x.
ROOMS = {
    # x 10.82 (street windows) to 15.02 (corridor door at z -17.2), z -17.88 (kitchen door at x 11.9) to -13.61
    "living": [
        ("sofa", 14.57, -15.10, 90), ("coffee_table", 13.45, -15.10, 90), ("armchair", 11.65, -16.55, -90),
        ("sideboard_closed", 13.55, -17.65, 0), ("desk_closed", 11.17, -14.90, -90), ("office_chair", 11.78, -14.90, 90),
        ("drawers_closed", 12.55, -13.86, 180), ("shelf_full", 13.55, -13.76, 180), ("cabinet_closed", 14.50, -13.85, 180),
        ("tv", 13.55, -17.65, 0, 0.85), ("floor_lamp", 14.75, -16.22, 0), ("filing_cabinet_closed", 11.30, -13.91, 180),
    ],
    # x 10.82 (three street windows) to 15.02 (corridor door at z -8.4), z -9.11 to -4.84 (a door at x 11.5)
    "bedroom": [
        ("bed", 13.60, -5.88, 180), ("nightstand_closed", 12.53, -5.06, 180), ("nightstand_closed", 14.68, -5.06, 180),
        ("wardrobe_closed", 11.90, -8.80, 0), ("drawers_closed", 13.35, -8.85, 0),
        ("cardboard_box_closed", 11.15, -6.70, -90), ("floor_lamp", 14.75, -7.40, 0),
    ],
    # x 12.45 to 15.77, z -21.31 (two gulley windows) to -18.0, with a nook out to x 10.82 (the door, a street window)
    "kitchen": [
        ("fridge_closed", 15.44, -18.36, 90), ("stove_closed", 15.47, -18.99, 90),
        ("kitchen_base_closed", 15.47, -19.91, 90), ("kitchen_wall_closed", 15.59, -19.91, 90, 1.45),
        ("kitchen_sink_closed", 15.47, -20.91, 90), ("washing_machine_closed", 13.85, -18.31, 180),
        ("dining_table", 13.55, -19.85, 90), ("dining_chair", 12.92, -19.85, -90), ("dining_chair", 14.18, -19.85, 90),
        ("cardboard_box_closed", 11.20, -19.40, 0),
    ],
}
GREY = {"wood": 0.22, "fabric": 0.32, "paper": 0.55, "metal": 0.14, "plastic": 0.25, "enamel": 0.6}
ROUGH = {"enamel": 0.35}  # every other slot 0.8

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lib = unreal.MaterialEditingLibrary


def grey(slot):
    path = f"/Game/Props/Materials/M_Prop_{slot}"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    mat = tools.create_asset(f"M_Prop_{slot}", "/Game/Props/Materials", unreal.Material, unreal.MaterialFactoryNew())
    colour = lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    value = GREY.get(slot, 0.3)
    colour.set_editor_property("constant", unreal.LinearColor(value, value, value, 1.0))
    lib.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
    rough.set_editor_property("r", ROUGH.get(slot, 0.8))
    lib.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def surface(slot):
    """The material of a slot kind: wave 2's (prop_materials.py, S133), which at `MA.PropTex 0` looks as wave 1's grey
    below; MA_PROPS_GREY=1 builds the grey assets themselves."""
    if os.environ.get("MA_PROPS_GREY"):
        return grey(slot)
    import sys
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import prop_materials
    return prop_materials.surface(slot, GREY.get(slot, 0.3), ROUGH.get(slot, 0.8))


def simple_collision(mesh, name):
    """P020: tools/P015_Physics_WaveOne/physics/build_prop_collisions.py gives the imported prop its simple boxes and physical material."""
    import sys
    here = str(Path(__file__).resolve().parents[1] / "P015_Physics_WaveOne" / "physics")
    if here not in sys.path:
        sys.path.insert(0, here)
    import build_prop_collisions
    build_prop_collisions.apply_to_mesh(mesh, name, log=False)


_PIPELINE = None


def lean_pipeline():
    """P305: the default glTF pipeline without the build steps props do not use (Nanite was built and then
    switched off below; 12 Lumen mesh cards, a distance field, fallback collision and lightmap UVs likewise
    only cost import time). Unlike the buildings, props keep the default normal/tangent recompute: their
    glbs carry UVs and wave 2's materials sample normal maps. `import_lods` is off and mesh_of checks the
    result, so a prop is always its full-detail LOD0: imported at room distance it is never reduced,
    no LOD screen-size switching within 8 m (or at any distance). Edited in memory only."""
    global _PIPELINE
    if _PIPELINE is None:
        pipe = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
        if pipe is None:
            raise RuntimeError("cannot load the default glTF Interchange assets pipeline")
        common = pipe.get_editor_property("common_meshes_properties")
        common.set_editor_property("import_lods", False)
        mesh_pipe = pipe.get_editor_property("mesh_pipeline")
        mesh_pipe.set_editor_property("build_nanite", False)
        mesh_pipe.set_editor_property("max_lumen_mesh_cards", 0)
        mesh_pipe.set_editor_property("distance_field_resolution_scale", 0.0)
        mesh_pipe.set_editor_property("collision", False)
        mesh_pipe.set_editor_property("generate_lightmap_u_vs", False)
        mesh_pipe.set_editor_property("build_reversed_index_buffer", False)
        pipe.set_editor_property("scene_name_sub_folder", False)
        pipe.set_editor_property("asset_type_sub_folders", False)
        _PIPELINE = unreal.InterchangePipelineStackOverride()
        _PIPELINE.add_pipeline(pipe)
    return _PIPELINE


def mesh_of(name):
    task = unreal.AssetImportTask()
    task.filename = str(MODELS / f"{name}.glb")
    task.destination_path = f"/Game/Props/{name}"
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = lean_pipeline()
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(task.destination_path, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{name}: expected one static mesh, got {len(meshes)}")
    mesh = meshes[0]
    if mesh.get_num_lods() != 1:  # P305: fail loudly rather than ever ship a prop reduced at room distance
        raise RuntimeError(f"{name}: imported with {mesh.get_num_lods()} LODs, expected LOD0 only")
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    simple_collision(mesh, name)  # P020: <= 6 boxes + PM_*, CTF_UseDefault (never complex-as-simple)
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        mesh.set_material(i, surface(str(slot.get_editor_property("imported_material_slot_name")).lower()))
    assets.save_loaded_asset(mesh)
    return mesh


def loot_table_for(room, name):
    """The id of the loot table (UMALootTableData) a searchable piece rolls from."""
    if room == "kitchen":
        return "Kitchen"
    if room == "bedroom":
        return "Bedroom"
    if name in ("desk_closed", "filing_cabinet_closed"):
        return "Office"
    if room == "living":
        return "Living"
    return "Default"


def city_mode():
    folder = Path(os.environ.get("MA_STREET") or ROOT / "models/street")
    path = folder / "city.json"
    return path.exists() and json.loads(path.read_text(encoding="utf-8")).get("layout_type") == "city"


def main():
    city = city_mode()
    if city:
        manifest = ROOT / "unreal/Saved/CityFurniture.json"
        pieces_by_room = {}
        for item in json.loads(manifest.read_text(encoding="utf-8")):
            x, y, z = item["at"]
            key = f"{item['building']}/{item['room']}"
            pieces_by_room.setdefault(key, []).append((item["model"], x, z, item["yaw"], y,
                                                       item.get("loot") or "Default"))
        if not pieces_by_room:
            raise RuntimeError("No city furniture generated")
    else:
        pieces_by_room = ROOMS
    # storage is placed full and shut; searching it in game shows its pair (S115, ALootContainer)
    info = json.loads((ROOT / "assets/props/props.json").read_text(encoding="utf-8"))
    looted = {e["id"]: e["pair"] for e in info if e.get("lootable") and e.get("state") in ("closed", "full")}
    container = unreal.load_class(None, "/Script/MakeAlive.LootContainer")
    wanted = sorted({piece[0] for room in pieces_by_room.values() for piece in room})
    wanted += sorted({looted[name] for name in wanted if name in looted} - set(wanted))
    meshes = {name: mesh_of(name) for name in wanted if (MODELS / f"{name}.glb").exists()}
    for name in wanted:
        if name not in meshes:
            unreal.log_warning(f"PROPS no model yet: {name}")
    if not level.load_level(MAP):
        raise RuntimeError("no street map: tools\\unreal.ps1 -Build")
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) or actor.actor_has_tag("MALivingRoom"):
            actors.destroy_actor(actor)
    placed = 0
    static_groups = {}
    for room, pieces in pieces_by_room.items():
        for name, x, z, yaw, *lift in pieces:
            if name not in meshes:
                continue
            at = unreal.Vector(x * 100, z * 100, (lift[0] if city else FLOOR + (lift[0] if lift else 0.0)) * 100)
            searchable = container is not None and looted.get(name) in meshes
            rotation = unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
            if city and not searchable:
                transform = unreal.Transform(location=at, rotation=rotation, scale=unreal.Vector(1, 1, 1))
                static_groups.setdefault(name, []).append(transform)
                continue
            actor = actors.spawn_actor_from_class(container if searchable else unreal.StaticMeshActor, at, rotation)
            if searchable:
                actor.set_editor_property("looted_mesh", meshes[looted[name]])
                actor.set_editor_property("loot_table_id", unreal.Name(lift[1] if city else loot_table_for(room, name)))
            actor.static_mesh_component.set_static_mesh(meshes[name])
            actor.set_editor_property("tags", [unreal.Name(TAG)])
            actor.set_actor_label(f"{room}_{name}".replace("/", "_"))
            actor.set_folder_path(f"Rooms/{room}")
            placed += 1
            if city:
                continue
            box = meshes[name].get_bounding_box()
            unreal.log(f"PROPS {room} {name}: {box.max.x - box.min.x:.0f} x {box.max.y - box.min.y:.0f} x "
                       f"{box.max.z - box.min.z:.0f} cm, floor {box.min.z:.0f}")
    if static_groups:
        import runpy
        add_hism = runpy.run_path(str(ROOT / "tools/P141_Foliage_WaveOne/trees/place_outskirts.py"))["add_hism"]
        host = actors.spawn_actor_from_class(unreal.Actor, unreal.Vector())
        host.set_actor_label("CityFurniture")
        host.set_editor_property("tags", [unreal.Name(TAG)])
        host.set_folder_path("Rooms")
        for name, transforms in sorted(static_groups.items()):
            group = add_hism(host, f"Furniture_{name}")
            group.set_static_mesh(meshes[name])
            group.set_collision_profile_name("BlockAll")
            group.set_cull_distances(0, 12000)
            group.add_instances(transforms, False, True)
            if group.get_instance_count() != len(transforms):
                raise RuntimeError(f"Failed to instance {name}")
            placed += len(transforms)
    if placed == 0 or not level.save_current_level():
        raise RuntimeError("Unable to save populated Street map")
    found = sum(1 for a in actors.get_all_level_actors() if container and a.get_class() == container)
    unreal.log(f"PROPS built: {placed} in {len(pieces_by_room)} rooms, {found} of them searchable")


if __name__ == "__main__":  # prop_room.py (S133) imports ROOMS and mesh_of without placing anything
    main()
