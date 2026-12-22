"""P363: the poses of build_poses.py into the game. Runs in the editor kept open:

    python tools/unreal/live.py run tools/P363_Poses_WaveOne/import_poses.py [ONLY=name,name] [SET=0]

/Game/Authored/Animations/MenuPoses/Her|His/AS_<name>   a loop for each body (rotations against the body's own rest pose)
/Game/Authored/Animations/MenuPoses/Weapons/SM_<weapon> the melee weapons of assets/melee, in the guns' materials
/Game/Authored/Data/Survivors/DA_PoseSet                which pose has which clips and things (UMAPoseSet, MAPoseSet.h)
The C++ must be compiled first. ONLY makes just those clips again; the set is always written whole (SET=0: not at all)."""
import json
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
DOC = json.loads((ROOT / "work/gated/P363/build/poses.json").read_text())
ANIMS = "/Game/Authored/Animations/MenuPoses"
PROPS = ANIMS + "/Weapons"
BODY = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh"
SKIN = {"metal": "MI_Gun_metal", "metal_worn": "MI_Gun_metal_worn", "wood": "MI_Gun_wood", "rubber": "MI_Gun_rubber"}
MELEE = ("bat", "crowbar", "fire_axe", "katana", "knife", "machete", "shovel", "tire_iron")
# the same materials for the black dice screen, where bare metal has nothing to mirror: satin, and lighter (M_NG_Gun's parameters)
POSE_SKIN = {"metal": dict(Metallic=0.1, EdgeMetallic=0.2, Rough=0.42, EdgeRough=0.36, Gamma=0.45, edge=(0.34, 0.34, 0.36)),
             "metal_worn": dict(Metallic=0.3, EdgeMetallic=0.35, Rough=0.4, EdgeRough=0.34, Gamma=0.9, edge=(0.62, 0.61, 0.6)),
             "polymer": dict(Rough=0.5, Gamma=0.85)}
KEPT = ("pipe", "sledgehammer")   # S119's models, already in Weapons: no newer one. They have no painted colours, so M_NG_Gun is white on them
STEEL = dict(Metallic=0.2, Rough=0.45, colour=(0.16, 0.16, 0.17))
GUNS = {"p19": ("body", "mag", "action"), "ak47": ("body", "mag", "action"), "dragunov": ("body", "mag", "action"), "spas12": ("body", "action")}
ONLY = [n for n in os.environ.get("ONLY", "").split(",") if n]
lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
bad = []


def log(*a):
    unreal.log("POSES " + " ".join(str(x) for x in a))


def fail(*a):
    bad.append(" ".join(str(x) for x in a))
    log("FAILED", *a)


def rest_pose(mesh):
    """Each bone against its parent, as the mesh was built."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = actors.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, -5000))
    comp = actor.skeletal_mesh_component
    comp.set_skinned_asset_and_update(mesh)
    out = {}
    for i in range(comp.get_num_bones()):
        n = comp.get_bone_name(i)
        out[str(n)] = comp.get_socket_transform(n, unreal.RelativeTransformSpace.RTS_PARENT_BONE_SPACE)
    actor.destroy_actor()
    return out


def clip(name, folder, mesh, rest, data):
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):  # written over: deleting one takes the editor five seconds
        anim = lib.load_asset(path)
    else:
        make = unreal.AnimSequenceFactory()
        make.set_editor_property("target_skeleton", mesh.get_editor_property("skeleton"))
        make.set_editor_property("preview_skeletal_mesh", mesh)
        anim = tools.create_asset(name, folder, unreal.AnimSequence, make)
    if not anim:
        return fail(path, "not made")
    ctl, n = anim.controller, DOC["keys"]
    ctl.open_bracket(unreal.Text("P363 pose"), False)
    ctl.remove_all_bone_tracks(False)
    ctl.set_frame_rate(unreal.FrameRate(DOC["fps"], 1), False)
    ctl.set_number_of_frames(unreal.FrameNumber(n - 1), False)
    for bone in ["pelvis"] + [b for b in data["rot"] if b != "pelvis"]:
        if bone not in rest:
            fail(path, "has no bone", bone)
            continue
        r, keys = rest[bone], data["rot"].get(bone, [[0, 0, 0, 1]])
        turn = [unreal.MathLibrary.multiply_quat_quat(r.rotation, unreal.Quat(*k)) for k in keys]
        at = [unreal.Vector(*p) for p in data["pelvis"]] if bone == "pelvis" else [r.translation]
        k = max(len(turn), len(at))
        turn, at = (turn * k if len(turn) == 1 else turn), (at * k if len(at) == 1 else at)
        ctl.add_bone_curve(bone, False)
        if not ctl.set_bone_track_keys(bone, at, turn, [r.scale3d] * k, False):
            fail(path, "track", bone)
    ctl.close_bracket(False)
    anim.set_editor_property("loop", True)
    anim.set_retarget_source_asset(mesh)  # else the bones' lengths are scaled from the skeleton's own person to this one twice
    lib.save_loaded_asset(anim)
    return anim


def melee():
    """glTF metres come in as Unreal's centimetres; the mesh keeps the axes the dictionary's grips are written in (handle +Z)."""
    for w in MELEE:
        path, scratch = f"{PROPS}/SM_{w}", f"{PROPS}/_in"
        task = unreal.AssetImportTask()
        task.filename, task.destination_path = str(ROOT / f"assets/melee/{w}.glb"), scratch
        task.automated = task.replace_existing = True
        tools.import_asset_tasks([task])
        got = [a for a in (lib.load_asset(p) for p in lib.list_assets(scratch, True)) if isinstance(a, unreal.StaticMesh)]
        if len(got) != 1:
            fail(w, "gave", len(got), "meshes")
            continue
        if lib.does_asset_exist(path):
            lib.delete_asset(path)
        mesh = lib.duplicate_asset(got[0].get_path_name(), path)
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            skin = SKIN.get(str(slot.get_editor_property("material_slot_name")).split(".")[0])
            if skin:
                mesh.set_material(i, lib.load_asset(f"/NightGuns/Materials/{skin}"))
            else:
                fail(w, "slot", slot.get_editor_property("material_slot_name"))
        lib.save_loaded_asset(mesh)
        lib.delete_directory(scratch)
        b = mesh.get_bounding_box()
        log("prop", path, b.min, b.max)


def steel():
    """The plain steel of the two old models."""
    inst = instance("MI_Pose_steel", lib.load_asset("/NightGuns/Materials/MI_Glove").get_editor_property("parent"), STEEL)
    for w in KEPT:
        mesh = lib.load_asset(f"{PROPS}/SM_{w}")
        slots = mesh.get_editor_property("static_materials")
        log("steel", w, [str(x.get_editor_property("material_slot_name")) for x in slots])
        for i in range(len(slots)):
            mesh.set_material(i, inst)
        lib.save_loaded_asset(mesh)


def instance(name, parent, values):
    edit, path = unreal.MaterialEditingLibrary, f"{PROPS}/{name}"
    inst = lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name, PROPS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    edit.set_material_instance_parent(inst, parent)
    for k, v in values.items():
        if k in ("edge", "colour"):
            edit.set_material_instance_vector_parameter_value(inst, {"edge": "EdgeColour", "colour": "Colour"}[k], unreal.LinearColor(*v, 1.0))
        else:
            edit.set_material_instance_scalar_parameter_value(inst, k, v)
    edit.update_material_instance(inst)
    lib.save_loaded_asset(inst)
    return inst


def skins():
    """{the guns' material: its version for the poses}"""
    out = {}
    for slot, values in POSE_SKIN.items():
        base = lib.load_asset(f"/NightGuns/Materials/MI_Gun_{slot}")
        out[base] = instance(f"MI_Pose_{slot}", base, values)
    return out


def meshes_of(item):
    if item in GUNS:
        return [f"/NightGuns/Guns/{item}/{item}_{p}" for p in GUNS[item]]
    if item in MELEE or item in KEPT:
        return [f"{PROPS}/SM_{item}"]
    return [f"/Game/Props/{item}/{item}"]


def things(items):
    out = []
    for it in items:
        one = unreal.MAPoseItem()
        found = [lib.load_asset(p) for p in meshes_of(it["id"])]
        if None in found:
            fail(it["id"], "misses a mesh")
        s = it.get("scale", 1.0)
        one.set_editor_property("meshes", [m for m in found if m])
        one.set_editor_property("bone", it["bone"] or "None")
        one.set_editor_property("at", unreal.Transform(unreal.Vector(*it["loc"]), unreal.Quat(*it["rot"]).rotator(), unreal.Vector(1, 1, s)))
        out.append(one)
    return out


def main():
    melee_there = all(lib.does_asset_exist(f"{PROPS}/SM_{w}") for w in MELEE)
    if not melee_there or os.environ.get("PROPS") == "1":
        melee()
    steel()
    clips = {}
    for who, sex in (("her", "Female"), ("his", "Male")):
        mesh = lib.load_asset(BODY % (sex, sex))
        rest = rest_pose(mesh)
        log(who, mesh.get_editor_property("skeleton").get_path_name(), "bones", len(rest), "root", rest["root"].rotation, "pelvis", rest["pelvis"].translation, rest["pelvis"].rotation,
            "upperarm_l", rest["upperarm_l"].rotation, rest["upperarm_l"].translation)
        for pose in DOC["poses"]:
            folder, name = f"{ANIMS}/{who.capitalize()}", "AS_" + pose["name"]
            if not ONLY or pose["name"] in ONLY:
                clip(name, folder, mesh, rest, pose["clips"][who])
            clips[who, pose["name"]] = lib.load_asset(f"{folder}/{name}")
        log(who, "clips done")
    if os.environ.get("SET", "1") != "0":
        path, folder = "DA_PoseSet", "/Game/Authored/Data/Survivors"
        found = lib.load_asset(f"{folder}/{path}") if lib.does_asset_exist(f"{folder}/{path}") else None
        if not found:
            make = unreal.DataAssetFactory()
            make.set_editor_property("data_asset_class", unreal.MAPoseSet)
            found = tools.create_asset(path, folder, unreal.MAPoseSet, make)
        rows = []
        for pose in DOC["poses"]:
            row = unreal.MAPose()
            for k, v in (("name", pose["name"]), ("moods", pose["mood"]), ("stance", pose["stance"]), ("weapon", "None" if pose["weapon"] == "none" else pose["weapon"]), ("gun", pose["weapon"] in GUNS)):
                row.set_editor_property(k, v)
            for who in ("her", "his"):
                on = unreal.MAPoseOn()
                on.set_editor_property("clip", clips[who, pose["name"]])
                on.set_editor_property("items", things(pose["items"][who]))
                row.set_editor_property(who, on)
            rows.append(row)
        found.set_editor_property("poses", rows)
        found.set_editor_property("skins", skins())
        for g, parts in GUNS.items():
            log("gun", g, sorted({str(m.get_editor_property("material_interface").get_path_name()) for p in parts for m in lib.load_asset(f"/NightGuns/Guns/{g}/{g}_{p}").get_editor_property("static_materials")}))
        lib.save_loaded_asset(found)
        log("set", len(rows), "poses")
    log("done", "FAILED %d: %s" % (len(bad), "; ".join(bad[:8])) if bad else "all good")


main()
