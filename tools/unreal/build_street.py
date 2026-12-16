"""Unreal editor: the grey street, or the city, as /Game/Maps/Street, from the prepared building models.

Run by tools/unreal.ps1. MA_STREET names the data's folder: models/street (the default, one street) or models/city
(-City: Barkhead, S132). A city imports each archetype's model once and places it on every lot that uses it.
The data is metres, Y up (the street runs along -Z; the city is x east, z south); Unreal's is
centimetres, Z up: (x, y, z) -> (x, z, y) * 100, and a turn about its Y is the opposite yaw.
"""
import json
import math
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
STREET_DIR = Path(os.environ.get("MA_STREET") or ROOT / "models/street")
STREET_JSON = STREET_DIR / "city.json"
if not STREET_JSON.exists():
    STREET_JSON = STREET_DIR / "street.json"
STREET = json.loads(STREET_JSON.read_text(encoding="utf-8"))
CITY = STREET.get("layout_type") == "city"
if any("placed" not in b for b in STREET["buildings"]):  # a street.json written before 2026-12-09
    raise SystemExit(f"{STREET_JSON} is out of date: run tools\\buildings.ps1 -{'City' if CITY else 'Street'}, then -Build again")
MODELS = ROOT / "unreal/Source_models"
BOUNDS = json.loads((MODELS / "bounds.json").read_text())
MESHES = "/Game/Street/Buildings"
MAP = "/Game/Maps/Street"
PHYSICS = "/Game/Authored/Physics"
# P023: "convex" (the default): each building's simple collision is P022's convex hulls from <key>_collision.json (prep.py), the
# drawn mesh blocks with them (profile MA_SimpleWorld, CTF_USE_SIMPLE_AS_COMPLEX: every trace, complex or not, meets the
# hulls and never the render triangles), steps and fire escapes are hidden companion meshes. "legacy": the old hidden `_col`
# triangle soup (CTF_USE_COMPLEX_AS_SIMPLE). A model without a hull file takes the legacy way whatever this says.
COLLISION = os.environ.get("MA_COLLISION", "convex")
WORLD_PROFILE = "MA_SimpleWorld"

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def place(x, y, z):
    return unreal.Vector(x * 100.0, z * 100.0, y * 100.0)


def grey(name, value):
    """A plain matte material: a grey level, or (r, g, b)."""
    r, g, b = value if isinstance(value, tuple) else (value, value, value)
    mat = tools.create_asset(name, "/Game/Street/Materials", unreal.Material, unreal.MaterialFactoryNew())
    lib = unreal.MaterialEditingLibrary
    colour = lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    colour.set_editor_property("constant", unreal.LinearColor(r, g, b, 1.0))
    if name == "M_FarmCrop":
        # UV.y measures metres across rows, including along clipped field edges.
        def node(kind, x, y):
            return lib.create_material_expression(mat, kind, x, y)
        uv = node(unreal.MaterialExpressionTextureCoordinate, -1100, -200)
        cross = node(unreal.MaterialExpressionComponentMask, -900, -200)
        for channel in ("r", "g", "b", "a"):
            cross.set_editor_property(channel, channel == "g")
        wave = node(unreal.MaterialExpressionSine, -700, -200)
        wave.set_editor_property("period", 1.2)
        shade = node(unreal.MaterialExpressionMultiply, -500, -200)
        shade.set_editor_property("const_b", 0.28)
        offset = node(unreal.MaterialExpressionAdd, -300, -200)
        offset.set_editor_property("const_b", 1.0)
        tint = node(unreal.MaterialExpressionMultiply, -130, 0)
        for src, dest, pin in ((uv, cross, ""), (cross, wave, ""), (wave, shade, "A"),
                               (shade, offset, "A"), (offset, tint, "A"), (colour, tint, "B")):
            if not lib.connect_material_expressions(src, "", dest, pin):
                raise RuntimeError("Crop material connection failed")
        colour = tint
    lib.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
    rough.set_editor_property("r", 0.85)
    lib.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat.set_editor_property("two_sided", True)
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


_PIPELINE = None


def lean_pipeline():
    """P305: the default glTF pipeline, stripped of every build step this project does not use. Our glbs
    have no UVs and the grey materials have no normal maps, but the defaults recompute normals/tangents
    with MikkTSpace anyway (pathologically slow on UV-less meshes: 79 s for a 5.7k-triangle building
    against 1.2 s without, and the 12-15 hangs), build Nanite (turned off below), generate 12 Lumen
    mesh cards and a distance field, and make fallback collision. The drawn buildings need none of it:
    collision is the hulls / `_col` meshes, lighting runs without Lumen by default, Nanite stays off.
    Edited in memory only, never saved."""
    global _PIPELINE
    if _PIPELINE is None:
        pipe = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
        if pipe is None:
            raise RuntimeError("cannot load the default glTF Interchange assets pipeline")
        common = pipe.get_editor_property("common_meshes_properties")  # on the assets pipeline, not the mesh one
        common.set_editor_property("recompute_normals", False)   # keep the glb's normals
        common.set_editor_property("recompute_tangents", False)
        common.set_editor_property("use_mikk_t_space", False)
        common.set_editor_property("import_lods", False)         # LOD0 only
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


def import_mesh(stem):
    import time
    t0 = time.perf_counter()
    task = unreal.AssetImportTask()
    task.filename = str(MODELS / f"{stem}.glb")
    task.destination_path = f"{MESHES}/{stem}"
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = lean_pipeline()
    tools.import_asset_tasks([task])
    unreal.log(f"STREET import {stem}: {time.perf_counter() - t0:.1f} s")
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


def hull_file(key):
    """The building's P022 hulls (prep.py), or None: the legacy `_col` soup then."""
    path = MODELS / f"{key}_collision.json"
    if COLLISION == "legacy" or not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if data["hulls"] else None


def physical_material(name):
    pm = assets.load_asset(f"{PHYSICS}/{name}")
    if pm is None:
        unreal.log_warning(f"STREET {name} missing (tools/P015_Physics_WaveOne/physics/seed_physical_materials.py): hulls keep no physical material")
    return pm


def convex_elem(verts):
    """One hull (points in Unreal's centimetres) as a KConvexElem: Unreal cooks its physics shape from VertexData."""
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    pts = ",".join(f"(X={x:.2f},Y={y:.2f},Z={z:.2f})" for x, y, z in verts)
    elem = unreal.KConvexElem()
    elem.import_text(f"(VertexData=({pts}),ElemBox=(Min=(X={lo[0]:.2f},Y={lo[1]:.2f},Z={lo[2]:.2f}),"
                     f"Max=(X={hi[0]:.2f},Y={hi[1]:.2f},Z={hi[2]:.2f}),IsValid=True))")
    return elem


def set_hulls(mesh, hull_points, material_name):
    """The mesh's whole simple collision becomes these hulls (replacing what was there), with one physical material.
    Simple stands for complex too: a bullet trace that asks for complex collision meets the hulls, not the triangles."""
    body = mesh.get_editor_property("body_setup")
    if body is None:
        mesh.create_body_setup()
        body = mesh.get_editor_property("body_setup")
    geom = unreal.KAggregateGeom()
    geom.set_editor_property("convex_elems", [convex_elem(v) for v in hull_points])
    body.set_editor_property("agg_geom", geom)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    pm = physical_material(material_name)
    if pm:
        body.set_editor_property("phys_material", pm)
    for fn in ("invalidate_physics_data", "create_physics_meshes"):  # exposed on some builds only; saving cooks it anyway
        if hasattr(body, fn):
            getattr(body, fn)()
    mesh.modify()
    assets.save_loaded_asset(mesh)


def companion_mesh(key, suffix, hull_points, material_name):
    """A hidden mesh that only carries collision: the engine's cube with the hulls in place of its box."""
    path = f"{MESHES}/{key}/{key}_{suffix}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    mesh = assets.duplicate_asset("/Engine/BasicShapes/Cube", path)
    if mesh is None:
        raise RuntimeError(f"cannot make {path}")
    set_hulls(mesh, hull_points, material_name)
    return mesh


def building_collision(key, drawn):
    """Puts P022's hulls into the building's meshes. -> {"ground": mesh, "fire_escape": mesh} (each only if it has hulls),
    or None when the building has no hull file (the legacy `_col` then)."""
    data = hull_file(key)
    if data is None:
        return None
    ground = [h["verts"] for h in data["hulls"] if h["group"] == "steps"]  # the ramps from the road: asphalt underfoot
    set_hulls(drawn, [h["verts"] for h in data["hulls"] if h["group"] != "steps"], "PM_Concrete")
    extra = {}
    if ground:
        extra["ground"] = companion_mesh(key, "ground", ground, "PM_Asphalt")
    if data["fire_escape"]:
        extra["fire_escape"] = companion_mesh(key, "fe", [h["verts"] for h in data["fire_escape"]], "PM_Metal")
    return extra


def solid_world(comp):
    """The drawn mesh stops bullets, melee, interact, sight and every body: MA_SimpleWorld (DefaultEngine.ini)."""
    comp.set_collision_profile_name(WORLD_PROFILE)


FIRE_ESCAPE_RESPONSES = (
    '(ResponseArray=((Channel="Pawn",Response=ECR_Ignore),(Channel="Camera",Response=ECR_Ignore),(Channel="Melee"),'
    '(Channel="Interact",Response=ECR_Ignore),(Channel="ZombieSight",Response=ECR_Ignore),'
    '(Channel="Survivor",Response=ECR_Ignore),(Channel="Zombie",Response=ECR_Ignore)))')


def fire_escape_world(comp):
    """Bullets, melee and ragdolls (Hitbox, PhysicsBody) meet the fire escape; the survivor and zombie capsules, any pawn and
    the camera never do, so nobody snags on a rail while walking up to the ladder or climbing it (a climbing survivor has
    SetActorEnableCollision(false) anyway: MASurvivorCharacter.cpp). It is MA_SimpleWorld with Pawn, Camera, Interact,
    ZombieSight, Survivor and Zombie set to ignore: a Custom profile, so the profile does not overwrite them at load."""
    comp.set_collision_profile_name(WORLD_PROFILE)
    body = comp.get_editor_property("body_instance")
    body.get_editor_property("collision_responses").import_text(FIRE_ESCAPE_RESPONSES)
    body.set_editor_property("collision_profile_name", "Custom")
    comp.set_editor_property("body_instance", body)


def spawn_companions(extra, location, yaw, label):
    for kind, mesh in extra.items():
        actor = spawn_mesh(mesh, location, yaw=yaw, label=f"{label}_{kind}", folder="Collision")
        comp = actor.static_mesh_component
        (fire_escape_world if kind == "fire_escape" else solid_world)(comp)
        comp.set_editor_property("visible", False)
        comp.set_editor_property("cast_shadow", False)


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


# --- the city's ground (layout_type "city") ------------------------------------------------------------------
# Heights in metres. Roads are the zero; what lies under them is a centimetre or more lower, so nothing flickers.
FARM_Y, PAD_Y, DIRT_Y = -0.02, -0.02, -0.008
SEA_BED_Y = -2.8
CURB_Y = 0.12
# The land and the sea past the playable map: how far they reach, and their tops, just under the map's own.
HORIZON_M, HORIZON_LAND_Y, HORIZON_SEA_Y = 8000.0, -0.10, -1.62
HORIZON_TILE_M = 2000.0  # the horizon is made of tiles no bigger than this
CITY_COLOURS = {
    "M_ForestFloor": (0.072, 0.080, 0.058), "M_DirtTrack": (0.108, 0.093, 0.074), "M_UrbanPad": 0.16,
    "M_FarmCrop": (0.098, 0.120, 0.080), "M_FarmPasture": (0.115, 0.145, 0.095),
    "M_WaterPlaceholder": (0.035, 0.065, 0.075), "M_PierWood": (0.165, 0.135, 0.100), "M_MilitaryWall": 0.26,
}


def oriented_slab(label, ax, az, bx, bz, width_m, top_y, thick_m, material, folder, collision=True):
    """A box along the line a -> b (data x, z), its top at top_y."""
    cube = assets.load_asset("/Engine/BasicShapes/Cube")
    actor = spawn_mesh(cube, place((ax + bx) / 2, top_y - thick_m / 2, (az + bz) / 2),
                       yaw=math.degrees(math.atan2(bz - az, bx - ax)),
                       scale=unreal.Vector(math.hypot(bx - ax, bz - az), width_m, thick_m),
                       label=label, folder=folder, material=material)
    if not collision:
        actor.static_mesh_component.set_collision_profile_name("NoCollision")
    return actor


def turn(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def triangulate(pts):
    """Ear clipping of a simple polygon of (x, z), concave allowed -> triples of indices."""
    left = list(range(len(pts)))
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
        left.reverse()
    out = []
    while len(left) > 3:
        for k in range(len(left)):
            i, j, l = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, b, c = pts[i], pts[j], pts[l]
            bend = turn(a, b, c)
            if abs(bend) <= 1e-7:  # a point on a straight edge: no triangle
                left.pop(k)
                break
            if bend < 0 or any(min(turn(a, b, pts[m]), turn(b, c, pts[m]), turn(c, a, pts[m])) >= -1e-7
                               for m in left if m not in (i, j, l)):
                continue
            out.append((i, j, l))
            left.pop(k)
            break
        else:
            raise RuntimeError(f"cannot triangulate a polygon of {len(pts)} points: does it cross itself?")
    if len(left) == 3 and abs(turn(*(pts[i] for i in left))) > 1e-7:
        out.append(tuple(left))
    return out


def add_mesh_component(actor):
    """A ProceduralMeshComponent on a placed actor, saved with the map; it becomes the actor's root."""
    subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    on_actor = subobjects.k2_gather_subobject_data_for_instance(actor)[0]
    _, failed = subobjects.add_new_subobject(
        unreal.AddNewSubobjectParams(parent_handle=on_actor, new_class=unreal.ProceduralMeshComponent))
    found = actor.get_components_by_class(unreal.ProceduralMeshComponent)
    if len(found) != 1:
        raise RuntimeError(f"cannot add a mesh component: {failed}")
    return found[0]


def polygon_mesh(label, pts_xz, top_y, material, folder, collision=True, down_to=None, more=(), row_angle_deg=0.0):
    """A flat polygon of (x, z) at the height top_y (and more of them in the same mesh), and with down_to its
    sides down to that height."""
    angle = math.radians(row_angle_deg)
    cs, sn = math.cos(angle), math.sin(angle)
    vertices, triangles, normals, uvs = [], [], [], []

    def triangle(corners, normal):
        """Three points in Unreal's centimetres, wound so that the face looks along normal."""
        p0, p1, p2 = corners
        u = [p1[i] - p2[i] for i in range(3)]
        v = [p0[i] - p2[i] for i in range(3)]
        seen = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])  # Unreal's front
        if sum(seen[i] * normal[i] for i in range(3)) < 0:
            p1, p2 = p2, p1
        for p in (p0, p1, p2):
            triangles.append(len(vertices))
            vertices.append(unreal.Vector(*p))
            normals.append(unreal.Vector(*normal))
            uvs.append(unreal.Vector2D((cs * p[0] + sn * p[1]) / 100.0, (cs * p[1] - sn * p[0]) / 100.0))

    def at(p, y):
        return (p[0] * 100.0, p[1] * 100.0, y * 100.0)

    for polygon in (pts_xz, *more):
        pts = [(float(p[0]), float(p[1])) for p in polygon]
        for tri in triangulate(pts):
            triangle([at(pts[i], top_y) for i in tri], (0.0, 0.0, 1.0))
        if down_to is None:
            continue
        outward = 1.0 if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) > 0 else -1.0
        for a, b in zip(pts, pts[1:] + pts[:1]):
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            if length < 1e-6:
                continue
            normal = (outward * (b[1] - a[1]) / length, -outward * (b[0] - a[0]) / length, 0.0)
            triangle([at(a, top_y), at(b, top_y), at(b, down_to)], normal)
            triangle([at(a, top_y), at(b, down_to), at(a, down_to)], normal)

    actor = actors.spawn_actor_from_class(unreal.Actor, unreal.Vector())
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    mesh = add_mesh_component(actor)
    mesh.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    mesh.create_mesh_section_linear_color(0, vertices, triangles, normals, uvs, [], [], [], [], [], collision)
    mesh.set_material(0, material)
    if mesh.get_num_sections() != 1:
        raise RuntimeError(f"{label}: the polygon's mesh was not made")
    return actor


def coast_z(coast, x):
    """The shoreline's z at x (the water is south of it, at greater z); far away where there is no bay."""
    for a, b in zip(coast, coast[1:]):
        if a[0] <= x <= b[0]:
            return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
    return float("inf")


def clip(pts, keep):
    """The part of a polygon where keep(p) >= 0, keep being linear in (x, z)."""
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        ka, kb = keep(a), keep(b)
        if ka >= 0:
            out.append(a)
        if (ka >= 0) != (kb >= 0):
            t = ka / (ka - kb)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def on_land(outline, coast):
    """The polygon without what lies in the bay, as pieces: each of its triangles cut along the shoreline,
    one straight stretch of it at a time."""
    far = 1e5
    stretches = [((-far, far), (coast[0][0], far))] + list(zip(coast, coast[1:])) + [((coast[-1][0], far), (far, far))]
    pieces = []
    pts = [(float(p[0]), float(p[1])) for p in outline]
    for tri in triangulate(pts):
        for a, b in stretches:
            part = [pts[i] for i in tri]
            part = clip(part, lambda p: p[0] - a[0])
            part = clip(part, lambda p: b[0] - p[0]) if part else part
            slope = (b[1] - a[1]) / (b[0] - a[0])
            part = clip(part, lambda p: a[1] + slope * (p[0] - a[0]) - p[1]) if part else part
            if len(part) >= 3 and abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(part, part[1:] + part[:1]))) > 0.5:
                pieces.append(part)
    return pieces


def off_segment(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dz * dz
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / length2)) if length2 else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)


def roads(surfaces, coast, materials, wet=None):
    """Every road's stretch, lengthened into the joints so no wedge is left open at a bend, and pavements along
    the asphalt ones, broken where another road crosses them. -> (roads, pavement slabs)"""
    ways = surfaces["roads"]
    for r in ways:
        a, b = r["a"], r["b"]
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        ends = []
        for end, way in ((a, -1.0), (b, 1.0)):
            joined = any(o is not r and off_segment(end, o["a"], o["b"]) < 0.6 for o in ways)
            grow = r["road_w"] / 2 if joined else 0.0
            ends.append((end[0] + u[0] * way * grow, end[1] + u[1] * way * grow))
        r["ends"], r["along"], r["length"] = ends, u, length
    for r in ways:
        dirt = r["kind"] == "dirt"
        (ax, az), (bx, bz) = r["ends"]
        oriented_slab(f"Road_{r['id']}", ax, az, bx, bz, r["road_w"], DIRT_Y if dirt else 0.0, 0.2,
                      materials["M_DirtTrack" if dirt else "M_Road"], "Ground/Roads")
    # Spatial hash so each pavement mark only tests nearby roads (a generated city has many long highways).
    grid = {}
    grid_cell = 120.0

    def mark_cells(box, item):
        for ix in range(math.floor(box[0] / grid_cell), math.floor(box[2] / grid_cell) + 1):
            for iz in range(math.floor(box[1] / grid_cell), math.floor(box[3] / grid_cell) + 1):
                grid.setdefault((ix, iz), []).append(item)

    for o in ways:
        e0, e1 = o["ends"]
        mark_cells((min(e0[0], e1[0]) - 20.0, min(e0[1], e1[1]) - 20.0,
                    max(e0[0], e1[0]) + 20.0, max(e0[1], e1[1]) + 20.0), o)

    def near_ways(p):
        return grid.get((math.floor(p[0] / grid_cell), math.floor(p[1] / grid_cell)), ())
    curbs = 0
    for r in ways:
        if r["kind"] != "asphalt" or r["tier"] > 4:
            continue
        a, u, length, wide = r["a"], r["along"], r["length"], r["curb_w"]
        for side in (-1.0, 1.0):
            off = side * (r["road_w"] + wide) / 2
            start = (a[0] - u[1] * off, a[1] + u[0] * off)

            def at(s):
                return (start[0] + u[0] * s, start[1] + u[1] * s)

            def free(s):
                p = at(s)
                if coast is not None and p[1] > coast_z(coast, p[0]):
                    return False
                if wet is not None and wet(p):
                    return False
                return not any(o is not r and off_segment(p, *o["ends"]) < o["road_w"] / 2 + wide / 2 - 0.05
                               for o in near_ways(p))

            steps = max(1, int(math.ceil((length + wide) / 0.5)))
            marks = [-wide / 2 + (length + wide) * i / steps for i in range(steps + 1)]
            run = []
            for s in marks + [None]:
                if s is not None and free(s):
                    run.append(s)
                    continue
                if len(run) >= 2 and run[-1] - run[0] >= 1.0:
                    p, q = at(run[0]), at(run[-1])
                    oriented_slab(f"Pavement_{r['id']}_{curbs}", p[0], p[1], q[0], q[1], wide, CURB_Y, 0.17,
                                  materials["M_Pavement"], "Ground/Pavements")
                    curbs += 1
                run = []
    return len(ways), curbs


def horizon_rects(base, coast):
    """The skirt round the playable map, as (name, x0, x1, z0, z1, top, material): forest land to the west, north
    and east, the coast going on south of the map on both sides of the bay's mouth, and the sea from the map's south
    edge (the sea slab runs on under the two coasts, out of sight). None reaches inside the map."""
    (west, north), (east, south) = base["min"], base["max"]
    far = HORIZON_M
    land, sea = (HORIZON_LAND_Y, "M_ForestFloor"), (HORIZON_SEA_Y, "M_WaterPlaceholder")
    return [
        ("North", -far, far, -far, north, *land),
        ("West", -far, west, north, south, *land),
        ("East", east, far, north, south, *land),
        ("Coast_SW", -far, coast[0][0], south, far, *land),
        ("Coast_SE", coast[-1][0], far, south, far, *land),
        ("Sea", -far, far, south, far, *sea),
    ]


def horizon_generic_rects(base):
    """Land skirt round any generated map (no assumed south bay): four land slabs from the map edge out."""
    (west, north), (east, south) = base["min"], base["max"]
    far = max(abs(west), abs(east), abs(north), abs(south)) + HORIZON_M
    land = (HORIZON_LAND_Y, "M_ForestFloor")
    return [
        ("North", -far, far, -far, north, *land),
        ("West", -far, west, north, south, *land),
        ("East", east, far, north, south, *land),
        ("South", -far, far, south, far, *land),
    ]


def horizon(base, coast, materials, rects=None):
    """So that no view ends in black. Only to be seen: nothing collides (no railing or wall at the water either:
    whoever walks off the quay is in it), and nothing this big goes into the shadows or the distance fields."""
    # Cube slabs scaled to 20-40 km drew no pixel at all; tiles of at most HORIZON_TILE_M in one procedural mesh per
    # surface (land, sea) draw like Base and Water_bay do.
    if rects is None:
        rects = horizon_rects(base, coast)
    tiles = {}
    for name, x0, x1, z0, z1, top, material in rects:
        nx, nz = max(1, math.ceil((x1 - x0) / HORIZON_TILE_M)), max(1, math.ceil((z1 - z0) / HORIZON_TILE_M))
        for i in range(nx):
            for j in range(nz):
                a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
                c, d = z0 + (z1 - z0) * j / nz, z0 + (z1 - z0) * (j + 1) / nz
                tiles.setdefault((top, material), []).append([(a, c), (b, c), (b, d), (a, d)])
    for (top, material), polygons in tiles.items():
        name = "Horizon_Land" if material == "M_ForestFloor" else "Horizon_Sea"
        comp = polygon_mesh(name, polygons[0], top, materials[material], "Ground/Horizon", collision=False,
                            more=polygons[1:]).get_components_by_class(unreal.ProceduralMeshComponent)[0]
        comp.set_editor_property("cast_shadow", False)
        comp.set_editor_property("affect_distance_field_lighting", False)
    return len(rects)


def point_in_polys(p, polys):
    return any(point_in_poly(p, poly) for poly in polys)


def point_in_poly(p, poly):
    hit = False
    x, z = p
    for (ax, az), (bx, bz) in zip(poly, poly[-1:] + poly[:-1]):
        if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
            hit = not hit
    return hit


def wet_test(polys):
    """Point-in-water check on a coarse grid (pavements ask for every 50 cm mark)."""
    cell = 100.0
    grid = {}
    for poly in polys:
        if len(poly) < 3:
            continue
        xs = [q[0] for q in poly]
        zs = [q[1] for q in poly]
        x0, z0, x1, z1 = min(xs), min(zs), max(xs), max(zs)
        for ix in range(math.floor(x0 / cell), math.floor(x1 / cell) + 1):
            for iz in range(math.floor(z0 / cell), math.floor(z1 / cell) + 1):
                grid.setdefault((ix, iz), []).append((x0, z0, x1, z1, poly))
    def inside(p):
        x, z = p
        for x0, z0, x1, z1, poly in grid.get((math.floor(x / cell), math.floor(z / cell)), ()):
            if x0 <= x <= x1 and z0 <= z <= z1 and point_in_poly(p, poly):
                return True
        return False
    return inside


def city_ground(materials):
    """Barkhead's surfaces, or a generated city's (land/water polygons + multiple water bodies). -> log numbers"""
    surfaces = STREET["surfaces"]
    base, water = surfaces["base"], surfaces["water"]
    (west, north), (east, south) = base["min"], base["max"]
    generic = ("land_polygons" in surfaces) or ("waters" in surfaces) or bool(STREET.get("generated_by"))
    coast = None
    wet = None
    if not generic:
        coast = [(float(p[0]), float(p[1])) for p in water["polygon"]]  # west to east; both ends on the south edge
        if any(b[0] <= a[0] for a, b in zip(coast, coast[1:])) or abs(coast[0][1] - south) > 0.01 \
                or abs(coast[-1][1] - south) > 0.01:
            raise RuntimeError("the bay's outline is not west to east, from the south edge back to it")
        # the land: the whole rectangle with the bay cut out of it
        land = [(west, north), (east, north), (east, south)] + coast[::-1] + [(west, south)]
        polygon_mesh("Base", land, base["y"], materials["M_ForestFloor"], "Ground", down_to=SEA_BED_Y)
        polygon_mesh("SeaBed", coast, SEA_BED_Y, materials["M_ForestFloor"], "Ground/Water")
        polygon_mesh("Water_bay", coast, water["y"], materials["M_WaterPlaceholder"], "Ground/Water", collision=False)
    else:
        # generated city: dry cell rectangles as land, each water kind drawn from its polygons, no coast assumption
        sea_rect = [(west, north), (east, north), (east, south), (west, south)]
        polygon_mesh("SeaBed", sea_rect, SEA_BED_Y, materials["M_ForestFloor"], "Ground/Water")
        lands = surfaces.get("land_polygons") or [sea_rect]
        polygon_mesh("Base", lands[0], base["y"], materials["M_ForestFloor"], "Ground", more=lands[1:])
        waters = surfaces.get("waters") or []
        water_polys = []
        for widx, w in enumerate(waters):
            polys = w.get("polygons") or ([w["polygon"]] if w.get("polygon") else [])
            polys = [p for p in polys if len(p) >= 3]
            if not polys:
                continue
            water_polys.extend(polys)
            polygon_mesh(f"Water_{w.get('kind', widx)}", polys[0], w.get("y", SEA_BED_Y + 1.0),
                         materials["M_WaterPlaceholder"], "Ground/Water", collision=False, more=polys[1:])
        if not waters and water.get("polygon"):
            polygon_mesh("Water_bay", water["polygon"], water["y"], materials["M_WaterPlaceholder"],
                         "Ground/Water", collision=False)
            water_polys.append(water["polygon"])
        wet = wet_test(water_polys)

    if generic and surfaces.get("urban_polygons"):
        up = [p for p in surfaces["urban_polygons"] if len(p) >= 3]
        if up:
            polygon_mesh("UrbanPad", up[0], PAD_Y, materials["M_UrbanPad"], "Ground/Urban", more=up[1:])
    else:
        pads = on_land(STREET["urban_outline"], coast)
        polygon_mesh("UrbanPad", pads[0], PAD_Y, materials["M_UrbanPad"], "Ground/Urban", more=pads[1:])
    for farm in surfaces["farms"]:
        material = materials["M_FarmCrop" if farm["kind"] == "crop" else "M_FarmPasture"]
        polygon_mesh(f"Farm_{farm['id']}", farm["polygon"], FARM_Y, material, "Ground/Farms",
                     row_angle_deg=farm.get("row_angle_deg", 0.0))
    for plaza in surfaces["plazas"]:
        polygon_mesh(f"Plaza_{plaza['id']}", plaza["polygon"], plaza["y"], materials["M_Pavement"], "Ground/Plazas",
                     down_to=base["y"])
    # Each building's lot paved at the pavements' height: its door steps and fire escape ladders end there.
    lots = [b["lot"] for b in STREET["buildings"]]
    if lots:
        polygon_mesh("LotPads", lots[0], CURB_Y, materials["M_Pavement"], "Ground/Lots", down_to=base["y"], more=lots[1:])
    ways, curbs = roads(surfaces, coast, materials, wet=wet)
    for w in surfaces.get("seawalls", []):
        oriented_slab(f"Seawall_{w['id']}", *w["a"], *w["b"], 0.8, w["top_y"], w["top_y"] - SEA_BED_Y,
                      materials["M_Building"], "Ground/Seawalls")
    for pier in surfaces.get("piers", []):
        oriented_slab(f"Pier_{pier['id']}", *pier["a"], *pier["b"], pier["w"], pier["y"], 0.35,
                      materials["M_PierWood"], "Ground/Piers")
    for w in surfaces.get("military_walls", []):
        (ax, az), (bx, bz) = w["a"], w["b"]
        length = math.hypot(bx - ax, bz - az)
        if length < 1e-6:
            continue
        gx, gz = (bx - ax) / length * w["t"] / 2, (bz - az) / length * w["t"] / 2  # closes the corners
        oriented_slab(f"MilitaryWall_{w['id']}", ax - gx, az - gz, bx + gx, bz + gz, w["t"], w["h"], w["h"] + 0.05,
                      materials["M_MilitaryWall"], "Walls")
    skirts = horizon(base, coast, materials,
                     rects=horizon_generic_rects(base) if generic else None)
    return (f"{ways} roads, {curbs} pavements, {len(lots)} lot pads, the urban pad, {len(surfaces['farms'])} farms, "
            f"{len(surfaces['plazas'])} plazas, {len(surfaces.get('seawalls', []))} seawalls, "
            f"{len(surfaces.get('piers', []))} piers, {len(surfaces.get('military_walls', []))} outpost walls, "
            f"{'generated waters' if generic else 'the bay'}, {skirts} horizon slabs")


def ground_water():
    """The puddles only in the middle of town, in coarse cells: left to itself it would survey the whole kilometre."""
    want = STREET["ground_water"]
    cls = unreal.load_class(None, "/Script/GroundWater.GroundWater")
    actor = actors.spawn_actor_from_class(cls, unreal.Vector())
    lo, hi = want["min_m"], want["max_m"]
    actor.set_editor_property("area", unreal.Box2D(min=unreal.Vector2D(lo[0] * 100.0, lo[1] * 100.0),
                                                   max=unreal.Vector2D(hi[0] * 100.0, hi[1] * 100.0)))
    actor.set_editor_property("cell_size", float(want["cell_cm"]))
    actor.set_actor_label("GroundWater")
    actor.set_folder_path("Weather")


def night_rain():
    """The rain actor with the area its cover map holds: left to itself it would fit it to the whole city. How hard
    it rains is the game's to say (NightRainDirector.cpp). Without the plugin's class, nothing."""
    cls = unreal.load_class(None, "/Script/NightRain.NightRain")
    if not cls:
        return
    cover = STREET["rain_cover"]
    lo, hi = cover["min_m"], cover["max_m"]
    actor = actors.spawn_actor_from_class(cls, unreal.Vector())
    actor.set_editor_property("cover_area", unreal.Box2D(unreal.Vector2D(lo[0] * 100.0, lo[1] * 100.0),
                                                         unreal.Vector2D(hi[0] * 100.0, hi[1] * 100.0)))
    actor.set_actor_label("NightRain")
    actor.set_folder_path("Weather")


def cull_volume():
    """Small things are not drawn from far away."""
    base = STREET["surfaces"]["base"]
    (west, north), (east, south) = base["min"], base["max"]
    volume = actors.spawn_actor_from_class(unreal.CullDistanceVolume,
                                           place((west + east) / 2, 50.0, (north + south) / 2))
    _, half = volume.get_actor_bounds(False)
    if half.x < 1.0 or half.y < 1.0:
        raise RuntimeError("the cull distance volume has no box")
    volume.set_actor_scale3d(unreal.Vector(((east - west) / 2 + 100) * 100.0 / half.x,
                                           ((south - north) / 2 + 100) * 100.0 / half.y, 100.0 * 100.0 / half.z))
    pairs = []
    # Unreal takes the pair whose size is nearest the thing's: the last one keeps the big things always drawn.
    for size, distance in ((0.0, 9000.0), (200.0, 9000.0), (500.0, 18000.0), (1200.0, 0.0), (100000.0, 0.0)):
        pair = unreal.CullDistanceSizePair()
        pair.set_editor_property("size", size)
        pair.set_editor_property("cull_distance", distance)
        pairs.append(pair)
    volume.set_editor_property("cull_distances", pairs)
    volume.set_actor_label("CullDistances")
    volume.set_folder_path("Optimisation")


def climbs():
    """The fire escapes as lines the player climbs (AClimbRoute; the game's code must be compiled first)."""
    for i, one in enumerate(json.loads((MODELS / "routes.json").read_text())["climbs"]):
        actor = actors.spawn_actor_from_class(unreal.ClimbRoute, unreal.Vector(*one["points"][0]), unreal.Rotator())
        actor.set_editor_property("points", [unreal.Vector(*p) for p in one["points"]])
        actor.set_editor_property("out", unreal.Vector(*one["out"]))
        actor.set_actor_label(f"{one['id']}_climb_{i}")
        actor.set_folder_path("Climbs")


def world_physics():
    """P031: the doors, breakable windows, clutter and cover wrecks (tools/P015_Physics_WaveOne/physics/place_world_physics.py, which also
    runs alone on a built map). The game's code must be compiled first. MA_NO_WORLD_PHYSICS=1 leaves them out."""
    if os.environ.get("MA_NO_WORLD_PHYSICS"):
        return
    import sys
    path = str(ROOT / "tools/P015_Physics_WaveOne/physics")
    if path not in sys.path:
        sys.path.insert(0, path)
    import place_world_physics
    place_world_physics.apply(STREET)


def navigation():
    """P053: the NavMeshBoundsVolumes over the districts and every door's nav modifier opened for the bake
    (tools/P035_ZombieLook_WaveOne/zombies/setup_navmesh.py). The tiles bake asynchronously: after -Build run
    `python tools\\unreal\\live.py run tools\\P035_ZombieLook_WaveOne\\zombies\\setup_navmesh.py` (bakes, tests the paths, saves the map).
    MA_NO_NAVMESH=1 leaves the volumes out."""
    if os.environ.get("MA_NO_NAVMESH"):
        return
    import sys
    path = str(ROOT / "tools/P035_ZombieLook_WaveOne/zombies")
    if path not in sys.path:
        sys.path.insert(0, path)
    import setup_navmesh
    setup_navmesh.apply(STREET)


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


def retrofit():
    """MA_COLLISION_ONLY=1: puts the hulls into a street that is already built (its meshes and /Game/Maps/Street), without
    importing anything again: each building's drawn mesh gets its hulls and MA_SimpleWorld, the hidden `_col` actors go, the
    companion actors (steps, fire escapes) are made. Safe to run again. Run in the live editor (tools/unreal/live.py run)."""
    if not level.load_level(MAP):
        raise RuntimeError(f"no {MAP}: build the street first")
    by_label = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    extras, counts = {}, {"drawn": 0, "legacy": 0, "ground": 0, "fire_escape": 0, "col_removed": 0}
    for b in STREET["buildings"]:
        key = b.get("archetype", b["id"])
        if key not in extras:
            found = [assets.load_asset(p) for p in assets.list_assets(f"{MESHES}/{key}", recursive=True)]
            drawn = [a for a in found if isinstance(a, unreal.StaticMesh) and a.get_name() == key]
            if len(drawn) != 1:
                raise RuntimeError(f"{key}: expected one drawn mesh in {MESHES}/{key}, got {len(drawn)}")
            extras[key] = building_collision(key, drawn[0])
        if extras[key] is None:
            counts["legacy"] += 1
            continue
        actor = by_label[b["id"]]
        solid_world(actor.static_mesh_component)
        counts["drawn"] += 1
        for name in (f"{b['id']}_col", f"{b['id']}_ground", f"{b['id']}_fire_escape"):
            if name in by_label:
                actors.destroy_actor(by_label[name])
                counts["col_removed"] += name.endswith("_col")
        spawn_companions(extras[key], actor.get_actor_location(), actor.get_actor_rotation().yaw, b["id"])
        for kind in extras[key]:
            counts[kind] += 1
    level.save_current_level()
    unreal.log(f"STREET collision retrofitted: {counts}")


def main():
    if os.environ.get("MA_COLLISION_ONLY"):
        retrofit()
        return
    if assets.does_directory_exist("/Game/Street") or assets.does_asset_exist(MAP):
        raise RuntimeError("Generated street content already exists: delete unreal/Content/Street and unreal/Content/Maps first (tools/unreal.ps1 -Build does)")
    building_grey = grey("M_Building", 0.45)
    road_grey = grey("M_Road", 0.055 if CITY else 0.06)
    pavement_grey = grey("M_Pavement", 0.20 if CITY else 0.22)
    glass_grey = grey("M_Glass", 0.08)
    meshes, solids, extras = {}, {}, {}
    for b in STREET["buildings"]:
        key = b.get("archetype", b["id"])  # the model: a city's lots share their archetype's
        if key in meshes:
            continue
        meshes[key] = import_mesh(key)
        check_axes(key, meshes[key])
        extras[key] = building_collision(key, meshes[key])
        if extras[key] is None:
            solids[key] = import_mesh(f"{key}_col")
            solid_triangles(solids[key])
        for i, slot in enumerate(meshes[key].get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name")).lower()
            meshes[key].set_material(i, glass_grey if "glass" in name else building_grey)
        assets.save_loaded_asset(meshes[key])
    if not level.new_level(MAP):
        raise RuntimeError("could not make the level")
    for b in STREET["buildings"]:
        at = b["placed"]
        key = b.get("archetype", b["id"])
        folder = f"Buildings/{b.get('district', 'core')}" if CITY else "Buildings"
        drawn = spawn_mesh(meshes[key], place(*at["origin"]), yaw=-at["rot_y"], label=b["id"], folder=folder)
        if extras[key] is None:
            drawn.static_mesh_component.set_collision_profile_name("NoCollision")
            spawn_unseen(solids[key], place(*at["origin"]), -at["rot_y"], f"{b['id']}_col")
        else:
            solid_world(drawn.static_mesh_component)
            spawn_companions(extras[key], place(*at["origin"]), -at["rot_y"], b["id"])
    surfaces = ""
    if CITY:
        materials = {name: grey(name, value) for name, value in CITY_COLOURS.items()}
        materials.update(M_Building=building_grey, M_Road=road_grey, M_Pavement=pavement_grey)
        surfaces = city_ground(materials)
        ground_water()
        night_rain()
        cull_volume()
    else:
        ground(road_grey, pavement_grey)
        walls(building_grey)
        end_buildings(meshes)
    climbs()
    sky()
    if CITY:
        world_physics()
        if STREET.get("barricades"):
            import runpy
            placer = runpy.run_path(str(ROOT / "tools/unreal/place_barricades.py"))
            placer["apply"](STREET)
        navigation()
    spawn = STREET.get("spawn") or {"at": [0.0, 0.0, 3.2], "facing": [0.0, -1.0]}
    sx, sy, sz = (spawn.get("at") or [0.0, 0.0, 3.2])[:3]
    facing = spawn.get("facing") or [0.0, -1.0]
    spawn_yaw = math.degrees(math.atan2(facing[1], facing[0])) if len(facing) >= 2 else -90.0
    start = actors.spawn_actor_from_class(unreal.PlayerStart, place(sx, max(sy, 0.0) + 1.0, sz),
                                          unreal.Rotator(roll=0.0, pitch=0.0, yaw=spawn_yaw))
    start.set_actor_label("Spawn")
    in_map = len(actors.get_all_level_actors())
    level.save_current_level()
    if not assets.does_asset_exist("/Game/Maps/Menu"):  # empty: the menu draws itself (AMenuMode); the city's build makes it too
        if not level.new_level("/Game/Maps/Menu"):
            raise RuntimeError("could not make the menu level")
        level.save_current_level()
    if CITY:
        unreal.log(f"STREET ground: {surfaces}")
        unreal.log(f"STREET built: {len(STREET['buildings'])} buildings from {len(meshes)} models, "
                   f"{in_map} actors in the map")
    else:
        unreal.log(f"STREET built: {len(meshes)} buildings")


main()
