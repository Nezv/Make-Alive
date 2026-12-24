"""P362, step 2 (in the editor kept open): the crouch clips into /Game/Survivors/Gaits, a sprint clip made from the jog, and
/Game/Authored/Data/Survivors/DA_SurvivorGaits (UMASurvivorGaitSet), measured on the survivors' own body.

    python tools\\P362_Walking_WaveOne\\make_gaits.py     runs step 1 when the FBX are not there, then this

The sprint: no Epic pack on this PC has one. It is their jog with the swing of every limb made larger about its own middle and
the back leaned forward (SWING, LEAN below)."""
import math
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
FBX = ROOT / "work/gated/P362/clips"
OUT = "/Game/Survivors/Gaits"
MANNY = "/Game/Characters/Mannequins/Anims/Unarmed/"
SET = "/Game/Authored/Data/Survivors/DA_SurvivorGaits"
BODY = "/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh"
WAYS = {"Fwd": (1, 0), "Fwd_Right": (1, 1), "Right": (0, 1), "Bwd_Right": (-1, 1), "Bwd": (-1, 0), "Bwd_Left": (-1, -1), "Left": (0, -1), "Fwd_Left": (1, -1)}
SWING = {"thigh": 1.22, "calf": 1.12, "upperarm": 1.45, "lowerarm": 1.15, "clavicle": 1.3}
LEAN = {"spine_01": 5.0, "spine_02": 5.0, "spine_03": 4.0, "neck_01": -4.0, "head": -4.0}  # degrees forward
lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
anim = unreal.AnimationLibrary


def log(text):
    unreal.log("GAITS " + text)


def bring(name):
    options = unreal.FbxImportUI()
    options.set_editor_property("import_mesh", False)
    options.set_editor_property("import_animations", True)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    options.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
    options.set_editor_property("skeleton", unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin"))
    task = unreal.AssetImportTask()
    for key, value in {"filename": str(FBX / (name + ".fbx")), "destination_path": OUT, "destination_name": name, "automated": True,
                       "replace_existing": True, "save": False, "options": options}.items():
        task.set_editor_property(key, value)
    tools.import_asset_tasks([task])
    clip = unreal.load_asset(OUT + "/" + name)
    if not isinstance(clip, unreal.AnimSequence):
        raise RuntimeError("GAITS no clip from " + name)
    clip.set_editor_property("enable_root_motion", False)
    clip.set_editor_property("force_root_lock", True)
    lib.save_loaded_asset(clip)
    return clip


times = unreal.MathLibrary.multiply_quat_quat


def mean(quats):
    first, total = quats[0], [0.0] * 4
    for q in quats:
        sign = 1.0 if q.x * first.x + q.y * first.y + q.z * first.z + q.w * first.w >= 0 else -1.0
        for i, v in enumerate((q.x, q.y, q.z, q.w)):
            total[i] += sign * v
    size = math.sqrt(sum(v * v for v in total))
    return unreal.Quat(*(v / size for v in total))


def larger(q, middle, k):
    """q swung k times as far from the middle."""
    off = times(unreal.Quat(-middle.x, -middle.y, -middle.z, middle.w), q)
    if off.w < 0:
        off = unreal.Quat(-off.x, -off.y, -off.z, -off.w)
    half = math.acos(max(-1.0, min(1.0, off.w)))
    if half < 1e-5:
        return q
    s = math.sin(half * k) / math.sin(half)
    return times(middle, unreal.Quat(off.x * s, off.y * s, off.z * s, math.cos(half * k)))


def sprint():
    path = OUT + "/AS_Survivor_Sprint_Fwd"
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    clip = lib.duplicate_asset(MANNY + "Jog/MF_Unarmed_Jog_Fwd", path)
    frames = anim.get_num_frames(clip)
    controller = clip.controller
    controller.open_bracket(unreal.Text("P362 sprint"), False)
    names = [str(n) for n in anim.get_animation_track_names(clip)]
    for name in names:
        part = name[:-2] if name[-2:] in ("_l", "_r") else name
        k, lean = SWING.get(part), LEAN.get(name)
        if not k and not lean:
            continue
        keys = [anim.get_bone_pose_for_frame(clip, name, f, False) for f in range(frames + 1)]
        turns = [t.rotation for t in keys]
        if k:
            middle = mean(turns)
            turns = [larger(q, middle, k) for q in turns]
        if lean:
            # the mannequin's spine runs along its bones' X and bends forward about their Z
            bend = unreal.Quat(0.0, 0.0, math.sin(math.radians(lean) / 2), math.cos(math.radians(lean) / 2))
            turns = [times(q, bend) for q in turns]
        controller.set_bone_track_keys(name, [t.translation for t in keys], turns, [t.scale3d for t in keys], False)
    controller.close_bracket(False)
    clip.set_editor_property("force_root_lock", True)
    lib.save_loaded_asset(clip)
    log("sprint: %d frames, %d bones" % (frames, len(names)))
    return clip


def gait(clips):
    out = unreal.MAGaitClips()
    ways = []
    for way, clip in clips.items():
        if not clip:
            raise RuntimeError("GAITS no clip for " + way)
        x, y = WAYS[way]
        size = math.hypot(x, y)
        one = unreal.MAGaitClip()
        one.set_editor_property("clip", clip)
        one.set_editor_property("way", unreal.Vector2D(x / size, y / size))
        ways.append(one)
    out.set_editor_property("ways", ways)
    return out


def main():
    crouch = {way: bring("MM_Unarmed_Crouch_Walk_" + way) for way in ("Fwd", "Bwd", "Left", "Right")}
    idle = bring("MM_Unarmed_Crouch_Idle")
    if lib.does_asset_exist(SET):
        made = unreal.load_asset(SET)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.MASurvivorGaitSet)
        made = tools.create_asset(SET.rsplit("/", 1)[1], SET.rsplit("/", 1)[0], unreal.MASurvivorGaitSet, factory)
    made.set_editor_property("sneak", gait(crouch))
    made.set_editor_property("walk", gait({w: unreal.load_asset(MANNY + "Walk/MF_Unarmed_Walk_" + w) for w in WAYS}))
    made.set_editor_property("run", gait({w: unreal.load_asset(MANNY + "Jog/MF_Unarmed_Jog_" + w) for w in WAYS}))
    made.set_editor_property("sprint", gait({"Fwd": sprint()}))
    made.set_editor_property("idle", unreal.load_asset(MANNY + "MM_Idle"))
    made.set_editor_property("crouch_idle", idle)
    for key, name in {"jump": "MM_Jump", "fall": "MM_Fall_Loop", "land": "MM_Land"}.items():
        made.set_editor_property(key, unreal.load_asset(MANNY + "Jump/" + name))
    good = made.measure(unreal.load_asset(BODY))
    lib.save_loaded_asset(made)
    log("measured: %s, leg %.1f cm" % ("ok" if good else "FAILED", made.get_editor_property("leg")))


main()
