"""Editor script: the test map /Game/Maps/PropsRoom for the furniture's pictures (S133): the living room, bedroom and
kitchen of rooms.py in small closed shells, lit by the real night rig (MALightingRig), and a gallery of all of
assets/props/props.json under the open sky. Needs props_join.py (unreal/Source_models/props). Safe to run again, also in
the editor kept open (live.py). Does not touch /Game/Maps/Street. Pictures: tools/P168_Props_WaveFour/props_views/.

The materials the pieces get are rooms.surface's: wave 2's (prop_materials.py), or wave 1's grey with MA_PROPS_GREY=1."""
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prop_layout  # noqa: E402
import rooms  # noqa: E402

MAP = "/Game/Maps/PropsRoom"
TAG = "MAPropsRoom"
WALL = 0.2
FLOOR_CM = prop_layout.FLOOR * 100
CEIL_CM = prop_layout.CEILING * 100

level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.MaterialEditingLibrary


def flat(name, grey_value, rough):
    path = f"/Game/PropsRoom/{name}"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    mat = tools.create_asset(name, "/Game/PropsRoom", unreal.Material, unreal.MaterialFactoryNew())
    c = lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    c.set_editor_property("constant", unreal.LinearColor(grey_value, grey_value, grey_value, 1.0))
    lib.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
    r.set_editor_property("r", rough)
    lib.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def box(label, x0, x1, y0, y1, z0, z1, material, folder):
    """A cube from corner to corner, Unreal centimetres."""
    cube = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    actor.static_mesh_component.set_static_mesh(cube)
    actor.static_mesh_component.set_material(0, material)
    actor.set_actor_scale3d(unreal.Vector((x1 - x0) / 100, (y1 - y0) / 100, (z1 - z0) / 100))
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    return actor


def shell(name, x0, x1, z0, z1, wall):
    """Four walls and a ceiling round a room's inside (street metres), the floor being the map's."""
    cx0, cx1, cy0, cy1, w = x0 * 100, x1 * 100, z0 * 100, z1 * 100, WALL * 100
    top = CEIL_CM + w
    for side, (a0, a1, b0, b1) in {
        "west": (cx0 - w, cx0, cy0 - w, cy1 + w), "east": (cx1, cx1 + w, cy0 - w, cy1 + w),
        "south": (cx0, cx1, cy0 - w, cy0), "north": (cx0, cx1, cy1, cy1 + w)}.items():
        box(f"{name}_wall_{side}", a0, a1, b0, b1, FLOOR_CM, top, wall, f"Shell/{name}")
    box(f"{name}_ceiling", cx0 - w, cx1 + w, cy0 - w, cy1 + w, CEIL_CM, top, wall, f"Shell/{name}")


def rig():
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.MALightingRig):
            actors.destroy_actor(actor)
    found = actors.spawn_actor_from_class(unreal.MALightingRig, unreal.Vector())
    found.set_actor_label("Lighting")
    houses = []
    for name, (x0, x1, z0, z1) in prop_layout.SHELLS.items():
        b = unreal.MABuilding()
        b.set_editor_property("footprint", [unreal.Vector2D(x0 * 100, z0 * 100), unreal.Vector2D(x1 * 100, z0 * 100),
                                            unreal.Vector2D(x1 * 100, z1 * 100), unreal.Vector2D(x0 * 100, z1 * 100)])
        b.set_editor_property("bottom", FLOOR_CM - 10)
        b.set_editor_property("top", CEIL_CM)
        houses.append(b)
    found.set_editor_property("buildings", houses)


def place(name, x, z, yaw, mesh, label, folder, lift=0.0, container=None, looted=None, table="Default"):
    at = unreal.Vector(x * 100, z * 100, (prop_layout.FLOOR + lift) * 100)
    searchable = container is not None and looted is not None
    actor = actors.spawn_actor_from_class(container if searchable else unreal.StaticMeshActor, at,
                                          unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
    if searchable:
        actor.set_editor_property("looted_mesh", looted)
        actor.set_editor_property("loot_table_id", unreal.Name(table))
    actor.static_mesh_component.set_static_mesh(mesh)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    actor.set_actor_label(label)
    actor.set_folder_path(folder)


def main():
    info = prop_layout.props()
    looted = {e["id"]: e["pair"] for e in info if e.get("lootable") and e.get("state") in ("closed", "full")}
    container = unreal.load_class(None, "/Script/MakeAlive.LootContainer")
    every = [e["id"] for e in info if (rooms.MODELS / f"{e['id']}.glb").exists()]
    meshes = {name: rooms.mesh_of(name) for name in every}
    unreal.log(f"PROPSROOM {len(meshes)} of {len(info)} meshes")
    if assets.does_asset_exist(MAP):  # a map made by an earlier run: emptied of what this script places
        if not level.load_level(MAP):
            raise RuntimeError("cannot load " + MAP)
        for actor in actors.get_all_level_actors():
            if actor.actor_has_tag(TAG) or isinstance(actor, (unreal.MALightingRig, unreal.PlayerStart)):
                actors.destroy_actor(actor)
    elif not level.new_level(MAP):
        raise RuntimeError("no new level " + MAP)
    wall, floor = flat("M_RoomWall", 0.30, 0.9), flat("M_RoomFloor", 0.12, 0.8)
    box("Ground", -200000, 900000, -600000, 400000, FLOOR_CM - 100, FLOOR_CM, floor, "Ground")
    for name, (x0, x1, z0, z1) in prop_layout.SHELLS.items():
        shell(name, x0, x1, z0, z1, wall)
    rig()
    start = actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(600000, 200000, FLOOR_CM + 100))
    start.set_actor_label("Start")
    placed = 0
    for room, pieces in rooms.ROOMS.items():
        for name, x, z, yaw, *lift in pieces:
            if name in meshes:
                pair = looted.get(name)
                place(name, x, z, yaw, meshes[name], f"{room}_{name}", f"Rooms/{room}", lift[0] if lift else 0.0,
                      container, meshes.get(pair), rooms.loot_table_for(room, name))
                placed += 1
    for name, x, z in prop_layout.gallery_cells(info):
        if name in meshes:
            place(name, x, z, 0, meshes[name], f"gallery_{name}", "Gallery")
            placed += 1
    level.save_current_level()
    unreal.log(f"PROPSROOM built: {placed} pieces, {len(prop_layout.SHELLS)} shells")


main()
