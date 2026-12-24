"""P362, step 1 (runs in Unreal with -EnablePlugins=MoverExamples): the engine's crouch and run clips as FBX.

    python tools\\P362_Walking_WaveOne\\make_gaits.py     runs this and then import_gaits.py

The clips are Epic's (MoverExamples of the installed engine, Unreal Engine EULA: may ship in a game, not as files), so the
FBX go to work\\gated\\P362\\clips and the imported ones to /Game/Survivors/Gaits, both outside git.
"""
import os

import unreal

HERE = "/MoverExamples/Characters/Mannequins/Animations/Manny/"
CLIPS = ["MM_Unarmed_Crouch_Idle", "MM_Unarmed_Crouch_Walk_Fwd", "MM_Unarmed_Crouch_Walk_Bwd", "MM_Unarmed_Crouch_Walk_Left",
         "MM_Unarmed_Crouch_Walk_Right", "MM_Unarmed_Crouch_Entry", "MM_Unarmed_Crouch_Exit", "MM_Run_Fwd"]
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "..", "work", "gated", "P362", "clips")
os.makedirs(OUT, exist_ok=True)

for name in CLIPS:
    clip = unreal.load_asset(HERE + name)
    if not clip:
        unreal.log_error("P362 fetch: no " + name)
        continue
    task = unreal.AssetExportTask()
    task.set_editor_property("object", clip)
    task.set_editor_property("filename", os.path.normpath(os.path.join(OUT, name + ".fbx")))
    task.set_editor_property("automated", True)
    task.set_editor_property("prompt", False)
    task.set_editor_property("replace_identical", True)
    task.set_editor_property("exporter", unreal.AnimSequenceExporterFBX())
    options = unreal.FbxExportOption()
    options.set_editor_property("export_preview_mesh", False)
    task.set_editor_property("options", options)
    done = unreal.Exporter.run_asset_export_task(task)
    length = clip.get_play_length()
    first = unreal.AnimationLibrary.get_bone_pose_for_time(clip, "root", 0.0, False).translation
    last = unreal.AnimationLibrary.get_bone_pose_for_time(clip, "root", length, False).translation
    unreal.log("P362 fetch %s: %s, %.3f s, root moves %.0f cm/s, skeleton %s" % (
        name, "ok" if done else "FAILED", length, (last - first).length() / length, clip.get_editor_property("skeleton").get_path_name()))
