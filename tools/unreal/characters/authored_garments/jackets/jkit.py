"""P161 Wave 3 outer jackets (canvas work jacket, matte leather moto jacket): shared kit (Blender only).
Reuses the flannel kit (Body, ArmGeo, studio, shoot, bmesh helpers). Env: JACKET=work|leather, SEX=F|M."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "flannel"))
from pkit import *  # noqa: F401,F403,E402
import pkit  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

JACKET = os.environ.get("JACKET", "work")
ROOT = pkit.ROOT
ANAME = {"work": "work_jacket", "leather": "leather_jacket"}[JACKET]        # asset folder + file stem
OUTA = os.path.join(ROOT, "assets", "garments", "wave3", ANAME)
OUTG = os.path.join(ROOT, "library", "gated", "S127")
WORK = os.path.join(OUTG, "jackets_work")
for _d in (OUTA, WORK):
    os.makedirs(_d, exist_ok=True)
TARGET_CLEAR = 0.0145       # min gap to every inner layer (tee, henley, flannel, jeans), metres: brief says 14-18 mm

CFG = {
    "work": dict(hem_dz=-0.085, c0=0.028, w0=0.0, arm=(0.028, 0.034, 0.034, 0.032, 0.028, 0.027), quads={"F": 4300, "M": 3500},
                 open_half_top=0.075, open_half_bot=0.090, collar_gap=0.052),
    "leather": dict(hem_dz=-0.020, c0=0.028, w0=0.0, arm=(0.026, 0.031, 0.031, 0.029, 0.026, 0.025), quads={"F": 3900, "M": 3300},
                    open_half_top=0.070, open_half_bot=0.085, collar_gap=0.052),
}[JACKET]

INNER = ("tee", "henley", "flannel", "jeans")


def inner_union(sex):
    """One BVH over the Wave 3 inner layers' LOD0 (rest pose) so a jacket can be kept clear of all of them. Returns (bvh, per-layer dict of verts)."""
    verts, polys, parts = [], [], {}
    base = 0
    for nm in INNER:
        p = os.path.join(ROOT, "assets", "garments", "wave3", nm, f"{nm}_{sex}_master.blend")
        with bpy.data.libraries.load(p) as (src, dst):
            dst.objects = [o for o in src.objects if o.endswith("LOD0")]
        o = dst.objects[0]
        m = o.data
        V = np.array([v.co[:] for v in m.vertices])
        verts.append(V)
        polys += [tuple(base + i for i in q.vertices) for q in m.polygons]
        parts[nm] = V
        base += len(V)
        bpy.data.objects.remove(o)
        if not m.users:
            bpy.data.meshes.remove(m)
    V = np.concatenate(verts)
    return BVHTree.FromPolygons([tuple(v) for v in V], polys), parts


def push_clear(P, N, bvh, target=TARGET_CLEAR, adj=None, iters=8, skip=None):
    """Move points P (n,3) away from the inner layers until none is within `target` of their surface. Each point leaves along the line from
    its nearest inner point (or, when it sits inside an inner layer, along that layer's outward normal); the displacement field is
    smoothed over the neighbours (adj = neighbour index lists) so no spikes form, and the last passes only top up what is still short.
    Returns (P, min_gap_before, count_moved)."""
    P = P.copy()
    n = len(P)
    d0 = np.full(n, 9.0)
    moved = np.zeros(n, bool)
    for it in range(iters):
        D = np.zeros((n, 3))
        for i, p in enumerate(P):
            if skip is not None and skip[i]:
                continue
            loc, nrm, _, dist = bvh.find_nearest(Vector(p), target * 4)
            if loc is None:
                continue
            if it == 0:
                d0[i] = dist
            if dist >= target:
                continue
            nn = np.array(nrm[:])
            away = p - np.array(loc[:])
            if np.dot(away, nn) >= 0 and dist > 1e-4:
                D[i] = away / dist * (target - dist)
            else:
                D[i] = nn * (target + dist)
        if not (np.linalg.norm(D, axis=1) > 1e-5).any():
            break
        moved |= np.linalg.norm(D, axis=1) > 1e-5
        if adj is not None and it < iters - 2:
            for _ in range(2):                  # spread the push to the neighbours (decaying) so the surface stays smooth
                S = np.array([D[a].mean(0) if a else np.zeros(3) for a in adj])
                hit = np.linalg.norm(D, axis=1) > 1e-5
                D = np.where(hit[:, None], D, 0.6 * S)
        P += D
    return P, float(d0.min()), int(moved.sum())


def blend_note():
    return f"{JACKET} jacket"


# ---- REWORK (P160R): structured shape --------------------------------------------------------------------------------------------------
CLEAR_INNER = 0.017         # the table below keeps the jacket this far off every inner layer (brief: 14-18 mm)


def arm_center(ag, Q):
    """Point on ArmGeo's path nearest each (mirrored-to-left) point Q (n,3): the centre `param` measures rho from."""
    tu = (Q - ag.up) @ ag.ua
    tf = ag.L1 + (Q - ag.lo) @ ag.fa
    w = smoothstep(-0.05, 0.05, (Q - ag.lo) @ ag.bis)[:, None]
    cu = ag.up + np.outer(tu, ag.ua)
    cf = ag.lo + np.outer(tf - ag.L1, ag.fa)
    return (1 - w) * cu + w * cf


def cylinder_sleeves(V, lab, ag, inner_pts=None, inner_lab=None, k=1.0, t0=0.03, t1=0.10, pct=60):
    """Sleeves as near-cylinders: every arm vertex's distance from the arm path becomes the inner layers' sleeve radius at its station
    (high percentile, smoothed, never widening past the upper arm) + CLEAR_INNER. Shoulder cap (t < t0..t1) untouched."""
    V = V.copy()
    nb = 60
    edges = np.linspace(0.0, ag.L + 0.03, nb + 1)
    mid_ = 0.5 * (edges[:-1] + edges[1:])
    for sd in (1, -1):
        m_ = np.nonzero(lab == sd)[0]
        if not len(m_):
            continue
        Q = ag.mir(V[m_], sd)
        t, rho, th = ag.param(V[m_], sd)
        c = arm_center(ag, Q)
        rel = Q - c
        src_t, src_r = t, rho + 0.0
        off = 0.0
        if inner_pts is not None:
            mi = inner_lab == sd
            ti, ri, _ = ag.param(inner_pts[mi], sd)
            src_t, src_r, off = ti, ri, CLEAR_INNER
        bi = np.clip(np.digitize(src_t, edges) - 1, 0, nb - 1)
        env = np.zeros(nb)
        for b_ in range(nb):
            r_ = src_r[bi == b_]
            env[b_] = np.percentile(r_, pct) if len(r_) > 4 else 0.0
        ok = env > 0
        env = np.interp(np.arange(nb), np.nonzero(ok)[0], env[ok])
        for _ in range(3):
            env = np.convolve(np.pad(env, 2, mode="edge"), np.ones(5) / 5, mode="valid")
        mono = np.minimum.accumulate(np.where(mid_ > 0.18, env, 9.0))      # a sleeve never widens again once it leaves the upper arm
        env = np.where(mid_ > 0.18, np.minimum(env, mono), env) + off
        e_t = np.interp(t, mid_, env)
        w = smoothstep(t0, t1, t) * k
        new_rho = rho + w * (e_t - rho)
        sc = np.where(rho > 1e-6, new_rho / np.maximum(rho, 1e-6), 1.0)
        V[m_] = ag.mir(c + rel * sc[:, None], sd)
    return V


def hang_shape(V2, lab, j, hem0, inner_pts=None, z_c=None, fill=1.0, flare=0.0, hold_lo=None, z_h0=None, margin=0.02):
    """The straight-fall torso (derived from the flannel's f1_shell HANG): polar table of the widest radius per angle and height from the eased body and
    the inner layers (+CLEAR_INNER); above z_c nothing moves, below it each direction's radius goes straight to the widest point beneath
    (a straight side seam), then falls vertically. Returns the new vertex array."""
    V2 = V2.copy()
    cy = float(j["pelvis"][1])
    NT, dz = 180, 0.005
    Z_LO = hem0 - margin
    zg = np.arange(Z_LO - 0.01, z_c + 0.04, dz)
    pts = [V2[(lab == 0)]]
    rx, ry, rz = V2[:, 0], V2[:, 1] - cy, V2[:, 2]
    rr, tt = np.hypot(rx, ry), np.arctan2(rx, -ry)
    tor = (lab == 0) & (np.abs(rx) < 0.32) & (rz > zg[0]) & (rz < zg[-1])
    R = np.zeros((NT, len(zg)))

    def put(x, y, z, r):
        k = ((np.arctan2(x, -y) + np.pi) / (2 * np.pi) * NT).astype(int) % NT
        zi = np.clip(((z - zg[0]) / dz).astype(int), 0, len(zg) - 1)
        np.maximum.at(R, (k, zi), r)

    put(rx[tor], ry[tor], rz[tor], rr[tor])
    if inner_pts is not None and len(inner_pts):
        ix, iy, iz = inner_pts[:, 0], inner_pts[:, 1] - cy, inner_pts[:, 2]
        m = (np.abs(ix) < 0.32) & (iz > zg[0]) & (iz < zg[-1])
        put(ix[m], iy[m], iz[m], np.hypot(ix[m], iy[m])[...] + CLEAR_INNER)
    for k in range(NT):
        col = R[k]
        ok = col > 0
        if ok.any() and not ok.all():
            col[~ok] = np.interp(np.nonzero(~ok)[0], np.nonzero(ok)[0], col[ok])
    for sh_ in (1, 2, 3, 4):                   # the cloth bridges the body's grooves (spine, sternum, glutes): widen the max in angle and height
        R = np.maximum(R, np.maximum(np.roll(R, sh_, 0), np.roll(R, -sh_, 0)))
    R = np.maximum(R, np.maximum(np.roll(R, 1, 1), np.roll(R, -1, 1)))
    R = np.maximum(R, np.maximum(np.roll(R, 2, 1), np.roll(R, -2, 1)))
    for _ in range(4):
        R = (np.roll(R, 1, 0) + 2 * R + np.roll(R, -1, 0)) / 4
    i_c = int(round((z_c - zg[0]) / dz))
    i_lo = int(round(((hold_lo if hold_lo is not None else Z_LO) - zg[0]) / dz))
    r_top = R[:, i_c]
    hold = R[:, i_lo:i_c + 1].max(1)
    TGT = R.copy()
    for i, z in enumerate(zg):
        if z >= z_c:
            continue
        if z > z_h0:
            s_ = (z_c - z) / (z_c - z_h0)
            line = r_top + (hold - r_top) * s_
            TGT[:, i] = R[:, i] + fill * np.maximum(line - R[:, i], 0)
        else:
            TGT[:, i] = hold * (1 + flare * float(smoothstep(z_h0, hem0 - 0.03, z)))
    if os.environ.get("DBG"):
        for i in range(0, len(zg), 4):
            print("DBG z %.3f R front %.3f back %.3f side %.3f | TGT front %.3f back %.3f side %.3f" % (zg[i], R[90, i], R[0, i], R[135, i], TGT[90, i], TGT[0, i], TGT[135, i]))
    fk = (tt + np.pi) / (2 * np.pi) * NT - 0.5
    k0 = np.floor(fk).astype(int)
    fa_ = fk - k0
    fz = np.clip((rz - zg[0]) / dz, 0, len(zg) - 1.001)
    z0 = np.floor(fz).astype(int)
    fb_ = fz - z0
    k0 %= NT
    k1 = (k0 + 1) % NT
    tg = (TGT[k0, z0] * (1 - fa_) * (1 - fb_) + TGT[k1, z0] * fa_ * (1 - fb_) + TGT[k0, z0 + 1] * (1 - fa_) * fb_ + TGT[k1, z0 + 1] * fa_ * fb_)
    w = (1 - smoothstep(z_c, z_c + 0.03, rz)) * tor
    new_r = rr + w * np.maximum(tg - rr, 0)
    sc_ = np.where(rr > 1e-6, new_r / np.maximum(rr, 1e-6), 1.0)
    V2[:, 0] = rx * sc_
    V2[:, 1] = cy + ry * sc_
    print("hang: z_c %.3f z_h0 %.3f hold max %.3f mean push %.4f" % (z_c, z_h0, hold.max(), float((new_r - rr)[tor].mean())))
    return V2
