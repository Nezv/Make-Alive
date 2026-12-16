"""Counts the built hero's triangles per mesh and LOD (S099): the budget is 200k for body, head and hair (SPECS 5.19).
Static meshes (the hair and eyebrow cards) tell their triangles; skeletal meshes (body, face) do not, so their LOD0 is written
as glTF into renders/hero_measure/ and counted there (tools/glb_info.py). Closes the editor when done."""
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / 'renders/hero_measure'
OUT.mkdir(parents=True, exist_ok=True)
FOLDER = '/Game/Characters/Hero/MetaHumans'


def log(*a):
    unreal.log('MEASURE ' + ' '.join(str(x) for x in a))


try:
    assets = unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path(FOLDER, recursive=True)
    log(len(assets), 'assets')
    for a in assets:
        cls, name = str(a.asset_class_path.asset_name), str(a.package_name)
        short = name.rsplit('/', 1)[-1]
        if cls == 'StaticMesh' and '/Grooms/' in name:
            m = a.get_asset()
            if hasattr(m, 'get_num_triangles'):
                log('static', short, 'lod0 tris', m.get_num_triangles(0))
            else:
                log('static', short, 'lod0 verts', unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_number_verts(m, 0))
        elif cls == 'SkeletalMesh' and ('BodyMesh' in short or 'FaceMesh' in short) and not short.endswith('_DNA'):
            m = a.get_asset()
            sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
            lods = sub.get_lod_count(m)
            log('skeletal', short, 'lods', lods, 'verts', [sub.get_num_verts(m, i) for i in range(lods)])
            if hasattr(unreal, 'GLTFExporter'):
                path = str(OUT / (short + '.glb'))
                opts = unreal.GLTFExportOptions()
                opts.set_editor_property('default_level_of_detail', 0)
                ok = unreal.GLTFExporter.export_to_gltf(m, path, opts, set())
                log('exported', path, ok is not None)
            else:
                log('no glTF exporter')
except Exception:
    unreal.log_error(traceback.format_exc())
log('done')
if 'LIVE' not in globals():  # the editor kept open (tools/unreal/live.py) stays open
    unreal.SystemLibrary.quit_editor()
