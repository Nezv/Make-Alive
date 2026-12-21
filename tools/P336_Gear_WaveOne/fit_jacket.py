"""P336: the military field jacket fitted to a survivor (P258 fit.py's method, adapted to the Tripo patch mesh).

1. the sleeve centrelines from the cuffs (slices across the sleeve, patches included);
2. scale from the item's setting, placed resting on the shoulders (shift front-back by the least cloth inside);
3. the body's arms aimed into the sleeves (upper arm, then forearm, least squares along the centreline);
4. cloth let out off the skin, a neck tube, a head ellipsoid and the wave3 polo (smooth membrane);
5. weights: sleeve from its arm's skin, trunk from the trunk's skin, blended across the armhole; unposed to rest."""
import json

import bpy
import numpy as np
from mathutils import Matrix, Vector

import gear
import gearlib as gl
import fitkit as fk

ARM = gl.ARM


def sleeve_track(V, F, cuff, inward, step=0.012, r_lim=0.09, stop_ratio=1.55, max_len=0.62):
    """Centreline from a cuff into the body: each cut is all the slice points within r_lim of the last centre."""
    d = np.asarray(inward, float)
    d /= np.linalg.norm(d)
    p = np.asarray(cuff, float) + d * 0.025
    C, R = [], []
    walked = 0.025
    while walked < max_len:
        loops = fk.slice_loops(V, F, p, d)
        if not loops:
            break
        pts = np.vstack(loops)
        ref = C[-1] if C else np.asarray(cuff, float)
        sel = np.linalg.norm(pts - ref, axis=1) < r_lim
        if sel.sum() < 4:
            break
        P = pts[sel]
        cn = P.mean(0)
        cn = cn - ((cn - p) @ d) * d
        r2 = P - cn
        r2 = r2 - np.outer(r2 @ d, d)
        r = float(np.percentile(np.linalg.norm(r2, axis=1), 85))
        if len(R) >= 3 and r > stop_ratio * np.median(R[-5:]):
            break
        if C and np.linalg.norm(cn - C[-1]) > 2.2 * step:
            break
        C.append(cn)
        R.append(r)
        if len(C) >= 3:
            nd = C[-1] - C[-3]
            nd /= np.linalg.norm(nd)
            d = 0.55 * d + 0.45 * nd
            d /= np.linalg.norm(d)
        p = cn + d * step
        walked += step
    return np.array(C), np.array(R)


# ---- helpers from P258 fit.py ----------------------------------------------------------------------------------------

def girth(P):
    return (np.percentile(np.abs(P[:, 0]), 97), (np.percentile(P[:, 1], 98) - np.percentile(P[:, 1], 2)) / 2)


def along(C, start, length):
    """The point of polyline C (cuff first, extended past both ends) at `length` from `start`, walking towards the cuff."""
    ext = np.vstack([C[0] - (C[1] - C[0]) / np.linalg.norm(C[1] - C[0]) * 0.4, C,
                     C[-1] + (C[-1] - C[-2]) / np.linalg.norm(C[-1] - C[-2]) * 0.4])
    pts = ext[::-1]
    dist = np.linalg.norm(pts - start, axis=1)
    for i in range(int(np.argmin(dist)), len(pts) - 1):
        if dist[i + 1] >= length:
            a, b = pts[i], pts[i + 1]
            d_, f_ = b - a, a - start
            qa, qb, qc = d_ @ d_, 2 * f_ @ d_, f_ @ f_ - length ** 2
            u = (-qb + np.sqrt(max(qb * qb - 4 * qa * qc, 0))) / (2 * qa)
            return a + np.clip(u, 0, 1) * d_
    return pts[-1]


def to_line(X, C):
    A, AB = C[:-1], C[1:] - C[:-1]
    t = np.clip(np.einsum('nmk,mk->nm', X[:, None, :] - A[None], AB) / np.einsum('mk,mk->m', AB, AB)[None], 0, 1)
    return np.linalg.norm(X[:, None, :] - (A[None] + t[..., None] * AB[None]), axis=-1).min(1)


def around(d0, span=50.0, step=2.5):
    d0 = d0 / np.linalg.norm(d0)
    u = np.cross(d0, [0.0, 0.0, 1.0]) if abs(d0[2]) < 0.9 else np.cross(d0, [1.0, 0.0, 0.0])
    u /= np.linalg.norm(u)
    v = np.cross(d0, u)
    a = np.tan(np.radians(np.arange(-span, span + 1e-6, step)))
    D = d0[None, None] + a[:, None, None] * u[None, None] + a[None, :, None] * v[None, None]
    D = D.reshape(-1, 3)
    return D / np.linalg.norm(D, axis=1, keepdims=True)


def on_line(start, length, d0, C, t0):
    D = around(d0)
    t = np.linspace(t0, 1.0, 8)
    X = start[None, None] + D[:, None] * (t[None, :, None] * length)
    cost = (to_line(X.reshape(-1, 3), C) ** 2).reshape(len(D), len(t)).mean(1)
    return D[int(np.argmin(cost))], float(np.sqrt(cost.min()))


def aim(rig, bone, target_dir):
    pb = rig.pose.bones[bone]
    child = {'upperarm': 'lowerarm', 'lowerarm': 'hand'}[bone[:-2]] + bone[-2:]
    rot = (rig.pose.bones[child].head - pb.head).rotation_difference(Vector(target_dir))
    pb.matrix = Matrix.Translation(pb.head) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
    bpy.context.view_layer.update()


def unpose(P, W, A):
    M = np.einsum('vg,gij->vij', W, A)
    ph = np.concatenate([P, np.ones((len(P), 1))], 1)
    return np.linalg.solve(M, ph[:, :, None])[:, :3, 0]


def neck_tube(B, BT, Wb, groups, gix, J, size):
    """A tube from the skin's neck cut up to the head, so the collar has a neck to clear (P258)."""
    Vw, Tw, inv = fk.weld(B, BT, 1e-5)
    loop = max(fk.rims(Vw, Tw), key=lambda r: r[1][2])[0]
    Rm = Vw[loop]
    cy = J['neck_01'][1]
    ang = np.arctan2(Rm[:, 1] - cy, Rm[:, 0])
    o = np.argsort(ang)
    K = 36
    th = np.linspace(-np.pi, np.pi, K, endpoint=False)
    rim = np.stack([np.interp(th, ang[o], Rm[o, d], period=2 * np.pi) for d in range(3)], 1)
    first = np.array([np.nonzero(inv == loop[np.argmin(np.linalg.norm(Rm - p, axis=1))])[0][0] for p in rim])
    w_rim = Wb[first]
    r_n = 0.054 * size
    z_top = J['head'][2] + 0.03 * size
    z_c = rim[:, 2].max() + 0.01
    rings, wts = [], []
    keys = [(J['neck_01'][2], 'neck_01'), (J['neck_02'][2], 'neck_02'), (J['head'][2], 'head')]

    def bone_w(z):
        w = np.zeros(len(groups), np.float32)
        zs = [k[0] for k in keys]
        if z <= zs[0]:
            w[gix['neck_01']] = 1
        elif z >= zs[-1]:
            w[gix['head']] = 1
        else:
            i = int(np.searchsorted(zs, z)) - 1
            u = (z - zs[i]) / (zs[i + 1] - zs[i])
            w[gix[keys[i][1]]] = 1 - u
            w[gix[keys[i + 1][1]]] = u
        return w

    for t in np.linspace(0, 1, 7):
        sm = t * t * (3 - 2 * t)
        zz = (1 - sm) * rim[:, 2] + sm * z_c
        yc = np.interp(zz, [J['neck_01'][2], J['neck_02'][2]], [J['neck_01'][1], J['neck_02'][1]])
        circ = np.stack([r_n * np.cos(th), yc + r_n * np.sin(th), zz], 1)
        P_ = (1 - sm) * rim + sm * circ
        P_[:, 2] = zz
        rings.append(P_)
        wts.append(np.array([(1 - sm) * w_rim[k] + sm * bone_w(zz[k]) for k in range(K)]))
    for zz in np.linspace(z_c, z_top, 5)[1:]:
        yc = np.interp(zz, [J['neck_01'][2], J['neck_02'][2], J['head'][2]],
                       [J['neck_01'][1], J['neck_02'][1], J['head'][1]])
        rings.append(np.stack([r_n * np.cos(th), yc + r_n * np.sin(th), np.full(K, zz)], 1))
        wts.append(np.array([bone_w(zz)] * K))
    X = np.vstack(rings)
    W = np.vstack(wts)
    T = []
    for j in range(len(rings) - 1):
        for k in range(K):
            a, b, c, d = j * K + k, j * K + (k + 1) % K, (j + 1) * K + (k + 1) % K, (j + 1) * K + k
            T += [(a, b, c), (a, c, d)]
    T = np.array(T)
    n = np.cross(X[T[0, 1]] - X[T[0, 0]], X[T[0, 2]] - X[T[0, 0]])
    if n @ (X[T[0, 0]] - np.array([0, cy, X[T[0, 0], 2]])) < 0:
        T = T[:, ::-1]
    return X, T, W / W.sum(1, keepdims=True)


def fit(name, it, sex, bd, Vw, Fw, E, deg, tex):
    rig, skin = bd['rig'], bd['skin']
    B, BT, J, REST, nB = bd['B'], bd['BT'], bd['J'], bd['REST'], len(bd['B'])
    scale = it['scale'][sex]
    clear_body = it.get('clear_body', 0.010)
    clear_polo = it.get('clear_polo', 0.007)
    nV = len(Vw)
    nF = len(Fw)
    size = (J['neck_01'][2] - J['pelvis'][2]) / (1.431 - 0.928)

    # groups (skin's own plus the neck/head bones the tube and the collar weights use)
    arm = gl.body_arms(bd)
    arm_w = {s: arm[s] for s in (1, -1)}
    old_groups, old_Wb = list(bd['groups']), bd['Wb']
    groups = list(old_groups)
    for n in ('neck_01', 'neck_02', 'head'):
        if n not in groups:
            groups.append(n)
    gix = {n: i for i, n in enumerate(groups)}
    bd['groups'] = groups                 # build.finish binds with bd['groups']
    Wb = np.zeros((nB, len(groups)), np.float32)
    Wb[:, :len(old_groups)] = old_Wb

    # neck tube and head ellipsoid (rest frame)
    X_n, T_n, W_n = neck_tube(B, BT, Wb, groups, gix, J, size)
    Bc = np.vstack([B, X_n])
    BTc = np.vstack([BT, T_n + nB])
    Wc = np.vstack([Wb, W_n])
    HEAD_C = J['head'] + np.array([0.0, -0.012, 0.078]) * size
    HEAD_AX = np.array([0.080, 0.100, 0.116]) * size + 0.012
    gl.log(name, sex, 'body', 'size', round(float(size), 3), 'neck tube', len(X_n), 'pts to z', round(float(X_n[:, 2].max()), 3),
           'head centre', np.round(HEAD_C, 3).tolist())

    # ---- 1. sleeve centrelines and membership ----------------------------------------------------------------------
    sleeves = {}
    for s in (1, -1):
        xm = float((s * Vw[:, 0]).max())
        cuff = Vw[s * Vw[:, 0] > xm - 0.03].mean(0)
        inward = fk.cuff_inward(Vw, cuff, 0.12)
        C, R = sleeve_track(Vw, Fw, cuff, inward)
        assert len(C) >= 4, f'sleeve track too short on side {s}'
        t, q, d = fk.polyline_param(C, Vw)
        cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        rad = np.interp(t, cum, R)
        member = (d < 1.7 * rad) & (t < cum[-1] - 0.01) & (Vw[:, 0] * s > 0)
        sleeves[s] = dict(cuff=cuff, line=C, radius=R, member=member)
        gl.log(name, sex, 'sleeve', 'L' if s > 0 else 'R', 'cuff', np.round(cuff, 3).tolist(), len(C), 'cuts to',
               np.round(C[-1], 3).tolist(), int(member.sum()), 'verts, radius', round(float(R.min()), 3), round(float(R.max()), 3))
    sleeve_any = sleeves[1]['member'] | sleeves[-1]['member']
    torso = ~sleeve_any

    # ---- 2. scale (item setting) and place resting on the shoulders -------------------------------------------------
    bvh_rest = gl.bvh_of(B, BT)
    arm_all = arm_w[1] + arm_w[-1]
    trunk_rest = arm_all[BT].max(1) <= 0.35
    bvh_tr = gl.bvh_of(B, BT[trunk_rest])

    def body_field(P):
        return gl.sd_body(P, B, bvh_tr, reach=0.25)

    band = (0.10 * size, 0.14 * size)
    b_top = float(B[(np.abs(B[:, 0]) > band[0]) & (np.abs(B[:, 0]) < band[1]) &
                    (np.abs(B[:, 1] - J['neck_01'][1]) < 0.06), 2].max())
    armpit_b = J['upperarm_l'][2] - 0.08 * size
    bm = (B[:, 2] > armpit_b - 0.06) & (B[:, 2] < armpit_b) & (arm_all < 0.3)
    b_hw, b_hd = girth(B[bm])
    gm = torso & (np.abs(Vw[:, 0]) * scale > band[0]) & (np.abs(Vw[:, 0]) * scale < band[1])
    z_sh = float(np.percentile(Vw[gm, 2], 99))
    dz = b_top + clear_body - z_sh * scale
    probe = np.random.default_rng(1).choice(np.nonzero(torso)[0], min(2500, int(torso.sum())), replace=False)

    def cost(dy):
        P = Vw[probe] * scale + np.array([0.0, dy, dz])
        sd, _ = gl.sd_body(P, B, bvh_tr, reach=0.25)
        ok = np.isfinite(sd)
        pen = np.maximum(0.0, clear_body - sd[ok])
        gap = np.maximum(0.0, sd[ok] - clear_body)
        c = float((pen ** 2).mean() + 0.1 * (gap ** 2).mean())
        return c, float(np.percentile(pen, 99)) if pen.any() else 0.0, float(np.median(gap))

    best = None
    for dy in np.arange(-0.08, 0.081, 0.01):
        c = cost(dy)
        if best is None or c[0] < best[0][0]:
            best = (c, float(dy))
    for dy in np.arange(best[1] - 0.008, best[1] + 0.0081, 0.004):
        c = cost(float(dy))
        if c[0] < best[0][0]:
            best = (c, float(dy))
    (_, pen99, gap50), dy = best
    T_fit = np.array([0.0, dy, dz])
    P = Vw * scale + T_fit
    P0 = P.copy()

    def place(X):
        return X * scale + T_fit

    gl.log(name, sex, 'place', 'scale', scale, 'dy', round(dy, 4), 'dz', round(dz, 4), 'b_top', round(b_top, 4),
           'trunk pen99', round(pen99 * 1000, 1), 'mm, gap50', round(gap50 * 1000, 1), 'mm')

    # ---- 3. arms aimed into the sleeves ----------------------------------------------------------------------------
    arm_dirs = {}
    for s, tag in ((1, 'l'), (-1, 'r')):
        C = place(sleeves[s]['line'])
        Cx = np.vstack([C[0] - (C[1] - C[0]) / np.linalg.norm(C[1] - C[0]) * 0.4, C,
                        C[-1] + (C[-1] - C[-2]) / np.linalg.norm(C[-1] - C[-2]) * 0.4])
        S = np.array(rig.pose.bones[f'upperarm_{tag}'].head)
        L1 = (rig.pose.bones[f'lowerarm_{tag}'].head - rig.pose.bones[f'upperarm_{tag}'].head).length
        L2 = (rig.pose.bones[f'hand_{tag}'].head - rig.pose.bones[f'lowerarm_{tag}'].head).length
        d1, e1 = on_line(S, L1, along(C, S, L1) - S, Cx, 0.35)
        aim(rig, f'upperarm_{tag}', d1)
        En = np.array(rig.pose.bones[f'lowerarm_{tag}'].head)
        d2, e2 = on_line(En, L2, along(C, En, L2) - En, Cx, 0.1)
        aim(rig, f'lowerarm_{tag}', d2)
        arm_dirs[tag] = dict(upper=d1.round(4).tolist(), lower=d2.round(4).tolist(),
                             upper_err_mm=round(e1 * 1000, 1), lower_err_mm=round(e2 * 1000, 1))
        gl.log(name, sex, 'arm', tag, 'upper', round(float(np.degrees(np.arcsin(-d1[2]))), 1), 'deg below level',
               round(e1 * 1000, 1), 'mm off centre (rms), forearm', round(e2 * 1000, 1), 'mm; wrist',
               np.round(np.array(rig.pose.bones[f'hand_{tag}'].head), 3).tolist(),
               'cuff', np.round(place(sleeves[s]['cuff'][None])[0], 3).tolist())
    POSE = gl.pose_matrices(rig)
    A_fit = gl.mats(POSE, groups, REST)
    A_rest = gl.mats({n: REST[n] for n in REST}, groups, REST)
    Bf = gl.lbs(Bc, Wc, A_fit)
    Bp_blender, _ = gl.posed(rig, skin)
    gl.log(name, sex, 'pose', 'numpy vs Blender skin',
           round(float(np.abs(Bf[:nB] - Bp_blender).max() * 1000), 2), 'mm apart')
    bvh_fit = gl.bvh_of(Bf, BTc)

    def head_sd(P_, A):
        H = A[gix['head']]
        c = H[:3, :3] @ HEAD_C + H[:3, 3]
        q = (P_ - c) @ H[:3, :3]
        f = np.linalg.norm(q / HEAD_AX, axis=1)
        r = np.linalg.norm(q, axis=1)
        sd_ = r - r / np.maximum(f, 1e-9)
        g = q / HEAD_AX ** 2
        n_ = g @ H[:3, :3].T
        return sd_, n_ / np.maximum(np.linalg.norm(n_, axis=1, keepdims=True), 1e-9)

    def sd_full(P_, reach=0.15):
        sd, n = gl.sd_body(P_, Bf, bvh_fit, reach=reach)
        hs, hn = head_sd(P_, A_fit)
        use = hs < sd
        sd[use], n[use] = hs[use], hn[use]
        return sd, n

    # the wave3 polo, worn under the jacket, posed with the body
    with bpy.data.libraries.load(str(gear.POLO[sex])) as (src, dst):
        dst.objects = [f'polo_{sex}_LOD0']
    polo = dst.objects[0]
    bpy.context.scene.collection.objects.link(polo)
    polo.parent = rig
    for m in polo.modifiers:
        if m.type == 'ARMATURE':
            m.object = rig
    Qp, QTp = gl.posed(rig, polo)
    QTp, n_flip = fk.outward(Qp, QTp, Bf[:nB], BT)
    bvh_polo = gl.bvh_of(Qp, QTp)
    gl.log(name, sex, 'polo', len(QTp), 'tris,', n_flip, 'turned to face out')

    # ---- 4. clearance: body (+neck tube + head) and polo -----------------------------------------------------------
    def body_field_fit(P_):
        return sd_full(P_, 0.15)

    def polo_field(P_):
        sd = np.full(len(P_), np.inf)
        n = np.zeros_like(P_)
        for i, p in enumerate(P_):
            loc, nn, fi, d = bvh_polo.find_nearest(Vector(p), 0.06)
            if loc is not None:
                sd[i] = d if (Vector(p) - loc).dot(nn) >= 0 else -d
                n[i] = nn[:]
        return sd, n

    moved_any = np.zeros(nV, bool)
    worst_body, worst_polo = 0.0, 0.0
    for k, (field, clear, rounds) in enumerate(((body_field_fit, clear_body, 6),
                                               (polo_field, clear_polo, 4),
                                               (body_field_fit, clear_body, 4),
                                               (polo_field, clear_polo, 3),
                                               (body_field_fit, clear_body, 3))):
        P_pre = P.copy()
        P, k_moved, w = gl.clear_of(P, field, clear, E, deg, rounds=rounds, iters=600)
        if k == 0:
            worst_body = w
        if k == 1:
            worst_polo = w
        moved_any |= (np.linalg.norm(P - P_pre, axis=1) > 1e-6)
        gl.log(name, sex, 'clear', 'body' if field is body_field_fit else 'polo',
               'round', k + 1, 'moved', k_moved, 'worst', round(w * 1000, 1), 'mm sd')
    mv = np.linalg.norm(P - P0, axis=1)
    moved_count = int((mv > 1e-4).sum())
    sd_end, _ = sd_full(P, 0.15)
    inside_rest = int((sd_end < -0.002).sum())
    p_sd, _ = polo_field(P)
    inside_polo = int((p_sd < -0.002).sum())

    # ---- 5. weights and unpose ------------------------------------------------------------------------------------
    arm_c = {s: np.concatenate([arm_w[s], np.zeros(len(X_n))]) for s in (1, -1)}

    def transfer(P_, keep_vertex):
        keep = keep_vertex[BTc].all(1)
        T = BTc[keep]
        bvh = gl.bvh_of(Bf, T)
        Wout = np.zeros((len(P_), len(groups)), np.float32)
        hs, _ = head_sd(P_, A_fit)
        for i, p in enumerate(P_):
            loc, _, fi, d = bvh.find_nearest(Vector(p))
            Wout[i] = gl.bary_at(Bf, T, fi, loc) @ Wc[T[fi]]
            if hs[i] < d:
                u = float(np.clip((d - hs[i]) / 0.04, 0, 1))
                Wout[i] *= 1 - u
                Wout[i, gix['head']] += u
        return Wout

    W_t = transfer(P, (arm_c[1] < 0.5) & (arm_c[-1] < 0.5))
    W_a = {s: transfer(P, arm_c[s] >= 0.15) for s in (1, -1)}
    blend = np.zeros(nV)
    side = np.where(P[:, 0] >= 0, 1, -1)
    for s in (1, -1):
        m = gl.smooth_W(sleeves[s]['member'].astype(float)[:, None], E, 12, 0.5)[:, 0]
        m = np.where(sleeves[s]['member'], np.maximum(m, fk.smoothstep(0.0, 1.0, m * 2)), m)
        blend = np.where(side == s, np.maximum(blend, m), blend)
    Wa = np.where((side == 1)[:, None], W_a[1], W_a[-1])
    W = W_t * (1 - blend[:, None]) + Wa * blend[:, None]
    W = gl.top(gl.smooth_W(W, E, 3, 0.5), 4)
    rest = unpose(P, W, A_fit)
    roundtrip = float(np.abs(gl.lbs(rest, W, A_fit) - P).max())

    gl.set_pose(rig, None)
    bpy.data.objects.remove(polo, do_unlink=True)

    rep = dict(kind='jacket', scale=scale, dy=round(dy, 4), dz=round(dz, 4), b_top=round(b_top, 4),
               z_shoulder_src=round(z_sh, 4), clear_body=clear_body, clear_polo=clear_polo,
               girth_body=[round(float(b_hw), 4), round(float(b_hd), 4)],
               moved=int(moved_any.sum()), displaced=moved_count, moved_mean_mm=round(float(mv.mean()) * 1000, 2),
               moved_max_mm=round(float(mv.max()) * 1000, 1),
               deepest_in_mm=round(-worst_body * 1000, 1), deepest_polo_in_mm=round(-worst_polo * 1000, 1),
               inside_rest=inside_rest, inside_polo=inside_polo,
               rest_roundtrip_mm=round(roundtrip * 1000, 4), arms=arm_dirs,
               sleeves={k: dict(cuts=int(len(v['line'])), members=int(v['member'].sum())) for k, v in
                        (('L', sleeves[1]), ('R', sleeves[-1]))})
    gl.log(name, sex, 'FIT', {k: rep[k] for k in ('scale', 'dy', 'dz', 'moved', 'deepest_in_mm', 'moved_max_mm',
                                                  'inside_rest', 'inside_polo')})
    return rest, W, rep
