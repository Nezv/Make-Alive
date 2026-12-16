"""P037 (ZOM-03): the zombie body of library/references/ref_body_zombie.jpg (Nez 12-12). Blender only.

Emaciated, skin tight over the bones (ribs, sternum, collarbones, neck tendons), sunken cheeks and temples, bald,
a screaming open jaw, long sinewy arms, long clawed fingers. Built on the survivors' MetaHuman bodies:

  1. ZombieProportions  the rest pose itself changes: longer upper arms, forearms, metacarpals and fingers and a
                        slightly longer neck. The bones move with the mesh (same names, same orientations), so the
                        zombie mesh keeps the MetaHuman skeleton; Unreal plays the shared animations on it with the
                        mesh's own bone lengths (translation retargeting "Skeleton" on the arm / finger chains).
  2. ZombieGaunt        shape key (0..1): fat and muscle gone, the bones show.
  3. ZombieJaw          shape key (0..1): the scream; the jaw swings ~30 degrees on the jaw joint, lips drawn back,
                        lower teeth and tongue with it. The head has no jaw bone, so the morph is the jaw.
  4. ZombieTeeth        shape key (0..1): long, uneven teeth.

Run:  python tools/P035_ZombieLook_WaveOne/zombies/build_zombie_body.py all      (both sexes through the Blender slots, then the sheet)
      SEX=F blender -b --python tools/P035_ZombieLook_WaveOne/zombies/build_zombie_body.py            (one sex)
Writes assets/zombies/body/ZombieBody_<S>.npz  (rest after proportions, the three deltas, the new bone heads)
                           ZombieBody_<S>_Body.fbx / _Head.fbx (skinned, rest = zombie proportions, keys on)
       work/gated/zombies/work_body/*.png and work/gated/zombies/zombie_body_sheet_4x2.png
Units metres, the body faces -Y, Z up, the character's left is +X.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUTA = os.path.join(ROOT, "assets", "zombies", "body")
OUTG = os.path.join(ROOT, "work", "gated", "zombies")
WORK = os.path.join(OUTG, "work_body")
REF = os.path.join(ROOT, "library", "references", "ref_body_zombie.jpg")
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}
PLAIN = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
BLENDER = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "blender-5.3.0-windows-x64", "blender.exe")

# the plain mesh's parts (same topology for both sexes)
HEAD_SKIN = (33040, 44565)
MOUTH_BAG = (32460, 33040)
INNER = (44574, 48345)            # teeth, gums, tongue (islands inside the mouth)
EYEBALLS = ((48345, 48731), (48731, 49117))   # L (+x) ball + iris, R
LASHES_START = 49447              # individual lash strips (same start on F 51621 and M 51617)
CARDS_BASE = [(32334, 32460), (44565, 44574), (49117, 49447)]   # lids/tearlines ride on skin

# 1. proportions: (bone, end joint or None = continue the parent's direction, factor)
FINGERS = ("index", "middle", "ring", "pinky")


def stretch_table():
    t = []
    for s in ("l", "r"):
        t += [(f"upperarm_{s}", f"lowerarm_{s}", 1.07), (f"lowerarm_{s}", f"hand_{s}", 1.16)]
        for f in FINGERS:
            t += [(f"{f}_metacarpal_{s}", f"{f}_01_{s}", 1.10), (f"{f}_01_{s}", f"{f}_02_{s}", 1.30),
                  (f"{f}_02_{s}", f"{f}_03_{s}", 1.32), (f"{f}_03_{s}", None, 1.40)]
        t += [(f"thumb_01_{s}", f"thumb_02_{s}", 1.10), (f"thumb_02_{s}", f"thumb_03_{s}", 1.22), (f"thumb_03_{s}", None, 1.30)]
    t += [("neck_01", "neck_02", 1.10), ("neck_02", "head", 1.10)]
    return t


# =====================================================================================================================
# numpy helpers
# =====================================================================================================================
def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def gauss(d2, sig):
    return np.exp(-d2 / (2.0 * sig * sig))


def seg_param(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0.0, 1.0)
    return t, np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def polyline_dist(P, pts):
    best = np.full(len(P), 1e9)
    for a, b in zip(pts[:-1], pts[1:]):
        best = np.minimum(best, seg_param(P, a, b)[1])
    return best


def stretch_matrix(o, d, f):
    """affine 4x4: scale by f along unit d about point o."""
    M = np.eye(4)
    M[:3, :3] = np.eye(3) + (f - 1.0) * np.outer(d, d)
    M[:3, 3] = o - M[:3, :3] @ o
    return M


def apply(M, P):
    return P @ M[:3, :3].T + M[:3, 3]


# =====================================================================================================================
# Blender side
# =====================================================================================================================
def blender_main():
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree

    sys.stdout.reconfigure(line_buffering=True)
    sex = os.environ.get("SEX", "F")
    male = sex == "M"
    only_pics = os.environ.get("PICS_ONLY") == "1"
    os.makedirs(OUTA, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    rep = {"sex": sex}

    # ------------------------------------------------------------------------------------------------ load
    bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
    sc = bpy.context.scene
    skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
    rig = bpy.data.objects["root"]
    rig.data.pose_position = "REST"
    n_body = len(skin.data.vertices)
    with bpy.data.libraries.load(PLAIN[sex]) as (src, dst):
        dst.meshes = list(src.meshes)
    pm = max(dst.meshes, key=lambda m: len(m.vertices))
    NP = len(pm.vertices)
    P0 = np.empty(NP * 3)
    pm.vertices.foreach_get("co", P0)
    P0 = P0.reshape(-1, 3)
    pm.calc_loop_triangles()
    tri = np.empty(len(pm.loop_triangles) * 3, int)
    pm.loop_triangles.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    edges = np.empty(len(pm.edges) * 2, int)
    pm.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    bones = list(rig.data.bones)
    BI = {b.name: i for i, b in enumerate(bones)}
    H0 = np.array([b.head_local[:] for b in bones])
    T0 = np.array([b.tail_local[:] for b in bones])
    par = np.array([BI[b.parent.name] if b.parent else -1 for b in bones])
    J0 = {b.name: H0[i] for i, b in enumerate(bones)}
    print("loaded", sex, NP, n_body, len(bones), "bones")

    # weights for every point: body from the skin's groups, head parts rigid to `head` blended into the neck
    K = 8
    WI = np.zeros((NP, K), int)
    WW = np.zeros((NP, K))
    gname = {g.index: g.name for g in skin.vertex_groups}
    for v in skin.data.vertices:
        gs = sorted(((g.weight, BI[gname[g.group]]) for g in v.groups if g.weight > 1e-4 and gname[g.group] in BI), reverse=True)[:K]
        tot = sum(w for w, _ in gs) or 1.0
        for k, (w, b) in enumerate(gs):
            WI[v.index, k] = b
            WW[v.index, k] = w / tot
    kd_body = KDTree(n_body)
    for i in range(n_body):
        kd_body.insert(Vector(P0[i]), i)
    kd_body.balance()
    hb = BI["head"]
    zn_lo, zn_hi = J0["neck_01"][2], J0["neck_02"][2] + 0.01
    for i in range(n_body, NP):
        t = float(ss(zn_lo, zn_hi, P0[i, 2])) if i < HEAD_SKIN[1] else 1.0
        acc = {}
        if t < 1.0:
            found = kd_body.find_n(Vector(P0[i]), 3)
            tw = sum(1.0 / (d + 2e-3) for _, _, d in found)
            for _, j, d in found:
                for k in range(K):
                    if WW[j, k] > 0:
                        acc[WI[j, k]] = acc.get(WI[j, k], 0.0) + WW[j, k] * (1.0 / (d + 2e-3)) / tw * (1 - t)
        acc[hb] = acc.get(hb, 0.0) + t
        items = sorted(acc.items(), key=lambda kv: -kv[1])[:K]
        tot = sum(w for _, w in items)
        for k, (b, w) in enumerate(items):
            WI[i, k] = b
            WW[i, k] = w / tot

    def wsum(pred):
        m = np.array([1.0 if pred(b.name) else 0.0 for b in bones])
        return (m[WI] * WW).sum(1)

    CARDS = CARDS_BASE + [(LASHES_START, NP)]
    # ------------------------------------------------------------------------------------------------ 1. proportions
    S = {b: (e, f) for b, e, f in stretch_table()}
    M = np.zeros((len(bones), 4, 4))
    done = np.zeros(len(bones), bool)

    def bone_M(i):
        if done[i]:
            return M[i]
        Mp = bone_M(par[i]) if par[i] >= 0 else np.eye(4)
        name = bones[i].name
        Mi = Mp.copy()
        if name in S:
            end, f = S[name]
            if end is None:  # last phalanx: continue the previous segment's direction
                d = unit(J0[name] - J0[bones[par[i]].name])
            else:
                d = unit(J0[end] - J0[name])
            Mi = Mp @ stretch_matrix(J0[name], d, f)
        M[i] = Mi
        done[i] = True
        return Mi

    for i in range(len(bones)):
        bone_M(i)
    H1 = np.array([apply(M[par[i]], H0[i][None])[0] if par[i] >= 0 else H0[i] for i in range(len(bones))])
    T1 = T0 + (H1 - H0)
    P1 = np.zeros_like(P0)
    for k in range(K):
        w = WW[:, k]
        Mk = M[WI[:, k]]
        P1 += w[:, None] * (np.einsum("nij,nj->ni", Mk[:, :3, :3], P0) + Mk[:, :3, 3])
    J = {b.name: H1[i] for i, b in enumerate(bones)}
    rep["proportions"] = {"hand_l_moved_cm": float(np.linalg.norm(J["hand_l"] - J0["hand_l"]) * 100),
                          "middle_tip_moved_cm": float(np.linalg.norm(J["middle_03_l"] - J0["middle_03_l"]) * 100),
                          "head_moved_cm": float(np.linalg.norm(J["head"] - J0["head"]) * 100)}
    print("proportions", rep["proportions"])

    # ------------------------------------------------------------------------------------------------ welded normals, neighbours
    def normals(P):
        fn = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
        vn = np.zeros_like(P)
        for c in range(3):
            np.add.at(vn, tri[:, c], fn)
        key = np.round(P * 2e4).astype(np.int64)   # 0.05 mm: the UV-seam splits
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.ravel()
        acc = np.zeros((inv.max() + 1, 3))
        np.add.at(acc, inv, vn)
        return unit(acc[inv])

    N1 = normals(P1)
    kd1 = KDTree(NP)
    for i in range(NP):
        kd1.insert(Vector(P1[i]), i)
    kd1.balance()
    bvh1 = BVHTree.FromPolygons([tuple(v) for v in P1], [tuple(t) for t in tri])

    def neighbourhood(radius, ids):
        rows, cols, wts = [], [], []
        for i in ids:
            for _, j, d in kd1.find_range(Vector(P1[i]), radius):
                if N1[i] @ N1[j] > 0.3:
                    rows.append(i)
                    cols.append(j)
                    wts.append(math.exp(-(d * d) / (2 * (radius / 2.0) ** 2)))
        return np.array(rows), np.array(cols), np.array(wts)

    def smooth(d, nb, passes=1):
        rows, cols, wts = nb
        for _ in range(passes):
            acc = np.zeros_like(d)
            tw = np.zeros(len(d))
            np.add.at(acc, rows, d[cols] * wts[:, None])
            np.add.at(tw, rows, wts)
            m = tw > 0
            d = d.copy()
            d[m] = acc[m] / tw[m, None]
        return d

    skin_ids = np.r_[0:n_body, HEAD_SKIN[0]:HEAD_SKIN[1]]
    nb5 = neighbourhood(0.006, skin_ids)
    print("neighbourhood", len(nb5[0]))

    # ------------------------------------------------------------------------------------------------ landmarks
    P, N = P1, N1
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    is_body = np.zeros(NP, bool)
    is_body[:n_body] = True
    is_head = np.zeros(NP, bool)
    is_head[HEAD_SKIN[0]:HEAD_SKIN[1]] = True
    is_skin = is_body | is_head
    W_arm = wsum(lambda n: any(k in n for k in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist")))
    W_leg = wsum(lambda n: any(k in n for k in ("thigh", "calf", "foot", "ball", "toe", "ankle")))
    W_upper = wsum(lambda n: "upperarm" in n)
    W_fore = wsum(lambda n: "lowerarm" in n or "wrist" in n)
    W_hand = wsum(lambda n: any(k in n for k in ("hand", "thumb", "index", "middle", "ring", "pinky")))
    W_thigh = wsum(lambda n: "thigh" in n)
    W_calf = wsum(lambda n: "calf" in n)
    W_torso = np.clip(1.0 - W_arm - W_leg, 0, 1) * is_body
    eye = [P0[a:b].mean(0) for a, b in EYEBALLS]            # eyes do not move with the proportions? they do: use P
    eye = [P[a:b].mean(0) for a, b in EYEBALLS]
    eye_z = 0.5 * (eye[0][2] + eye[1][2])
    eye_y = 0.5 * (eye[0][1] + eye[1][1])
    eye_x = abs(eye[0][0])
    hs = np.where(is_head)[0]
    mid = hs[np.abs(x[hs]) < 0.006]
    nose = P[mid[np.argmin(y[mid])]]
    # the mouth hole of the head skin: its boundary loop nearest the mouth bag
    hf = tri[(tri >= HEAD_SKIN[0]).all(1) & (tri < HEAD_SKIN[1]).all(1)]
    e_all = np.sort(np.vstack([hf[:, [0, 1]], hf[:, [1, 2]], hf[:, [2, 0]]]), axis=1)
    eu, ec = np.unique(e_all, axis=0, return_counts=True)
    bnd = eu[ec == 1]
    bag_c = P[MOUTH_BAG[0]:MOUTH_BAG[1]].mean(0)
    adj_all = {}
    for a, b in bnd:
        adj_all.setdefault(int(a), []).append(int(b))
        adj_all.setdefault(int(b), []).append(int(a))
    seen, loops = set(), []
    for v in adj_all:
        if v in seen:
            continue
        cur, lp = v, []
        while cur not in seen:
            seen.add(cur)
            lp.append(cur)
            nxts = [n for n in adj_all[cur] if n not in seen]
            if not nxts:
                break
            cur = nxts[0]
        if len(lp) >= 30:
            arr = np.array(lp)
            c = P[arr].mean(0)
            if abs(c[0]) < 0.02 and abs(c[2] - bag_c[2]) < 0.03 and c[1] < bag_c[1]:
                loops.append(arr)
    mouth_ring = max(loops, key=len)
    kL = int(mouth_ring[np.argmax(x[mouth_ring])])
    kR = int(mouth_ring[np.argmin(x[mouth_ring])])
    corner = [P[kL], P[kR]]
    mouth_z = 0.5 * (corner[0][2] + corner[1][2])
    mouth_x = 0.5 * (corner[0][0] - corner[1][0])
    # the lip line: the ring's two chains between the corners
    mset = set(mouth_ring.tolist())
    chains = []
    for start in [n for n in adj_all[kL] if n in mset]:
        ch, prev, cur = [kL], kL, start
        while cur != kR and len(ch) < 2000:
            ch.append(cur)
            nxt = [n for n in adj_all[cur] if n != prev and n in mset]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
        ch.append(kR)
        chains.append(np.array(ch))
    chains.sort(key=lambda c: -z[c].mean())
    lip_up, lip_lo = chains[0], chains[1]
    chin = P[mid[(z[mid] < mouth_z - 0.02) & (z[mid] > mouth_z - 0.07)]]
    chin = chin[np.argmin(chin[:, 1])]
    # the jaw joint, in front of the ear
    tmj = np.array([0.0, eye_y + (0.083 if not male else 0.090), eye_z - (0.040 if not male else 0.044)])
    rep["landmarks"] = {"eye": [e.round(4).tolist() for e in eye], "nose": nose.round(4).tolist(), "corners": [c.round(4).tolist() for c in corner],
                        "chin": chin.round(4).tolist(), "tmj": tmj.round(4).tolist(), "lip_chains": [len(lip_up), len(lip_lo)]}
    print("landmarks", rep["landmarks"])

    # torso frame: the midline's front / back per height (1 cm bins)
    zb = np.arange(0.80, 1.50, 0.01)
    sel = is_body & (ax < 0.02) & (W_torso > 0.5)
    yf = np.array([y[sel & (np.abs(z - zz) < 0.008)].min() if (sel & (np.abs(z - zz) < 0.008)).any() else np.nan for zz in zb])
    yk = np.array([y[sel & (np.abs(z - zz) < 0.008)].max() if (sel & (np.abs(z - zz) < 0.008)).any() else np.nan for zz in zb])
    ok = ~np.isnan(yf) & ~np.isnan(yk)
    yc_z = np.interp(z, zb[ok], 0.5 * (yf[ok] + yk[ok]))
    phi = np.degrees(np.arctan2(ax, -(y - yc_z)))            # 0 front, 90 side, 180 back
    ks = 1.12 if male else 1.0

    # ================================================================================================ 2. ZombieGaunt
    D = np.zeros(NP)                                        # inward (-) / outward (+) along N, metres
    # --- rib cage: margin (inverted V from the xiphoid), ribs as sloped grooves, the sternum
    z_xi = J["spine_04"][2] + (0.040 if not male else 0.050)
    z_m = z_xi - 0.14 * ss(0, 85, phi) + 0.02 * ss(120, 180, phi)
    z_top = J["spine_05"][2] + 0.025
    above_m = ss(-0.015, 0.032, z - z_m)
    rib_band = above_m * (1 - ss(z_top - 0.035, z_top + 0.015, z))
    drop = np.where(phi < 70, 0.075 * ss(0, 70, phi) + 0.012, 0.087 * (1 - ss(70, 175, phi)))
    period = 0.028 if not male else 0.030
    u = (z + drop - z_xi) / period
    c = 0.5 + 0.5 * np.cos(2 * math.pi * u)
    ribs_vis = ss(8, 28, phi) * (1 - 0.75 * ss(115, 165, phi))
    torso_soft = W_torso * is_body
    D += torso_soft * rib_band * ribs_vis * (-0.0052 * (1 - c ** 1.4) - 0.0015) * ks
    # sternum ridge and its gutters, intercostal hollow just below the notch
    stern = torso_soft * ss(z_xi - 0.01, z_xi + 0.03, z) * (1 - ss(z_top + 0.04, z_top + 0.08, z)) * (phi < 42)
    D += stern * (0.0032 * gauss(x * x, 0.008) - 0.0050 * gauss((ax - 0.030) ** 2, 0.010)) * ks
    # --- the belly sucked in under the rib cage, the flanks pinched, the hip bones
    z_pel = J["pelvis"][2]
    belly = torso_soft * ss(0.0, 0.035, z_m - z) * ss(z_pel - 0.07, z_pel + 0.03, z)
    amp_b = -0.030 * (1 - ss(0, 95, phi)) - 0.012 * ss(0, 95, phi) * (1 - ss(110, 170, phi)) - 0.006
    D += belly * amp_b * ks
    crest = torso_soft * gauss((z - (z_pel + 0.035 - 0.02 * ss(30, 90, phi))) ** 2, 0.010) * ss(20, 50, phi) * (1 - ss(100, 140, phi))
    D += crest * 0.004 * ks
    # --- the bust (F) / the pecs (M) gone flat
    for sg in (1, -1):
        cand = np.where(is_body & (sg * x > 0.05) & (sg * x < 0.15) & (z > J["spine_04"][2]) & (z < J["spine_05"][2] + 0.04) & (W_torso > 0.6))[0]
        nip = P[cand[np.argmin(y[cand])]]
        r2 = (x - nip[0]) ** 2 + (z - nip[2]) ** 2
        D += is_body * (y < nip[1] + 0.09) * gauss(r2, 0.050 if not male else 0.045) * (-0.024 if not male else -0.008) * ss(-0.2, 0.4, -N[:, 1])
    # --- collarbones: ridge, hollow above (behind), hollow below
    def surf_line(pts_xz, y0=-0.6):
        out = []
        for px, pz in pts_xz:
            h = bvh1.ray_cast(Vector((px, y0, pz)), Vector((0, 1, 0)), 1.5)
            if h[0] is not None:
                out.append(np.array(h[0][:]))
        return np.array(out)
    for sg in (1, -1):
        s_ = "l" if sg > 0 else "r"
        x0, x1 = 0.020, abs(J[f"upperarm_{s_}"][0]) - 0.025
        zc0 = J[f"clavicle_{s_}"][2] + 0.012
        line = surf_line([(sg * (x0 + t * (x1 - x0)), zc0 + 0.008 * math.sin(t * math.pi) + 0.006 * t) for t in np.linspace(0, 1, 16)])
        dd = polyline_dist(P, line)
        front = ss(-0.2, 0.4, -N[:, 1] + 0.3 * N[:, 2])
        D += is_skin * front * (0.0030 * gauss(dd * dd, 0.0065)) * ks
        above = polyline_dist(P, line + np.array([0, 0.012, 0.024]))
        D += is_skin * (-0.011 * gauss(above ** 2, 0.014)) * (z > zc0) * ks
        below = polyline_dist(P, line + np.array([0, 0.004, -0.026]))
        D += is_skin * front * (-0.005 * gauss(below ** 2, 0.013)) * ks
    # --- neck: thin, the two tendons from behind the ears to the notch, the notch, the hollows behind
    zn0, zn1 = J["neck_01"][2] - 0.035, J["head"][2] + 0.01
    neck = is_skin * ss(zn0 - 0.02, zn0 + 0.01, z) * (1 - ss(zn1 - 0.02, zn1 + 0.01, z)) * (1 - W_arm)
    ync = np.interp(z, [zn0, zn1], [J["neck_01"][1] - 0.005, J["neck_02"][1]])
    psi = np.degrees(np.arctan2(ax, -(y - ync)))
    tz = np.clip((z - zn0) / (zn1 - zn0), 0, 1)
    psi_scm = 13 + 72 * tz ** 1.15
    D += neck * (-0.0055 + 0.0078 * gauss((psi - psi_scm) ** 2, 9.5) - 0.0055 * gauss((psi - psi_scm - 28) ** 2, 13.0) * (psi < 150)) * ks
    notch = neck * gauss(psi ** 2, 12.0) * gauss((z - (zn0 + 0.012)) ** 2, 0.012)
    D += notch * -0.0095 * ks
    if male:
        D += neck * gauss(psi ** 2, 8.0) * gauss((z - (zn0 + 0.062)) ** 2, 0.008) * 0.0045
    # --- arms: thin & sinewy between joints, bony elbows; legs the same, shins and knees stay
    for sg in (1, -1):
        s_ = "l" if sg > 0 else "r"
        side = (sg * x > 0)
        tU, _ = seg_param(P, J[f"upperarm_{s_}"], J[f"lowerarm_{s_}"])
        tF, _ = seg_param(P, J[f"lowerarm_{s_}"], J[f"hand_{s_}"])
        # sinew groove between bicep/tricep + thin arm
        arm_groove = gauss((N[:, 1]) ** 2, 0.30) * ss(0.15, 0.85, tU) * (1 - ss(0.85, 0.98, tU))
        D += side * is_body * W_upper * (-0.0075 * np.sin(np.pi * tU) ** 0.8 * (0.6 + 0.4 * ss(0.0, 0.5, tU)) - 0.0022 * arm_groove) * ks
        D += side * is_body * W_fore * (-0.0050 * np.sin(np.pi * np.clip(tF * 1.15, 0, 1)) ** 0.9) * ks
        tT, _ = seg_param(P, J[f"thigh_{s_}"], J[f"calf_{s_}"])
        tC, _ = seg_param(P, J[f"calf_{s_}"], J[f"foot_{s_}"])
        D += side * is_body * W_thigh * (-0.013 * np.sin(np.pi * tT) ** 0.7) * ks
        shin = ss(0.2, 0.8, -N[:, 1])
        D += side * is_body * W_calf * (-0.008 * np.sin(np.pi * tC) ** 0.8 * (1 - 0.8 * shin)) * ks
        # back of the hand: the tendons and knuckles show
        D += side * is_body * W_hand * -0.0014
    # --- buttocks, lower back, shoulder blades and spine
    back = torso_soft * ss(110, 160, phi)
    D += back * ss(z_pel - 0.15, z_pel - 0.05, z) * (1 - ss(z_pel + 0.0, z_pel + 0.05, z)) * -0.010
    D += is_body * W_thigh * ss(130, 170, phi) * (z > J["calf_l"][2] + 0.25) * -0.008 * ks
    spine_bumps = torso_soft * gauss(x * x, 0.007) * ss(150, 175, phi) * (0.5 + 0.5 * np.cos(2 * math.pi * (z - z_pel) / 0.034)) * (z > z_pel + 0.04) * (z < J["neck_01"][2])
    D += spine_bumps * 0.0022
    # --- face: cheeks and temples hollow, cheekbones and furrowed brow stand out, eye sockets deep
    face = is_head & (y < eye_y + 0.06)
    for sg in (1, -1):
        e = eye[0] if sg > 0 else eye[1]
        lat = ss(0.0, 0.5, sg * N[:, 0] + 0.35)
        cx, cz = sg * (mouth_x + 0.016), 0.5 * (mouth_z + e[2]) - 0.006
        cheek = gauss(((x - cx) / 1.0) ** 2, 0.016) * gauss((z - cz) ** 2, 0.022)
        D += face * lat * cheek * (-0.016 if not male else -0.018)
        # zygomatic arch: from under the eye's outer corner back to the ear
        zline = np.array([[sg * (eye_x + 0.006), e[1] + 0.012, e[2] - 0.026], [sg * (eye_x + 0.030), e[1] + 0.045, e[2] - 0.024], [sg * (eye_x + 0.040), e[1] + 0.080, e[2] - 0.028]])
        dz = polyline_dist(P, zline)
        D += face * ss(-0.1, 0.4, sg * N[:, 0]) * 0.0038 * gauss(dz * dz, 0.006)
        temple = gauss((x - sg * (eye_x + 0.036)) ** 2, 0.016) * gauss((z - (e[2] + 0.028)) ** 2, 0.020) * gauss((y - (e[1] + 0.050)) ** 2, 0.025)
        D += is_head * ss(0.3, 0.8, sg * N[:, 0]) * temple * -0.0090
        de2 = np.sum((P - e) ** 2, axis=1)
        sock = is_head * gauss((x - e[0]) ** 2, 0.016)
        D += sock * gauss((z - (e[2] + 0.016)) ** 2, 0.005) * -0.0045          # deep upper lid crease
        D += sock * gauss((z - (e[2] - 0.019)) ** 2, 0.006) * -0.0055          # hollow under-eye
        D += sock * gauss((z - (e[2] + 0.028)) ** 2, 0.006) * 0.0042           # prominent brow ridge
        D *= 1 - is_head * gauss(de2, 0.0105)                                   # the lids stay on the eyeball
    # furrowed glabella scowl + pinched gaunt nose bridge
    glab = is_head * gauss(x ** 2, 0.012) * gauss((z - (eye_z + 0.020)) ** 2, 0.008) * ss(0.3, 0.8, -N[:, 1])
    D += glab * (0.0030 - 0.0045 * gauss(x ** 2, 0.0035))
    nose_pinch = is_head * gauss((ax - 0.007) ** 2, 0.004) * gauss((z - (nose[2] + 0.012)) ** 2, 0.014) * (y < eye_y)
    D += nose_pinch * -0.0028
    # lips stay; the jaw angle sharpens a little
    dm = np.minimum(np.linalg.norm(P - corner[0], axis=1), np.linalg.norm(P - corner[1], axis=1))
    D *= 1 - is_head * gauss(np.minimum(dm, np.abs(z - mouth_z) + 0.5 * np.maximum(ax - mouth_x, 0)) ** 2, 0.008) * (ax < mouth_x + 0.01)

    Dv = (D * is_skin)[:, None] * N
    Dv = smooth(Dv, nb5, passes=2)
    # cards follow the skin under them; eyes, teeth, tongue stay; eyelashes tuck inside the lid so zombies look bald/sunken
    def follow(field, ranges):
        out = field.copy()
        for a, b in ranges:
            for i in range(a, min(b, NP)):
                _, j, _ = kd_skin.find(Vector(P[i]))
                out[i] = field[j]
        return out
    kd_skin = KDTree(len(skin_ids))
    for k, i in enumerate(skin_ids):
        kd_skin.insert(Vector(P[i]), int(i))
    kd_skin.balance()
    Dv[MOUTH_BAG[0]:] = 0.0
    Dv[n_body:HEAD_SKIN[0]] = 0.0
    Dv[HEAD_SKIN[0]:HEAD_SKIN[1]] = (D * is_skin)[HEAD_SKIN[0]:HEAD_SKIN[1], None] * N[HEAD_SKIN[0]:HEAD_SKIN[1]]
    Dv = smooth(Dv, nb5, passes=2)
    Dv = follow(Dv, CARDS_BASE)
    for i in range(LASHES_START, NP):
        _, j, _ = kd_skin.find(Vector(P[i]))
        Dv[i] = (P[j] - P[i]) + Dv[j] + np.array([0.0, 0.003, 0.0])  # collapse lashes onto lid behind surface
    for a, b in [MOUTH_BAG, INNER, *EYEBALLS, (n_body, HEAD_SKIN[0])]:
        Dv[a:b] = 0.0
    Dv[n_body:HEAD_SKIN[0]] = follow(Dv, [(n_body, HEAD_SKIN[0])])[n_body:HEAD_SKIN[0]]
    gaunt = Dv
    rep["gaunt"] = {"max_mm": float(np.linalg.norm(gaunt, axis=1).max() * 1000), "mean_mm": float(np.linalg.norm(gaunt[is_skin], axis=1).mean() * 1000)}
    print("gaunt", rep["gaunt"])

    # ================================================================================================ 3. ZombieJaw (scream)
    # jaw weight on the head skin: harmonic field, lower lip edge 1, upper lip edge 0, chin 1, cranium / neck base 0
    hidx = np.arange(HEAD_SKIN[0], HEAD_SKIN[1])
    loc = {int(g): i for i, g in enumerate(hidx)}
    he = e_all - HEAD_SKIN[0]
    he = np.unique(he, axis=0)
    nH = len(hidx)
    Ph = P[hidx]
    w = np.zeros(nH)
    fixed = np.zeros(nH, bool)
    def fix(mask, val):
        w[mask] = val
        fixed[mask] = True
    rel_y = Ph[:, 1] - tmj[1]
    rel_z = Ph[:, 2] - tmj[2]
    fix((Ph[:, 2] > nose[2] - 0.004) | (rel_y > 0.012) | (Ph[:, 2] > tmj[2] + 0.01), 0.0)   # above the nose base, behind the joint
    fix(Ph[:, 2] < J["neck_01"][2] + 0.01, 0.0)                                            # the neck's base stays
    chin_m = (Ph[:, 2] < mouth_z - 0.022) & (Ph[:, 2] > chin[2] - 0.035) & (Ph[:, 1] < chin[1] + 0.035) & (np.abs(Ph[:, 0]) < 0.045)
    fix(chin_m, 1.0)
    for g in lip_lo:
        w[loc[int(g)]] = 1.0
        fixed[loc[int(g)]] = True
    for g in lip_up:
        w[loc[int(g)]] = 0.0
        fixed[loc[int(g)]] = True
    for g in (kL, kR):
        w[loc[int(g)]] = 0.45
    # the corners themselves sit between: the lip edges near them blend
    for ch, v0 in ((lip_lo, 1.0), (lip_up, 0.0)):
        n = len(ch)
        for k, g in enumerate(ch):
            tcorner = min(k, n - 1 - k) / max(1, 0.18 * n)
            w[loc[int(g)]] = 0.45 + (v0 - 0.45) * min(1.0, tcorner)
    # cut the graph across the lip slit: no edge joins the upper lip edge to the lower one
    lipset_u = set(loc[int(g)] for g in lip_up[1:-1])
    lipset_l = set(loc[int(g)] for g in lip_lo[1:-1])
    keep = np.array([not ((a in lipset_u and b in lipset_l) or (a in lipset_l and b in lipset_u)) for a, b in he])
    he2 = he[keep]
    deg = np.zeros(nH)
    np.add.at(deg, he2[:, 0], 1)
    np.add.at(deg, he2[:, 1], 1)
    for it in range(2500):
        acc = np.zeros(nH)
        np.add.at(acc, he2[:, 0], w[he2[:, 1]])
        np.add.at(acc, he2[:, 1], w[he2[:, 0]])
        nw = np.where(deg > 0, acc / np.maximum(deg, 1), w)
        w = np.where(fixed, w, nw)
    wj = np.zeros(NP)
    wj[hidx] = w
    # the mouth bag by height; INNER (teeth, gums, tongue) by connected island so no tooth is sliced in half!
    bite_z = 0.5 * (P[lip_up, 2].mean() + P[lip_lo, 2].mean()) - 0.003
    seg_bag = np.arange(*MOUTH_BAG)
    wj[seg_bag] = 1 - ss(bite_z - 0.006, bite_z + 0.006, z[seg_bag])
    itris = tri[(tri >= INNER[0]).all(1) & (tri < INNER[1]).all(1)]
    iadj = {}
    for a, b, c in itris:
        for u, v in ((a, b), (b, c), (c, a)):
            iadj.setdefault(int(u), []).append(int(v))
            iadj.setdefault(int(v), []).append(int(u))
    iseen, inner_islands = set(), []
    for v in range(INNER[0], INNER[1]):
        if v in iseen:
            continue
        st, comp = [v], []
        iseen.add(v)
        while st:
            cur = st.pop()
            comp.append(cur)
            for nb_ in iadj.get(cur, ()):
                if nb_ not in iseen:
                    iseen.add(nb_)
                    st.append(nb_)
        inner_islands.append(np.array(comp))
    # upper islands: mean z above the median z of all inner islands (upper teeth/gums ~1.545, lower ~1.525 on F)
    inner_z_mid = float(np.median([z[c].mean() for c in inner_islands if len(c) > 100]))
    upper_teeth_ids, lower_teeth_ids = [], []
    for c in inner_islands:
        is_up = (z[c].mean() > inner_z_mid) and not (len(c) < 500 and y[c].max() > -0.035)  # tongue goes to lower jaw
        wj[c] = 0.0 if is_up else 1.0
        if len(c) > 800:  # the two main teeth+gum arches (~1166 and ~1176 verts)
            (upper_teeth_ids if is_up else lower_teeth_ids).append(c)
    # body neck under the chin: nothing (the head mesh covers the throat); cards ride along
    wj[n_body:HEAD_SKIN[0]] = 0
    for a, b in CARDS:
        for i in range(a, b):
            _, j, _ = kd_skin.find(Vector(P[i]))
            wj[i] = wj[j]
    ang = math.radians(31.0 if not male else 29.0)
    th = ang * wj
    ry, rz = y - tmj[1], z - tmj[2]
    # rotate about X through the joint: the chin goes down and back
    ny_ = ry * np.cos(th) - rz * np.sin(th)
    nz_ = ry * np.sin(th) + rz * np.cos(th)
    jaw = np.zeros_like(P)
    jaw[:, 1] = ny_ - ry
    jaw[:, 2] = nz_ - rz
    # scream: the upper lip snarled up and out, the corners pulled wide and back, the lower lip rolled down off the teeth
    up = is_head & (wj < 0.5)
    near_mouth = gauss(np.minimum(dm, np.abs(z - mouth_z) + 0.3 * np.maximum(ax - mouth_x, 0)) ** 2, 0.013)
    upper_lip = up * near_mouth * ss(-0.004, 0.008, z - mouth_z + 0.004) * (1 - ss(nose[2] - 0.016, nose[2] - 0.004, z)) * (ax < mouth_x + 0.010)
    jaw[:, 2] += upper_lip * 0.0085
    jaw[:, 1] += upper_lip * -0.0018
    corners_w = is_head * gauss(dm ** 2, 0.012)
    jaw[:, 0] += corners_w * np.sign(x) * 0.0075
    jaw[:, 1] += corners_w * 0.0035
    lower_lip = is_head * (wj > 0.5) * near_mouth * (ax < mouth_x + 0.010)
    jaw[:, 2] += lower_lip * -0.0045
    jaw[:, 1] += lower_lip * 0.0010
    for a, b in CARDS_BASE:
        jaw[a:b] = follow(jaw, [(a, b)])[a:b]
    for i in range(LASHES_START, NP):
        _, j, _ = kd_skin.find(Vector(P[i]))
        jaw[i] = jaw[j]
    for a, b in EYEBALLS:
        jaw[a:b] = 0.0
    rep["jaw"] = {"angle_deg": math.degrees(ang), "bite_z": float(bite_z), "lip_gap_cm": float((P[lip_up, 2].mean() + jaw[lip_up, 2].mean() - (P[lip_lo] + jaw[lip_lo])[:, 2].mean()) * 100)}
    print("jaw", rep["jaw"])

    # ================================================================================================ 4. ZombieTeeth (long, uneven, prominent canines — on the teeth arches only)
    teeth = np.zeros_like(P)
    rng = np.random.default_rng(7 if not male else 8)
    for ids_list, sign in ((upper_teeth_ids, -1.0), (lower_teeth_ids, +1.0)):
        if not ids_list:
            continue
        seg = np.concatenate(ids_list)
        zi = z[seg]
        # upper arch: crowns are the lowest Z (z_min..z_min+0.011); lower arch: crowns are the highest Z (z_max-0.011..z_max)
        if sign < 0:
            t_crown = ss(zi.min() + 0.012, zi.min() + 0.002, zi)
        else:
            t_crown = ss(zi.max() - 0.012, zi.max() - 0.002, zi)
        jitter = 1.0 + 0.16 * np.sin(x[seg] * 900.0 + rng.uniform(0, 6))
        canine = 1.0 + 1.35 * gauss((np.abs(x[seg]) - 0.0125) ** 2, 0.0032)
        front = ss(0.025, -0.01, y[seg] - (nose[1] + 0.03))
        teeth[seg, 2] += sign * 0.0045 * t_crown * canine * jitter * (0.4 + 0.6 * front)
    rep["teeth"] = {"max_mm": float(np.abs(teeth).max() * 1000)}

    # ------------------------------------------------------------------------------------------------ save
    np.savez_compressed(os.path.join(OUTA, f"ZombieBody_{sex}.npz"), rest=P1.astype(np.float32), rest_plain=P0.astype(np.float32),
                        gaunt=gaunt.astype(np.float32), jaw=jaw.astype(np.float32), teeth=teeth.astype(np.float32),
                        bone_names=np.array([b.name for b in bones]), heads=H1.astype(np.float32), heads_plain=H0.astype(np.float32),
                        body_points=n_body, jaw_weight=wj.astype(np.float32))

    # ------------------------------------------------------------------------------------------------ Blender objects: rig at the zombie rest, body + head with keys
    bnames = [b.name for b in bones]
    bpy.context.view_layer.objects.active = rig
    for o in bpy.data.objects:
        o.select_set(o is rig)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for i, b in enumerate(bones):
        e = eb[b.name]
        roll = e.roll
        e.head = Vector(H1[i])
        e.tail = Vector(T1[i])
        e.roll = roll
    bpy.ops.object.mode_set(mode="OBJECT")

    def set_keys(obj, ids):
        base = P1[ids]
        obj.data.vertices.foreach_set("co", base.ravel())
        obj.shape_key_add(name="Basis", from_mix=False)
        for name, field in (("ZombieGaunt", gaunt), ("ZombieJaw", jaw), ("ZombieTeeth", teeth)):
            k = obj.shape_key_add(name=name, from_mix=False)
            k.data.foreach_set("co", (base + field[ids]).ravel())
            k.value = 0.0
        obj.data.update()

    set_keys(skin, np.arange(n_body))
    head_ids = np.arange(n_body, NP)
    hfaces = tri[(tri >= n_body).all(1)] - n_body
    hme = bpy.data.meshes.new(f"{sex}_zombie_head")
    hme.from_pydata([tuple(v) for v in P1[head_ids]], [], [tuple(int(i) for i in t) for t in hfaces])
    hme.update()
    head = bpy.data.objects.new(f"{sex}_zombie_head", hme)
    sc.collection.objects.link(head)
    head.parent = rig
    for i in range(len(head_ids)):
        g = head_ids[i]
        for k in range(K):
            if WW[g, k] > 0.01:
                bn = bnames[WI[g, k]]
                vg = head.vertex_groups.get(bn) or head.vertex_groups.new(name=bn)
                vg.add([i], float(WW[g, k]), "REPLACE")
    md = head.modifiers.new("Armature", "ARMATURE")
    md.object = rig
    set_keys(head, head_ids)
    for o in (skin, head):
        o.data.shade_smooth() if hasattr(o.data, "shade_smooth") else None

    if not only_pics:
        for o, nm in ((skin, "Body"), (head, "Head")):
            for oo in bpy.data.objects:
                oo.select_set(oo in (o, rig))
            bpy.context.view_layer.objects.active = o
            bpy.ops.export_scene.fbx(filepath=os.path.join(OUTA, f"ZombieBody_{sex}_{nm}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                                     add_leaf_bones=False, use_armature_deform_only=False, bake_anim=False, mesh_smooth_type="FACE", global_scale=1.0,
                                     apply_unit_scale=True, use_tspace=False)

    # ------------------------------------------------------------------------------------------------ pictures
    render(sc, rig, skin, head, sex, J, rep, eye, tmj)
    json.dump(rep, open(os.path.join(OUTA, f"ZombieBody_{sex}_report.json"), "w"), indent=1)
    print("DONE", sex)


def render(sc, rig, skin, head, sex, J, rep, eye, tmj):
    import bpy
    from mathutils import Matrix, Vector, Quaternion

    for o in list(bpy.data.objects):
        if o.type == "LIGHT" or o.type == "CAMERA":
            bpy.data.objects.remove(o)
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.film_transparent = False
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.040, 0.040, 0.036, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    clay = bpy.data.materials.new("clay")
    clay.use_nodes = True
    bs = clay.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.36, 0.25, 0.19, 1)
    bs.inputs["Roughness"].default_value = 0.62
    for o in (skin, head):
        o.data.materials.clear()
        o.data.materials.append(clay)
        for p in o.data.polygons:
            p.use_smooth = True
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in (skin, head):
            o.hide_render = True

    def light(name, loc, energy, size, target=(0, 0, 1.2)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    light("key", (1.4, -1.5, 2.6), 520, 1.2)       # high, from the figure's left front: rakes the ribs
    light("fill", (-2.2, -1.2, 1.3), 90, 3.0)
    light("rim", (-0.6, 2.2, 2.2), 260, 1.5)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.01

    def shot(path, eye_, target, lens, res):
        cam.location = Vector(eye_)
        cam.rotation_euler = (Vector(target) - Vector(eye_)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def keys(g, j, t):
        for o in (skin, head):
            kb = o.data.shape_keys.key_blocks
            kb["ZombieGaunt"].value = g
            kb["ZombieJaw"].value = j
            kb["ZombieTeeth"].value = t

    hz = J["head"][2]
    out = {}
    # rest pose, base vs zombie
    rig.data.pose_position = "REST"
    for tag, g, j, t in (("base", 0, 0, 0), ("zombie", 1, 1, 1)):
        keys(g, j, t)
        out[f"front_{tag}"] = os.path.join(WORK, f"{sex}_front_{tag}.png")
        shot(out[f"front_{tag}"], (0.0, -3.1, 1.05), (0, 0, 0.92), 60, (560, 900))
        out[f"torso_{tag}"] = os.path.join(WORK, f"{sex}_torso_{tag}.png")
        shot(out[f"torso_{tag}"], (0.45, -0.95, 1.30), (0.0, 0.0, 1.17), 50, (800, 900))
        out[f"face_{tag}"] = os.path.join(WORK, f"{sex}_face_{tag}.png")
        shot(out[f"face_{tag}"], (0.22, -0.48, hz + 0.06), (0.0, -0.03, hz + 0.03), 85, (700, 800))
        out[f"side_{tag}"] = os.path.join(WORK, f"{sex}_side_{tag}.png")
        shot(out[f"side_{tag}"], (0.55, -0.12, hz + 0.02), (0.0, -0.03, hz + 0.0), 85, (700, 800))

    # the reference's pose: hunched forward, head thrust up, arms forward and bent, fingers clawed, knees bent
    rig.data.pose_position = "POSE"
    pb = rig.pose.bones
    vl = bpy.context.view_layer

    def rot_world(name, axis, deg):
        b = pb[name]
        vl.update()
        hd = b.head.copy()
        R = Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized())
        b.matrix = Matrix.Translation(hd) @ R @ Matrix.Translation(-hd) @ b.matrix
        vl.update()

    X = (1, 0, 0)
    rot_world("spine_01", X, 10)
    rot_world("spine_02", X, 10)
    rot_world("spine_03", X, 12)
    rot_world("spine_04", X, 8)
    rot_world("spine_05", X, 4)
    rot_world("neck_01", X, -16)
    rot_world("neck_02", X, -14)
    rot_world("head", X, -16)
    rot_world("head", (0, 0, 1), -18)
    for sg, s in ((1, "l"), (-1, "r")):
        rot_world(f"clavicle_{s}", (0, 1, 0), sg * 4)
        rot_world(f"upperarm_{s}", X, -36 if s == "r" else -22)
        rot_world(f"upperarm_{s}", (0, 1, 0), sg * -12)
        rot_world(f"lowerarm_{s}", X, -42 if s == "r" else -24)
        # claw: curl every finger segment toward the palm (the palm faces the body's middle)
        for f in FINGERS:
            for seg, deg in (("01", 28), ("02", 34), ("03", 24)):
                n = f"{f}_{seg}_{s}"
                b = pb[n]
                vl.update()
                d = (b.tail - b.head) if seg == "03" else (pb[n.replace(seg, {"01": "02", "02": "03"}.get(seg, seg))].head - b.head)
                palm = Vector((-sg, -0.3, 0.0))
                ax_ = d.cross(palm)
                if ax_.length > 1e-6:
                    rot_world(n, ax_, -deg)
        for seg, deg in (("02", 12), ("03", 18)):
            n = f"thumb_{seg}_{s}"
            vl.update()
            d = pb[n].tail - pb[n].head
            rot_world(n, d.cross(Vector((-sg, -0.3, 0))), -deg)
        rot_world(f"thigh_{s}", X, -34)
        rot_world(f"calf_{s}", X, 52)
        rot_world(f"foot_{s}", X, -18)
    keys(1, 1, 1)
    vl.update()
    out["pose_ref"] = os.path.join(WORK, f"{sex}_pose_ref.png")
    shot(out["pose_ref"], (-0.95, -1.75, 1.42), (-0.03, -0.10, 1.05), 50, (736, 905))
    out["pose_face"] = os.path.join(WORK, f"{sex}_pose_face.png")
    hd = rig.matrix_world @ pb["head"].head
    shot(out["pose_face"], (hd.x - 0.30, hd.y - 0.45, hd.z + 0.05), (hd.x, hd.y - 0.06, hd.z + 0.02), 85, (700, 800))
    out["pose_hand"] = os.path.join(WORK, f"{sex}_pose_hand.png")
    hh = rig.matrix_world @ pb["middle_01_r"].head
    shot(out["pose_hand"], (hh.x - 0.24, hh.y - 0.16, hh.z - 0.01), (hh.x, hh.y - 0.02, hh.z - 0.03), 75, (700, 800))
    rig.data.pose_position = "REST"
    rep["pictures"] = out


# =====================================================================================================================
# plain Python side: run both sexes, compose the sheet
# =====================================================================================================================
def run_sex(sex, extra_env=None):
    env = dict(os.environ, SEX=sex, **(extra_env or {}))
    log = os.path.join(WORK, f"run_{sex}.log")
    os.makedirs(WORK, exist_ok=True)
    with open(log, "w", encoding="utf-8") as fh:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "night", "turn.py"), "--", BLENDER, "-b", "--python", os.path.abspath(__file__)],
                           env=env, stdout=fh, stderr=subprocess.STDOUT)
    txt = open(log, encoding="utf-8", errors="replace").read()
    ok = f"DONE {sex}" in txt
    print(sex, "ok" if ok else "FAILED (see %s)" % log)
    return ok


def sheet():
    from PIL import Image, ImageDraw, ImageFont
    W, Hh = 2000, 1600
    img = Image.new("RGB", (W, Hh), (18, 18, 20))
    dr = ImageDraw.Draw(img)
    try:
        f1 = ImageFont.truetype("segoeuib.ttf", 26)
        f2 = ImageFont.truetype("segoeui.ttf", 17)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    dr.text((14, 8), "P037 · zombie body (ZombieProportions + ZombieGaunt + ZombieJaw + ZombieTeeth) on the MetaHuman F / M  ·  target: ref_body_zombie.jpg", fill=(235, 235, 235), font=f1)
    cw, ch = W // 4, (Hh - 50) // 2
    cells = [("Reference (Nez 12-12)", REF), ("F · reference pose", os.path.join(WORK, "F_pose_ref.png")), ("M · reference pose", os.path.join(WORK, "M_pose_ref.png")),
             ("M · scream close-up", os.path.join(WORK, "M_pose_face.png")),
             ("F · base -> zombie (rest)", (os.path.join(WORK, "F_front_base.png"), os.path.join(WORK, "F_front_zombie.png"))),
             ("M · base -> zombie (rest)", (os.path.join(WORK, "M_front_base.png"), os.path.join(WORK, "M_front_zombie.png"))),
             ("M · torso: ribs, sternum, collarbones, tendons", os.path.join(WORK, "M_torso_zombie.png")),
             ("F · claw hand / F face", (os.path.join(WORK, "F_pose_hand.png"), os.path.join(WORK, "F_pose_face.png")))]
    for k, (title, src) in enumerate(cells):
        cx, cy = (k % 4) * cw, 50 + (k // 4) * ch
        srcs = src if isinstance(src, tuple) else (src,)
        sub = cw // len(srcs)
        for j, s in enumerate(srcs):
            if not os.path.exists(s):
                continue
            im = Image.open(s).convert("RGB")
            sc_ = min(sub / im.width, (ch - 34) / im.height)
            im = im.resize((max(1, int(im.width * sc_)), max(1, int(im.height * sc_))), Image.LANCZOS)
            img.paste(im, (cx + j * sub + (sub - im.width) // 2, cy + 34 + (ch - 34 - im.height) // 2))
        dr.text((cx + 10, cy + 6), title, fill=(230, 230, 230), font=f2)
        dr.rectangle([cx, cy, cx + cw - 1, cy + ch - 1], outline=(60, 60, 64))
    out = os.path.join(OUTG, "zombie_body_sheet_4x2.png")
    img.save(out)
    print("sheet", out)


if __name__ == "__main__":
    if "bpy" in sys.modules:
        blender_main()
    else:
        args = sys.argv[1:]
        if not args or args[0] == "all":
            oks = [run_sex(s) for s in ("F", "M")]
            sheet()
            sys.exit(0 if all(oks) else 1)
        elif args[0] == "sheet":
            sheet()
        else:
            sys.exit(0 if run_sex(args[0]) else 1)
