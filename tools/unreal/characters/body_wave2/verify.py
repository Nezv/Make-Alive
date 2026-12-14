"""Check the FBX reports against measured Unreal import and socket data."""
from pathlib import Path
import json

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
GATE = ROOT/'library/gated/characters/body_wave2'
BODY = ROOT/'assets/characters/body_wave2'
meshes = json.loads((GATE/'unreal.json').read_text())
joints = json.loads((GATE/'unreal_joints.json').read_text())
for tag in ('Female','Male','Zombie'):
    fbx = json.loads((GATE/(tag+'_export.json')).read_text())
    ue = meshes[tag]
    assert fbx['round_trip'] and fbx['bones']==341
    assert fbx['max_bone_error_mm']<.1 and fbx['max_influences']<=8
    assert abs(fbx['height_cm']-ue['height_cm'])<.1
    assert ue['triangles']==[fbx['triangles']]
    assert ue['materials']==1 and ue['morphs']==[fbx['morph']]
    assert ue['skeleton'].endswith('.metahuman_base_skel')
    fit = np.load(BODY/(tag+'_fit.npz'))
    assert fit['target'].shape==fit['rest'].shape==(32334,3)
    assert np.isfinite(fit['target']).all()
    by_name = dict(zip(fit['bone_names'],fit['bone_heads']))
    assert len(joints[tag])==8
    max_mm = max(10*np.linalg.norm(by_name[b]*[100,-100,100]-xyz)
                 for b,xyz in joints[tag].items())
    assert max_mm<.1, (tag,max_mm)
    print(tag,ue['triangles'][0],'triangles,',ue['height_cm'],'cm, maximum UE joint error',round(max_mm,5),'mm')

