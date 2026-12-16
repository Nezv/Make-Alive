"""The base mesh (base_dump.py) made into the standard male: the hands closed, the arms brought from
the base's A pose into the references', torso and legs to the references' widths and depths, the
muscles raised, then the surface cut into smooth planes with hard edges between them. Plain Python.

    python tools/P256_SurvivorBodies_WaveOne/standard_body/base_shape.py [--in models/standard_body/base_raw.npz]
            [--out models/standard_body/base_shaped.npz] [--planes 260] [--flat 0.85] [--muscle 0.7]
"""
import argparse
import os
import time

import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import cg
from scipy.spatial import cKDTree

import charts

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HEIGHT = 1.80
SHARP = 17.0                    # degrees: edges turning more than this stay hard

# the base's left arm, measured on it (scaled to HEIGHT): shoulder, elbow, wrist
BASE = np.array(((0.205, 0.045, 1.430), (0.312, -0.003, 1.163), (0.401, -0.066, 0.938)))
# and where the references have them
POSE = np.array(((0.208, 0.038, 1.425), (0.250, 0.048, 1.152), (0.272, -0.024, 0.905)))

# the references, as measured: z, half width of the torso, front y, back y
TORSO = [(0.90, 0.168, -0.112, 0.092), (0.955, 0.165, -0.110, 0.108), (1.01, 0.146, -0.120, 0.092),
         (1.065, 0.130, -0.134, 0.068), (1.12, 0.131, -0.142, 0.092), (1.18, 0.140, -0.136, 0.104),
         (1.24, 0.153, -0.146, 0.110), (1.30, 0.168, -0.140, 0.120), (1.36, 0.170, -0.138, 0.132),
         (1.42, 0.168, -0.112, 0.126), (1.50, 0.085, -0.062, 0.088), (1.56, 0.055, -0.068, 0.060)]
# z, inner x, outer x, front y, back y of the left leg
LEG = [(0.10, 0.089, 0.146, -0.016, 0.082), (0.17, 0.090, 0.141, -0.014, 0.081), (0.25, 0.076, 0.151, -0.016, 0.092),
       (0.34, 0.062, 0.160, -0.022, 0.114), (0.42, 0.062, 0.158, -0.035, 0.098), (0.49, 0.056, 0.154, -0.062, 0.070),
       (0.57, 0.046, 0.158, -0.070, 0.062), (0.65, 0.022, 0.173, -0.090, 0.078), (0.73, 0.012, 0.182, -0.106, 0.080),
       (0.81, 0.010, 0.185, -0.116, 0.076), (0.88, 0.011, 0.175, -0.112, 0.082), (0.93, 0.012, 0.168, -0.110, 0.100)]


def smooth_step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def adjacency(n, edges):
    a = np.concatenate([edges[:, 0], edges[:, 1]])
    b = np.concatenate([edges[:, 1], edges[:, 0]])
    return csr_matrix((np.ones(len(a)), (a, b)), shape=(n, n))


def spread(adj, ones, zeros):
    """A weight over the mesh: 1 on `ones`, 0 on `zeros`, flowing smoothly between them."""
    free = ~ones & ~zeros
    w = ones.astype(float)
    lap = (diags(np.asarray(adj.sum(1)).ravel()) - adj).tocsr()
    system = lap[free][:, free]
    right = -(lap[free][:, ones] @ np.ones(ones.sum()))
    w[free], bad = cg(system, right, x0=np.full(free.sum(), 0.5), rtol=1e-7, maxiter=20000,
                      M=diags(1.0 / system.diagonal()))
    assert bad == 0, "the weights did not settle"
    return np.clip(w, 0, 1)


def relax(adj, v, rounds, weight=None):
    """Every point toward the middle of its neighbours, `rounds` times."""
    average = diags(1.0 / np.asarray(adj.sum(1)).ravel()) @ adj
    out = v.copy()
    for _ in range(rounds):
        step = average @ out - out
        out += 0.6 * step if weight is None else 0.6 * step * weight[:, None]
    return out


def normals(v, tris):
    a, b, c = v[tris[:, 0]], v[tris[:, 1]], v[tris[:, 2]]
    face = np.cross(b - a, c - a)
    out = np.stack([np.bincount(tris.ravel(), np.repeat(face[:, k], 3), len(v)) for k in range(3)], 1)
    return unit(out)


def turn(p, pivot, axis, angle):
    """Each point turned about `axis` through `pivot` by its own angle."""
    q = p - pivot
    c, s = np.cos(angle)[:, None], np.sin(angle)[:, None]
    return pivot + q * c + np.cross(axis, q) * s + np.outer(q @ axis, axis) * (1 - c)


def swing(p, pivot, was, want, w):
    """The direction `was` turned onto `want` about `pivot`, each point by its share `w` of the angle."""
    was, want = unit(was), unit(want)
    axis = np.cross(was, want)
    size = np.linalg.norm(axis)
    if size < 1e-9:
        return p
    return turn(p, pivot, axis / size, np.arccos(np.clip(was @ want, -1, 1)) * w)


# ---------------------------------------------------------------- the hand

def fist(v, edges, adj, side):
    """The fingers curled into the palm and the thumb closed over them."""
    mirror = np.array((side, 1.0, 1.0))
    p = v * mirror                                      # worked on as the left hand
    elbow, wrist = BASE[1], BASE[2]
    along = unit(wrist - elbow)
    u = (p - wrist) @ along
    hand = (p[:, 0] > 0.33) & (p[:, 2] > 0.6) & (u > -0.02) & (np.linalg.norm(p - wrist, axis=1) < 0.26)

    def pieces(mask):
        index = np.full(len(p), -1)
        index[mask] = np.arange(mask.sum())
        e = edges[mask[edges[:, 0]] & mask[edges[:, 1]]]
        _, label = connected_components(adjacency(mask.sum(), index[e]), directed=False)
        found = [np.nonzero(mask)[0][label == k] for k in range(label.max() + 1)]
        return [f for f in found if len(f) > 200]

    fingers = sorted(pieces(hand & (u > 0.125)), key=lambda f: p[f, 1].mean())
    assert len(fingers) == 4, "found %d fingers" % len(fingers)
    low = pieces(hand & (u > 0.07) & (u < 0.2))
    thumb = min(low, key=lambda f: p[f, 1].mean())
    palm = unit(np.array((-0.895, 0.109, -0.431)))       # out of the palm
    lines = []
    for f in fingers:
        c = p[f].mean(0)
        axis = np.linalg.svd(p[f] - c, full_matrices=False)[2][0]
        axis = unit(axis * np.sign(axis @ along))
        reach = (p[f] - c) @ axis
        root = c + axis * (reach.min() - 0.024)          # the knuckle, inside the hand
        lines.append((root, axis, reach.max() - reach.min() + 0.024))
    middle = lines[1][1]
    # every point past the knuckles belongs to the nearest finger's line
    candidates = np.nonzero(hand & (u > 0.085))[0]
    distance = []
    for root, axis, length in lines:
        t = np.clip((p[candidates] - root) @ axis, 0, length)
        distance.append(np.linalg.norm(p[candidates] - root - np.outer(t, axis), axis=1))
    distance = np.array(distance)
    owner = distance.argmin(0)
    thumb_axis = np.linalg.svd(p[thumb] - p[thumb].mean(0), full_matrices=False)[2][0]
    thumb_axis = unit(thumb_axis * np.sign(thumb_axis @ along))
    tip = p[thumb].mean(0) + thumb_axis * ((p[thumb] - p[thumb].mean(0)) @ thumb_axis).max()
    base = tip - thumb_axis * 0.085
    t = np.clip((p - base) @ thumb_axis, 0, 0.085)
    off = np.linalg.norm(p - base - np.outer(t, thumb_axis), axis=1)
    on_thumb = off < 0.019
    on_thumb &= (p - base) @ thumb_axis > 0.030
    thumb_set = np.zeros(len(p), bool)
    thumb_set[thumb] = True
    on_thumb |= thumb_set
    out = p.copy()
    for k, (root, axis, length) in enumerate(lines):
        mine = candidates[(owner == k) & (distance[k] < 0.024)]
        mine = mine[~on_thumb[mine]]
        q = out[mine]
        s = (q - root) @ axis
        # side by side: the splay taken out
        q = swing(q, root, axis, unit(middle + 0.25 * (axis - middle)), smooth_step(-0.008, 0.02, s))
        axis2 = unit(middle + 0.25 * (axis - middle))
        hinge = unit(np.cross(axis2, palm))                 # turning about it closes toward the palm
        for at, angle, soft in ((0.70, 45, 0.007), (0.43, 84, 0.009), (0.02, 68, 0.014)):
            joint = root + axis2 * (at * length)
            q = turn(q, joint, hinge, np.radians(angle) * smooth_step(at * length - soft, at * length + soft, s))
        out[mine] = q
    # the thumb swung across the front of the curled first two fingers
    root, axis, length = lines[0]
    goal = root + middle * 0.030 + palm * 0.040 + unit(lines[1][0] - root) * 0.004
    ones = on_thumb & ((p - base) @ thumb_axis > 0.040)
    zeros = ~hand | (off > 0.040) | ((p - base) @ thumb_axis < -0.012)
    w = spread(adj, ones, zeros & ~ones)
    out = swing(out, base, tip - base, goal - base, w)
    bend = base + unit(goal - base) * 0.055
    s = (out - base) @ unit(goal - base)
    hinge = unit(np.cross(unit(goal - base), palm - middle * 0.6))
    out = turn(out, bend, hinge, np.radians(28) * w * smooth_step(0.047, 0.063, s))
    return out * mirror - v, hand


# ---------------------------------------------------------------- the pose and the proportions

def arm_weights(v, adj, side):
    """How much of each point goes with the whole arm, with the forearm, and with the hand."""
    p = v * (side, 1.0, 1.0)
    shoulder, elbow, wrist = BASE

    def to_segment(a, b):
        t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        return np.linalg.norm(p - a - np.outer(t, b - a), axis=1), t

    upper, tu = to_segment(shoulder, elbow)
    fore, _ = to_segment(elbow, wrist)
    hand, _ = to_segment(wrist, wrist + unit(wrist - elbow) * 0.2)
    right = p[:, 0] > 0
    ones = right & (p[:, 2] > 0.6) & (((upper < 0.075) & (tu > 0.45)) | (fore < 0.075) | (hand < 0.12)) \
        & (p[:, 0] > 0.21)
    zeros = ~right | (p[:, 2] < 0.62) | (p[:, 0] < 0.125) | (np.minimum(np.minimum(upper, fore), hand) > 0.15) \
        | ((p[:, 0] < 0.175) & (p[:, 2] < 1.34)) | (p[:, 2] > 1.52)
    arm = spread(adj, ones, zeros & ~ones)
    axis = unit(unit(elbow - shoulder) + unit(wrist - elbow))
    forearm = smooth_step(-0.065, 0.065, (p - elbow) @ axis) * smooth_step(0.45, 0.98, arm)
    return smooth_step(0.02, 0.98, arm), forearm


def pose_arm(v, arm, forearm, side):
    """The arm turned about the shoulder, the forearm about the elbow, and both brought to their
    lengths: shoulder, elbow and wrist land on POSE. Returns each point's move."""
    p = v * (side, 1.0, 1.0)
    shoulder, elbow, wrist = BASE
    new_shoulder, new_elbow, new_wrist = POSE
    upper, fore = elbow - shoulder, wrist - elbow
    new_upper, new_fore = new_elbow - new_shoulder, new_wrist - new_elbow
    turned = swing(np.stack([elbow, wrist]), shoulder, upper, new_upper, np.ones(2))
    q = swing(p, shoulder, upper, new_upper, arm)
    q = swing(q, turned[0], turned[1] - turned[0], new_fore, forearm)
    t = np.clip((p - shoulder) @ upper / (upper @ upper), 0, 1)
    f = np.clip((p - elbow) @ fore / (fore @ fore), 0, 1)
    q += np.outer(arm, new_shoulder - shoulder)
    q += np.outer(arm * t, unit(new_upper) * (np.linalg.norm(new_upper) - np.linalg.norm(upper)))
    q += np.outer(forearm * f, unit(new_fore) * (np.linalg.norm(new_fore) - np.linalg.norm(fore)))
    return (q - p) * (side, 1.0, 1.0)


def profile(v, mask, zs, columns):
    """The extremes of the masked points in a slab round each z, smoothed along z."""
    out = []
    for z in zs:
        p = v[mask & (np.abs(v[:, 2] - z) < 0.018)]
        out.append([f(p) for f in columns] if len(p) > 3 else [np.nan] * len(columns))
    out = np.array(out)
    for c in range(out.shape[1]):
        good = ~np.isnan(out[:, c])
        out[:, c] = np.interp(zs, zs[good], out[good, c])
        for _ in range(2):
            out[1:-1, c] = (out[:-2, c] + 2 * out[1:-1, c] + out[2:, c]) / 4
    return out


def proportions(v, arms, amount=1.0):
    """Torso and legs stretched to the references' widths and depths; the feet go with the ankles."""
    zs = np.arange(0.92, 1.57, 0.02)
    mine = profile(v, ~arms & (np.abs(v[:, 0]) < 0.21), zs,
                   (lambda p: np.abs(p[:, 0]).max(), lambda p: p[:, 1].min(), lambda p: p[:, 1].max()))
    want = np.array(TORSO)
    zz = np.clip(v[:, 2], zs[0], zs[-1])
    mw, mf, mb = (np.interp(zz, zs, mine[:, c]) for c in range(3))
    tw, tf, tb = (np.interp(zz, want[:, 0], want[:, c]) for c in (1, 2, 3))
    torso = v.copy()
    # at the shoulders the base keeps its own width: the references' there is the deltoids'
    torso[:, 0] = v[:, 0] * (1 + (tw / mw - 1) * (1 - smooth_step(1.30, 1.40, v[:, 2])))
    torso[:, 1] = tf + (v[:, 1] - mf) * (tb - tf) / (mb - mf)
    ls = np.arange(0.10, 0.95, 0.02)
    mine = profile(v, ~arms & (v[:, 0] > 0.002), ls,
                   (lambda p: p[:, 0].min(), lambda p: p[:, 0].max(), lambda p: p[:, 1].min(), lambda p: p[:, 1].max()))
    want = np.array(LEG)
    zz = np.clip(v[:, 2], ls[0], ls[-1])
    mi, mo, mf, mb = (np.interp(zz, ls, mine[:, c]) for c in range(4))
    ti, to, tf, tb = (np.interp(zz, want[:, 0], want[:, c]) for c in (1, 2, 3, 4))
    legs = v.copy()
    legs[:, 0] = np.sign(v[:, 0]) * (ti + (np.abs(v[:, 0]) - mi) * (to - ti) / (mo - mi))
    legs[:, 1] = tf + (v[:, 1] - mf) * (tb - tf) / (mb - mf)
    near_middle = smooth_step(0.0, 0.05, np.abs(v[:, 0]))[:, None]       # at the crotch the middle stays
    legs[:, 0:1] = v[:, 0:1] + (legs[:, 0:1] - v[:, 0:1]) * near_middle
    up = smooth_step(0.86, 0.96, v[:, 2])[:, None]
    fitted = legs * (1 - up) + torso * up
    ankle = (np.abs(v[:, 2] - 0.13) < 0.02) & (v[:, 0] > 0)
    shift = (fitted[ankle] - v[ankle]).mean(0)
    feet = v + shift * np.stack([np.sign(v[:, 0]), np.ones(len(v)), np.zeros(len(v))], 1)
    low = smooth_step(0.08, 0.16, v[:, 2])[:, None]
    fitted = feet * (1 - low) + fitted * low
    return v + (fitted - v) * amount


# ---------------------------------------------------------------- the surface

def muscles(v, tris, adj, amount, plain):
    """What stands out of a smoothed copy stands out further; `plain` points are smoothed instead."""
    soft = relax(adj, v, 700)
    n = normals(soft, tris)
    detail = np.sum((v - soft) * n, axis=1)
    strength = amount * smooth_step(0.13, 0.22, v[:, 2]) * (1 - smooth_step(1.49, 1.55, v[:, 2]))
    strength *= 1 - plain
    out = v + n * (np.clip(detail, -0.010, 0.010) * strength)[:, None]
    return relax(adj, out, 140, plain)


def planes(v, tris, edges, count, flat, fine, rounds=24, seed=1):
    """The surface grouped into `count` patches a side that face one way (k-means on place and facing,
    the two halves folded together), each pressed flat; points on a border go to where the two planes
    meet, which makes the hard edge. `fine` (0 to 1) makes patches smaller there."""
    n = normals(relax(adjacency(len(v), edges), v, 12), tris)
    fold = np.array((1.0, 1.0, 1.0))
    where = np.abs(v) * fold
    facing = n.copy()
    facing[:, 0] *= np.where(v[:, 0] < 0, -1, 1)
    density = 1.0 + 2.2 * fine
    feature = np.concatenate([where / 0.052 * np.array((1.0, 1.0, 0.8)), facing / 0.30], 1)
    feature[:, :3] *= density[:, None]
    rng = np.random.default_rng(seed)
    half = np.nonzero(v[:, 0] >= 0)[0]
    weight = density[half] ** 2
    weight /= weight.sum()
    centres = [feature[rng.choice(half, p=weight)]]
    nearest = np.sum((feature[half] - centres[0]) ** 2, 1)
    while len(centres) < count:                       # spread out to begin with
        chance = nearest * weight
        pick = half[rng.choice(len(half), p=chance / chance.sum())]
        centres.append(feature[pick])
        nearest = np.minimum(nearest, np.sum((feature[half] - feature[pick]) ** 2, 1))
    centres = np.array(centres)
    for _ in range(rounds):
        label = cKDTree(centres).query(feature[half])[1]
        size = np.bincount(label, minlength=count)
        sums = np.stack([np.bincount(label, feature[half, k], count) for k in range(6)], 1)
        centres[size > 0] = sums[size > 0] / size[size > 0][:, None]
    label = cKDTree(centres).query(feature)[1]
    # each side of the body its own patch, so mirrored ones do not share a plane
    label = label * 2 + (v[:, 0] < 0)
    total = count * 2
    middle = np.zeros(total, bool)
    for k in range(count):
        mine = v[label // 2 == k]
        if len(mine) and np.percentile(np.abs(mine[:, 0]), 15) < 0.006 and np.abs(mine[:, 0]).mean() < 0.03:
            label[label // 2 == k] = 2 * k             # a patch across the middle line stays one
            middle[2 * k] = True
    size = np.maximum(np.bincount(label, minlength=total), 1)[:, None]
    point = np.stack([np.bincount(label, v[:, k], total) for k in range(3)], 1) / size
    direction = np.stack([np.bincount(label, n[:, k], total) for k in range(3)], 1)
    direction[middle, 0] = 0.0
    point[middle, 0] = 0.0
    direction = unit(direction)
    # the patches meeting at each point: its own and its neighbours'
    a = np.concatenate([edges[:, 0], edges[:, 1], np.arange(len(v))])
    b = np.concatenate([edges[:, 1], edges[:, 0], np.arange(len(v))])
    meet = np.unique(np.stack([a, label[b]], 1), axis=0)
    at, patch = meet[:, 0], meet[:, 1]
    d = direction[patch]
    off = np.sum((point[patch] - v[at]) * d, 1)
    matrix = np.zeros((len(v), 3, 3))
    right = np.zeros((len(v), 3))
    for i in range(3):
        right[:, i] = np.bincount(at, d[:, i] * off, len(v))
        for j in range(3):
            matrix[:, i, j] = np.bincount(at, d[:, i] * d[:, j], len(v))
    matrix += np.eye(3) * 0.06
    move = np.linalg.solve(matrix, right[..., None])[..., 0]
    length = np.linalg.norm(move, axis=1, keepdims=True)
    move *= np.minimum(1.0, 0.012 / np.maximum(length, 1e-12))
    strength = flat * (1 - 0.9 * fine)
    return v + move * strength[:, None], label


# the deltoid's border on the left shoulder, as the references draw it: from the collarbone down its
# front to the point on the upper arm, and up its back
DELTOID = [(0.170, -0.060, 1.462), (0.182, -0.075, 1.405), (0.215, -0.060, 1.362), (0.248, -0.020, 1.322),
           (0.278, 0.025, 1.308), (0.268, 0.070, 1.345), (0.225, 0.100, 1.390), (0.185, 0.105, 1.430)]


def shoulders(v, tris, adj):
    """The deltoid filled out and its border cut in, along DELTOID snapped to the surface."""
    n = normals(relax(adj, v, 20), tris)
    folded = v * np.stack([np.sign(v[:, 0]), np.ones(len(v)), np.ones(len(v))], 1)
    left = np.nonzero(v[:, 0] > 0)[0]
    tree = cKDTree(v[left])
    on = v[left][tree.query(np.array(DELTOID))[1]]
    path = np.concatenate([a + (b - a) * np.linspace(0, 1, 40)[:, None] for a, b in zip(on, on[1:])])
    path = v[left][tree.query(path)[1]]
    for _ in range(30):
        path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
    distance = cKDTree(path).query(folded)[0]
    cap = 1 - smooth_step(0.3, 1.0, np.linalg.norm((folded - (0.240, 0.025, 1.395)) / (0.075, 0.10, 0.085), axis=1))
    height = 0.007 * cap * smooth_step(0.0, 0.016, distance) - 0.0055 * np.exp(-(distance / 0.0065) ** 2)
    return v + n * height[:, None]


def shape(raw, count, flat, muscle, relief, say=print):
    t = time.time()
    v = raw["verts"].astype(float)
    edges, tris = raw["edges"], raw["tris"]
    v[:, 2] -= v[:, 2].min()
    v *= HEIGHT / v[:, 2].max()
    adj = adjacency(len(v), edges)
    hands = np.zeros(len(v), bool)
    curl = np.zeros_like(v)
    for side in (1, -1):
        move, hand = fist(v, edges, adj, side)
        curl += move * hand[:, None]
        hands |= hand
    say("hands closed, %.0f s" % (time.time() - t))
    weights = [arm_weights(v, adj, side) for side in (1, -1)]
    arms = (weights[0][0] + weights[1][0]) > 0.5
    closed = v + curl
    closed = closed + (relax(adj, closed, 6) - closed) * hands[:, None]
    posed = sum(pose_arm(closed, arm, forearm, side) for side, (arm, forearm) in zip((1, -1), weights))
    both = np.clip(weights[0][0] + weights[1][0], 0, 1)[:, None]
    fitted = proportions(v, arms)
    fitted = fitted * (1 - both) + closed * both + posed
    elbows = 1 - smooth_step(0.045, 0.085, np.linalg.norm(np.abs(fitted * (1, 0, 0)) + fitted * (0, 1, 1) - POSE[1], axis=1))
    fitted = relax(adj, fitted, 90, elbows)
    say("posed and fitted, %.0f s" % (time.time() - t))

    def blob(centre, radius):
        d = np.linalg.norm((np.abs(fitted * (1, 0, 0)) + fitted * (0, 1, 1) - centre) / radius, axis=1)
        return 1 - smooth_step(0.6, 1.0, d)

    # a mannequin, as the references: nothing between the legs, no navel pit or nipples
    plain = np.maximum(blob((0.0, -0.095, 0.895), (0.075, 0.075, 0.085)),
                       blob((0.088, -0.135, 1.335), (0.022, 0.05, 0.022)))
    fitted = muscles(fitted, tris, adj, muscle, plain)
    fitted = relax(adj, fitted, 900, blob((0.0, -0.05, 0.885), (0.06, 0.09, 0.06)))
    feet = 1 - smooth_step(0.09, 0.14, fitted[:, 2])
    fine = np.maximum(hands * smooth_step(0.0, 0.5, both[:, 0]), feet)
    fitted, label = planes(fitted, tris, edges, count, flat, fine)
    toes = (1 - smooth_step(0.035, 0.06, fitted[:, 2])) * (1 - smooth_step(-0.10, -0.07, fitted[:, 1]))
    fitted = relax(adj, fitted, 12, np.maximum(toes, hands * smooth_step(0.5, 0.9, both[:, 0])))
    fitted = relax(adj, fitted, 2)
    # the muscle borders of the references, drawn as flat charts (charts.py), pressed on top of the planes
    n = normals(relax(adj, fitted, 20), tris)
    body = 1 - smooth_step(0.15, 0.6, both[:, 0])
    pressed = np.zeros(len(fitted))
    for chart, part in ((charts.front_chart(), 1.0), (charts.back_chart(), 0.65)):
        pressed += chart(np.abs(fitted[:, 0]), fitted[:, 1], fitted[:, 2]) * part
    fitted = fitted + n * (pressed * relief * body)[:, None]
    fitted = shoulders(fitted, tris, adj)
    fitted = relax(adj, fitted, 4)
    fitted[:, 2] -= fitted[:, 2].min()
    say("muscles and planes, %.0f s" % (time.time() - t))
    return fitted


def main():
    ap = argparse.ArgumentParser()
    made = os.path.join(ROOT, "models", "standard_body")
    ap.add_argument("--in", dest="source", default=os.path.join(made, "base_raw.npz"))
    ap.add_argument("--out", default=os.path.join(made, "base_shaped.npz"))
    ap.add_argument("--planes", type=int, default=380)
    ap.add_argument("--flat", type=float, default=0.7)
    ap.add_argument("--muscle", type=float, default=0.8)
    ap.add_argument("--relief", type=float, default=0.75)
    a = ap.parse_args()
    raw = np.load(a.source)
    verts = shape(raw, a.planes, a.flat, a.muscle, a.relief)
    np.savez_compressed(a.out, verts=verts.astype(np.float32), tris=raw["tris"], edges=raw["edges"], sharp=SHARP)
    print("shaped %d points into %s" % (len(verts), a.out))


if __name__ == "__main__":
    main()
