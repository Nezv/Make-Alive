"""P273: the drivable cars from assets/vehicles/drivable into /Game/Authored/Vehicles/<model>/ (Git LFS):
    SK_<model>      the body, a skeletal mesh with an upright root bone and one bone per wheel (wheel_fl, wheel_fr, ...)
    SKEL_<model>    its skeleton
    PHYS_<model>    one convex chassis body on root from the generator's hulls (above the ground: the wheels carry it)
    SM_<model>_wheel_<pos>   each wheel, centred on its axle, no collision (AMADrivableVehicle turns them)
    python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/import_drivable.py [MODELS=sedan,pickup,van]
    python tools/night/turn.py --ue -- python tools/P202_Vehicles_WaveOne/vehicles_unreal/drive_check.py --import   (a standalone editor)
Made by tools/P202_Vehicles_WaveOne/vehicles/drivable.py (Blender). The frame: X forward, Y right, Z up, origin on the ground in the
middle; drivable.json's metres are Blender's (Y left), so Unreal cm = (x, -y, z) * 100. The log ends in a
DRIVABLE line per model and the report goes to work/gated/P273/import_drivable.json."""
import json
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SRC = ROOT / "assets" / "vehicles" / "drivable"
PKG = "/Game/Authored/Vehicles"
MATS = "/Game/Authored/Environment/Vehicles"
PHYSICS = "/Game/Authored/Physics"
CHASSIS_FLOOR_CM = 30.0  # the chassis hull stops this far above the ground: under it, only the wheels' rays touch
DEFAULT_COLOUR = {"sedan": "Beige", "taxi": "Taxi", "police": "Police", "van": "White", "ambulance": "OffWhite",
                  "suv4x4": "Khaki", "pickup": "FadedBrown", "firetruck": "FireRed", "bus": "BusCream",
                  "military_truck": "OliveDrab"}

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def log(text):
    unreal.log(f"[drivable] {text}")


def ue_cm(p):
    return unreal.Vector(p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)


def material(name):
    path = f"{MATS}/Instances/MI_Vehicle{name}"
    m = assets.load_asset(path)
    if m is None:
        raise RuntimeError(f"no {path}: run vehicle_materials.py")
    return m


def slot_materials(model):
    colour = DEFAULT_COLOUR[model]
    return {"paint": material(f"Paint_{colour}"), "trim": material(f"Paint_{colour}"), "glass": material("Glass"),
            "glass_far": material("GlassFar"), "interior": material("Interior")}


def slot_key(name):
    name = name.lower()
    return next((k for k in ("glass_far", "paint", "trim", "glass", "interior") if name.startswith(k)), None)


def import_into(path, folder):
    """-> every asset the importer made from path, imported into folder."""
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = False
    before = set(assets.list_assets(folder, recursive=True)) if assets.does_directory_exist(folder) else set()
    tools.import_asset_tasks([task])
    made = [p for p in assets.list_assets(folder, recursive=True) if p not in before]
    return [a for a in (assets.load_asset(p.split(".")[0]) for p in made) if a is not None]


def rename(asset, path):
    if asset.get_path_name().split(".")[0] == path:
        return
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    if not assets.rename_loaded_asset(asset, path):
        raise RuntimeError(f"cannot move {asset.get_name()} to {path}")


def stand_root(mesh):
    """The importer turns the root bone (glTF's axes), and Chaos drives along the root's physics body: a turned root has
    its wheel rays going sideways, so the car rests on its belly. Upright again; the other bones and the vertices stay."""
    mod = unreal.SkeletonModifier()
    if not mod.set_skeletal_mesh(mesh):
        raise RuntimeError("the skeleton cannot be edited")
    was = mod.get_bone_transform("root", True)
    q = was.rotation
    if abs(q.w) > 0.99999:
        return
    upright = unreal.Transform(location=was.translation, rotation=unreal.Rotator(0.0, 0.0, 0.0), scale=was.scale3d)
    if not mod.set_bone_transform("root", upright, False) or not mod.commit_skeleton_to_skeletal_mesh():
        raise RuntimeError("the root bone could not be turned upright")
    log(f"root of {mesh.get_name()} stood upright (was {was.rotation.rotator()})")


def import_model(model, info, pm):
    folder = f"{PKG}/{model}"
    if assets.does_directory_exist(folder):
        assets.delete_directory(folder)
    assets.make_directory(folder)
    scratch = f"{folder}/_Import"

    # the body
    made = import_into(SRC / info["body"], scratch)
    skel_meshes = [a for a in made if isinstance(a, unreal.SkeletalMesh)]
    if len(skel_meshes) != 1:
        kinds = sorted({type(a).__name__ for a in made})
        raise RuntimeError(f"{model}: {len(skel_meshes)} skeletal meshes from {info['body']} (made {kinds})")
    mesh = skel_meshes[0]
    skeleton = mesh.get_editor_property("skeleton")
    phys = mesh.get_editor_property("physics_asset")
    for other in made:
        if other not in (mesh, skeleton, phys):
            assets.delete_loaded_asset(other)
    rename(mesh, f"{folder}/SK_{model}")
    if skeleton is not None:
        rename(skeleton, f"{folder}/SKEL_{model}")
    if phys is not None:
        rename(phys, f"{folder}/PHYS_{model}")
    stand_root(mesh)  # before the chassis body, which is placed in the root bone's frame

    # its materials by slot name
    mats = slot_materials(model)
    slots = list(mesh.get_editor_property("materials"))
    names = []
    for slot in slots:
        name = str(slot.get_editor_property("material_slot_name"))
        key = slot_key(name)
        if key is None:
            raise RuntimeError(f"{model}: unknown slot {name}")
        slot.set_editor_property("material_interface", mats[key])
        names.append(key)
    mesh.set_editor_property("materials", slots)

    # the wheel bones where the generator put them
    lib = unreal.MADrivableVehicleLibrary
    bones = [w["bone"] for w in info["wheels"]]
    got = lib.bone_locations(mesh, bones)
    worst = 0.0
    for w, at in zip(info["wheels"], got):
        want = ue_cm(w["centre_m"])
        worst = max(worst, (at - want).length())
    if worst > 2.0:
        raise RuntimeError(f"{model}: wheel bones {worst:.1f} cm from drivable.json: " +
                           ", ".join(f"{b} {g}" for b, g in zip(bones, got)))

    # the chassis body: the generator's hulls, floors raised off the ground
    points, sizes = [], []
    for hull in info["hulls_m"]:
        pts = {(round(p[0], 3), round(p[1], 3), round(max(p[2] * 100.0, CHASSIS_FLOOR_CM) / 100.0, 3)) for p in hull}
        sizes.append(len(pts))
        points += [ue_cm(p) for p in sorted(pts)]
    built = lib.build_chassis_physics(mesh, "root", points, sizes, pm)
    if built.startswith("ERROR"):
        raise RuntimeError(f"{model}: {built}")
    phys = mesh.get_editor_property("physics_asset")

    # the wheels, one static mesh each, centred on their axle
    wheel_meshes = {}
    for pos, fname in info["wheel_files"].items():
        made = import_into(SRC / fname, scratch)
        statics = [a for a in made if isinstance(a, unreal.StaticMesh)]
        if len(statics) != 1:
            raise RuntimeError(f"{model}: {fname} gave {len(statics)} static meshes")
        wheel = statics[0]
        for other in made:
            if other is not wheel:
                assets.delete_loaded_asset(other)
        rename(wheel, f"{folder}/SM_{model}_wheel_{pos}")
        wheel.set_editor_property("nanite_settings", unreal.MeshNaniteSettings(enabled=False))
        for i, slot in enumerate(wheel.get_editor_property("static_materials")):
            key = slot_key(str(slot.get_editor_property("material_slot_name"))) or "trim"
            wheel.set_material(i, mats.get(key, mats["trim"]))
        body = wheel.get_editor_property("body_setup")
        if body is not None:
            body.set_editor_property("agg_geom", unreal.KAggregateGeom())
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        box = wheel.get_bounding_box()
        wheel_meshes[pos] = {"size_cm": [round(getattr(box.max, a) - getattr(box.min, a), 1) for a in "xyz"],
                             "centre_cm": [round((getattr(box.max, a) + getattr(box.min, a)) / 2, 1) for a in "xyz"],
                             "triangles": wheel.get_num_triangles(0)}

    if assets.does_directory_exist(scratch):
        assets.delete_directory(scratch)
    for p in assets.list_assets(folder, recursive=True):
        data = assets.find_asset_data(p)
        cls = str(data.asset_class_path.asset_name) if hasattr(data, "asset_class_path") else str(data.asset_class)
        if cls == "ObjectRedirector":
            assets.delete_asset(p.split(".")[0])
    assets.save_directory(folder, only_if_is_dirty=False, recursive=True)

    box = mesh.get_bounds().box_extent if hasattr(mesh, "get_bounds") else None
    out = {"model": model, "mesh": mesh.get_path_name(), "physics": phys.get_path_name() if phys else None,
           "skeleton": mesh.get_editor_property("skeleton").get_path_name(), "slots": names,
           "bones": {b: [round(v, 1) for v in (g.x, g.y, g.z)] for b, g in zip(bones, got)},
           "bone_error_cm": round(worst, 2), "chassis": built, "wheels": wheel_meshes,
           "extent_cm": [round(box.x, 1), round(box.y, 1), round(box.z, 1)] if box else None,
           "assets": sorted(p.split(".")[0] for p in assets.list_assets(folder, recursive=True))}
    log(f"DRIVABLE {model}: {json.dumps(out)}")
    return out


def main():
    data = json.loads((SRC / "drivable.json").read_text(encoding="utf-8"))
    want = [m for m in os.environ.get("MODELS", "").split(",") if m] or sorted(data["models"])
    pm = assets.load_asset(f"{PHYSICS}/PM_Metal") if assets.does_asset_exist(f"{PHYSICS}/PM_Metal") else None
    assets.make_directory(PKG)
    report, faults = [], []
    for model in want:
        if model not in data["models"]:
            faults.append(f"{model}: not in drivable.json (run tools/P202_Vehicles_WaveOne/vehicles/drivable.py)")
            continue
        try:
            report.append(import_model(model, data["models"][model], pm))
        except Exception as e:  # one model failing leaves the others
            faults.append(f"{model}: {e}")
            unreal.log_error(f"[drivable] {model}: {e}")
    out = ROOT / "work" / "gated" / "P273"
    out.mkdir(parents=True, exist_ok=True)
    (out / "import_drivable.json").write_text(json.dumps({"models": report, "faults": faults}, indent=1), encoding="utf-8")
    log(f"imported {len(report)} drivable cars into {PKG}; faults: {faults or 'none'}")
    if os.environ.get("P273_QUIT") == "1":  # the standalone run (drive_check.py --import), never the live editor
        unreal.SystemLibrary.quit_editor()


main()
