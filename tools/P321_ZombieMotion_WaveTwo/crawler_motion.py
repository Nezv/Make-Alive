"""Crawler clips: a big-cat quadruped set on the SlowWalker rig, authored procedurally. Blender 5.3.

Source and licence: every pose here is computed by this script (no captured or downloaded motion). The gait timing
follows public-domain big-cat reference (Eadweard Muybridge, "Animal Locomotion", 1887, lion and tiger plates) and
textbook gallop biomechanics (rotary gallop footfalls, spine flexion in the gathered phase, ground-speed matching).

Bone mapping, human rig to quadruped: clavicle = scapula, upperarm = humerus, lowerarm = forearm (elbow points back
like a cat's), hand = forepaw (palm raised, fingers clawed on the ground: digitigrade), thigh/calf as they are (knee =
stifle, forward), foot = metatarsus with the heel high (hock), ball = toes flat on the ground. The spine (pelvis,
spine_01-03) carries flexion and extension; neck_01 absorbs the body's bob so the head stays level and steady.

Blender space: forward -Y, the character's left +X, up +Z, centimetres, 30 fps. result[b] is the bone's delta rotation
in armature space (posed = result @ rest), as in tools/P321_ZombieMotion_WaveOne/motion.py.
Run: python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python <this file>
"""
import bpy, json
from mathutils import Vector as V, Quaternion as Q, Matrix
from math import pi, sin, cos, radians, degrees, sqrt, asin, atan2
from pathlib import Path
root = Path(__file__).resolve().parents[2]
out = root / 'work/gated/crawler_motion'
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(root / 'work/gated/slow_walkers/SlowWalker.blend'))
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
rig = bpy.data.objects['Armature']
mesh = next(o for o in scene.objects if o.type == 'MESH')
bones = rig.data.bones
base = {b.name: b.matrix_local.to_quaternion() for b in bones}
rest = {b.name: b.head_local.copy() for b in bones}
tail = {b.name: b.tail_local.copy() for b in bones}
UP, FWD = V((0, 0, 1)), V((0, -1, 0))
SIDES = (('l', 1), ('r', -1))  # +X is the character's left
FINGERS = ('index', 'middle', 'ring', 'pinky')

# The biped's chase pose, frame 1: the start of the drop (a walker that lost a leg).
rig.animation_data.action = bpy.data.actions['Chasing']
scene.frame_set(1)
biped = {p.name: (p.matrix.to_quaternion() @ base[p.name].inverted()) for p in rig.pose.bones}
biped_center = rig.pose.bones['pelvis'].matrix.translation.copy()
rig.animation_data_clear()
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
for p in rig.pose.bones:
    p.matrix_basis = Matrix.Identity(4)


def rot(x=0, y=0, z=0):
    """World-axis rotation in degrees: pitch about X first (+ = nose down), then roll about Y, then yaw about Z."""
    return Q((0, 0, 1), radians(z)) @ Q((0, 1, 0), radians(y)) @ Q((1, 0, 0), radians(x))


def frame(a, n):
    a = a.normalized()
    n = (n - a * n.dot(a)).normalized()
    return Matrix((a, n, a.cross(n))).transposed()


def remap(a0, n0, a1, n1):
    """The rotation that takes the frame (a0, n0) onto (a1, n1): aims a bone and keeps its hinge axis."""
    return (frame(a1, n1) @ frame(a0, n0).transposed()).to_quaternion()


def ease(t):
    t = min(1., max(0., t))
    return t * t * (3 - 2 * t)


def clamp(x, a, b):
    return min(b, max(a, x))


def pos(b):
    """Posed head of a bone, from the rotations already in `result`."""
    if b not in P:
        parent = bones[b].parent
        if parent is None:
            P[b] = rest[b].copy()
        elif b == 'pelvis':
            P[b] = center.copy()
        else:
            P[b] = pos(parent.name) + result[parent.name] @ (rest[b] - rest[parent.name])
    return P[b]


def limb(upper, lower, end, start, target, pole, slack=.985):
    """Two-bone solve that keeps the joint a hinge: both bones turn by frame maps that share one bend axis."""
    a = (rest[lower] - rest[upper]).length
    b = (rest[end] - rest[lower]).length
    delta = target - start
    d = clamp(delta.length, abs(a - b) + 1, (a + b) * slack)
    axis = delta.normalized()
    pole = (pole - axis * pole.dot(axis)).normalized()
    u = (a * a + d * d - b * b) / (2 * d)
    joint = start + axis * u + pole * sqrt(max(0., a * a - u * u))
    stop = start + axis * d
    u0, l0 = rest[lower] - rest[upper], rest[end] - rest[lower]
    n0 = u0.cross(l0)
    n1 = (joint - start).cross(stop - joint)
    result[upper] = remap(u0, n0, joint - start, n1)
    result[lower] = remap(l0, n0, stop - joint, n1)
    stats.append((upper, delta.length / (a + b)))
    return joint, stop


def heading(deg):
    """A horizontal direction, `deg` degrees from straight ahead towards the character's left."""
    return V((sin(radians(deg)), -cos(radians(deg)), 0))


def pitched(h, deg):
    """Direction along heading h, `deg` degrees below the horizontal."""
    return h * cos(radians(deg)) - UP * sin(radians(deg))


hand_dir0 = {s: tail['hand_' + s] - rest['hand_' + s] for s, _ in SIDES}
across0 = {s: (rest['index_01_' + s] - rest['pinky_01_' + s]).normalized() for s, _ in SIDES}
flat = lambda v: V((v.x, v.y, 0)).normalized()
foot0 = {s: (tail['foot_' + s] - rest['foot_' + s], UP.cross(flat(tail['foot_' + s] - rest['foot_' + s]))) for s, _ in SIDES}
ball0 = {s: (tail['ball_' + s] - rest['ball_' + s], UP.cross(flat(tail['ball_' + s] - rest['ball_' + s]))) for s, _ in SIDES}
neck0 = rest['head'] - rest['neck_01']
neck_elev = atan2(neck0.z, -neck0.y)
MIDX = (rest['thigh_l'].x + rest['thigh_r'].x) / 2


ARM = {s: ['lowerarm_' + s, 'hand_' + s] + ['%s_%02d_%s' % (n, j, s) for n in FINGERS + ('thumb',) for j in (1, 2, 3)] for s, _ in SIDES}
# Lowest fingertip bone end, cm above the floor, that puts its pad on the floor (measured on the skin: the right hand's
# pads sit higher over their bones than the left's).
TIP_Z = {'l': -0.4, 'r': -0.45}
TW_PREV, LAST_TWIST = {}, {}


def claw(psi):
    """The claw curl that keeps the fingers flat on the floor whatever the palm's pitch (the knuckles absorb it: a paw
    rolling over its fingers does not drag them)."""
    return (CLAW[0] - (psi - 38), CLAW[1], CLAW[2])


def foreleg(s, k, F, yaw, lifted):
    """Solve one foreleg for knuckle mark F['K'] raised by `lifted`; returns the lowest fingertip bone end."""
    for b in ARM[s]:
        P.pop(b, None)
    h = heading(F.get('turn', 0) * k + yaw)
    hd = pitched(h, F['psi'])
    wrist = V(F['K']) + UP * lifted - hand_dir0[s].length * hd
    limb('upperarm_' + s, 'lowerarm_' + s, 'hand_' + s, pos('upperarm_' + s), wrist, V((k * F.get('out', .3), 1, F.get('up', .15))))
    across = -k * UP.cross(h)
    across = (across * cos(radians(F.get('tilt', 0))) + UP * k * sin(radians(F.get('tilt', 0))))
    hand = remap(hand_dir0[s], across0[s], hd, across)
    low = result['lowerarm_' + s]
    f = (low @ (rest['hand_' + s] - rest['lowerarm_' + s])).normalized()
    rel = hand @ low.inverted()
    if rel.w < 0:
        rel.negate()
    twist = Q((rel.w, *(f * V(rel[1:]).dot(f))))
    twist.normalize()
    angle = 2 * atan2(V(twist[1:]).dot(f), twist.w)
    if s in TW_PREV:  # the same turn as the frame before, not its other way round (no flip past 180)
        angle += 2 * pi * round((TW_PREV[s] - angle) / (2 * pi))
    LAST_TWIST[s] = angle
    result['lowerarm_' + s] = Q(f, angle * TWIST_SHARE[s]) @ low
    result['hand_' + s] = hand
    axis = -k * across0[s]
    tips = []
    for name, curl in [(n, F['curl']) for n in FINGERS] + [('thumb', F.get('thumb', (-25, 0, 0)))]:
        total = 0
        for j, c in enumerate(curl, 1):
            total += c
            result['%s_%02d_%s' % (name, j, s)] = hand @ Q(axis, radians(total))
        b = '%s_03_%s' % (name, s)
        tips.append((pos(b) + result[b] @ (tail[b] - rest[b])).z)
    if lifted == 0:
        stats.append(('twist_' + s, degrees(angle)))
    return min(tips)


def build(S):
    """Pose the rig from a spec: centre, torso angles, head height, scapulae, paws. Fills result and center."""
    global result, P, center
    result, P = {'root': Q()}, {}
    center = V(S['c'])
    pitch, flex, roll, yaw, bend = S['pitch'], S['flex'], S.get('roll', 0), S.get('yaw', 0), S.get('bend', 0)
    for b, wf, wb, w in zip(('pelvis', 'spine_01', 'spine_02', 'spine_03'), (-1.5, -.5, .5, 1.5), (-1, -.3, .3, 1), (.45, .65, .85, 1)):
        result[b] = rot(pitch + wf * flex + (S['tilt'] if b == 'pelvis' else 0), roll * w, yaw * w + wb * bend)
    # Neck: lifts or drops the head to its height; the head itself keeps its own (level) orientation.
    nb = pos('neck_01')
    th = degrees(neck_elev - asin(clamp((S['head_z'] - nb.z) / neck0.length, -.97, .97)))
    hy = S.get('head_yaw', 0)
    result['neck_01'] = rot(th, roll * .5, yaw + bend + hy * .55)
    result['head'] = rot(S.get('head_pitch', 0), S.get('head_roll', 0), yaw * .5 + hy)
    for s, k in SIDES:
        lift, swing = S['clav'][s]
        result['clavicle_' + s] = rot(0, -k * lift, -k * swing) @ result['spine_03']
        # Foreleg: knuckles (hand tail) on their mark, the hand pitched, the elbow back. Then the paw is lifted until no
        # fingertip is below the floor (TIP_Z: the bone ends sit that far inside the pads), and solved again.
        # A paw on its floor mark (K at KZ) is snapped so its lowest fingertip sits on the floor; a paw in the air is only
        # kept above it.
        F = S['fore'][s]
        grounded = F['K'][2] <= KZ + .05
        lifted = 0.
        for attempt in range(4):
            low_tip = foreleg(s, k, F, yaw, lifted)
            if abs(low_tip - TIP_Z[s]) < .05 or (not grounded and low_tip >= TIP_Z[s]):
                break
            lifted += TIP_Z[s] - low_tip
        TW_PREV[s] = LAST_TWIST[s]
        # Hind leg: toes on their mark, the heel up, the knee forward and out.
        H = S['hind'][s]
        h = heading(H.get('turn', 8) * k + yaw)
        fd = pitched(h, H['phi'])
        ankle = V(H['B']) - foot0[s][0].length * fd
        limb('thigh_' + s, 'calf_' + s, 'foot_' + s, pos('thigh_' + s), ankle, V((k * H.get('out', .5), -1, H.get('up', 0))))
        lat = UP.cross(h)
        result['foot_' + s] = remap(*foot0[s], fd, lat)
        result['ball_' + s] = remap(*ball0[s], pitched(h, H.get('theta', 0)), lat)
    for p in rig.pose.bones:
        if p.name not in result:
            result[p.name] = result[p.parent.name]


# ---------------------------------------------------------------- stances
CY = 30.  # the hips sit behind the capsule's centre, the head in front of it
KZ = 7.5  # knuckle mark height (the paw is lifted further when a fingertip would go under the floor)
TWIST_SHARE = dict(l=.55, r=.55)  # of the forearm-to-palm twist, the part the forearm takes (no twist bones)
CLAW = (-25, 38, 22)  # finger curls on the ground (MCP extended, the last two joints dug in)


def stance(**o):
    paw_f = lambda k: dict(K=(MIDX + 13 * k, CY - 70, KZ), psi=38, curl=CLAW, thumb=(-25, 0, 0), turn=0, out=.3, up=.15, tilt=0)
    paw_h = lambda k: dict(B=(MIDX + 18 * k, CY + 6, 3.9), phi=55, theta=0, turn=8, out=.5, up=0)
    S = dict(c=(MIDX, CY, 61), pitch=80, tilt=12, flex=0, roll=0, yaw=0, bend=0, head_z=56, head_pitch=4, head_yaw=0, head_roll=0,
             clav=dict(l=(4, 0), r=(4, 0)), fore=dict(l=paw_f(1), r=paw_f(-1)), hind=dict(l=paw_h(1), r=paw_h(-1)))
    for k, v in o.items():
        S[k] = v
    return json.loads(json.dumps(S))


def merge(S, **o):
    """Deep copy of a spec with some fields replaced (fore/hind/clav per side merge their dicts)."""
    T = json.loads(json.dumps(S))
    for k, v in o.items():
        if k in ('fore', 'hind', 'clav') and isinstance(v, dict):
            for s, d in v.items():
                if isinstance(d, dict):
                    T[k][s].update(d)
                else:
                    T[k][s] = d
        else:
            T[k] = v
    return T


def flatten(S, keys=None):
    out = []
    def walk(x, path):
        if isinstance(x, dict):
            for k in sorted(x):
                walk(x[k], path + (k,))
        elif isinstance(x, (list, tuple)):
            for i, y in enumerate(x):
                walk(y, path + (i,))
        else:
            out.append((path, float(x)))
    walk(S, ())
    return out


def unflatten(pairs, like):
    T = json.loads(json.dumps(like))
    for path, x in pairs:
        node = T
        for k in path[:-1]:
            node = node[k]
        node[path[-1]] = x
    return T


def track(t, keys):
    """Monotone cubic through keyed specs (time, spec): no overshoot, eases at reversals (motion.py's curve)."""
    rows = [(k[0], [x for _, x in flatten(k[1])]) for k in keys]
    paths = [p for p, _ in flatten(keys[0][1])]
    for i in range(len(rows) - 1):
        if t <= rows[i + 1][0] + 1e-9:
            break
    (t0, a), (t1, b) = rows[i], rows[i + 1]
    u = clamp((t - t0) / (t1 - t0), 0, 1)
    def slope(j, n):
        if j == 0 or j == len(rows) - 1:
            return 0
        (tl, l), (tm, m), (tr, r) = rows[j - 1:j + 2]
        x, y = (m[n] - l[n]) / (tm - tl), (r[n] - m[n]) / (tr - tm)
        return 2 * x * y / (x + y) * (t1 - t0) if x * y > 0 else 0
    h00, h10, h01, h11 = 2 * u**3 - 3 * u**2 + 1, u**3 - 2 * u**2 + u, -2 * u**3 + 3 * u**2, u**3 - u**2
    vals = [h00 * a[n] + h10 * slope(i, n) + h01 * b[n] + h11 * slope(i + 1, n) for n in range(len(a))]
    # A paw that changes its mark between two keys steps there: it leaves the floor for the move (no sliding).
    for kind, mark in (('fore', 'K'), ('hind', 'B')):
        for s, _ in SIDES:
            n = paths.index((kind, s, mark, 0))
            d = sqrt((b[n] - a[n]) ** 2 + (b[n + 1] - a[n + 1]) ** 2)
            if d > .5:
                vals[n + 2] += min(10., 2 + .3 * d) * sin(pi * u)
    return unflatten(list(zip(paths, vals)), keys[0][1])


def paw(p, td, duty, stride, home, lift, reach, rise=1.25):
    """One paw over a gait cycle: locked to the ground in stance (moving back at the gait's speed), a Hermite swing
    whose ends match that speed (the paw overshoots, then retracts onto its mark: no skid), and a forward reach."""
    u = (p - td) % 1
    sweep = stride * duty
    if u < duty:
        return home - sweep / 2 + sweep * u / duty, 0., True, u / duty
    w = (u - duty) / (1 - duty)
    lo, down, m = home + sweep / 2, home - sweep / 2, stride * (1 - duty)
    y = (2 * w**3 - 3 * w**2 + 1) * lo + (w**3 - 2 * w**2 + w) * m + (-2 * w**3 + 3 * w**2) * down + (w**3 - w**2) * m
    y -= reach * sin(pi * w ** 1.35) ** 2
    return y, lift * sin(pi * w) ** rise, False, w


def gait(p, G):
    """A loop stance spec: G holds the cycle, the footfalls and the body's waves."""
    S = stance()
    S['c'] = (MIDX + G['sway'] * sin(2 * pi * (p - G['sway_at'])), CY + G['surge'] * sin(2 * pi * (p - G['surge_at'])),
              G['z'] + G['bob'] * cos(2 * pi * (p - G['high_at'])))
    S['pitch'] = G['pitch'] + G['rock'] * cos(2 * pi * (p - G['down_at']))
    S['flex'] = G['flex'] * cos(2 * pi * (p - G['flex_at']))
    S['roll'] = G['roll'] * sin(2 * pi * (p - G['roll_at']))
    S['bend'] = G['bend'] * sin(2 * pi * (p - G['bend_at']))
    S['head_z'] = G['head_z'] + G['head_bob'] * cos(2 * pi * (p - G['high_at']))
    S['head_pitch'] = G['head_pitch'] + G['nod'] * cos(2 * pi * (p - G['down_at']))
    for s, k in SIDES:
        td, duty = G['fore'][s]
        y, z, planted, w = paw(p, td, duty, G['stride'], CY + G['fore_home'], G['fore_lift'], G['fore_reach'], .9)
        F = S['fore'][s]
        F['K'] = (MIDX + k * G['fore_x'], y, KZ + z)
        if planted:
            F['psi'] = G['psi'] + G['psi_roll'] * w * w
            F['curl'] = claw(F['psi'])
            sw = G['scap'] * (.5 - w)
        else:
            fold, opened = sin(pi * min(1, w * 1.25)), sin(pi * clamp((w - .45) / .55, 0, 1))
            F['psi'] = G['psi'] + G['psi_roll'] * (1 - ease(w)) + (G['fold'] - G['psi'] - G['psi_roll']) * fold - 18 * opened
            c = sin(pi * w)
            c0 = claw(G['psi'] + G['psi_roll'] * (1 - ease(w)))[0]  # from the lift-off curl to the touchdown one
            swing = (c0 + 35 * c - 10 * opened, CLAW[1] - 10 * c - 26 * opened, CLAW[2] - 8 * c - 16 * opened)
            # Toe-off: the fingers stay as they lay on the floor while the wrist peels up, then fold into the swing.
            b = ease(w / .25)
            F['curl'] = tuple((1 - b) * a + b * e for a, e in zip(claw(F['psi']), swing))
            sw = G['scap'] * (-.5 + w)
        S['clav'][s] = (4 + G['scap_lift'] * (0 if planted else sin(pi * w)), sw)
        td, duty = G['hind'][s]
        y, z, planted, w = paw(p, td, duty, G['stride'], CY + G['hind_home'], G['hind_lift'], G['hind_reach'])
        H = S['hind'][s]
        H['B'] = (MIDX + k * G['hind_x'], y, 3.9 + z)
        H['out'] = G['knee_out']
        if planted:
            H['phi'] = G['phi'] + G['heel'] * ease((w - .45) / .55)
            H['theta'] = 0
        else:
            H['phi'] = G['phi'] + (G['heel'] + (G['tuck'] - G['heel']) * sin(pi * min(1, w * 1.2))) * (1 - ease((w - .4) / .6))
            H['theta'] = 38 * sin(pi * w) ** 1.5
    return S


GALLOP = dict(stride=72, z=65, bob=3.2, high_at=.72, pitch=80, rock=6, down_at=.68, flex=11, flex_at=.95,
              roll=3, roll_at=.3, bend=0, bend_at=0, sway=1.0, sway_at=.25, surge=2.5, surge_at=.2,
              head_z=57, head_bob=.8, head_pitch=6, nod=-4,
              fore=dict(r=(.44, .36), l=(.52, .36)), hind=dict(l=(0., .40), r=(.08, .40)),
              fore_home=-75, fore_x=10.5, fore_lift=15, fore_reach=13, psi=34, psi_roll=26, fold=118, scap=14, scap_lift=6,
              hind_home=9, hind_x=22, hind_lift=18, hind_reach=14, knee_out=.75, phi=52, heel=22, tuck=105)
CRAWL = dict(stride=60, z=60, bob=1.0, high_at=.12, pitch=80, rock=1.5, down_at=.0, flex=2.5, flex_at=.25,
             roll=3.5, roll_at=.0, bend=5, bend_at=.0, sway=2.0, sway_at=.0, surge=0, surge_at=0,
             head_z=50, head_bob=.3, head_pitch=10, nod=0,
             fore=dict(l=(.25, .62), r=(.75, .62)), hind=dict(l=(0., .64), r=(.5, .64)),
             fore_home=-71, fore_x=11, fore_lift=9, fore_reach=4, psi=36, psi_roll=24, fold=95, scap=16, scap_lift=7,
             hind_home=9, hind_x=22, hind_lift=11, hind_reach=4, knee_out=.75, phi=54, heel=16, tuck=85)


def idle(t):
    """3 s stalk: low crouch, slow breath, the head scanning, a forepaw kneading, claws flexing. t in [0,1)."""
    a = 2 * pi * t
    S = stance(c=(MIDX + .8 * sin(a), CY + .6 * sin(a + 1), 59.5 + .7 * sin(2 * a)), pitch=81 + .8 * sin(2 * a + .5),
               flex=.6 * sin(2 * a), head_z=50 + 1.2 * sin(a + .4), head_pitch=8 + 3 * sin(a - .7),
               clav=dict(l=(7 + 1.5 * sin(2 * a), 0), r=(7 + 1.5 * sin(2 * a + .4), 0)))
    S['head_yaw'] = 16 * sin(a) + 5 * sin(3 * a + .3)
    S['head_roll'] = 6 * sin(a - .9)
    S['yaw'] = 3 * sin(a)
    # The right forepaw lifts a little and sets back on its own mark (a knead), the claws flex now and then.
    w = clamp((t - .55) / .25, 0, 1)
    k = sin(pi * w)
    F = S['fore']['r']
    F['K'] = (F['K'][0], F['K'][1], KZ + 5 * k)
    F['psi'] = 38 + 40 * k
    F['curl'] = (CLAW[0] + 30 * k, CLAW[1] - 10 * k, CLAW[2] - 8 * k)
    g = sin(pi * clamp((t - .15) / .2, 0, 1))
    S['fore']['l']['curl'] = (CLAW[0] - 6 * g, CLAW[1] + 14 * g, CLAW[2] + 12 * g)
    return S


IDLE0 = idle(0)


def pounce(t):
    """0.9 s ankle strike: coil, launch with both forepaws, bite and shake, back to the stalk."""
    S = IDLE0
    coil = merge(S, c=(MIDX, CY + 6, 52), pitch=83, flex=4, head_z=44, head_pitch=14,
                 clav=dict(l=(10, -4), r=(10, -4)),
                 fore=dict(l=dict(psi=48), r=dict(psi=48)), hind=dict(l=dict(phi=48), r=dict(phi=48)))
    launch = merge(S, c=(MIDX, CY - 26, 60), pitch=72, flex=-6, head_z=52, head_pitch=-6,
                   clav=dict(l=(2, 10), r=(2, 10)),
                   fore=dict(l=dict(K=(MIDX + 15, CY - 118, 32), psi=-15, curl=(-10, 10, 8), thumb=(-10, 0, 0)),
                             r=dict(K=(MIDX - 15, CY - 114, 28), psi=-10, curl=(-10, 10, 8), thumb=(-10, 0, 0))),
                   hind=dict(l=dict(phi=78), r=dict(phi=76)))
    strike = merge(S, c=(MIDX, CY - 34, 50), pitch=86, flex=-2, head_z=26, head_pitch=34,
                   clav=dict(l=(4, 8), r=(4, 8)),
                   fore=dict(l=dict(K=(MIDX + 16, CY - 112, KZ), psi=30, curl=(-30, 50, 34)),
                             r=dict(K=(MIDX - 16, CY - 108, KZ), psi=30, curl=(-30, 50, 34))),
                   hind=dict(l=dict(phi=80), r=dict(phi=78)))
    shake_l = merge(strike, yaw=-7, head_yaw=-24, head_roll=-14, roll=-4, fore=dict(l=dict(turn=7), r=dict(turn=-7)))
    shake_r = merge(strike, yaw=6, head_yaw=22, head_roll=12, roll=4, c=(MIDX, CY - 32, 49), fore=dict(l=dict(turn=-6), r=dict(turn=6)))
    pull = merge(strike, c=(MIDX, CY - 20, 54), pitch=83, head_z=40, head_pitch=16,
                 fore=dict(l=dict(K=(MIDX + 15, CY - 98, KZ + 6), psi=70, curl=(10, 40, 30)),
                           r=dict(K=(MIDX - 16, CY - 108, KZ), psi=40, curl=(-40, 50, 34))))
    step = merge(S, c=(MIDX, CY - 6, 57), pitch=82, head_z=48,
                 fore=dict(l=dict(K=(MIDX + 13, CY - 70, KZ)), r=dict(K=(MIDX - 14, CY - 86, KZ + 7), psi=75, curl=(10, 40, 30))))
    keys = [(0, S), (.13, coil), (.27, launch), (.36, strike), (.45, shake_l), (.53, shake_r), (.6, strike),
            (.72, pull), (.85, step), (1, S)]
    return track(t, keys)


def getup(t):
    """4 s: face down on the floor, a twitch, the head comes up, the chest is pushed off, one knee then the other drawn
    under, up into the stalk. Paws that change marks between keys step (track())."""
    S = IDLE0
    FL, FR = S['fore']['l']['K'], S['fore']['r']['K']
    HL, HR = S['hind']['l']['B'], S['hind']['r']['B']
    prone = merge(S, c=(MIDX, CY + 10, 21.5), pitch=75, tilt=0, flex=-1, head_z=19, head_pitch=-12, head_yaw=-25, head_roll=-30,
                  clav=dict(l=(-2, 6), r=(-2, 6)),
                  fore=dict(l=dict(K=(MIDX + 27, CY - 62, KZ + .1), psi=12, curl=(0, 12, 8), out=.9, up=.25, turn=-5),
                            r=dict(K=(MIDX - 37, CY - 62, KZ + .1), psi=12, curl=(0, 12, 8), out=1., up=0, turn=-5)),
                  hind=dict(l=dict(B=(MIDX + 22, CY + 90, 7.5), phi=92, out=.2, up=-1),
                            r=dict(B=(MIDX - 20, CY + 91, 6.5), phi=95, out=.2, up=-1)))
    twitch = merge(prone, head_yaw=-5, head_roll=-10, head_z=24, c=(MIDX, CY + 10, 22.5),
                   fore=dict(r=dict(curl=(20, 45, 35), K=(MIDX - 37, CY - 62, KZ + 8))), clav=dict(l=(0, 2), r=(3, 8)))
    look = merge(prone, head_yaw=4, head_roll=4, head_z=34, head_pitch=-20, c=(MIDX, CY + 9, 26),
                 fore=dict(l=dict(K=FL, curl=claw(24), psi=24), r=dict(K=FR, curl=claw(24), psi=24)))
    push = merge(look, c=(MIDX, CY + 8, 30), pitch=66, tilt=4, flex=-5, head_z=44, head_pitch=-4, head_yaw=0, head_roll=0,
                 clav=dict(l=(6, -2), r=(6, -2)),
                 fore=dict(l=dict(psi=36, curl=claw(36), out=.4, up=.3, turn=0), r=dict(psi=36, curl=claw(36), out=.4, up=.3, turn=0)),
                 hind=dict(l=dict(phi=85, up=-.6), r=dict(phi=88, up=-.6)))
    knee_r = merge(push, c=(MIDX, CY + 9, 40), pitch=74, tilt=8, flex=2, head_z=46, head_pitch=2,
                   hind=dict(r=dict(B=(HR[0], CY + 40, 3.9), phi=70, out=.5, up=0)))
    knee_l = merge(knee_r, c=(MIDX, CY + 8, 46), pitch=80, tilt=12, flex=5, head_z=47,
                   hind=dict(l=dict(B=(HL[0], CY + 34, 3.9), phi=66, out=.5, up=0)))
    settle = merge(S, c=(MIDX, CY + 2, 57), flex=2, head_z=48, hind=dict(l=dict(B=HL), r=dict(B=HR)))
    # The twitching hand comes off the floor before its fingers clench, and opens again before it is laid back down.
    hand_up = merge(prone, fore=dict(r=dict(K=(MIDX - 37, CY - 62, KZ + 7))))
    keys = [(0, prone), (.08, prone), (.105, hand_up), (.13, twitch), (.165, hand_up), (.2, prone), (.34, look), (.5, push), (.62, knee_r), (.74, knee_l),
            (.88, settle), (1, S)]
    return track(t, keys)


def drop(t):
    """1.1 s: a walker that has just lost a leg buckles, falls forward onto its hands and draws its feet back into the stalk."""
    S = IDLE0
    stand = merge(S, c=(MIDX, 5, 86), pitch=12, tilt=0, flex=0, head_z=153, head_pitch=0, head_yaw=0, head_roll=0,
                  clav=dict(l=(0, 0), r=(0, 0)),
                  fore=dict(l=dict(K=(MIDX + 24, -30, 104), psi=50, curl=(10, 30, 25)), r=dict(K=(MIDX - 24, -26, 100), psi=55, curl=(10, 30, 25))),
                  hind=dict(l=dict(B=(MIDX + 14, -8, 3.9), phi=20), r=dict(B=(MIDX - 14, -2, 3.9), phi=20)))
    buckle = merge(stand, c=(MIDX, 9, 74), pitch=30, head_z=128, head_pitch=6,
                   fore=dict(l=dict(K=(MIDX + 27, -44, 78), psi=40), r=dict(K=(MIDX - 27, -42, 76), psi=40)),
                   hind=dict(l=dict(phi=34), r=dict(phi=34)))
    fall = merge(buckle, c=(MIDX, 15, 60), pitch=60, flex=-4, head_z=82, head_pitch=-4,
                 fore=dict(l=dict(K=(S['fore']['l']['K'][0] + 9, S['fore']['l']['K'][1] - 8, 36), psi=15, curl=(-15, 20, 15), out=.9, up=.45),
                           r=dict(K=(S['fore']['r']['K'][0] - 9, S['fore']['r']['K'][1] - 8, 34), psi=15, curl=(-15, 20, 15), out=.9, up=.45)),
                 hind=dict(l=dict(phi=48, out=1.), r=dict(phi=48, out=1.)))
    land = merge(fall, c=(MIDX, 18, 50), pitch=76, tilt=6, flex=-2, head_z=50, head_pitch=10,
                 fore=dict(l=dict(K=S['fore']['l']['K'], psi=32, curl=claw(32), out=.6, up=.3), r=dict(K=S['fore']['r']['K'], psi=32, curl=claw(32), out=.6, up=.3)),
                 hind=dict(l=dict(phi=62, out=1.), r=dict(phi=64, out=1.)))
    step_r = merge(land, c=(MIDX, 25, 54), pitch=79, tilt=10, head_z=48, fore=dict(l=dict(out=.45, up=.2), r=dict(out=.45, up=.2)),
                   hind=dict(r=dict(B=S['hind']['r']['B'], phi=55, out=.6)))
    step_l = merge(step_r, c=(MIDX, 29, 57), pitch=80, tilt=12, head_z=49, fore=dict(l=dict(out=.3, up=.15), r=dict(out=.3, up=.15)),
                   hind=dict(l=dict(B=S['hind']['l']['B'], phi=55, out=.5), r=dict(out=.5)))
    return build(track(t, [(0, stand), (.14, buckle), (.32, fall), (.42, land), (.6, step_r), (.76, step_l), (1, S)]))


clips = [  # name, frames (keys = frames + 1), loop, pose(t)
    ('CrawlerIdle', 90, True, lambda t: build(idle(t))),
    ('CrawlerCrawl', 36, True, lambda t: build(gait(t, CRAWL))),
    ('CrawlerGallop', 16, True, lambda t: build(gait(t, GALLOP))),
    ('CrawlerPounce', 27, False, lambda t: build(pounce(t))),
    ('CrawlerGetUp', 120, False, lambda t: build(getup(t))),
    ('CrawlerDrop', 33, False, drop),
]
speeds = {'CrawlerCrawl': CRAWL['stride'] / (36 / 30), 'CrawlerGallop': GALLOP['stride'] / (16 / 30)}


def fbx(file):
    bpy.ops.export_scene.fbx(filepath=str(out / (file + '.fbx')), use_selection=True, object_types={'ARMATURE'}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_simplify_factor=0.,
                             use_armature_deform_only=True, axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                             apply_scale_options='FBX_SCALE_UNITS', path_mode='STRIP')


only = [a for a in __import__('sys').argv if a.startswith('--only=')]
only = only[0][7:].split(',') if only else None
rig.animation_data_create()
for o in scene.objects:
    o.select_set(o == rig)
bpy.context.view_layer.objects.active = rig
report = {}
for label, count, loop, pose in clips:
    if only and label not in only:
        continue
    act = bpy.data.actions.new(label)
    act.use_fake_user = True
    rig.animation_data.action = act
    scene.frame_start, scene.frame_end = 1, count + 1
    previous = {}
    worst = {}
    TW_PREV.clear()
    for f in range(count + 1):
        stats = []
        pose(f / count)
        for name, v in stats:
            worst.setdefault(name, []).append(v)
        for p in rig.pose.bones:
            b = p.name
            parent = result[p.parent.name] if p.parent else Q()
            q = base[b].inverted() @ parent.inverted() @ result[b] @ base[b]
            if b in previous:
                q.make_compatible(previous[b])
            previous[b] = q
            p.rotation_mode = 'QUATERNION'
            p.rotation_quaternion = q
            p.keyframe_insert('rotation_quaternion', frame=f + 1, group=b)
            if b == 'pelvis':
                p.location = base[b].inverted() @ (center - rest[b])
                p.keyframe_insert('location', frame=f + 1, group=b)
    report[label] = dict(frames=count + 1, seconds=count / 30, loop=loop, speed_cm_s=speeds.get(label),
                         reach={k: [round(min(v), 3), round(max(v), 3)] for k, v in worst.items()})
    print('BAKED', label, json.dumps(report[label]), flush=True)
    scene.frame_set(1)
    fbx('AS_' + label)
(out / 'clips.json').write_text(json.dumps(report, indent=1))
rig.animation_data.action = bpy.data.actions[clips[2][0]] if not only else act
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'Crawler.blend'))
print('CRAWLER MOTION COMPLETE', flush=True)
