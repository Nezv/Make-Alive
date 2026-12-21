"""Source foot/ball world direction & height: rest vs posed (a few actions)."""
import sys
from pathlib import Path
import bpy
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/P337_ZombieAnim_WaveOne'))
import retarget as R
SRC = ROOT / 'work/gated/P337/sources/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 30
src, acts = R.import_source(SRC)
by = {a.name: a for a in acts}
sin = R.rest_snapshot(src)
for name in ('Hit_Chest', 'Punch_Cross', 'Death01'):
    R.use_action(src, by[name])
    for f in (0, 3):
        bpy.context.scene.frame_set(f)
        bpy.context.view_layer.update()
        for n in ('foot_l', 'ball_l', 'foot_r', 'ball_r'):
            pb = src.pose.bones[n]
            m = src.matrix_world @ pb.matrix
            td = (sin['tail'][n] - sin['head'][n]).normalized()
            pd = (m.to_quaternion() @ (pb.bone.matrix_local.to_quaternion().inverted() @ (src.matrix_world @ (pb.bone.tail_local - pb.bone.head_local))))
            print('FOOT %s f%d %s z=%.1f dir=%s restdir=%s' % (name, f, n, m.translation.z, tuple(round(v, 2) for v in pd.normalized()), tuple(round(v, 2) for v in td)))
