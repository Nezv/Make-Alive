"""Validation of the retargeted zombie clips (assets/zombies/anim/AS_*.fbx + clips.json) against the baked actions in
work/gated/P337/Retarget.blend and the dumped skins in work/gated/P337/dump/:

  * clips.json schema and agreement with the baked action and the FBX (frame count, duration, bones keyed);
  * bone coverage: FBX armature has all 53 SlowWalker bones with the same hierarchy, no meshes;
  * keyframe layout: rotation on 53 bones + pelvis location, a key on every frame, root in place;
  * FBX round-trip: import each FBX, evaluate every frame, compare every bone's world head with the baked action (mm);
  * floor and loop seam from the evaluated skin dump (lowest vertex per clip, first/last frame difference).

Writes work/gated/P337/validate.json; exits 1 when a hard check fails.
  $b = & tools\\blender.ps1
  python tools\\night\\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools/P337_ZombieAnim_WaveOne/validate.py
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/gated/P337'
ANIM = ROOT / 'assets/zombies/anim'
BLEND = WORK / 'Retarget.blend'
FPS = 30
PREFIX = 'AS_'
REQUIRED = ('frames', 'seconds', 'loop', 'source_action', 'source_seconds', 'src_fps', 'bones', 'mapped',
            'pelvis_scale', 'max_turn_deg_per_frame', 'aim_error_deg', 'leg_ik_deg', 'source')


def channelbag(act):
    """Blender 5.x slotted action -> channelbag of its first slot (falls back to action.fcurves)."""
    if hasattr(act, 'layers') and act.layers:
        strip = act.layers[0].strips[0]
        if hasattr(strip, 'channelbags') and strip.channelbags:
            return strip.channelbags[0]
    return act


def use_action(rig, act):
    ad = rig.animation_data or rig.animation_data_create()
    ad.action = act
    if act and hasattr(ad, 'action_slot') and getattr(act, 'slots', None) and len(act.slots):
        ad.action_slot = act.slots[0]


def main():
    info = json.loads((ANIM / 'clips.json').read_text())
    report, broken = {'clips': {}}, []
    files = sorted(p.name for p in ANIM.glob('AS_*.fbx'))
    wanted = sorted(PREFIX + k + '.fbx' for k in info)
    if files != wanted:
        broken.append('FBX files %s do not match clips.json %s' % (files, wanted))

    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene = bpy.context.scene
    rig = bpy.data.objects['Armature']
    target_bones = [b.name for b in rig.data.bones]
    target_parent = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
    target_set = set(target_bones)
    report['target_bones'] = len(target_bones)

    # evaluate every baked action once (frame 1 .. frames)
    baked = {}
    for name, c in info.items():
        act = bpy.data.actions.get(name)
        if act is None:
            broken.append('%s: action missing from Retarget.blend' % name)
            continue
        r = {'in_blend': True}
        f0, f1 = act.frame_range
        cb = channelbag(act)
        fcurves = list(cb.fcurves)
        rot_bones = sorted({fc.data_path.split('"')[1] for fc in fcurves
                            if fc.data_path.endswith('.rotation_quaternion') and '"' in fc.data_path})
        loc_bones = sorted({fc.data_path.split('"')[1] for fc in fcurves
                            if fc.data_path.endswith('.location') and '"' in fc.data_path})
        keys = sorted({len(fc.keyframe_points) for fc in fcurves})
        r['action_name'] = act.name
        r['frame_range'] = [round(f0, 2), round(f1, 2)]
        r['keys_per_curve'] = keys
        r['scalar_curves'] = len(fcurves)  # 53*4 rotation + 3 pelvis location = 215
        r['bones_rotation_keyed'] = len(rot_bones)
        r['location_bones'] = loc_bones
        r['frames_match'] = (int(round(f1 - f0)) + 1 == c['frames'])
        r['seconds_match'] = abs((f1 - f0) / FPS - c['seconds']) < 1e-3
        if not r['frames_match']:
            broken.append('%s: action frames %s != clips.json %s' % (name, [f0, f1], c['frames']))
        if not r['seconds_match']:
            broken.append('%s: action seconds %.4f != clips.json %.4f' % (name, (f1 - f0) / FPS, c['seconds']))
        if len(rot_bones) != 53 or len(loc_bones) != 1 or keys != [c['frames']]:
            broken.append('%s: key layout rot_bones=%d loc=%s keys=%s' % (name, len(rot_bones), loc_bones, keys))
        use_action(rig, act)
        seq = []
        for f in range(int(round(f0)), int(round(f1)) + 1):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            seq.append({b: (rig.matrix_world @ rig.pose.bones[b].head).copy() for b in target_bones})
        baked[name] = seq
        report['clips'][name] = r

    # per FBX: fresh import into the same scene, checks + round-trip
    for name, c in info.items():
        r = report['clips'].setdefault(name, {})
        fbx = ANIM / (PREFIX + name + '.fbx')
        if not fbx.exists():
            broken.append('%s: missing %s' % (name, fbx))
            continue
        missing_keys = [k for k in REQUIRED if k not in c]
        if missing_keys:
            broken.append('%s: clips.json lacks %s' % (name, missing_keys))
        r['clips_json'] = {k: c.get(k) for k in ('frames', 'seconds', 'loop', 'source_action', 'source_seconds',
                                                  'bones', 'mapped', 'pelvis_scale', 'aim_error_deg', 'leg_ik_deg',
                                                  'max_turn_deg_per_frame', 'source')}
        before = set(bpy.data.objects)
        before_acts = set(bpy.data.actions)
        bpy.ops.import_scene.fbx(filepath=str(fbx))
        new = [o for o in bpy.data.objects if o not in before]
        new_acts = [a for a in bpy.data.actions if a not in before_acts]
        arm = next((o for o in new if o.type == 'ARMATURE'), None)
        meshes = [o.name for o in new if o.type == 'MESH']
        if arm is None:
            broken.append('%s: FBX has no armature' % name)
            continue
        if meshes:
            broken.append('%s: FBX carries meshes %s' % (name, meshes))
        imp_bones = [b.name for b in arm.data.bones]
        imp_parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
        coverage = len([b for b in target_bones if b in set(imp_bones)])
        r['fbx_bones'] = len(imp_bones)
        r['fbx_coverage'] = '%d/%d' % (coverage, len(target_bones))
        r['fbx_extra_bones'] = sorted(set(imp_bones) - target_set)
        r['fbx_missing_bones'] = sorted(target_set - set(imp_bones))
        r['fbx_hierarchy_ok'] = all(imp_parent.get(b) == target_parent[b] for b in target_bones if b in imp_parent)
        if coverage != len(target_bones) or r['fbx_extra_bones'] or not r['fbx_hierarchy_ok']:
            broken.append('%s: FBX skeleton %d/%d hierarchy=%s' % (name, coverage, len(target_bones),
                                                                   r['fbx_hierarchy_ok']))
        if len(new_acts) != 1:
            broken.append('%s: FBX has %d actions' % (name, len(new_acts)))
        iact = new_acts[0] if new_acts else None
        if iact is not None:
            iad = arm.animation_data or arm.animation_data_create()
            iad.action = iact
            if hasattr(iad, 'action_slot') and getattr(iact, 'slots', None) and len(iact.slots):
                iad.action_slot = iact.slots[0]
            f0, f1 = iact.frame_range
            n = int(round(f1 - f0)) + 1
            icb = channelbag(iact)
            ifc = list(icb.fcurves)
            irot = sorted({fc.data_path.split('"')[1] for fc in ifc
                           if fc.data_path.endswith('.rotation_quaternion') and '"' in fc.data_path})
            iloc = sorted({fc.data_path.split('"')[1] for fc in ifc
                           if fc.data_path.endswith('.location') and '"' in fc.data_path})
            ikeys = sorted({len(fc.keyframe_points) for fc in ifc})
            # Blender's FBX importer keys location on every bone (constant zero for all but the pelvis)
            loc_moving = []
            for fc in ifc:
                if not (fc.data_path.endswith('.location') and '"' in fc.data_path):
                    continue
                bone = fc.data_path.split('"')[1]
                vals = [kp.co[1] for kp in fc.keyframe_points]
                if bone == 'pelvis':
                    if max(vals) - min(vals) > 1e-4:
                        loc_moving.append(bone)
                elif max(abs(v) for v in vals) > 1e-4:
                    loc_moving.append(bone)
            r['fbx_location_keys_moving'] = sorted(set(loc_moving))
            r['fbx_action'] = iact.name
            r['fbx_frame_range'] = [round(f0, 2), round(f1, 2)]
            r['fbx_frames'] = n
            r['fbx_seconds'] = round((f1 - f0) / FPS, 4)
            r['fbx_bones_rotation_keyed'] = len(irot)
            r['fbx_location_bones'] = iloc
            r['fbx_keys_per_curve'] = ikeys
            r['fbx_root_at_origin'] = bool(np.allclose(
                np.array([(arm.matrix_world @ arm.pose.bones['root'].head)[:] for _ in [0]]), 0, atol=1e-6))
            if n != c['frames']:
                broken.append('%s: FBX frames %d != clips.json %d' % (name, n, c['frames']))
            if abs(r['fbx_seconds'] - c['seconds']) > 1e-3:
                broken.append('%s: FBX seconds %.4f != clips.json %.4f' % (name, r['fbx_seconds'], c['seconds']))
            loc_moving = sorted(set(loc_moving))
            if len(irot) != 53 or 'pelvis' not in iloc or ikeys != [c['frames']] or loc_moving != ['pelvis']:
                broken.append('%s: FBX key layout rot_bones=%d loc=%d keys=%s moving_loc=%s' % (
                    name, len(irot), len(iloc), ikeys, loc_moving))
            # round-trip: imported armature pose vs baked action, frame by frame
            seq = baked.get(name)
            worst, worst_at, sums, count = 0.0, None, 0.0, 0
            root_shift = 0.0
            seam = 0.0
            first = last = None
            # root must stay at the origin the whole clip (in-place)
            root_at_origin = True
            for i in range(n):
                scene.frame_set(int(round(f0)) + i)
                bpy.context.view_layer.update()
                pts = {b: (arm.matrix_world @ arm.pose.bones[b].head).copy() for b in imp_bones if b in target_set}
                root_shift = max(root_shift, (arm.matrix_world @ arm.pose.bones['root'].head).length * 100.0)
                if (arm.matrix_world @ arm.pose.bones['root'].head).length > 1e-5:
                    root_at_origin = False
                if seq is not None and i < len(seq):
                    for b in target_bones:
                        if b not in pts:
                            continue
                        d = (pts[b] - seq[i][b]).length * 1000.0
                        sums += d * d
                        count += 1
                        if d > worst:
                            worst, worst_at = d, [b, i + 1]
                if i == 0:
                    first = pts
                last = pts
            r['roundtrip_max_mm'] = round(worst, 4)
            r['roundtrip_rms_mm'] = round(math.sqrt(sums / max(1, count)), 4)
            r['roundtrip_worst'] = worst_at
            r['roundtrip_compared_joints'] = count
            r['root_travel_cm'] = round(root_shift, 4)
            r['root_at_origin'] = root_at_origin
            if first and last:
                seam = max((first[b] - last[b]).length * 1000.0 for b in first)
                r['fbx_seam_mm'] = round(seam, 3) if c['loop'] else None
            if worst > 0.5:
                broken.append('%s: FBX round-trip error %.3f mm (%s)' % (name, worst, worst_at))
            if root_shift > 1e-4:
                broken.append('%s: root moves %.4f cm (not in place)' % (name, root_shift))
            if c['loop'] and seam > 5.0:
                broken.append('%s: loop seam %.2f mm' % (name, seam))
        # clean the imported armature and its action before the next clip
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        for a in new_acts:
            bpy.data.actions.remove(a)

    # floor / skin checks from dump (evaluated skin, cm in the Walkers units)
    dump = WORK / 'dump'
    for name, c in info.items():
        r = report['clips'].setdefault(name, {})
        p = dump / (name + '.npy')
        if not p.exists():
            r['dump'] = None
            broken.append('%s: no skin dump %s' % (name, p.name))
            continue
        v = np.load(p)
        r['dump_frames'] = int(len(v))
        r['lowest_vertex_cm'] = round(float(v[:, :, 2].min()), 2)
        r['highest_vertex_cm'] = round(float(v[:, :, 2].max()), 2)
        r['max_vertex_step_cm'] = round(float(np.linalg.norm(v[1:] - v[:-1], axis=2).max()), 2)
        r['skin_seam_cm'] = round(float(np.abs(v[-1] - v[0]).max()), 4)
        r['pelvis_rest_cm'] = None
        if len(v) != c['frames']:
            broken.append('%s: dump frames %d != clips.json %d' % (name, len(v), c['frames']))
        if r['lowest_vertex_cm'] < -1.5:
            broken.append('%s: under the floor by %.2f cm' % (name, -r['lowest_vertex_cm']))
        if c['loop'] and r['skin_seam_cm'] > 0.5:
            broken.append('%s: skin loop seam %.3f cm' % (name, r['skin_seam_cm']))

    report['ok'] = not broken
    report['broken'] = broken
    (WORK / 'validate.json').write_text(json.dumps(report, indent=1))
    for name, r in report['clips'].items():
        cj = r.get('clips_json', {})
        print('CHECK %-12s frames=%s/%s dur=%.4fs bones=%s rot=%s/%s keys=%s roundtrip=%.3fmm(rms %.3f) '
              'root=%.4fcm low=%.2fcm loopseam=%s' % (
                  name, r.get('frames_match'), r.get('fbx_frames'), cj.get('seconds', 0), r.get('fbx_coverage'),
                  r.get('fbx_bones_rotation_keyed'), r.get('fbx_bones', 0), r.get('fbx_keys_per_curve'),
                  r.get('roundtrip_max_mm', -1), r.get('roundtrip_rms_mm', -1), r.get('root_travel_cm', -1),
                  r.get('lowest_vertex_cm', 0), r.get('skin_seam_cm') if cj.get('loop') else '-'), flush=True)
    print('VALIDATE', 'OK' if not broken else 'BROKEN', flush=True)
    for b in broken:
        print('  ' + b, flush=True)
    return 0 if not broken else 1


if __name__ == '__main__':
    sys.exit(main())
