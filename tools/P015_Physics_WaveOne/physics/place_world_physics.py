"""P031 (PHYS-17): the physical world of Barkhead: doors, breakable windows, loose clutter and the street cover.

    python tools/unreal/live.py run tools/P015_Physics_WaveOne/physics/place_world_physics.py [ONLY=doors,windows,clutter,cover] [CHECK=1]
        into /Game/Maps/Street as it stands (the editor kept open): safe to run again, it removes its own `WP_*` actors first.
    tools/unreal/build_street.py (-Build -City) calls apply() after the buildings are placed.

What it places (all data from models/city/city.json: building["world_physics"] and the city's "world_physics", written by
tools/P242_City_WaveFour/buildings/city_layout.py; a street without that data gets nothing, the old one-street build is unchanged):
  doors     AMADoorActor in every ground-floor doorway: the street doors, the side doors and the inner doorways. The hinge
            is at one jamb; a doorway wider than 2.1 m gets two leaves, one hinged at each jamb.
  windows   AMABreakableWindowActor in every ground-floor window hole. The building's own glass above the ground floor
            stays; the ground floor's is hidden by a mask (M_GlassUpper: CutZ per archetype), the pane stands in its place.
  clutter   AMAPhysicsClutterActor tin cans, boxes, buckets and bottles in the alleys and the back rooms (asleep until kicked).
  cover     the six street_cover models (assets/props/street_cover): imported once into /Game/CityKit/Cover, their UCX hulls
            made the simple collision (PM_Metal / PM_Concrete / PM_DirtGrass), placed along Main Spine, Harbour Blvd, at the
            police roadblocks and in front of the military gate.
Nothing here calls quit_editor; it runs through live.py (or inside build_street.py).
"""
import json
import math
import os
import struct
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
CITY_JSON = Path(os.environ.get("MA_STREET") or ROOT / "models/city") / "city.json"
COVER_DIR = ROOT / "assets/props/street_cover"
MAP = "/Game/Maps/Street"
MESHES = "/Game/Street/Buildings"
COVER_PKG = "/Game/CityKit/Cover"
COVER_MATERIALS = "/Game/CityKit/Materials"  # the city's own: nothing it draws is under /Game/Street
MATERIALS = "/Game/Street/Materials"
PHYSICS = "/Game/Authored/Physics"
PROP_MATS = "/Game/Props/Materials"
PREFIX = "WP_"
WORLD_PROFILE = "MA_SimpleWorld"
FLOOR_Y = 0.42

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

COVER_MODELS = ("sedan_wreck", "pickup_wreck", "jersey_barrier", "dumpster_closed", "dumpster_open", "shipping_container",
                "sandbag_wall")
COVER_SURFACE = {"jersey_barrier": "PM_Concrete", "sandbag_wall": "PM_DirtGrass"}   # the rest: PM_Metal
SLOT_MATERIAL = {"metal": "MP2_metal", "fabric": "MP2_fabric", "plastic": "MP2_plastic"}
SLOT_GREY = {"concrete": 0.30, "metal": 0.22, "fabric": 0.16, "plastic": 0.12}

counts = {}


def log(text):
    unreal.log(f"WORLDPHYS {text}")


def place(x, y, z):
    """The street's metres (Y up) to Unreal's centimetres."""
    return unreal.Vector(x * 100.0, z * 100.0, y * 100.0)


def yaw_of(dx, dz):
    return math.degrees(math.atan2(dz, dx))


# ------------------------------------------------------------------------------------------------ materials

def grey(name, value, folder=MATERIALS):
    path = f"{folder}/{name}"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    r, g, b = value if isinstance(value, tuple) else (value, value, value)
    mat = tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    colour = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    colour.set_editor_property("constant", unreal.LinearColor(r, g, b, 1.0))
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
    rough.set_editor_property("r", 0.85)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat.set_editor_property("two_sided", True)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def glass_upper_master():
    """The building glass with everything under CutZ (cm, world Z) cut away: the window panes' own glass stands there."""
    path = f"{MATERIALS}/M_GlassUpper"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    mat = tools.create_asset("M_GlassUpper", MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    colour = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -700, -200)
    colour.set_editor_property("constant", unreal.LinearColor(0.08, 0.08, 0.08, 1.0))
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -700, 0)
    rough.set_editor_property("r", 0.85)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -900, 300)
    z = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -700, 300)
    z.set_editor_property("b", True)
    mel.connect_material_expressions(wp, "", z, "")
    cut = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, 450)
    cut.set_editor_property("parameter_name", "CutZ")
    cut.set_editor_property("default_value", 0.0)
    sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -500, 350)
    mel.connect_material_expressions(z, "", sub, "A")
    mel.connect_material_expressions(cut, "", sub, "B")
    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -330, 350)
    mul.set_editor_property("const_b", 1000.0)
    mel.connect_material_expressions(sub, "", mul, "A")
    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -170, 350)
    mel.connect_material_expressions(mul, "", sat, "")
    mel.connect_material_property(sat, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def glass_upper_for(archetype, cut_z_cm):
    name = f"MI_GlassUpper_{archetype}"
    path = f"{MATERIALS}/{name}"
    if assets.does_asset_exist(path):
        inst = assets.load_asset(path)
    else:
        inst = tools.create_asset(name, MATERIALS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(inst, glass_upper_master())
    mel.set_material_instance_scalar_parameter_value(inst, "CutZ", float(cut_z_cm))
    mel.update_material_instance(inst)
    assets.save_loaded_asset(inst)
    return inst


# ------------------------------------------------------------------------------------------------ the cover models

def _read_glb(path):
    data = Path(path).read_bytes()
    jlen, = struct.unpack("<I", data[12:16])
    doc = json.loads(data[20:20 + jlen])
    return doc, data[20 + jlen + 8:]


def _accessor(doc, blob, index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    fmt = {5126: "f", 5123: "H", 5125: "I"}[a["componentType"]]
    width = {"VEC3": 3, "SCALAR": 1}[a["type"]]
    off = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    flat = struct.unpack_from("<%d%s" % (a["count"] * width, fmt), blob, off)
    return [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)] if width == 3 else list(flat)


def glb_visual_bounds(stem):
    """(lo, hi) in glTF metres of the model's drawn meshes (UCX_ hulls and empties left out)."""
    doc, blob = _read_glb(COVER_DIR / f"{stem}.glb")
    pts = []
    for node in doc["nodes"]:
        if "mesh" not in node or str(node.get("name", "")).startswith("UCX_"):
            continue
        t = node.get("translation", (0, 0, 0))
        s = node.get("scale", (1, 1, 1))
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            pts += [(x * s[0] + t[0], y * s[1] + t[1], z * s[2] + t[2])
                    for x, y, z in _accessor(doc, blob, prim["attributes"]["POSITION"])]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def glb_hulls(stem):
    """The model's UCX_ hulls as lists of glTF-space points (metres, node transforms applied)."""
    doc, blob = _read_glb(COVER_DIR / f"{stem}.glb")
    out = []
    for node in doc["nodes"]:
        if not str(node.get("name", "")).startswith("UCX_") or "mesh" not in node:
            continue
        pts = []
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            pts += _accessor(doc, blob, prim["attributes"]["POSITION"])
        if "matrix" in node:
            m = node["matrix"]
            pts = [tuple(m[0 + r] * x + m[4 + r] * y + m[8 + r] * z + m[12 + r] for r in range(3)) for x, y, z in pts]
        else:
            t = node.get("translation", (0, 0, 0))
            s = node.get("scale", (1, 1, 1))
            pts = [(x * s[0] + t[0], y * s[1] + t[1], z * s[2] + t[2]) for x, y, z in pts]
        out.append(sorted(set(tuple(round(c, 4) for c in p) for p in pts)))
    return out


def _hull_in_mesh_frame(hulls, box, visual):
    """glTF points to the imported mesh's frame (cm): the axis assignment is found by matching the drawn mesh's bounds to the imported mesh's."""
    import itertools
    lo, hi = visual
    want_lo = (box.min.x, box.min.y, box.min.z)
    want_hi = (box.max.x, box.max.y, box.max.z)
    best = None
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            err = 0.0
            for out_axis in range(3):
                src, sg = perm[out_axis], signs[out_axis]
                a, b = (lo[src] * 100 * sg, hi[src] * 100 * sg)
                a, b = min(a, b), max(a, b)
                err += abs(a - want_lo[out_axis]) + abs(b - want_hi[out_axis])
            if best is None or err < best[0]:
                best = (err, perm, signs)
    err, perm, signs = best
    if err > 12.0:
        raise RuntimeError(f"hulls do not match the imported mesh bounds (error {err:.1f} cm)")
    return [[tuple(p[perm[a]] * 100.0 * signs[a] for a in range(3)) for p in h] for h in hulls]


def _convex(verts):
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    pts = ",".join(f"(X={x:.2f},Y={y:.2f},Z={z:.2f})" for x, y, z in verts)
    elem = unreal.KConvexElem()
    elem.import_text(f"(VertexData=({pts}),ElemBox=(Min=(X={lo[0]:.2f},Y={lo[1]:.2f},Z={lo[2]:.2f}),"
                     f"Max=(X={hi[0]:.2f},Y={hi[1]:.2f},Z={hi[2]:.2f}),IsValid=True))")
    return elem


def import_cover():
    """-> {model: (mesh, long_axis)}: each street_cover model imported (LOD0), hulls as its simple collision, materials set.
    long_axis: 'x' or 'y', the mesh's long side in Unreal's frame."""
    assets.make_directory(COVER_PKG)
    meta = {m["id"]: m for m in json.loads((COVER_DIR / "street_cover.json").read_text(encoding="utf-8"))}
    made = {}
    for stem in COVER_MODELS:
        path = f"{COVER_PKG}/{stem}/{stem}"
        mesh = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if mesh is None:
            task = unreal.AssetImportTask()
            task.filename = str(COVER_DIR / f"{stem}.glb")
            task.destination_path = f"{COVER_PKG}/{stem}"
            task.automated = True
            task.replace_existing = True
            task.save = True
            tools.import_asset_tasks([task])
            found = [assets.load_asset(p) for p in assets.list_assets(task.destination_path, recursive=True)]
            meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
            if not meshes:
                raise RuntimeError(f"{stem}: nothing imported")
            mesh = next((m for m in meshes if m.get_name() == stem), meshes[0])
            for extra in meshes:
                if extra is not mesh:
                    assets.delete_loaded_asset(extra)
            nanite = mesh.get_editor_property("nanite_settings")
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name")).lower()
            kind = next((k for k in SLOT_GREY if k in name), "plastic")
            ready = SLOT_MATERIAL.get(kind)
            material = assets.load_asset(f"{PROP_MATS}/{ready}") if ready and assets.does_asset_exist(f"{PROP_MATS}/{ready}") else None
            mesh.set_material(i, material or grey(f"M_Cover_{kind}", SLOT_GREY[kind], COVER_MATERIALS))
        hulls = glb_hulls(stem)
        if not hulls:
            raise RuntimeError(f"{stem}: no UCX_ hulls in the glb")
        box = mesh.get_bounding_box()
        body = mesh.get_editor_property("body_setup")
        if body is None:
            mesh.create_body_setup()
            body = mesh.get_editor_property("body_setup")
        geom = unreal.KAggregateGeom()
        geom.set_editor_property("convex_elems", [_convex(h) for h in _hull_in_mesh_frame(hulls, box, glb_visual_bounds(stem))])
        body.set_editor_property("agg_geom", geom)
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        pm = assets.load_asset(f"{PHYSICS}/{COVER_SURFACE.get(stem, 'PM_Metal')}")
        if pm:
            body.set_editor_property("phys_material", pm)
        for fn in ("invalidate_physics_data", "create_physics_meshes"):
            if hasattr(body, fn):
                getattr(body, fn)()
        mesh.modify()
        assets.save_loaded_asset(mesh)
        box = mesh.get_bounding_box()
        long_axis = "x" if (box.max.x - box.min.x) >= (box.max.y - box.min.y) else "y"
        made[stem] = (mesh, long_axis)
        log(f"cover {stem}: {len(hulls)} hulls, mesh {box.max.x - box.min.x:.0f} x {box.max.y - box.min.y:.0f} x "
            f"{box.max.z - box.min.z:.0f} cm, long side {long_axis}, expected {meta[stem]['size_m']}")
    return made


# ------------------------------------------------------------------------------------------------ the actors

def _class(name):
    cls = getattr(unreal, name, None)
    return cls if cls else unreal.load_class(None, f"/Script/MakeAlive.{name}")


def _spawn(cls, loc, yaw, label, folder):
    actor = actors.spawn_actor_from_class(cls, loc, unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
    if actor is None:
        raise RuntimeError(f"cannot spawn {label}")
    actor.set_actor_label(label)
    actor.set_folder_path(f"WorldPhysics/{folder}")
    return actor


def remove_previous(only=None):
    removed = 0
    for a in actors.get_all_level_actors():
        label = a.get_actor_label()
        if label.startswith(PREFIX) and (only is None or label.split("_")[1].rstrip("s") in {o.rstrip("s") for o in only}):
            actors.destroy_actor(a)
            removed += 1
    log(f"removed {removed} earlier actors")


def exported_doors(building, plans):
    """Use the exact ground-floor door holes exported with this archetype."""
    original = building["world_physics"]["doors"]
    model = plans.get(building.get("archetype"))
    if not model:
        return original
    if model["spec"]["seed"] != building["seed"]:
        raise RuntimeError(f"Outdated building model for {building['id']}")
    x, y, z = building["placed"]["origin"]
    angle = math.radians(building["placed"]["rot_y"])
    cs, sn = math.cos(angle), math.sin(angle)
    result = [d for d in original if d["kind"] != "inner"]
    lining = 0.05  # interior.LINING
    for door in model["rooms"]["doors"]:
        if door["floor"] != 0:
            continue
        if door["axis"] == "x":
            u, v, tangent = door["c"], door["u"], [-sn, -cs]
        else:
            u, v, tangent = door["u"], door["c"], [cs, -sn]
        result.append({"kind": "inner", "at": [x + u * cs - v * sn, y, z - u * sn - v * cs],
                       "tan": tangent, "w": door["hole_w"] - 2 * lining,
                       "h": door["hole_h"] - lining, "front": False})
    return result


def place_doors(street, door_material):
    cls = _class("MADoorActor")
    index = CITY_JSON.with_name("street_build.json")
    plans = {v["id"]: v for v in json.loads(index.read_text(encoding="utf8"))["buildings"]} if index.exists() else {}
    for b in street["buildings"]:
        for k, d in enumerate(exported_doors(b, plans)):
            x, y, z = d["at"]
            tx, tz = d["tan"]
            w, h = d["w"], d["h"]
            two = w > 2.1
            leaf_w = (w / 2 - 0.01) if two else w - 0.02
            hinges = [(-1.0, 0.0)] + ([(1.0, 180.0)] if two else [])   # (side of the jamb, extra yaw)
            for j, (side, extra_yaw) in enumerate(hinges):
                hx, hz = x + tx * side * w / 2, z + tz * side * w / 2
                yaw = yaw_of(tx, tz) + extra_yaw
                actor = _spawn(cls, place(hx, y, hz), yaw, f"{PREFIX}door_{b['id']}_{d['kind']}{k}_{j}", "Doors")
                actor.set_editor_property("door_width", leaf_w * 100.0)
                actor.set_editor_property("door_height", h * 100.0)
                actor.set_editor_property("door_thickness", 5.0)
                for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
                    comp.set_material(0, door_material)
                counts["doors"] = counts.get("doors", 0) + 1
    log(f"doors {counts.get('doors', 0)}")


def place_windows(street):
    cls = _class("MABreakableWindowActor")
    for b in street["buildings"]:
        for k, w in enumerate(b["world_physics"]["windows"]):
            x, y, z = w["at"]
            nx, nz = w["n"]
            actor = _spawn(cls, place(x, y, z), yaw_of(nx, nz), f"{PREFIX}window_{b['id']}_{k}", "Windows")
            actor.set_editor_property("pane_size_cm", unreal.Vector2D(w["w"] * 100.0, w["h"] * 100.0))
            counts["windows"] = counts.get("windows", 0) + 1
    log(f"windows {counts.get('windows', 0)}")


def hide_ground_glass(street):
    """Each archetype's glass slot: the glass over the ground floor goes (the panes replace it)."""
    done = 0
    seen = set()
    for b in street["buildings"]:
        key = b["archetype"]
        if key in seen:
            continue
        seen.add(key)
        mesh = next((a for a in (assets.load_asset(q) for q in assets.list_assets(f"{MESHES}/{key}", recursive=True))
                     if isinstance(a, unreal.StaticMesh)), None)
        if mesh is None:
            continue
        ground = b["spec"]["ground_h"]
        inst = glass_upper_for(key, (FLOOR_Y + ground + 0.3) * 100.0)
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            if "glass" in str(slot.get_editor_property("imported_material_slot_name")).lower():
                mesh.set_material(i, inst)
                done += 1
        assets.save_loaded_asset(mesh)
    log(f"ground-floor glass hidden in {done} slots of {len(seen)} archetypes")


CLUTTER = {   # kind: (engine mesh, size cm (x, y, z), grey)
    "TinCan": ("Cylinder", (7.5, 7.5, 11.0), 0.30),
    "CardboardBox": ("Cube", (42.0, 30.0, 30.0), 0.34),
    "PaintBucket": ("Cylinder", (28.0, 28.0, 32.0), 0.20),
    "Bottle": ("Cylinder", (7.0, 7.0, 26.0), 0.14),
}

CLUTTER_ENUM = {"TinCan": "TIN_CAN", "CardboardBox": "CARDBOARD_BOX", "PaintBucket": "PAINT_BUCKET", "Bottle": "BOTTLE"}


def place_clutter(street):
    cls = _class("MAPhysicsClutterActor")
    kinds = {}
    for kind, (shape, size, g) in CLUTTER.items():
        kinds[kind] = (assets.load_asset(f"/Engine/BasicShapes/{shape}"), size, grey(f"M_Clutter_{kind}", g))
    for k, c in enumerate(street["world_physics"]["clutter"]):
        mesh, size, material = kinds[c["kind"]]
        x, y, z = c["at"]
        actor = _spawn(cls, place(x, y + size[2] / 200.0 + 0.004, z), c["yaw"], f"{PREFIX}clutter_{c['building']}_{k}", "Clutter")
        actor.set_editor_property("kind", getattr(unreal.MAClutterKind, CLUTTER_ENUM[c["kind"]]))
        comp = actor.get_clutter_mesh()
        comp.set_static_mesh(mesh)
        comp.set_material(0, material)
        actor.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
        counts["clutter"] = counts.get("clutter", 0) + 1
    log(f"clutter {counts.get('clutter', 0)}")


def place_cover(street):
    models = import_cover()
    for k, c in enumerate(street["world_physics"]["cover"]):
        mesh, long_axis = models[c["model"]]
        x, y, z = c["at"]
        dx, dz = c["dir"]
        yaw = yaw_of(dx, dz) - (0.0 if long_axis == "x" else 90.0)
        actor = _spawn(unreal.StaticMeshActor, place(x, y, z), yaw, f"{PREFIX}cover_{c['site']}_{c['model']}_{k}", f"Cover/{c['site']}")
        comp = actor.static_mesh_component
        comp.set_mobility(unreal.ComponentMobility.STATIC)
        comp.set_static_mesh(mesh)
        comp.set_collision_profile_name(WORLD_PROFILE)
        counts["cover"] = counts.get("cover", 0) + 1
    log(f"cover {counts.get('cover', 0)}")


def apply(street, only=None):
    """Places the world's physics actors into the open level. only: a set of 'doors', 'windows', 'clutter', 'cover' (None: all)."""
    if "world_physics" not in street:
        log("no world_physics in the city data: run tools/buildings.ps1 -City (city_layout.py) first; nothing placed")
        return
    only = set(only) if only else {"doors", "windows", "clutter", "cover"}
    remove_previous(only)
    if "doors" in only:
        place_doors(street, grey("M_Door", (0.20, 0.15, 0.11)))
    if "windows" in only:
        place_windows(street)
        hide_ground_glass(street)
    if "clutter" in only:
        place_clutter(street)
    if "cover" in only:
        place_cover(street)
    log("placed " + ", ".join(f"{v} {k}" for k, v in counts.items()))


def main():
    street = json.loads(CITY_JSON.read_text(encoding="utf-8"))
    if not level.load_level(MAP):
        raise RuntimeError(f"no {MAP}: build the city first (tools\\unreal.ps1 -Build -City)")
    only = os.environ.get("ONLY")
    apply(street, only.split(",") if only else None)
    level.save_current_level()
    log("level saved")


if __name__ == "__main__":
    main()
