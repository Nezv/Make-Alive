"""Source-side metrics for audit.py: per source action, the largest frame-to-frame relative bone turn (deg) on the SOURCE
rig, so a fast target turn can be compared with what the source itself does (a retarget flip would exceed it).
Also prints the turn series around the worst frame for the chosen actions (--watch).
Writes work/gated/P337/source_metrics.json.
python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P337_ZombieAnim_WaveOne/source_metrics.py
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/gated/P337'
SRC = WORK / 'sources/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb'


def turn(a, b):
    return math.degrees(2 * math.acos(min(1.0, abs(a.dot(b)))))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=str(SRC))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    ad = arm.animation_data
    for t in ad.nla_tracks:
        t.mute = True
    bones = arm.data.bones
    order = [b.name for b in bones]
    parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
    out = {}
    for act in sorted(bpy.data.actions, key=lambda a: a.name):
        ad.action = act
        if getattr(act, 'slots', None):
            ad.action_slot = act.slots[0]
        f0, f1 = act.frame_range
        n0, n1 = int(math.floor(f0 + 1e-6)), int(math.ceil(f1 - 1e-6))
        seq = []
        for f in range(n0, n1 + 1):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            seq.append({n: arm.pose.bones[n].matrix.to_quaternion() for n in order})
        worst = (0.0, '', 0)
        series = []
        for i in range(1, len(seq)):
            fmax = 0.0
            for n in order:
                p = parent[n]
                a0, a1 = seq[i - 1][n], seq[i][n]
                if p:
                    r0 = seq[i - 1][p].inverted() @ a0
                    r1 = seq[i][p].inverted() @ a1
                else:
                    r0, r1 = a0, a1
                d = turn(r0, r1)
                fmax = max(fmax, d)
                if d > worst[0]:
                    worst = (d, n, n0 + i)
            series.append(round(fmax, 1))
        out[act.name] = dict(frames=(n0, n1), seconds=round((n1 - n0) / 30, 3), worst_turn_deg=round(worst[0], 1),
                             worst_bone=worst[1], worst_frame=worst[2], turn_series=series)
        print('SMETRIC %-24s worst=%5.1f deg %s @f%d  series[:12]=%s' % (act.name, worst[0], worst[1], worst[2], series[:12]), flush=True)
    (WORK / 'source_metrics.json').write_text(json.dumps(out))
    print('SOURCE METRICS COMPLETE', flush=True)


main()
