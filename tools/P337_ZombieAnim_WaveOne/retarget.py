"""Zombie animation retarget harness: a humanoid clip from another skeleton (UE5 Manny-named GLB/FBX, Mixamo FBX, or a
.blend with actions) onto the SlowWalker rig (SK_SlowWalker, 53 bones), baked as in-place AS_*.fbx clips in the same
format P321's crawler_motion.py exports. Blender 5.3 headless.

    $b = & tools\\blender.ps1
    python tools\\night\\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools/P337_ZombieAnim_WaveOne/retarget.py -- --source <file> --preset ual1
    ... --source <file> --clip Punch_Cross=AttackSwipe --clip Hit_Chest=HitFront
    ... --source <file> --list

What it does, per bone, by name/hierarchy (the bone map is printed and saved to work/gated/P337/map.json):
  * Rest poses differ (SlowWalker is an A-pose, the UAL rig is a T-pose; bone roll differs), so a plain world-space delta
    would fold the arms. Each bone instead transfers its posed direction in its parent's rest-aligned frame plus the twist
    about its own axis (see solve_pose). When both rigs share a rest pose this is exactly the world delta.
  * root stays at rest: clips are in place (travel is the C++ capsule's, as for the five walker clips).
  * pelvis translation is the source's pelvis displacement from its rest, scaled by target leg length / source leg length
    (one number: unit conversion cm/m and proportion together).
  * Target fcurves: rotation_quaternion on all 53 bones, location on pelvis, 30 fps, key per frame, no simplification.
  * Floor clamp: after baking, the pelvis is lifted (never lowered) per frame where the skinned mesh would go below z=0.
  * Feet/toes keep flat_foot's world delta through leg_ik (re-parenting their basis to the IK'd calf, not rotating them with it).
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[2]
TARGET_BLEND = ROOT / 'work/gated/slow_walkers/SlowWalker.blend'
OUT_DIR = ROOT / 'assets/zombies/anim'
WORK = ROOT / 'work/gated/P337'
FPS = 30
PREFIX = 'AS_'
TARGET_CLIPS = ('Idle', 'Roaming', 'Chasing', 'GettingUp', 'GettingUpSit')  # the five walker actions in SlowWalker.blend


# ------------------------------------------------------------------------------------------------ bone map
def normalize(name):
    """Case/prefix-free key: 'mixamorig:LeftForeArm' -> 'leftforearm', 'spine_01' -> 'spine01'."""
    n = name.split(':')[-1].split('|')[-1]
    return n.lower().replace('_', '').replace(' ', '').replace('-', '').replace('.', '')


# Target bone (normalised) -> source aliases (normalised). Manny names (already normalised) need no alias.
ALIASES = {
    'pelvis': ['hips', 'hip'],
    'spine_01': ['spine'],
    'spine_02': ['spine1', 'spine01'],
    'spine_03': ['spine2', 'chest', 'upperchest'],
    'neck_01': ['neck', 'neck1'],
    'clavicle_l': ['leftshoulder'], 'clavicle_r': ['rightshoulder'],
    'upperarm_l': ['leftarm'], 'upperarm_r': ['rightarm'],
    'lowerarm_l': ['leftforearm'], 'lowerarm_r': ['rightforearm'],
    'hand_l': ['lefthand'], 'hand_r': ['righthand'],
    'thigh_l': ['leftupleg'], 'thigh_r': ['rightupleg'],
    'calf_l': ['leftleg'], 'calf_r': ['rightleg'],
    'foot_l': ['leftfoot'], 'foot_r': ['rightfoot'],
    'ball_l': ['lefttoebase'], 'ball_r': ['righttoebase'],
}
for _s, _m in (('l', 'left'), ('r', 'right')):
    for _f in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for _j in (1, 2, 3):
            ALIASES['%s_%02d_%s' % (_f, _j, _s)] = ['%shand%s%d' % (_m, _f, _j)]

# Which child gives a bone its direction (target side; the source uses the mapped partner). Without one: tail - head.
PRIORITY = {
    'pelvis': ['spine_01'], 'spine_03': ['neck_01'],
    'hand_l': ['middle_01_l', 'index_01_l'], 'hand_r': ['middle_01_r', 'index_01_r'],
}
SKIP_SUFFIX = ('leaf', 'end', 'nub')
# The foot chain is transferred as a delta from rest, not as an absolute direction: both rigs' rest feet are flat on the
# floor, but the bone vectors differ (the UAL foot bone slopes 45 deg down, the SlowWalker boot's 20 deg), so the absolute
# direction would drive the boot's ball/toe under the floor. A delta keeps flat flat and copies plantar/dorsiflexion.
DELTA_BONES = ('foot_l', 'foot_r', 'ball_l', 'ball_r')
REACH_SLACK = 0.9998      # leg IK: never fully lock the knee (a locked knee flips its bend axis)
ANKLE_FOLLOW = True       # leg IK: the ankle follows the source's ankle (scaled), so planted feet stay on the floor
FLOOR_CLAMP = True        # after baking, lift the pelvis (never lower) wherever the skinned mesh would go under z=0
FLOOR_TOL_CM = 0.05       # penetration below this is left alone (numerical noise)


def _skipped(key):
    return key.endswith(SKIP_SUFFIX)


def build_mapping(src_names, tgt_names):
    """{target_bone: source_bone}. Manny names (exact normalised match) first, then the Mixamo aliases."""
    tgt_by_key = {normalize(t): t for t in tgt_names}
    alias_to_tgt = {}
    for tb in tgt_names:
        for a in ALIASES.get(normalize(tb), []):
            alias_to_tgt.setdefault(a, tb)
    src_by_key = {}
    for s in src_names:
        k = normalize(s)
        if not _skipped(k):
            src_by_key.setdefault(k, s)
    mapping, taken = {}, set()
    for k, s in src_by_key.items():
        tb = tgt_by_key.get(k) or alias_to_tgt.get(k)
        if tb and tb not in taken:
            mapping[tb] = s
            taken.add(tb)
    return mapping


# ------------------------------------------------------------------------------------------------ rig snapshots
def _depth(b):
    d = 0
    while b.parent:
        b = b.parent
        d += 1
    return d


def rest_snapshot(arm):
    """World rest rotation, head and tail per bone, plus the hierarchy, parents first."""
    mw = arm.matrix_world
    bones = arm.data.bones
    order = sorted([b.name for b in bones], key=lambda n: (_depth(bones[n]), n))
    rest_q, head, tail, parent = {}, {}, {}, {}
    for n in order:
        b = bones[n]
        rest_q[n] = (mw @ b.matrix_local).to_quaternion()
        head[n] = mw @ b.head_local
        tail[n] = mw @ b.tail_local
        parent[n] = b.parent.name if b.parent else None
    return dict(order=order, rest_q=rest_q, head=head, tail=tail, parent=parent)


def direction_refs(target_order, parent, mapping, trest, srest):
    """Per mapped target bone: its rest direction (unit) in both rigs, from the same anatomical child.
    Returns ({tb: dir_t}, {tb: dir_s}, {tb: reference child or None})."""
    children = {b: [] for b in target_order}
    for b in target_order:
        p = parent.get(b)
        if p:
            children[p].append(b)
    dir_t, dir_s, ref = {}, {}, {}
    for tb in target_order:
        if tb not in mapping:
            continue
        sb = mapping[tb]
        kids = children.get(tb, [])
        pick = next((c for c in PRIORITY.get(tb, []) if c in kids), None)
        if pick is None and kids:
            pick = sorted(kids)[0]
        if pick is not None and pick in mapping:
            vt = trest['head'][pick] - trest['head'][tb]
            vs = srest['head'][mapping[pick]] - srest['head'][sb]
        else:
            pick = None
            vt = trest['tail'][tb] - trest['head'][tb]
            vs = srest['tail'][sb] - srest['head'][sb]
            if vs.length < 1e-7:  # a leaf with no tail: use its own head-to-parent axis
                vs = srest['head'][sb] - srest['head'][srest['parent'][sb]]
        if vt.length < 1e-7:
            vt = trest['head'][tb] - trest['head'][trest['parent'][tb]]
        if vs.length < 1e-7:
            vs = srest['head'][sb] - srest['head'][srest['parent'][sb]]
        dir_t[tb] = vt.normalized()
        dir_s[tb] = vs.normalized()
        ref[tb] = pick
    return dir_t, dir_s, ref


def leg_length(rest, mapping, leg='l'):
    """Rest length hip joint -> ankle of one leg, in the rig's own world units."""
    a, b = mapping['thigh_' + leg], mapping['foot_' + leg]
    return (rest['head'][a] - rest['head'][b]).length


# ------------------------------------------------------------------------------------------------ source import
def import_source(path):
    """Import a .glb/.gltf/.fbx/.blend as the source; returns its armature object. Scene fps must be 30 first.
    The source's meshes are dropped: only its bones are needed here."""
    path = Path(path)
    before = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)
    ext = path.suffix.lower()
    if ext in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == '.fbx':
        bpy.ops.import_scene.fbx(filepath=str(path), automatic_bone_orientation=True, ignore_leaf_bones=False,
                                 use_anim=True, anim_offset=0.0)
    elif ext == '.blend':
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            dst.objects = list(src.objects)
        for o in dst.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
    else:
        raise SystemExit('unsupported source %s (glb, gltf, fbx, blend)' % ext)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next((o for o in new if o.type == 'ARMATURE'), None)
    if arm is None:
        raise SystemExit('no armature in %s' % path)
    for o in new:
        if o.type == 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)
    acts = [a for a in bpy.data.actions if a not in before_actions]
    return arm, acts


def use_action(arm, act):
    ad = arm.animation_data or arm.animation_data_create()
    for t in ad.nla_tracks:
        t.mute = True
    ad.action = act
    if hasattr(ad, 'action_slot') and getattr(act, 'slots', None) and len(act.slots):
        try:
            ad.action_slot = act.slots[0]
        except Exception as e:  # noqa: BLE001
            print('STATUS slot assign failed:', e, flush=True)


# ------------------------------------------------------------------------------------------------ the retarget
IDENT = Quaternion((1.0, 0.0, 0.0, 0.0))


def source_pose(arm, sin):
    """World pose rotation and head position of every source bone at the current frame, and the world deltas."""
    mw = arm.matrix_world
    pbs = arm.pose.bones
    q, h = {}, {}
    for n in sin['order']:
        m = mw @ pbs[n].matrix
        q[n] = m.to_quaternion()
        h[n] = m.translation
    sin['D'] = {n: q[n] @ sin['rest_q'][n].inverted() for n in sin['order']}
    return q, h


def solve_pose(tin, sin, mapping, tdir, sdir, prev=None):
    """One frame. Returns ({target bone: matrix_basis rotation}, {target bone: world delta quaternion}).
    World delta D(b) = P(b) R(b)^-1 (posed world rotation times rest world rotation inverse), so the posed world
    direction of the bone is D(b) @ rest_direction.
      * root: identity (in place; the source root's motion is dropped).
      * every other bone: its posed WORLD direction becomes the source's posed world direction, and the source's twist
        about the bone's own axis is copied:  D_t = twist_s @ swing_t @ D_t(parent), where swing_t turns the direction the
        parent carries (D_t(parent) @ rest_dir_t) onto the source's world direction, and twist_s (about that direction)
        is the source's residual. Rest poses may differ (T vs A, bone roll): only directions and twist cross over.
        Validated: with both rigs in the same rest pose this reduces to D_t = D_s exactly.
      * DELTA_BONES (feet, toes): D_t = D_t(parent) @ D_t(parent)^-1-style rest delta of the source, so "flat on the
        floor" stays flat whatever each rig's foot bone vector is.
    prev: the previous frame's basis quaternions (keeps quaternion signs continuous)."""
    t_par, s_par, Ds = tin['parent'], sin['parent'], sin['D']
    G = Ds.get(mapping.get('root'), IDENT).inverted()  # root-removed source deltas
    Dt, basis = {}, {}
    for tb in tin['order']:
        if tb not in mapping:
            Dt[tb] = IDENT      # unmapped target bones stay at rest
            continue
        sb = mapping[tb]
        par = t_par.get(tb)
        Dt_par = Dt.get(par, IDENT) if par else IDENT
        spat = s_par.get(sb)
        Ds_par = G @ Ds[spat] if spat else IDENT
        if tb == 'root':
            Dt[tb] = IDENT
        else:
            Ds_b = G @ Ds[sb]
            w = Ds_b @ sdir[tb]                             # the source's posed world direction for this bone
            if tb in DELTA_BONES:
                # pitch only (about the lateral axis): each rig keeps its own foot turn-out, the source's toe-up/down copies
                Dt[tb] = flat_foot(Dt_par, tdir[tb], sdir[tb], w)
            else:
                swing_s = (Ds_par @ sdir[tb]).rotation_difference(w)
                twist_s = Ds_b @ Ds_par.inverted() @ swing_s.inverted()   # rotation about w: the source's axial twist
                swing_t = (Dt_par @ tdir[tb]).rotation_difference(w)
                Dt[tb] = twist_s @ swing_t @ Dt_par
        q = tin['rest_q'][tb].inverted() @ Dt_par.inverted() @ Dt[tb] @ tin['rest_q'][tb]
        if prev is not None and tb in prev:
            q.make_compatible(prev[tb])
        basis[tb] = q
    return basis, Dt


def flat_foot(Dt_par, tdir, sdir, w):
    """Foot/toe delta: yaw with the leg the foot hangs from (the carried rest direction's heading), sole kept level
    (no roll: the boot's heel edge would dip under the floor), pitch = the source's posed elevation for that bone."""
    c = Dt_par @ tdir
    yaw = math.atan2(c.x, -c.y)
    a = math.asin(max(-1.0, min(1.0, sdir.z)))
    b = math.asin(max(-1.0, min(1.0, w.z)))
    return Quaternion((0.0, 0.0, 1.0), yaw) @ Quaternion((1.0, 0.0, 0.0), a - b)


def frame_axes(a, n):
    """Orthonormal frame (aim, hinge normal, cross): same as crawler_motion.frame()."""
    a = a.normalized()
    n = (n - a * n.dot(a)).normalized()
    return Matrix((a, n, a.cross(n))).transposed()


def remap(a0, n0, a1, n1):
    """Rotation taking the frame (a0, n0) onto (a1, n1): aims a bone and keeps its hinge axis."""
    return (frame_axes(a1, n1) @ frame_axes(a0, n0).transposed()).to_quaternion()


def leg_ik(tin, sin, mapping, k, Dt, basis, h, pelvis_head, prev=None):
    """Two-bone leg IK per side. The ankle goes where the source's ankle is, scaled by k about the rest ankles (the
    rotation pass put it off by the thigh/calf length split: 5-10 cm under the floor on a bent-knee stance). The knee
    keeps the direction the rotation pass gave it (a natural forward bend), thigh/calf are remapped by frame axes as in
    crawler_motion.limb, and the foot and toes keep their world orientation (their deltas are re-parented)."""
    rh, rq, par = tin['head'], tin['rest_q'], tin['parent']
    for s in ('l', 'r'):
        th, ca, fo, ba = 'thigh_' + s, 'calf_' + s, 'foot_' + s, 'ball_' + s
        if any(b not in mapping or b not in Dt for b in (th, ca, fo, ba)):
            continue
        H = pelvis_head + Dt['pelvis'] @ (rh[th] - rh['pelvis'])
        pass_ankle = H + Dt[th] @ (rh[ca] - rh[th]) + Dt[ca] @ (rh[fo] - rh[ca])
        A = Vector((pass_ankle.x, pass_ankle.y, rh[fo].z + k * (h[mapping[fo]].z - sin['head'][mapping[fo]].z)))
        L1 = (rh[ca] - rh[th]).length
        L2 = (rh[fo] - rh[ca]).length
        v = A - H
        dist = v.length
        if dist < 1e-6:
            continue
        d = min(dist, (L1 + L2) * REACH_SLACK)
        d = max(d, abs(L1 - L2) + 1e-3)
        axis = v.normalized()
        K0 = H + Dt[th] @ (rh[ca] - rh[th])            # the knee the rotation pass gave this leg
        pole = K0 - H
        pole = pole - axis * pole.dot(axis)
        if pole.length < 1e-4:
            pole = Dt['pelvis'] @ Vector((0, -1, 0))
            pole = pole - axis * pole.dot(axis)
        pole.normalize()
        u = (L1 * L1 + d * d - L2 * L2) / (2 * d)
        knee = H + axis * u + pole * math.sqrt(max(0.0, L1 * L1 - u * u))
        stop = H + axis * d
        u0, l0 = rh[ca] - rh[th], rh[fo] - rh[ca]
        n0 = u0.cross(l0)
        n1 = (knee - H).cross(stop - knee)
        old = dict(Dt)
        Dt[th] = remap(u0, n0, knee - H, n1)
        Dt[ca] = remap(l0, n0, stop - knee, n1)
        Dt[fo] = old[fo]  # keep the foot's world orientation (flat_foot); the basis below absorbs the new calf
        Dt[ba] = old[fo] @ (old[fo].inverted() @ old[ba])
        for b in (th, ca, fo, ba):
            p = par[b]
            q = rq[b].inverted() @ Dt[p].inverted() @ Dt[b] @ rq[b]
            if prev is not None and b in prev:
                q.make_compatible(prev[b])
            basis[b] = q
    return basis, Dt


def turn_deg(a, b):
    return math.degrees(2 * math.acos(min(1.0, abs(a.dot(b)))))


def bake_clip(target, tin, src, sin, mapping, tdir, sdir, k, act, out_name, loop, out_dir, export=True, report=None):
    """Bake one source action (already evaluated via `act`) onto the target rig; writes AS_<out_name>.fbx.
    Returns the new target action and its metadata."""
    use_action(src, act)
    scene = bpy.context.scene
    f0, f1 = act.frame_range
    src_fps = scene.render.fps / scene.render.fps_base
    seconds = (f1 - f0) / src_fps
    count = max(1, int(round(seconds * FPS)))
    frames = count + 1
    target.animation_data_create()
    target.animation_data.action = None
    for pb in target.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    out_act = bpy.data.actions.new(out_name)
    out_act.use_fake_user = True
    target.animation_data.action = out_act
    scene.frame_start, scene.frame_end = 1, frames
    prev, last_dt = {}, None
    pel_s, pel_t = mapping['pelvis'], 'pelvis'
    pelvis_rest_s, pelvis_rest_t = sin['head'][pel_s], tin['head'][pel_t]
    worst_turn, worst_bone = 0.0, ''
    dir_err, ik_err = 0.0, 0.0
    leg_bones = ('thigh_l', 'calf_l', 'thigh_r', 'calf_r')
    for i in range(frames):
        sf = f0 + (i / FPS) * src_fps
        fi = int(math.floor(sf + 1e-9))
        scene.frame_set(fi, subframe=min(1.0, max(0.0, sf - fi)))
        bpy.context.view_layer.update()
        q, h = source_pose(src, sin)
        basis, Dt = solve_pose(tin, sin, mapping, tdir, sdir, prev)
        delta = (h[pel_s] - pelvis_rest_s) * k
        pelvis_head = pelvis_rest_t + delta
        if ANKLE_FOLLOW:
            basis, Dt = leg_ik(tin, sin, mapping, k, Dt, basis, h, pelvis_head, prev)
        # validation: target posed bone direction vs the source's posed direction (root-removed), in degrees
        root_m = mapping.get('root')
        Ds_use = {k2: (sin['D'][root_m].inverted() @ v if root_m else v) for k2, v in sin['D'].items()}
        for tb in mapping:
            if tb == 'root' or tb in DELTA_BONES:
                continue
            a = (Dt[tb] @ tdir[tb]).normalized()
            b = (Ds_use[mapping[tb]] @ sdir[tb]).normalized()
            ang = math.degrees(math.acos(max(-1.0, min(1.0, a.dot(b)))))
            if tb in leg_bones:
                ik_err = max(ik_err, ang)
            else:
                dir_err = max(dir_err, ang)
        if last_dt is not None:
            for tb in Dt:
                par = tin['parent'].get(tb)
                c = Dt.get(par, IDENT).inverted() @ Dt[tb]
                p = last_dt.get(par, IDENT).inverted() @ last_dt[tb]
                d = turn_deg(p, c)
                if d > worst_turn:
                    worst_turn, worst_bone = d, tb
        last_dt = Dt
        for tb in tin['order']:
            if tb not in basis:
                continue
            pb = target.pose.bones[tb]
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = basis[tb]
            pb.keyframe_insert('rotation_quaternion', frame=i + 1, group=tb)
        prev = basis
        pb = target.pose.bones[pel_t]
        pb.location = tin['rest_q'][pel_t].inverted() @ delta
        pb.keyframe_insert('location', frame=i + 1, group=pel_t)
    floor_lift_max = 0.0
    mesh = next((o for o in bpy.context.scene.objects if o.type == 'MESH'), None)
    if FLOOR_CLAMP and mesh is not None:
        graph = bpy.context.evaluated_depsgraph_get()
        mw = mesh.matrix_world
        nv = len(mesh.data.vertices)
        lifts = []
        for i in range(frames):
            scene.frame_set(i + 1)
            bpy.context.view_layer.update()
            ev = mesh.evaluated_get(graph)
            arr = np.empty(nv * 3, 'f')
            ev.data.vertices.foreach_get('co', arr)
            arr = arr.reshape(-1, 3)
            z = arr[:, 0] * mw[2][0] + arr[:, 1] * mw[2][1] + arr[:, 2] * mw[2][2] + mw[2][3]
            zmin = float(z.min())
            lifts.append(-zmin if zmin < -FLOOR_TOL_CM else 0.0)
        floor_lift_max = max(lifts) if lifts else 0.0
        if floor_lift_max > 0:
            inv = tin['rest_q'][pel_t].inverted()
            for i, lift in enumerate(lifts):
                if lift <= 0:
                    continue
                scene.frame_set(i + 1)
                bpy.context.view_layer.update()
                pb = target.pose.bones[pel_t]
                pb.location = pb.location + inv @ Vector((0.0, 0.0, lift))
                pb.keyframe_insert('location', frame=i + 1, group=pel_t)
    meta = dict(frames=frames, seconds=round(count / FPS, 4), loop=bool(loop), source_action=act.name,
                source_seconds=round(seconds, 4), src_fps=src_fps, bones=len(tin['order']), mapped=len(mapping),
                pelvis_scale=round(k, 4), max_turn_deg_per_frame=[round(worst_turn, 2), worst_bone],
                aim_error_deg=round(dir_err, 3), leg_ik_deg=round(ik_err, 2),
                floor_lift_max_cm=round(floor_lift_max, 2))
    scene.frame_set(1)
    if export:
        out_dir.mkdir(parents=True, exist_ok=True)
        export_fbx(target, out_dir / (PREFIX + out_name + '.fbx'))
    if report is not None:
        report[out_name] = meta
    print('BAKED %-14s <- %-22s frames=%d seconds=%.3f loop=%s turn=%.2f (%s) aim_err=%.3f leg_ik=%.2f' % (
        out_name, act.name, frames, count / FPS, loop, worst_turn, worst_bone, dir_err, ik_err), flush=True)
    return out_act, meta


def export_fbx(rig, path):
    """Exactly P321 crawler_motion.py's export: armature only, 30 fps, no simplification, FBX scale units."""
    for o in bpy.context.scene.objects:
        o.select_set(o == rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'ARMATURE'}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_simplify_factor=0., use_armature_deform_only=True, axis_forward='-Z', axis_up='Y',
                             apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', path_mode='STRIP')


# ------------------------------------------------------------------------------------------------ presets
# Quaternius Universal Animation Library (CC0 1.0), UAL1_Standard.glb (Unreal-Godot folder, root motion off).
# out name -> (source action, loop)
PRESETS = {
    'ual1': {
        'AttackSwipe': ('Punch_Cross', False),
        'AttackJab': ('Punch_Jab', False),
        'AttackLunge': ('Spell_Simple_Shoot', False),
        'HitFront': ('Hit_Chest', False),
        'HitHead': ('Hit_Head', False),
        'Death': ('Death01', False),
        'GetUp': ('Sitting_Exit', False),
        'Notice': ('Idle_Talking_Loop', True),
    },
}


# ------------------------------------------------------------------------------------------------ CLI
def open_target(blend=None):
    bpy.ops.wm.open_mainfile(filepath=str(Path(blend or TARGET_BLEND)))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    rig = bpy.data.objects['Armature']
    if rig.type != 'ARMATURE':
        raise SystemExit('target Armature is not an armature')
    scene.frame_set(1)
    return rig


def list_source(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    arm, acts = import_source(path)
    print('SOURCE %s' % path)
    print('SOURCE armature=%s bones=%d scale=%s' % (arm.name, len(arm.data.bones), tuple(round(v, 4) for v in arm.scale)))
    for b in arm.data.bones:
        print('  SBONE %-24s parent=%s' % (b.name, b.parent.name if b.parent else '-'))
    for a in sorted(acts, key=lambda a: a.name):
        r = a.frame_range
        print('  SACT %-26s frames=%.1f..%.1f (%.2f s)' % (a.name, r[0], r[1], (r[1] - r[0]) / FPS))


def main(argv):
    args = argv[argv.index('--') + 1:] if '--' in argv else argv[1:]
    opts = {'source': None, 'preset': 'ual1', 'clip': [], 'outdir': str(OUT_DIR), 'blend': None,
            'save': str(WORK / 'Retarget.blend'), 'list': False, 'no-export': False}
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--list':
            opts['list'] = True
        elif a == '--no-export':
            opts['no-export'] = True
        elif a.startswith('--'):
            key = a[2:]
            if key not in opts:
                raise SystemExit('unknown option ' + a)
            if key == 'clip':
                opts['clip'].append(args[i + 1])
            else:
                opts[key] = args[i + 1]
            i += 1
        i += 1
    if not opts['source']:
        raise SystemExit(__doc__)
    source = Path(opts['source'])
    if not source.is_absolute():
        source = ROOT / source
    if opts['list']:
        list_source(source)
        return 0

    WORK.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    target = open_target(opts['blend'])
    tin = rest_snapshot(target)
    src, src_acts = import_source(source)
    sin = rest_snapshot(src)
    by_name = {a.name: a for a in src_acts}
    mapping = build_mapping([b.name for b in src.data.bones], tin['order'])
    missing = [b for b in tin['order'] if b not in mapping]
    tdir, sdir, ref = direction_refs(tin['order'], tin['parent'], mapping, tin, sin)
    k = leg_length(tin, {x: x for x in tin['order']}) / max(1e-9, leg_length(sin, mapping))
    print('MAP %d/%d target bones; missing=%s; pelvis scale=%.4f; source=%s' % (
        len(mapping), len(tin['order']), missing, k, src.name), flush=True)

    jobs = {}
    if opts['clip']:
        for c in opts['clip']:
            for part in c.split(','):
                bits = part.split(':')
                s, o = bits[0].split('=')
                jobs[o] = (s, len(bits) > 1 and bits[1] == 'loop')
    else:
        jobs = dict(PRESETS[opts['preset']])

    out_dir = Path(opts['outdir'])
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    report, made = {}, []
    for out_name, (src_act, loop) in jobs.items():
        if src_act not in by_name:
            raise SystemExit('source action %r not found; have: %s' % (src_act, ', '.join(sorted(by_name))))
        act, meta = bake_clip(target, tin, src, sin, mapping, tdir, sdir, k, by_name[src_act], out_name, loop, out_dir,
                              export=not opts['no-export'], report=report)
        made.append(act)
        for nm, mt in report.items():
            mt['source'] = source.name
    meta_path = out_dir / 'clips.json'
    if meta_path.exists():
        try:
            merged = json.loads(meta_path.read_text())
        except Exception:  # noqa: BLE001
            merged = {}
        merged.update(report)
        report = merged
    meta_path.write_text(json.dumps(report, indent=1))
    (WORK / 'map.json').write_text(json.dumps(dict(
        target_bones=tin['order'], mapped=mapping, missing=missing, direction_ref={a: b for a, b in ref.items()},
        pelvis_scale=k, source=str(source), target=target.name), indent=1))
    if opts['save']:
        for o in list(bpy.data.objects):
            if o.type == 'ARMATURE' and o != target:
                bpy.data.objects.remove(o, do_unlink=True)
        for a in list(bpy.data.actions):
            if a not in made and a.name not in TARGET_CLIPS:
                bpy.data.actions.remove(a)
        if made:
            target.animation_data.action = made[-1]
        scene = bpy.context.scene
        scene.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(opts['save'])))
    print('RETARGET COMPLETE %d clips in %.1fs -> %s' % (len(report), time.time() - t0, out_dir), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
