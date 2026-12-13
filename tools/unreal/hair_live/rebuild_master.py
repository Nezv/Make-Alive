import sys, traceback, importlib, unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / 'library/gated/S109/_work/rebuild_master.txt'
sys.path.insert(0, str(ROOT / 'tools/hair'))
L = []
try:
    import build_hair_material as B
    importlib.reload(B)
    t1 = unreal.load_asset(B.DIR + '/Textures/T_MAHair_Strands')
    t2 = unreal.load_asset(B.DIR + '/Textures/T_MAHair_StrandN')
    m, stats = B.build_master(t1, t2)
    mi = B.build_instance(m, t1, t2)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    L.append(f'stats {stats}')
    L += B.LOG_LINES
except Exception:
    L.append(traceback.format_exc())
OUT.write_text('\n'.join(L), encoding='utf-8')
