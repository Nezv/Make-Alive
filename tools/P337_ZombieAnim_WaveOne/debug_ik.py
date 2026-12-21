"""Debug: leg IK inputs for Hit_Chest frames 0..4 (both sides)."""
import sys
import math
from pathlib import Path

import bpy
from mathutils import Vector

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
k = R.leg_length(tin, {x: x for x in tin['order']}) / R.leg_length(sin, mapping)
print('K', k, 'src leg', R.leg_length(sin, mapping), 'tgt leg', R.leg_length(tin, {x: x for x in tin['order']}))
for n in ('thigh_l', 'calf_l', 'foot_l', 'ball_l'):
    print('REST', n, 't', tuple(round(v, 1) for v in tin['head'][n]), 's', tuple(round(v, 1) for v in sin['head'][mapping[n]]))
R.use_action(src, by['Hit_Chest'])
scene = bpy.context.scene
prev = None
for f in range(0, 4):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    q, h = R.source_pose(src, sin)
    basis, Dt = R.solve_pose(tin, sin, mapping, tdir, sdir, prev)
    delta = (h[mapping['pelvis']] - sin['head'][mapping['pelvis']]) * k
    ph = tin['head']['pelvis'] + delta
    old = {b: Dt[b].copy() for b in Dt}
    for s in 'l':
        th, ca, fo = 'thigh_' + s, 'calf_' + s, 'foot_' + s
        H = ph + Dt['pelvis'] @ (tin['head'][th] - tin['head']['pelvis'])
        A = tin['head'][fo] + k * (h[mapping[fo]] - sin['head'][mapping[fo]])
        K0 = H + Dt[th] @ (tin['head'][ca] - tin['head'][th])
        An0 = K0 + Dt[ca] @ (tin['head'][fo] - tin['head'][ca])
        print('f%d H=%s A=%s pass_ankle=%s err=%.1f | pass knee=%s | src ankle=%s src knee=%s' % (
            f, tuple(round(v, 1) for v in H), tuple(round(v, 1) for v in A), tuple(round(v, 1) for v in An0), (A - An0).length,
            tuple(round(v, 1) for v in K0), tuple(round(v, 1) for v in h[mapping[fo]]), tuple(round(v, 1) for v in h[mapping[ca]])))
    basis2, Dt = R.leg_ik(tin, sin, mapping, k, Dt, basis, h, ph, prev)
    for s in 'l':
        th, ca, fo = 'thigh_' + s, 'calf_' + s, 'foot_' + s
        K1 = H_check = None
        Knew = (ph + Dt['pelvis'] @ (tin['head'][th] - tin['head']['pelvis'])) + Dt[th] @ (tin['head'][ca] - tin['head'][th])
        Anew = Knew + Dt[ca] @ (tin['head'][fo] - tin['head'][ca])
        def ang(a, b):
            return math.degrees(a.angle(b))
        print('   IK knee=%s ankle=%s | thigh turned %.1f deg, calf turned %.1f deg' % (
            tuple(round(v, 1) for v in Knew), tuple(round(v, 1) for v in Anew),
            ang(old[th] @ tdir[th], Dt[th] @ tdir[th]), ang(old[ca] @ tdir[ca], Dt[ca] @ tdir[ca])))
    prev = basis2
