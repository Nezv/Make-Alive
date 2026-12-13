import unreal, traceback
from pathlib import Path
OUT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent / 'library/gated/S109/_work/probe_cap.txt'
L = []
try:
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    L.append('world ' + w.get_name())
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in eas.get_all_level_actors():
        L.append(f'{a.get_class().get_name():28s} {a.get_actor_location()} {a.get_actor_label()}')
    cap = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == 'SceneCapture2D'][0]
    comp = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
    rt = comp.get_editor_property('texture_target')
    L.append(f'rt {rt} src {comp.get_editor_property("capture_source")} fov {comp.get_editor_property("fov_angle")} rot {cap.get_actor_rotation()}')
    d = OUT.parent / 'shots_probe'
    d.mkdir(exist_ok=True)
    for tag, src in (('hdr', unreal.SceneCaptureSource.SCS_SCENE_COLOR_HDR), ('base', unreal.SceneCaptureSource.SCS_BASE_COLOR), ('ldr', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)):
        comp.set_editor_property('capture_source', src)
        comp.capture_scene()
        unreal.RenderingLibrary.export_render_target(w, rt, str(d), tag + '.png')
        L.append('exported ' + tag)
except Exception:
    L.append(traceback.format_exc())
OUT.write_text('\n'.join(L), encoding='utf-8')
