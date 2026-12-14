"""P275: place the seeded barricades of the city (tools/buildings/barricades.py) into the Street map.

    python tools/unreal/live.py run tools/unreal/place_barricades.py
        into /Game/Maps/Street as it stands (the editor kept open): safe to run again, it removes its own
        MABarricade actors first. build_street.py can call apply() later, next to place_world_physics.apply().

Data: the "barricades" key of models/city/city.json (MA_STREET overrides the folder, as in place_world_physics).
A street without that key gets nothing.

Vehicles are the real static meshes of /Game/Vehicles (import_vehicles.py; run it per family first), turned to
face their `dir` - the front sign is read off the ambulance mesh's bounds the way shots_heavy.py does it.
Jersey blocks and sandbag walls use /Game/Street/Cover when place_world_physics has imported them. Everything
else has no model yet and gets a simple blockout from the engine's Cube/Cylinder, sized from the item's
`size_m`: a fallen tree is a horizontal cylinder (its trunk), razor wire a fat one, a checkpoint gate a thin
arm at 1 m, furniture and crates scaled cubes. A vehicle whose mesh is not imported yet falls back to a cube
of its size and is logged, so the script still runs before the vehicles are imported.
Every actor is tagged MABarricade (plus MABarricade_<kind>) and labelled MABarricade_<cluster>_<item>.
"""
import json
import math
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
CITY_JSON = Path(os.environ.get("MA_STREET") or ROOT / "models/city") / "city.json"
MAP = "/Game/Maps/Street"
VEHICLE_PKG = "/Game/Vehicles"
COVER_PKG = "/Game/Street/Cover"
MATERIALS = "/Game/Street/Materials"
TAG = "MABarricade"
WORLD_PROFILE = "MA_SimpleWorld"

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

counts = {}
_mesh_cache = {}
_front_sign = [None]
_missing_logged = set()

# grey blockout colours by item kind (the game is grey-modelled for now, SPECS 6.1)
KIND_GREY = {
    "vehicle": (0.25, 0.18, 0.14), "fallen_tree": (0.23, 0.16, 0.10), "jersey_block": (0.45, 0.45, 0.45),
    "sandbag_wall": (0.45, 0.38, 0.25), "razor_wire": (0.30, 0.30, 0.32), "checkpoint_booth": (0.32, 0.34, 0.28),
    "checkpoint_gate": (0.20, 0.20, 0.22), "crate": (0.42, 0.32, 0.20), "furniture": (0.35, 0.27, 0.20),
}
COVER_MODELS = {"jersey_block": "jersey_barrier", "sandbag_wall": "sandbag_wall"}


def log(text):
    unreal.log(f"BARRICADE {text}")


def place(x, y, z):
    """The street's metres (Y up) to Unreal's centimetres."""
    return unreal.Vector(x * 100.0, z * 100.0, y * 100.0)


def yaw_of(dx, dz):
    return math.degrees(math.atan2(dz, dx))


def grey(name, value):
    path = f"{MATERIALS}/{name}"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    r, g, b = value
    mat = tools.create_asset(name, MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    colour = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    colour.set_editor_property("constant", unreal.LinearColor(r, g, b, 1.0))
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
    rough.set_editor_property("r", 0.85)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def load_mesh(path, what):
    """A static mesh by asset path, or None (logged once) when it has not been imported yet."""
    if path not in _mesh_cache:
        mesh = assets.load_asset(path) if path and assets.does_asset_exist(path) else None
        if mesh is None and what not in _missing_logged:
            _missing_logged.add(what)
            log(f"no mesh at {path} ({what}): blockout fallback - run the import first")
        _mesh_cache[path] = mesh if isinstance(mesh, unreal.StaticMesh) else None
    return _mesh_cache[path]


def long_axis(mesh):
    box = mesh.get_bounding_box()
    return "x" if (box.max.x - box.min.x) >= (box.max.y - box.min.y) else "y"


def axis_yaw(mesh, dx, dz):
    """Actor yaw putting the mesh's long side along (dx, dz)."""
    yaw = yaw_of(dx, dz)
    return yaw if long_axis(mesh) == "x" else yaw - 90.0


def front_sign():
    """+1/-1: the /Game/Vehicles fronts look along +Y/-Y (shots_heavy.front_sign, off the ambulance bounds)."""
    if _front_sign[0] is None:
        mesh = load_mesh(f"{VEHICLE_PKG}/ambulance_intact", "vehicle front sign")
        if mesh is None:
            _front_sign[0] = 1
        else:
            b = mesh.get_bounding_box()
            _front_sign[0] = 1 if (b.min.y + b.max.y) < 0 else -1
    return _front_sign[0]


def vehicle_yaw(mesh, dx, dz):
    yaw = yaw_of(dx, dz)
    if long_axis(mesh) == "x":
        return yaw
    return yaw - (90.0 if front_sign() > 0 else -90.0)


def spawn(mesh, loc, rotator, label, folder, kind, scale=None, material=None):
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, loc, rotator)
    if actor is None:
        raise RuntimeError(f"cannot spawn {label}")
    actor.set_actor_label(label)
    actor.set_folder_path(f"Barricades/{folder}")
    actor.tags = [unreal.Name(TAG), unreal.Name(f"{TAG}_{kind}")]
    comp = actor.static_mesh_component
    comp.set_mobility(unreal.ComponentMobility.STATIC)
    comp.set_static_mesh(mesh)
    if material is not None:
        comp.set_material(0, material)
    try:
        comp.set_collision_profile_name(WORLD_PROFILE)
    except Exception:
        pass
    if scale is not None:
        actor.set_actor_scale3d(unreal.Vector(scale[0], scale[1], scale[2]))
    counts[kind] = counts.get(kind, 0) + 1
    return actor


def remove_previous():
    removed = 0
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith(f"{TAG}_") or TAG in [str(t) for t in a.tags]:
            actors.destroy_actor(a)
            removed += 1
    log(f"removed {removed} earlier actors")


def blockout_cube(item, kind, material, centre_y=None):
    x, y, z = item["at"]
    w, ln, h = item["size_m"]
    dx, dz = item["dir"]
    cy = (y + h / 2.0) if centre_y is None else centre_y
    cube = load_mesh("/Engine/BasicShapes/Cube", "blockout cube")
    return spawn(cube, place(x, cy, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw_of(dx, dz)),
                 f"{TAG}_{item['id']}", kind, kind, scale=(ln, w, h), material=material)


def blockout_cylinder(item, kind, material, diameter):
    """A trunk or a razor-wire coil lying along the item's dir (the Cylinder's axis is its local Z)."""
    x, y, z = item["at"]
    _w, ln, _h = item["size_m"]
    dx, dz = item["dir"]
    cylinder = load_mesh("/Engine/BasicShapes/Cylinder", "blockout cylinder")
    return spawn(cylinder, place(x, y + diameter / 2.0, z),
                 unreal.Rotator(roll=0.0, pitch=90.0, yaw=yaw_of(dx, dz)),
                 f"{TAG}_{item['id']}", kind, kind, scale=(diameter, diameter, ln), material=material)


def place_item(item, cluster_kind, materials):
    kind = item["kind"]
    x, y, z = item["at"]
    dx, dz = item["dir"]
    if kind == "vehicle":
        mesh = load_mesh(f"{VEHICLE_PKG}/{item['model']}", f"vehicle {item['model']}")
        if mesh is not None:
            return spawn(mesh, place(x, y, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=vehicle_yaw(mesh, dx, dz)),
                         f"{TAG}_{item['id']}", cluster_kind, kind)
        return blockout_cube(item, kind, materials[kind])
    if kind in COVER_MODELS:
        stem = COVER_MODELS[kind]
        mesh = load_mesh(f"{COVER_PKG}/{stem}/{stem}", f"cover {stem}")
        if mesh is not None:
            return spawn(mesh, place(x, y, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=axis_yaw(mesh, dx, dz)),
                         f"{TAG}_{item['id']}", cluster_kind, kind)
        return blockout_cube(item, kind, materials[kind])
    if kind == "fallen_tree":
        return blockout_cylinder(item, kind, materials[kind], diameter=0.55)
    if kind == "razor_wire":
        return blockout_cylinder(item, kind, materials[kind], diameter=item["size_m"][0])
    if kind == "checkpoint_gate":
        # the arm hangs at 1 m over the jersey row it passes above
        return blockout_cube(item, kind, materials[kind], centre_y=y + 1.05)
    return blockout_cube(item, kind, materials[kind])


def apply(street):
    """Places every barricade of the city dict into the open level (the Street map)."""
    if "barricades" not in street:
        log("no barricades in the city data: run tools/buildings.ps1 -City (city_layout.py) first; nothing placed")
        return
    _mesh_cache.clear()
    _missing_logged.clear()
    _front_sign[0] = None
    remove_previous()
    assets.make_directory(MATERIALS)
    materials = {kind: grey(f"M_Barricade_{kind}", value) for kind, value in KIND_GREY.items()}
    cluster_kind = {c["id"]: c.get("kind", "barricade") for c in street["barricades"].get("clusters", [])}
    for item in street["barricades"].get("items", []):
        place_item(item, cluster_kind.get(item.get("cluster", ""), "barricade"), materials)
    log("placed " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))


def main():
    street = json.loads(CITY_JSON.read_text(encoding="utf-8"))
    if not level.load_level(MAP):
        raise RuntimeError(f"no {MAP}: build the city first (tools\\unreal.ps1 -Build -City)")
    apply(street)
    level.save_current_level()
    log("level saved")


if __name__ == "__main__":
    main()
