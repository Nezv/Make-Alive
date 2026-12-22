"""Background Blender: the New Game screen's ten melee poses as bone matrices, for fit.py and fitview.py (P258, Wave Four).

  blender -b --factory-startup --python poses.py        (through tools/night/turn.py)

Each pose is put on her and on his rig by the melee set's own code (tools/P259_NewGame_WaveTwo/characters/poses/melee:
make_melee.apply_entry, which also fits his hands to the grips), the same poses that export_melee.py writes as the
AS_Melee_NN_<id> animations. Writes work/gated/P258_fit/poses_<F|M>.npz: ids (10), bones (the rig's pose bones, in
order), M (10, bones, 4, 4): each bone's pose matrix in the armature's space (Blender `pose_bone.matrix`, metres).
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MELEE = ROOT / 'tools/P259_NewGame_WaveTwo/characters/poses/melee'
sys.path.insert(0, str(MELEE))
import make_melee as mm  # noqa: E402

OUT = ROOT / 'work/gated/P258_fit'
OUT.mkdir(parents=True, exist_ok=True)
poses = json.loads((MELEE / 'poses_melee.json').read_text(encoding='utf-8'))['poses']
for who, sex in (('her', 'F'), ('his', 'M')):
    rig = mm.Rig(who)
    names = [pb.name for pb in rig.pb]
    M = np.zeros((len(poses), len(names), 4, 4))
    for k, e in enumerate(poses):
        mm.apply_entry(rig, e)
        M[k] = [np.array(pb.matrix) for pb in rig.pb]
    np.savez_compressed(OUT / f'poses_{sex}.npz', ids=np.array([e['id'] for e in poses]), bones=np.array(names), M=M)
    print('POSES', sex, len(poses), 'poses,', len(names), 'bones ->', OUT / f'poses_{sex}.npz', flush=True)
