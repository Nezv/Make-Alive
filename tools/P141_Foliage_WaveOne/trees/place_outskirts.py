"""Unreal editor: the outskirts forest (S051) in /Game/Maps/Street. Safe to run again.

Imports the six grey trees of assets/trees into /Game/CityKit/Trees (LOD0-2, a trunk capsule, no Nanite, no distance
field), makes their wind material, and puts them into the map as one actor with one HISM per species, where city.json's
"forest" says. A legacy street.json has no forest: it gets a ring of trees outside its walls.

    tools\\trees.ps1 -Place                  in the editor kept open (tools/unreal/live.py)
    place_outskirts.run(street_folder)      from tools/P245_Lighting_WaveOne/S089/place.py

Needs the full editor (a commandlet has no mesh editor subsystems) and the Street map built. MA_STREET names the data's
folder; without it models/city if it has a city.json, else models/street.
"""
import json
import math
import os
import random
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[3]
MODELS = ROOT / "assets/trees"
DIR = "/Game/CityKit/Trees"
MAP = "/Game/Maps/Street"
TAG = "MAOutskirtsForest"
GROUND_Y = -0.05  # the top of the street's base slab (build_street.ground)

# slot -> (linear colour, roughness): tools/P141_Foliage_WaveOne/trees/common.py SLOTS, which only Blender can import
SLOTS = {
    "bark": ((0.085, 0.082, 0.078), 0.92),
    "foliage_dark": ((0.145, 0.148, 0.146), 0.87),
    "foliage_light": ((0.275, 0.278, 0.274), 0.81),
}
LOD_SCREEN_SIZES = [1.0, 0.25, 0.08]
CULL_CM = 42000
WIND_OFF_CM = 7000

# World position offset in cm. WindWeights (vertex colour RGB): trunk sway, branch flex, leaf flutter; WindPhase (A):
# one value per bough. The mesh build stores vertex colour RGB sRGB-encoded, so it is decoded first; alpha is not.
WIND_CODE = """float3 Stored = saturate(WindWeights);
float3 W = lerp(Stored / 12.92, pow((Stored + 0.055) / 1.055, 2.4), step(0.04045, Stored));
float TreePhase = dot(ObjPos.xy, float2(0.0013, 0.0021)) + InstRand * 6.2831853;
float T = TimeSec * Speed;
float2 Along = float2(0.8, 0.6);
float2 Across = float2(-0.6, 0.8);
float Gust = 0.65 + 0.35 * sin(T * 0.37 - dot(ObjPos.xy, Along) * 0.0009);
float3 Move = float3(0.0, 0.0, 0.0);
// the whole tree leans with the wind and comes back, a little sideways too
Move.xy += Along * (0.4 + 0.6 * sin(T * 1.1 + TreePhase)) * 16.0 * W.r * Gust;
Move.xy += Across * sin(T * 0.73 + TreePhase * 1.7) * 5.0 * W.r;
// each bough nods on its own
float Bough = T * 2.3 + TreePhase + WindPhase * 6.2831853;
Move.z += sin(Bough) * 7.0 * W.g * Gust;
Move.xy += Along * sin(Bough * 0.8 + 1.3) * 3.5 * W.g * Gust;
// leaves shiver
float Leaf = T * 7.5 + WindPhase * 40.0 + dot(VertPos, float3(0.031, 0.027, 0.023));
Move += float3(sin(Leaf), sin(Leaf * 1.31 + 2.1), sin(Leaf * 1.73 + 4.2)) * 2.2 * W.b * Gust;
return Move * Strength;"""

lib = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary


def subsystem(cls):
    found = unreal.get_editor_subsystem(cls)
    if not found:
        raise RuntimeError(f"no {cls.__name__}: the forest needs the full editor, not a commandlet")
    return found


# ---- where the trees stand -----------------------------------------------------------------------------------

def street_folder():
    if os.environ.get("MA_STREET"):
        return Path(os.environ["MA_STREET"])
    city = ROOT / "models/city"
    return city if (city / "city.json").exists() else ROOT / "models/street"


def perimeter_ring(street, species, count=120):
    """The legacy street has no forest: `count` trees round it, beyond the side walls and the end buildings."""
    back = max(abs(p[0]) for b in street["buildings"] for p in b["lot"]) + 0.5
    back = max(back, street["front_x"] + 10.0)  # build_street.walls
    beyond = max(b["spec"]["lot"].get("d", 25.0) for b in street["buildings"]) + 8.0  # build_street.end_buildings
    x0, x1 = -(back + 6.0), back + 6.0
    z0, z1 = street["far_z"] - beyond, street["end_z"] + beyond
    corners = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    sides = list(zip(corners, corners[1:] + corners[:1], [(0, -1), (1, 0), (0, 1), (-1, 0)]))
    total = 2 * ((x1 - x0) + (z1 - z0))
    r = random.Random(51)
    trees = []
    for i in range(count):
        along = total * (i + r.uniform(0.2, 0.8)) / count
        for (ax, az), (bx, bz), (ox, oz) in sides:
            length = math.hypot(bx - ax, bz - az)
            if along <= length:
                break
            along -= length
        t, out = min(along / length, 1.0), r.uniform(0.0, 14.0)
        trees.append({"species": r.choice(species),
                      "at": [ax + (bx - ax) * t + ox * out, GROUND_Y, az + (bz - az) * t + oz * out],
                      "yaw": r.uniform(0.0, 360.0), "scale": r.uniform(0.8, 1.2)})
    return trees


def read_forest(folder, species):
    """[{"species", "at": [x, y up, z] in metres, "yaw", "scale"}]"""
    city, street = folder / "city.json", folder / "street.json"
    if city.exists():
        trees = json.loads(city.read_text(encoding="utf-8")).get("forest")
        if not trees:
            raise RuntimeError(f"{city} has no forest")
    elif street.exists():
        trees = perimeter_ring(json.loads(street.read_text(encoding="utf-8")), species)
    else:
        raise RuntimeError(f"no city.json or street.json in {folder}")
    unknown = sorted({t["species"] for t in trees} - set(species))
    if unknown:
        raise RuntimeError(f"the forest names trees that assets/trees/trees.json does not have: {unknown}")
    return trees


def transform(tree):
    x, y, z = tree["at"]
    s = tree["scale"]
    return unreal.Transform(location=unreal.Vector(x * 100.0, z * 100.0, y * 100.0),
                            rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=-tree["yaw"]),
                            scale=unreal.Vector(s, s, s))


# ---- materials ------------------------------------------------------------------------------------------------

def asset(name, cls, factory):
    """The asset DIR/name, made if it is not there. It is never deleted: the meshes and the map point at it."""
    path = f"{DIR}/{name}"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    made = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, cls, factory)
    if not made:
        raise RuntimeError(f"cannot make {path}")
    return made


def wind_material():
    mat = asset("M_TreeWind", unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    # without this the packaged game draws instances in the default material
    lib.set_base_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    y = [0]

    def node(cls, x=-900, **props):
        n = lib.create_material_expression(mat, cls, x, y[0])
        y[0] += 120
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def scalar(name, default):
        return node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=default)

    def to_property(source, prop):
        if not lib.connect_material_property(source, "", prop):
            raise RuntimeError(f"M_TreeWind: cannot wire {prop}")

    tint = node(unreal.MaterialExpressionVectorParameter, -400, parameter_name="Tint",
                default_value=unreal.LinearColor(0.15, 0.15, 0.15, 1.0))
    to_property(tint, unreal.MaterialProperty.MP_BASE_COLOR)
    to_property(scalar("Roughness", 0.87), unreal.MaterialProperty.MP_ROUGHNESS)
    to_property(node(unreal.MaterialExpressionConstant, -400, r=0.0), unreal.MaterialProperty.MP_METALLIC)

    colour = node(unreal.MaterialExpressionVertexColor)
    inputs = [("WindWeights", colour, ""), ("WindPhase", colour, "A"),
              ("TimeSec", node(unreal.MaterialExpressionTime), ""),
              ("ObjPos", node(unreal.MaterialExpressionObjectPositionWS), ""),
              ("InstRand", node(unreal.MaterialExpressionPerInstanceRandom), ""),
              ("VertPos", node(unreal.MaterialExpressionWorldPosition), ""),
              ("Strength", scalar("WindStrength", 1.0), ""), ("Speed", scalar("WindSpeed", 1.0), "")]
    pins = []
    for name, _, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    wind = node(unreal.MaterialExpressionCustom, -400, inputs=pins, code=WIND_CODE,
                output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for name, source, out in inputs:
        if not lib.connect_material_expressions(source, out, wind, name):
            raise RuntimeError(f"M_TreeWind: cannot wire {name}")
    to_property(wind, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    errors = lib.recompile_material(mat)
    if errors:
        raise RuntimeError(f"M_TreeWind does not compile: {list(errors)}")
    assets.save_loaded_asset(mat)
    return mat


def materials():
    """{slot: material instance}"""
    parent = wind_material()
    out = {}
    for slot, (rgb, rough) in SLOTS.items():
        mi = asset(f"MI_Tree_{slot}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        lib.set_material_instance_parent(mi, parent)
        lib.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*rgb, 1.0))
        lib.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
        lib.update_material_instance(mi)
        assets.save_loaded_asset(mi)
        out[slot] = mi
    return out


# ---- the tree meshes ------------------------------------------------------------------------------------------

def import_lod0(sid, file):
    task = unreal.AssetImportTask()
    task.filename = str(MODELS / file)
    task.destination_path = f"{DIR}/{sid}"
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(task.destination_path, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{sid}: expected one static mesh, got {len(meshes)}")
    return meshes[0]


def add_lods(editor, mesh, info):
    sid = info["id"]
    if editor.get_lod_count(mesh) > 1:
        editor.remove_lods(mesh)
    for index in (1, 2):
        file = MODELS / info["lods"][f"lod{index}"]["file"]
        got = editor.import_lod(mesh, index, str(file))
        # import_lod can answer with the index even when a .glb failed to import, so the count is what tells
        if got != index or editor.get_lod_count(mesh) != index + 1:
            raise RuntimeError(f"{sid}: LOD{index} was not imported from {file.name}")
    verts = [editor.get_number_verts(mesh, i) for i in range(3)]
    if not verts[0] > verts[1] > verts[2] > 0:
        raise RuntimeError(f"{sid}: LOD vertex counts {verts} should fall from LOD0 to LOD2")
    try:
        if not editor.set_lod_screen_sizes(mesh, LOD_SCREEN_SIZES):
            unreal.log_warning(f"TREES {sid}: LOD screen sizes not set, the automatic ones stay")
    except Exception as error:  # only the switching distances: the LODs are there either way
        unreal.log_warning(f"TREES {sid}: LOD screen sizes not set ({error})")
    return verts


def trunk_collision(editor, mesh, capsule):
    """One upright capsule round the trunk: the crown is walked through."""
    radius, height = capsule["radius_m"] * 100.0, capsule["height_m"] * 100.0
    editor.remove_collisions(mesh)
    body = mesh.get_editor_property("body_setup")
    if not body:
        editor.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.CAPSULE)  # makes the body setup
        body = mesh.get_editor_property("body_setup")
    trunk = unreal.KSphylElem()
    trunk.set_editor_property("center", unreal.Vector(0.0, 0.0, height * 0.5))
    trunk.set_editor_property("radius", radius)
    trunk.set_editor_property("length", height)
    shapes = body.get_editor_property("agg_geom")
    for kind in ("sphere_elems", "box_elems", "convex_elems", "tapered_capsule_elems"):
        shapes.set_editor_property(kind, [])
    shapes.set_editor_property("sphyl_elems", [trunk])
    body.set_editor_property("agg_geom", shapes)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    if len(body.get_editor_property("agg_geom").get_editor_property("sphyl_elems")) != 1:
        raise RuntimeError(f"{mesh.get_name()}: the trunk capsule did not stick")


def import_tree(info, made):
    sid = info["id"]
    editor = subsystem(unreal.StaticMeshEditorSubsystem)
    mesh = import_lod0(sid, info["lods"]["lod0"]["file"])
    top = mesh.get_bounding_box().max.z
    want = info["bounds"]["height_m"] * 100.0
    if abs(top - want) > 15.0:
        raise RuntimeError(f"{sid}: {top:.0f} cm tall but trees.json says {want:.0f}: import axes or units differ")

    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    verts = add_lods(editor, mesh, info)

    # thousands of trees must not fill Lumen's distance field memory
    build = editor.get_lod_build_settings(mesh, 0)
    build.set_editor_property("distance_field_resolution_scale", 0.0)
    editor.set_lod_build_settings(mesh, 0, build)

    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        name = str(slot.get_editor_property("imported_material_slot_name")).lower()
        key = next((k for k in SLOTS if k in name), None)
        if not key:
            raise RuntimeError(f"{sid}: unknown material slot '{name}'")
        mesh.set_material(i, made[key])
    trunk_collision(editor, mesh, info["collision_capsule"])
    assets.save_loaded_asset(mesh)
    unreal.log(f"TREES imported {sid}: LOD vertices {verts}")
    return mesh


# ---- the map --------------------------------------------------------------------------------------------------

def open_street():
    """Loads the Street map unless it is the one open: loading it again would drop what place.py has not saved."""
    world = subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world and world.get_path_name().split(".")[0] == MAP:
        return
    if not subsystem(unreal.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"cannot load {MAP}: build the street first (tools\\unreal.ps1 -Build)")


def remove_forest():
    actors = subsystem(unreal.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG):
            actors.destroy_actor(actor)


def add_hism(actor, name):
    """A new HISM component on a placed actor, saved with the map. The first one becomes the actor's root.
    (Actor.add_component_by_class is not open to Python.)"""
    subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    cls = unreal.HierarchicalInstancedStaticMeshComponent
    before = [c.get_path_name() for c in actor.get_components_by_class(cls)]
    on_actor = subobjects.k2_gather_subobject_data_for_instance(actor)[0]
    handle, failed = subobjects.add_new_subobject(
        unreal.AddNewSubobjectParams(parent_handle=on_actor, new_class=cls))
    new = [c for c in actor.get_components_by_class(cls) if c.get_path_name() not in before]
    if len(new) != 1:
        raise RuntimeError(f"cannot add the component {name}: {failed}")
    subobjects.rename_subobject(handle, unreal.Text(name))
    return new[0]


def spawn_forest(meshes, trees):
    actor = subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.Actor, unreal.Vector())
    actor.set_actor_label("OutskirtsForest")
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    actor.set_folder_path("Outskirts/Forest")
    placed = hisms = 0
    for sid, mesh in meshes.items():
        here = [transform(t) for t in trees if t["species"] == sid]
        hism = add_hism(actor, f"Trees_{sid}")
        hism.set_static_mesh(mesh)
        hism.set_cull_distances(0, CULL_CM)
        hism.set_editor_property("world_position_offset_disable_distance", WIND_OFF_CM)
        hism.set_editor_property("affect_distance_field_lighting", False)
        hism.set_collision_profile_name("BlockAll")
        if here:
            hism.add_instances(here, False, True)  # no indices back, world space
        if hism.get_instance_count() != len(here):
            raise RuntimeError(f"{sid}: {hism.get_instance_count()} instances, expected {len(here)}")
        placed += len(here)
        hisms += 1
    return placed, hisms


def run(street_dir=None):
    folder = Path(street_dir) if street_dir else street_folder()
    species = json.loads((MODELS / "trees.json").read_text(encoding="utf-8"))
    trees = read_forest(folder, [s["id"] for s in species])
    open_street()
    remove_forest()
    made = materials()
    meshes = {s["id"]: import_tree(s, made) for s in species}
    placed, hisms = spawn_forest(meshes, trees)
    if not subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError(f"cannot save {MAP}")
    unreal.log(f"TREES placed: {placed} instances across {hisms} HISMs")
    return placed


if __name__ == "__main__":
    run()
