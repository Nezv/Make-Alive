import unreal, traceback
from pathlib import Path
OUT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent / 'library/gated/S109/_work/probe_cap2.txt'
L = []
try:
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cap = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == 'SceneCapture2D'][0]
    comp = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
    rt = comp.get_editor_property('texture_target')
    d = OUT.parent / 'shots_probe'
    comp.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    for b in (10, 11, 12, 13, 14):
        pp = comp.get_editor_property('post_process_settings')
        pp.override_auto_exposure_method = True
        pp.auto_exposure_method = unreal.AutoExposureMethod.AEM_MANUAL
        pp.override_auto_exposure_bias = True
        pp.auto_exposure_bias = float(b)
        comp.set_editor_property('post_process_settings', pp)
        comp.capture_scene()
        unreal.RenderingLibrary.export_render_target(w, rt, str(d), f'ldr_b{b}.png')
        L.append(f'bias {b}')
except Exception:
    L.append(traceback.format_exc())
OUT.write_text('\n'.join(L), encoding='utf-8')
