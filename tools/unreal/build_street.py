"""Unreal editor: the grey street as /Game/Maps/Street, from the prepared building models.

Run by tools/unreal.ps1. The street's data is metres, Y up, along -Z; Unreal's is
centimetres, Z up: (x, y, z) -> (x, z, y) * 100, and a turn about its Y is the opposite yaw.
"""
import json
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
STREET = json.loads((ROOT / "models/street/street.json").read_text())
if any("placed" not in b for b in STREET["buildings"]):  # a street.json written before 2026-12-09
    raise SystemExit("models/street/street.json is out of date: run tools\\buildings.ps1 -Street, then -Build again")
MODELS = ROOT / "unreal/Source_models"
BOUNDS = json.loads((MODELS / "bounds.json").read_text())
MESHES = "/Game/Street/Buildings"
MAP = "/Game/Maps/Street"

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def place(x, y, z):
    return unreal.Vector(x * 100.0, z * 100.0, y * 100.0)


def grey(name, value):
    """A plain grey material."""
    mat = tools.create_asset(name, "/Game/Street/Materials", unreal.Material, unreal.MaterialFactoryNew())
    lib = unreal.MaterialEditingLibrary
    colour = lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    colour.set_editor_property("constant", unreal.LinearColor(value, value, value, 1.0))
    lib.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
    rough.set_editor_property("r", 0.85)
    lib.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat.set_editor_property("two_sided", True)
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def import_mesh(stem):
    task = unreal.AssetImportTask()
    task.filename = str(MODELS / f"{stem}.glb")
    task.destination_path = f"{MESHES}/{stem}"
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(task.destination_path, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{stem}: expected one static mesh, got {len(meshes)}")
    # Nanite off: the pictures draw its simplified stand-in, which mangles the facades.
    nanite = meshes[0].get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    meshes[0].set_editor_property("nanite_settings", nanite)  # no editor subsystem in a commandlet
    assets.save_loaded_asset(meshes[0])
    return meshes[0]


def solid_triangles(mesh):
    """A collision mesh: what you bump into is exactly its triangles."""
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    assets.save_loaded_asset(mesh)


def check_axes(stem, mesh):
    """The imported mesh must sit where the model says, or every placement below is wrong."""
    box = mesh.get_bounding_box()
    want = BOUNDS[stem]
    lo = place(*want["min"])
    hi = place(*want["max"])
    for axis in ("x", "y", "z"):
        got = (getattr(box.min, axis), getattr(box.max, axis))
        exp = (getattr(lo, axis), getattr(hi, axis))
        if abs(got[0] - exp[0]) > 5 or abs(got[1] - exp[1]) > 5:
            raise RuntimeError(f"{stem}: bounds {axis} {got} but expected {exp}: import axes differ")


def spawn_mesh(mesh, location, yaw=0.0, scale=None, label="", folder="", material=None):
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, location,
                                          unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    if scale:
        actor.set_actor_scale3d(scale)
    if material:
        for i in range(comp.get_num_materials()):
            comp.set_material(i, material)
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    return actor


def spawn_unseen(mesh, location, yaw, label):
    actor = spawn_mesh(mesh, location, yaw=yaw, label=label, folder="Collision")
    comp = actor.static_mesh_component
    comp.set_collision_profile_name("BlockAll")
    comp.set_editor_property("visible", False)
    comp.set_editor_property("cast_shadow", False)


def slab(label, x0, x1, z0, z1, top, material, thick=0.5):
    cube = assets.load_asset("/Engine/BasicShapes/Cube")
    spawn_mesh(cube, place((x0 + x1) / 2, top - thick / 2, (z0 + z1) / 2),
               scale=unreal.Vector(x1 - x0, abs(z1 - z0), thick), label=label, folder="Ground", material=material)


def ground(road, pavement):
    z0, z1 = STREET["end_z"], STREET["far_z"]
    half, kerb = STREET["road_half"], STREET["pavement_y"]
    back = max(abs(p[0]) for b in STREET["buildings"] for p in b["lot"]) + 1.0
    side_near, side_far = sorted(STREET["side_street"], reverse=True)
    slab("Base", -300.0, 300.0, 260.0, -340.0, -0.05, pavement)  # no black void around the street
    slab("Road", -half, half, z0, z1, 0.0, road)
    for sign, name in ((-1, "Left"), (1, "Right")):
        a, b = sorted((sign * half, sign * back))
        slab(f"Pavement_{name}_near", a, b, z0, side_near, kerb, pavement)
        slab(f"Pavement_{name}_far", a, b, side_far, z1, kerb, pavement)
        slab(f"SideStreet_{name}", a, b, side_near, side_far, 0.0, road)


def walls(grey_wall):
    """The street closed: a wall across each end and behind the lots, two low buildings beyond."""
    z0, z1 = STREET["end_z"], STREET["far_z"]
    back = max(abs(p[0]) for b in STREET["buildings"] for p in b["lot"]) + 0.5
    back = max(back, STREET["front_x"] + 10.0)
    mid, length = (z0 + z1) / 2, z0 - z1
    for z, name in ((z0 + 0.3, "near"), (z1 - 0.3, "far")):
        slab(f"Wall_{name}", -back - 0.3, back + 0.3, z - 0.3, z + 0.3, 3.0, grey_wall, thick=3.0)
    for sign, name in ((-1, "left"), (1, "right")):
        x = sign * back
        slab(f"Wall_{name}", x - 0.3, x + 0.3, mid - length / 2 - 0.6, mid + length / 2 + 0.6, 3.0, grey_wall, thick=3.0)


def end_buildings(meshes):
    low = [b for b in STREET["buildings"] if b["floors"] in (2, 3, 4)]
    z0, z1 = STREET["end_z"], STREET["far_z"]
    for end in range(2):
        pair = [low[(end * 2) % len(low)], low[(end * 2 + 1) % len(low)]]
        widths = [b["spec"]["lot"]["w"] for b in pair]
        x = sum(widths) / 2 if end == 0 else -sum(widths) / 2
        for k, b in enumerate(pair):
            z, turn = (z0 + 0.65, 180.0) if end == 0 else (z1 - 0.65, 0.0)
            spawn_mesh(meshes[b["id"]], place(x, STREET["floor_y"], z), yaw=-turn,
                       label=f"end_{end}_{k}", folder="EndBuildings").static_mesh_component.set_collision_profile_name(
                           "NoCollision")
            x += -widths[k] if end == 0 else widths[k]


def climbs():
    """The fire escapes as lines the player climbs (AClimbRoute; the game's code must be compiled first)."""
    for i, one in enumerate(json.loads((MODELS / "routes.json").read_text())["climbs"]):
        actor = actors.spawn_actor_from_class(unreal.ClimbRoute, unreal.Vector(*one["points"][0]), unreal.Rotator())
        actor.set_editor_property("points", [unreal.Vector(*p) for p in one["points"]])
        actor.set_editor_property("out", unreal.Vector(*one["out"]))
        actor.set_actor_label(f"{one['id']}_climb_{i}")
        actor.set_folder_path("Climbs")


def sky():
    def light(cls, label, rot=None):
        actor = actors.spawn_actor_from_class(cls, unreal.Vector(0, 0, 2000), rot or unreal.Rotator())
        actor.set_actor_label(label)
        actor.set_folder_path("Sky")
        return actor

    sun = light(unreal.DirectionalLight, "Sun", unreal.Rotator(roll=0.0, pitch=-52.0, yaw=-62.0))
    comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_editor_property("intensity", 6.0)
    comp.set_editor_property("atmosphere_sun_light", True)
    light(unreal.SkyAtmosphere, "SkyAtmosphere")
    sky_light = light(unreal.SkyLight, "SkyLight").get_component_by_class(unreal.SkyLightComponent)
    sky_light.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky_light.set_editor_property("real_time_capture", True)
    sky_light.set_editor_property("intensity", 4.0)  # open shade stays readable
    sky_light.set_editor_property("lower_hemisphere_is_black", False)
    volume = light(unreal.PostProcessVolume, "Exposure")
    volume.set_editor_property("unbound", True)
    settings = volume.get_editor_property("settings")
    # Fixed exposure, so every picture is lit alike.
    settings.set_editor_property("override_auto_exposure_method", True)
    settings.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
    settings.set_editor_property("override_auto_exposure_min_brightness", True)
    settings.set_editor_property("auto_exposure_min_brightness", 1.0)
    settings.set_editor_property("override_auto_exposure_max_brightness", True)
    settings.set_editor_property("auto_exposure_max_brightness", 1.0)
    volume.set_editor_property("settings", settings)


def main():
    if assets.does_directory_exist("/Game/Street") or assets.does_asset_exist(MAP):
        raise RuntimeError("Content already built: delete unreal/Content first (tools/unreal.ps1 -Build does)")
    building_grey = grey("M_Building", 0.45)
    road_grey = grey("M_Road", 0.06)
    pavement_grey = grey("M_Pavement", 0.22)
    glass_grey = grey("M_Glass", 0.08)
    meshes, solids = {}, {}
    for b in STREET["buildings"]:
        meshes[b["id"]] = import_mesh(b["id"])
        check_axes(b["id"], meshes[b["id"]])
        solids[b["id"]] = import_mesh(f"{b['id']}_col")
        solid_triangles(solids[b["id"]])
    if not level.new_level(MAP):
        raise RuntimeError("could not make the level")
    for b in STREET["buildings"]:
        at = b["placed"]
        mesh = meshes[b["id"]]
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name")).lower()
            mesh.set_material(i, glass_grey if "glass" in name else building_grey)
        assets.save_loaded_asset(mesh)
        drawn = spawn_mesh(mesh, place(*at["origin"]), yaw=-at["rot_y"], label=b["id"], folder="Buildings")
        drawn.static_mesh_component.set_collision_profile_name("NoCollision")
        spawn_unseen(solids[b["id"]], place(*at["origin"]), -at["rot_y"], f"{b['id']}_col")
    ground(road_grey, pavement_grey)
    walls(building_grey)
    end_buildings(meshes)
    climbs()
    sky()
    start = actors.spawn_actor_from_class(unreal.PlayerStart, place(0.0, 1.0, 3.2),
                                          unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0))
    start.set_actor_label("Spawn")
    level.save_current_level()
    if not level.new_level("/Game/Maps/Menu"):  # empty: the menu draws itself (AMenuMode)
        raise RuntimeError("could not make the menu level")
    level.save_current_level()
    unreal.log(f"STREET built: {len(meshes)} buildings")


main()
