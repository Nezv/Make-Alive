"""Debug: source vs target relative rotation of lowerarm_l for Punch_Jab, frames 3..8."""
import sys
import math
from pathlib import Path

import bpy
from mathutils import Quaternion

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/P337_ZombieAnim_WaveOne'))
import retarget as R  # noqa: E402

SRC = ROOT / 'work/gated/P337/sources/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb'

target = R.open_target()
tin = R.rest_snapshot(target)
src, acts = R.import_source(SRC)
sin = R.rest_snapshot(src)
by = {a.name: a for a in acts}
mapping = R.build_mapping([b.name for b in src.data.bones], tin['order'])
tdir, sdir, ref = R.direction_refs(tin['order'], tin['parent'], mapping, tin, sin)
act = by['Punch_Jab']
R.use_action(src, act)
scene = bpy.context.scene


def ang(q):
    return math.degrees(2 * math.acos(min(1.0, abs(q.w))))


for tb in ('lowerarm_l', 'upperarm_l'):
    sb = mapping[tb]
    print('== %s <- %s  sdir=%s tdir=%s' % (tb, sb, tuple(round(v, 2) for v in sdir[tb]), tuple(round(v, 2) for v in tdir[tb])))
    prev = None
    for f in range(0, 10):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        q, h = R.source_pose(src, sin)
        Ds = sin['D']
        spat = sin['parent'][sb]
        Rel_s = Ds[spat].inverted() @ Ds[sb]
        ds = Rel_s @ sdir[tb]
        swing_s = sdir[tb].rotation_difference(ds)
        twist_s = Rel_s @ swing_s.inverted()
        swing_t = tdir[tb].rotation_difference(ds)
        Rel_t = twist_s @ swing_t
        line = 'f%d Rel_s=%.1f (axis %s, ang %.1f) ds=(%.2f,%.2f,%.2f) dot(sdir,ds)=%.2f swing_s=%.1f twist=%.1f swing_t=%.1f Rel_t=%.1f' % (
            f, ang(Rel_s), tuple(round(v, 2) for v in Rel_s.axis) if ang(Rel_s) > 0.01 else '-', ang(Rel_s),
            ds.x, ds.y, ds.z, sdir[tb].dot(ds), ang(swing_s), ang(twist_s), ang(swing_t), ang(Rel_t))
        if prev:
            print(line, '| dRel_s=%.1f dRel_t=%.1f' % (R.turn_deg(prev[0], Rel_s), R.turn_deg(prev[1], Rel_t)))
        else:
            print(line)
        prev = (Rel_s.copy(), Rel_t.copy())
