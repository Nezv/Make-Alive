"""Checks on the crawler clips' evaluated skin (dump.py): floor, planted-paw slip, loop seams, rotation jumps, limb
clearance. Writes work/gated/crawler_motion/Checks.json; exits 1 when a limit is broken.
python tools/P321_ZombieMotion_WaveTwo/audit.py"""
import json, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
root = Path(__file__).resolve().parents[2]
tmp = root / 'work/crawltest'
out = root / 'work/gated/crawler_motion'
geo = np.load(tmp / 'geo.npz')
names = list(geo['bones'])
dom = geo['weights'].argmax(1)
info = json.loads((out / 'clips.json').read_text())


def verts(*prefixes, side):
    ids = [i for i, n in enumerate(names) if n.endswith('_' + side) and n.startswith(prefixes)]
    return np.flatnonzero(np.isin(dom, ids))


PAWS = {('fore', s): verts('index', 'middle', 'ring', 'pinky', 'thumb', side=s) for s in 'lr'}
PAWS.update({('hind', s): verts('ball', 'foot', side=s) for s in 'lr'})
LIMBS = {('fore', s): verts('lowerarm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb', side=s) for s in 'lr'}
LIMBS.update({('hind', s): verts('calf', 'foot', 'ball', side=s) for s in 'lr'})
LIMBS.update({('thigh', s): verts('thigh', side=s) for s in 'lr'})
PAIRS = [(('fore', 'l'), ('hind', 'l')), (('fore', 'r'), ('hind', 'r')), (('fore', 'l'), ('thigh', 'l')), (('fore', 'r'), ('thigh', 'r')),
         (('fore', 'l'), ('fore', 'r')), (('hind', 'l'), ('hind', 'r')), (('fore', 'l'), ('hind', 'r')), (('fore', 'r'), ('hind', 'l'))]
CONTACT = 1.2  # cm: a paw vertex this close to the floor bears weight
report, broken = {}, []
for clip, c in info.items():
    v = np.load(tmp / (clip + '.npy'))
    q = np.load(tmp / (clip + '_joints.npy'))[:, :, 6:10]
    speed = (c['speed_cm_s'] or 0) / 30  # cm per frame the floor moves back (+Y) under an in-place clip
    r = dict(frames=len(v), seconds=c['seconds'], loop=c['loop'])
    low = v[:, :, 2].min(1)
    r['lowest_cm'] = round(float(low.min()), 2)
    if c['loop']:
        r['seam_cm'] = round(float(abs(v[-1] - v[0]).max()), 4)
    # Slip: a paw's lowest vertex at the start of each contact is followed while it stays on the floor.
    slips = {}
    for (kind, s), ids in PAWS.items():
        z = v[:, ids, 2]
        worst, drift = 0., 0.
        f = 0
        while f < len(v) - 1:
            if z[f].min() > CONTACT:
                f += 1
                continue
            k = ids[z[f].argmin()]
            g = f
            while g + 1 < len(v) and v[g + 1, k, 2] <= CONTACT + .6:
                step = v[g + 1, k, :2] - v[g, k, :2] - [0, speed]
                worst = max(worst, float(np.linalg.norm(step)) * 30)
                g += 1
            if g > f:
                d = v[g, k, :2] - v[f, k, :2] - [0, speed * (g - f)]
                drift = max(drift, float(np.linalg.norm(d)))
            f = g + 1
        planted = z.min(1)[z.min(1) <= CONTACT]
        slips['%s_%s' % (kind, s)] = dict(max_slip_cm_s=round(worst, 1), max_drift_cm=round(drift, 2),
                                          planted_frames=int(len(planted)), planted_height_cm=[round(float(planted.min()), 2), round(float(planted.max()), 2)] if len(planted) else None)
    r['planted_paws'] = slips
    # Rotation jumps: the largest frame-to-frame turn of any joint, relative to its parent (a flip shows as a spike).
    parent = [names.index(p) if p in names else -1 for p in geo['parents']]
    loc = np.empty_like(q)
    for i, pi_ in enumerate(parent):
        if pi_ < 0:
            loc[:, i] = q[:, i]
            continue
        a, b = q[:, pi_], q[:, i]  # conj(a) * b
        aw, ax, ay, az = a[:, 0], -a[:, 1], -a[:, 2], -a[:, 3]
        bw, bx, by, bz = b.T
        loc[:, i] = np.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                              aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], 1)
    q = loc
    dots = abs((q[1:] * q[:-1]).sum(2)).clip(0, 1)
    turn = np.degrees(2 * np.arccos(dots))
    b = np.unravel_index(turn.argmax(), turn.shape)
    r['max_turn_deg_per_frame'] = [round(float(turn.max()), 1), names[b[1]], int(b[0])]
    # Clearance between limbs (nearest vertices), the worst frame.
    clear = {}
    for a, bb in PAIRS:
        best = (1e9, -1)
        for f in range(0, len(v), max(1, len(v) // 40)):
            d = cKDTree(v[f, LIMBS[a]]).query(v[f, LIMBS[bb]])[0].min()
            best = min(best, (float(d), f))
        clear['%s_%s~%s_%s' % (*a, *bb)] = [round(best[0], 1), best[1]]
    r['limb_clearance_cm'] = clear
    r['max_vertex_step_cm'] = round(float(np.linalg.norm(v[1:] - v[:-1], axis=2).max()), 1)
    report[clip] = r
    print('AUDIT', clip, json.dumps(r), flush=True)
    if r['lowest_cm'] < -1.5:
        broken.append(f'{clip}: under the floor by {-r["lowest_cm"]} cm')
    if c['loop'] and r['seam_cm'] > .01:
        broken.append(f'{clip}: loop seam {r["seam_cm"]} cm')
    if r['max_turn_deg_per_frame'][0] > 45:
        broken.append(f'{clip}: {r["max_turn_deg_per_frame"]} (a flip?)')
    for k, s in slips.items():
        if s['max_drift_cm'] > 2.5:
            broken.append(f'{clip}: {k} slides {s["max_drift_cm"]} cm while planted')
    for k, (d, f) in clear.items():
        if d < .4:
            broken.append(f'{clip}: {k} touch or cross ({d} cm, frame {f})')
(out / 'Checks.json').write_text(json.dumps(report, indent=1))
print('BROKEN' if broken else 'AUDIT OK', *broken, sep='\n  ')
sys.exit(1 if broken else 0)
