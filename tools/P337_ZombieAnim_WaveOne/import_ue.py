"""The zombie's attack/hit/death clips (assets/zombies/anim/AS_*.fbx) onto the slow walker skeleton as
/Game/Authored/Characters/SlowWalker/AS_*. Only animations: the walker's mesh, skeleton and materials are left as they
are. Run by import.ps1 (UnrealEditor-Cmd -run=pythonscript, under tools/night/turn.py --ue).
Mirrors tools/P321_ZombieMotion_WaveTwo/import_ue.py (which imports the crawler set under .../SlowWalker/Crawler)."""
import json
import unreal as u
from pathlib import Path

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent
src = root / 'assets/zombies/anim'
dest = '/Game/Authored/Characters/SlowWalker'
skeleton = '/Game/Authored/Characters/SlowWalker/SK_SlowWalker_Skeleton'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
info = json.loads((src / 'clips.json').read_text())


def clip(name, sk):
    o = u.FbxImportUI()
    o.set_editor_property('automated_import_should_detect_type', False)
    o.import_mesh = False
    o.import_as_skeletal = False
    o.import_materials = False
    o.import_textures = False
    o.import_animations = True
    o.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    o.skeleton = sk
    data = o.anim_sequence_import_data
    data.set_editor_property('import_bone_tracks', True)
    data.set_editor_property('use_default_sample_rate', True)
    data.set_editor_property('animation_length', u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    task = u.AssetImportTask()
    task.filename = str(src / ('AS_' + name + '.fbx'))
    task.destination_path = dest
    task.destination_name = 'AS_' + name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = o
    tools.import_asset_tasks([task])
    a = u.load_asset(dest + '/AS_' + name)
    assert a, name
    return a


def run():
    sk = u.load_asset(skeleton)
    assert sk, skeleton
    lib.make_directory(dest)
    for name, c in info.items():
        a = clip(name, sk)
        duration = a.get_editor_property('sequence_length')
        tracks = len(u.AnimationLibrary.get_animation_track_names(a))
        hip = u.AnimationLibrary.get_bone_pose_for_time(a, 'pelvis', 0., False).translation
        u.log('ZOMBIE CLIP %s duration=%.3f expected=%.3f tracks=%d hip=%s' % (name, duration, c['seconds'], tracks, hip))
        assert a.get_skeleton() == sk, name
        assert abs(duration - c['seconds']) < .05, (name, duration, c['seconds'])
        assert tracks >= 50, (name, tracks)
    lib.save_directory(dest, only_if_is_dirty=False, recursive=True)
    u.log('ZOMBIE IMPORT COMPLETE')


flag = 'Interchange.FeatureFlags.Import.FBX'
initial = u.SystemLibrary.get_console_variable_int_value(flag)
u.SystemLibrary.execute_console_command(None, flag + ' 0')
try:
    run()
finally:
    u.SystemLibrary.execute_console_command(None, flag + ' ' + str(initial))
