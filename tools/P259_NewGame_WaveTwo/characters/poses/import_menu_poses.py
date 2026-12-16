"""P011 (S119): the melee poses 11-20 into the game, for the New Game screen's three (SPECS 2.14).

  python tools/unreal/live.py run tools/P259_NewGame_WaveTwo/characters/poses/import_menu_poses.py [ONLY=her|his|props] [REPLACE=1]

Imports assets/poses/melee_11_20/ (made by poses/melee/export_melee.py, P010) into /Game/Authored/Animations/MenuPoses/:
  Her/AS_Melee_NN_<id>   one-frame animation sequences on the female MetaHuman body's skeleton
  His/AS_Melee_NN_<id>   the same on the male body's skeleton
  Props/SM_<item>        the ten weapons and the belt loop (origin at the butt, handle along +Z, centimetres)
and prints a line per asset (MENUPOSES ...). Dice.cpp (ADiceStage) holds the table of what each pose carries and where.
Never calls quit_editor (it runs through live.py)."""
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SRC = ROOT / "assets/poses/melee_11_20"
DEST = "/Game/Authored/Animations/MenuPoses"
MESH = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh"
ONLY = os.environ.get("ONLY", "").lower()
REPLACE = os.environ.get("REPLACE", "1") != "0"
SAVE = unreal.EditorAssetLibrary


def log(msg):
    unreal.log("MENUPOSES " + msg)


def metres_to_cm(anim):
    """Blender's FBX carries the one frame's bone translations in metres (a pelvis at 0.91): the importer's uniform scale leaves them, so they are scaled here.
    Skipped when the pelvis is already in centimetres."""
    lib = unreal.AnimationLibrary
    if abs(lib.get_bone_pose_for_time(anim, "pelvis", 0.0, False).translation.z) > 5.0:
        return False
    ctl = anim.controller
    ctl.open_bracket(unreal.Text("menu pose metres to centimetres"), False)
    for name in lib.get_animation_track_names(anim):
        t = lib.get_bone_pose_for_time(anim, name, 0.0, False)
        ctl.set_bone_track_keys(name, [t.translation * 100.0], [t.rotation], [t.scale3d], False)
    ctl.close_bracket(False)
    SAVE.save_loaded_asset(anim)
    return True


def import_anim(fbx, folder, skeleton):
    name = fbx.stem
    if not REPLACE and SAVE.does_asset_exist("%s/%s" % (folder, name)):
        log("keep %s/%s" % (folder, name))
        return
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_animations", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
    ui.set_editor_property("skeleton", skeleton)
    data = ui.get_editor_property("anim_sequence_import_data")
    data.set_editor_property("import_bone_tracks", True)
    data.set_editor_property("use_default_sample_rate", True)
    data.set_editor_property("animation_length", unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    task = unreal.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    got = SAVE.load_asset("%s/%s" % (folder, name))
    if not isinstance(got, unreal.AnimSequence):
        log("FAILED %s -> %s" % (fbx.name, got))
        return
    scaled = metres_to_cm(got)
    log("anim%s %s/%s frames=%s length=%.3fs skeleton=%s" % (" (x100)" if scaled else "", folder, name, got.get_editor_property("number_of_sampled_frames"),
                                                          got.get_editor_property("sequence_length"), got.get_skeleton().get_name()))


def import_prop(fbx, folder):
    name = fbx.stem
    if not REPLACE and SAVE.does_asset_exist("%s/%s" % (folder, name)):
        log("keep %s/%s" % (folder, name))
        return
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    sm = ui.get_editor_property("static_mesh_import_data")
    sm.set_editor_property("combine_meshes", True)
    task = unreal.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    got = SAVE.load_asset("%s/%s" % (folder, name))
    if not isinstance(got, unreal.StaticMesh):
        log("FAILED %s -> %s" % (fbx.name, got))
        return
    box = got.get_bounding_box()
    log("prop %s/%s min=%s max=%s" % (folder, name, box.min, box.max))


def main():
    for who, label in (("Female", "her"), ("Male", "his")):
        if ONLY and ONLY != label:
            continue
        mesh = unreal.load_asset(MESH % (who, who))
        if mesh is None:
            log("no %s body mesh: skipped" % who)
            continue
        skeleton = mesh.get_editor_property("skeleton")
        log("%s skeleton %s" % (label, skeleton.get_path_name()))
        for fbx in sorted((SRC / label).glob("AS_Melee_*.fbx")):
            import_anim(fbx, "%s/%s" % (DEST, label.capitalize()), skeleton)
    if not ONLY or ONLY == "props":
        for fbx in sorted((SRC / "props").glob("SM_*.fbx")):
            import_prop(fbx, DEST + "/Props")
    log("done")


main()
