"""The vehicles from assets/vehicles into /Game/Vehicles (P202a): one static mesh per model and state, with its three LODs
(screen sizes 1.0 / 0.25 / 0.08), its UCX_ hulls as simple collision (used as complex too), Nanite off, and the slots'
materials from vehicle_materials.py (made first when missing).

    python tools/unreal/live.py run tools/unreal/vehicles/import_vehicles.py FAMILY=sedan [ONLY=taxi,police] [MATERIALS=1]

Unreal gets a copy of each LOD0 .glb without the UCX_ nodes and the empties (unreal/Saved/Vehicles), so neither is drawn;
the hulls are read from the original. The empties' positions stay in assets/vehicles/<family>.json (anchors, metres).
The car's length runs along Unreal's Y (front +Y? see the log's size), its origin on the ground in the middle."""
import itertools
import json
import os
import struct
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SRC = ROOT / "assets" / "vehicles"
TMP = ROOT / "unreal" / "Saved" / "Vehicles"
PKG = "/Game/Vehicles"
SCRATCH = "/Game/Vehicles/_Import"
MATS = "/Game/Authored/Environment/Vehicles"
PHYSICS = "/Game/Authored/Physics"
SCREEN = [1.0, 0.25, 0.08]
DEFAULT_COLOUR = {"sedan": "Beige", "taxi": "Taxi", "police": "Police"}
DEFAULT_COLOUR.update({"van": "White", "ambulance": "OffWhite", "suv4x4": "Khaki", "pickup": "FadedBrown"})  # P202b
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def log(text):
    unreal.log(f"[vehicles] {text}")


def env(name, default=""):
    return os.environ.get(name, default)


# ------------------------------------------------------------------ .glb reading

def read_glb(path):
    data = Path(path).read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + n])
    rest = data[20 + n:]
    blob = rest[8:8 + struct.unpack_from("<I", rest, 0)[0]] if rest else b""
    return doc, blob, data


def accessor(doc, blob, i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", 12)
    return [struct.unpack_from("<3f", blob, start + k * stride) for k in range(a["count"])]


def node_points(doc, blob, node):
    t = node.get("translation", (0, 0, 0))
    s = node.get("scale", (1, 1, 1))
    pts = []
    for prim in doc["meshes"][node["mesh"]]["primitives"]:
        pts += [(x * s[0] + t[0], y * s[1] + t[1], z * s[2] + t[2])
                for x, y, z in accessor(doc, blob, prim["attributes"]["POSITION"])]
    return pts


def drawn_copy(path):
    """The .glb with only its drawn meshes in the scene (no UCX_ hull, no empty) -> path of the copy, visual bounds."""
    doc, blob, data = read_glb(path)
    keep = [i for i, n in enumerate(doc["nodes"]) if "mesh" in n and not n.get("name", "").startswith("UCX_")]
    pts = [p for i in keep for p in node_points(doc, blob, doc["nodes"][i])]
    doc["scenes"][doc.get("scene", 0)]["nodes"] = keep
    for n in doc["nodes"]:
        n.pop("children", None)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    n_old = struct.unpack_from("<I", data, 12)[0]
    rest = data[20 + n_old:]
    out = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + len(rest)) + struct.pack("<I4s", len(text), b"JSON") + text + rest
    TMP.mkdir(parents=True, exist_ok=True)
    dst = TMP / Path(path).name
    dst.write_bytes(out)
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return dst, (lo, hi)


def hulls_of(path):
    doc, blob, _ = read_glb(path)
    return [sorted(set(tuple(round(c, 4) for c in p) for p in node_points(doc, blob, n)))
            for n in doc["nodes"] if "mesh" in n and n.get("name", "").startswith("UCX_")]


def axes(box, visual):
    """glTF metres -> the imported mesh's cm: the axis permutation and signs whose image of the drawn bounds matches the
    mesh's bounds, among the mirroring ones only (glTF is right-handed, Unreal left-handed)."""
    lo, hi = visual
    want = ((box.min.x, box.max.x), (box.min.y, box.max.y), (box.min.z, box.max.z))
    best = None
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            m = [[signs[r] if perm[r] == c else 0 for c in range(3)] for r in range(3)]
            det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                   + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
            if det > 0:
                continue
            err = 0.0
            for r in range(3):
                a, b = sorted((lo[perm[r]] * 100 * signs[r], hi[perm[r]] * 100 * signs[r]))
                err += abs(a - want[r][0]) + abs(b - want[r][1])
            if best is None or err < best[0]:
                best = (err, perm, signs)
    if best[0] > 6.0:
        raise RuntimeError(f"the imported mesh's bounds do not match the glb ({best[0]:.1f} cm off)")
    _, perm, signs = best
    return lambda p: tuple(p[perm[r]] * 100.0 * signs[r] for r in range(3))


def convex(verts):
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    pts = ",".join(f"(X={x:.2f},Y={y:.2f},Z={z:.2f})" for x, y, z in verts)
    elem = unreal.KConvexElem()
    elem.import_text(f"(VertexData=({pts}),ElemBox=(Min=(X={lo[0]:.2f},Y={lo[1]:.2f},Z={lo[2]:.2f}),"
                     f"Max=(X={hi[0]:.2f},Y={hi[1]:.2f},Z={hi[2]:.2f}),IsValid=True))")
    return elem


# ------------------------------------------------------------------ import

def import_one(path, folder, name):
    """-> the static mesh imported from path, as folder/name (the importer's own folders and materials deleted)."""
    scratch = f"{SCRATCH}/{name}"
    for where in (scratch, f"{folder}/{name}"):
        if assets.does_directory_exist(where):
            assets.delete_directory(where)
    if assets.does_asset_exist(f"{folder}/{name}"):
        assets.delete_asset(f"{folder}/{name}")
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = scratch
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p.split(".")[0]) for p in assets.list_assets(scratch, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{path.name}: {len(meshes)} static meshes imported, expected one")
    mesh = meshes[0]
    for other in found:
        if other is not mesh:
            assets.delete_loaded_asset(other)
    if not assets.rename_loaded_asset(mesh, f"{folder}/{name}"):
        raise RuntimeError(f"cannot move {name} to {folder}")
    return mesh


def material(name):
    path = f"{MATS}/Instances/MI_Vehicle{name}"
    m = assets.load_asset(path)
    if m is None:
        raise RuntimeError(f"no {path}: run vehicle_materials.py")
    return m


def slot_materials(model, state):
    burned = state == "burned"
    colour = DEFAULT_COLOUR[model] + ("_Burned" if burned else "")
    return {"paint": material(f"Paint_{colour}"), "trim": material(f"Paint_{colour}"),
            "glass": material("Glass_Broken" if state == "crashed" else "Glass"), "glass_far": material("GlassFar"),
            "interior": material("Interior_Burned" if burned else "Interior")}


def import_vehicle(entry, pm):
    vid, model, state = entry["id"], entry["model"], entry["state"]
    files = entry["files"]
    lod0, visual = drawn_copy(SRC / files["lod0"])
    mesh = import_one(lod0, PKG, vid)
    mesh.set_editor_property("nanite_settings", unreal.MeshNaniteSettings(enabled=False))
    # LOD1 and LOD2 from their own files
    for lod in (1, 2):
        scratch = import_one(SRC / files[f"lod{lod}"], SCRATCH, f"{vid}_lod{lod}")
        src_names = [str(m.get_editor_property("material_slot_name")).lower() for m in scratch.get_editor_property("static_materials")]
        src_sections = [src_names[sms.get_lod_material_slot(scratch, 0, i)] for i in range(scratch.get_num_sections(0))]
        got = sms.set_lod_from_static_mesh(mesh, lod, scratch, 0, True)
        if got != lod:
            raise RuntimeError(f"{vid}: LOD{lod} not set ({got})")
        # a section whose slot LOD0 lacks (glass_far) gets its own slot
        for i, want in enumerate(src_sections):
            names = [str(m.get_editor_property("material_slot_name")).lower() for m in mesh.get_editor_property("static_materials")]
            if want not in names:
                try:
                    slot = unreal.StaticMaterial(material_slot_name=want, imported_material_slot_name=want)
                except Exception:  # the imported name read-only in this build: the slot name is what is matched
                    slot = unreal.StaticMaterial(material_slot_name=want)
                mesh.set_editor_property("static_materials", list(mesh.get_editor_property("static_materials")) + [slot])
                names.append(want)
            sms.set_lod_material_slot(mesh, names.index(want), lod, i)
        assets.delete_loaded_asset(scratch)
    sms.set_lod_screen_sizes(mesh, SCREEN)
    # materials by slot name
    mats = slot_materials(model, state)
    slots = mesh.get_editor_property("static_materials")
    names = []
    for i, slot in enumerate(slots):
        name = str(slot.get_editor_property("material_slot_name")).lower()
        key = next((k for k in ("glass_far", "paint", "trim", "glass", "interior") if name.startswith(k)), None)
        if key is None:
            raise RuntimeError(f"{vid}: unknown slot {name}")
        mesh.set_material(i, mats[key])
        names.append(key)
    # collision: the hulls in the mesh's frame
    to_mesh = axes(mesh.get_bounding_box(), visual)
    hulls = [[to_mesh(p) for p in h] for h in hulls_of(SRC / files["lod0"])]
    body = mesh.get_editor_property("body_setup")
    if body is None:
        mesh.create_body_setup()
        body = mesh.get_editor_property("body_setup")
    geom = unreal.KAggregateGeom()
    geom.set_editor_property("convex_elems", [convex(h) for h in hulls])
    body.set_editor_property("agg_geom", geom)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    if pm:
        body.set_editor_property("phys_material", pm)
    for fn in ("invalidate_physics_data", "create_physics_meshes"):
        if hasattr(body, fn):
            getattr(body, fn)()
    mesh.modify()
    assets.save_loaded_asset(mesh)
    # what Unreal holds
    box = mesh.get_bounding_box()
    size = [round((getattr(box.max, a) - getattr(box.min, a)) / 100.0, 3) for a in "xyz"]
    tris = [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())]
    lod_slots = [mesh.get_num_sections(lod) for lod in range(mesh.get_num_lods())]
    lod_names = [[names[sms.get_lod_material_slot(mesh, lod, s)] for s in range(mesh.get_num_sections(lod))]
                 for lod in range(mesh.get_num_lods())]
    uvs = sms.get_num_uv_channels(mesh, 0)
    colours = None
    for lib in (sms, getattr(unreal, "EditorStaticMeshLibrary", None)):
        if lib is not None and hasattr(lib, "has_vertex_colors"):
            colours = lib.has_vertex_colors(mesh)
            break
    out = {"id": vid, "lods": mesh.get_num_lods(), "screen": [round(s, 3) for s in sms.get_lod_screen_sizes(mesh)],
           "draws": lod_slots, "sections": lod_names, "triangles": tris, "slots": names, "uv_channels": uvs, "vertex_colours": colours,
           "hulls": len(hulls), "size_m": size, "min_z_cm": round(box.min.z, 2)}
    log(f"{vid}: {json.dumps(out)}")
    return out


def main():
    fam = env("FAMILY", "sedan")
    only = [s for s in env("ONLY").split(",") if s]
    if env("MATERIALS") == "1" or not assets.does_asset_exist(f"{MATS}/Instances/MI_VehiclePaint_Beige"):
        import importlib.util
        spec = importlib.util.spec_from_file_location("vehicle_materials", str(Path(__file__).with_name("vehicle_materials.py")))
        vm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vm)
        vm.make_all()
    info = json.loads((SRC / f"{fam}.json").read_text(encoding="utf-8"))
    pm = assets.load_asset(f"{PHYSICS}/PM_Metal") if assets.does_asset_exist(f"{PHYSICS}/PM_Metal") else None
    assets.make_directory(PKG)
    report = []
    for e in info["entries"]:
        if only and e["model"] not in only:
            continue
        report.append(import_vehicle(e, pm))
    if assets.does_directory_exist(SCRATCH):
        assets.delete_directory(SCRATCH)
    (ROOT / "library" / "gated" / "vehicles").mkdir(parents=True, exist_ok=True)
    (ROOT / "library" / "gated" / "vehicles" / f"P202a_{fam}_unreal.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    bad = [r["id"] for r in report if r["lods"] != 3 or r["draws"][0] > 4 or r["draws"][1] > 2 or r["draws"][2] > 1
           or r["min_z_cm"] < -0.5 or r["uv_channels"] < 2]
    log(f"imported {len(report)} {fam} vehicles into {PKG}; faults: {bad or 'none'}")
    if bad:
        raise RuntimeError(f"vehicles out of contract: {bad}")


main()
