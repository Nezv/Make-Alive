"""P155 / S109 · parametric hair builder (Proposal A of work/gated/characters/hair_research/report.md).

One hair part per style = a smooth opaque SCALP SHELL grown on the MetaHuman head + tapered LOCK RIBBONS that fall with gravity
over the head and shoulders. Output: a skinned mesh (head / neck_01 / neck_02 + 12 sway-chain bones), LOD0..3 FBX in cm, ready
for a UE skeletal mesh (and Mutable).

  Blender:  python tools/night/turn.py -- powershell -ExecutionPolicy Bypass -File tools/blender.ps1 -b --python tools/P155_Hair_WaveThree/hair/build_hair.py -- --sex F
            (--sex F|M, --style <name>, --out <dir>, --no-render, --no-export)
  Sheet:    python tools/P155_Hair_WaveThree/hair/build_hair.py --sheet          (system Python + PIL: work/gated/S109/pilot_blender_3x2.png)

Vertex data (per vertex, FBX colour layer `Col`, linear, nothing is gamma-converted):
  R = root-to-tip U along a lock (0 at the root .. 1 at the tip); 0 on the shell
  G = fall height 0..1: metres below the crown divided by H_LONG (see hair_meta.json); a cut at G = c is a level cut
  B = alpha feather: 1 inside; the shell's hairline border fades 1 -> 0 over its last ring rows; locks: 1
  A = 0 on the shell, 0.1..1 random per lock (shader variation, the shell/lock switch)
UV0 : shell = polar disc in the left half (u 0..0.5); locks = 4-strip atlas in the right half (u 0.5..1, v = root->tip)
UV1 : clip mask for the 5 Mutable length steps (Buzz, Short, Chin, Shoulder, Long): u = (step + 0.5) / 5, v = lock random
      (nearest-sampled 5-column mask; a vertex of step s is kept at a length step >= s; the shell is step 0 = kept always)
"""
import json
import math
import os
import sys
from pathlib import Path

try:
    import bpy
    import bmesh
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
except ImportError:  # system Python: only --sheet
    bpy = None

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT_DEFAULT = ROOT / "assets" / "hair" / "wave2" / "pilot"
GATED = ROOT / "work" / "gated" / "S109"
WORK = GATED / "_work"

STEPS = ["Buzz", "Short", "Chin", "Shoulder", "Long"]
LOD_TARGETS = [9500, 4800, 1900, 400]
LOD_SPEC = [  # shell (azimuth, rings), lock count, cols across a lock, width multiplier
    dict(A=56, R=27, locks=90, cols=3, wmul=1.0),
    dict(A=40, R=26, locks=42, cols=2, wmul=1.25),
    dict(A=28, R=19, locks=21, cols=2, wmul=1.7),
    dict(A=16, R=8, locks=8, cols=1, wmul=3.0),
]
BONE_CHAIN = ["fringe", "side_l", "side_r", "back"]
HAIR_BONES = [f"hair_{g}_{k:02d}" for g in BONE_CHAIN for k in (1, 2, 3)]
SKEL = ["root", "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"]

# --------------------------------------------------------------------------------------------------------------------------------------
# styles. Angles theta: 0 = front (-Y), +90 = the character's left (+X), 180 = back. Node tables are given at |theta| and mirrored;
# `side` = (left, right) multipliers of the fall depth. Falls are metres below the crown.
STYLES = {
    # ref_face_female.jpg: side-swept bob, long fringe swept to the character's right (viewer's left), chin-to-shoulder length
    "bob_sweep": dict(
        sex="F", seed=11, color_root=(0.030, 0.017, 0.010), color_tip=(0.105, 0.060, 0.034),
        hairline={0: 58, 35: 63, 70: 71, 100: 80, 125: 114, 150: 131, 180: 134},
        shell_thick=0.0062, volume=1.0,
        fall={0: 0.100, 30: 0.115, 55: 0.19, 90: 0.30, 135: 0.30, 180: 0.29}, side=(0.90, 1.08),
        max_len={0: 0.30, 30: 0.30, 55: 0.40, 90: 0.60, 135: 0.60, 180: 0.60},
        sweep_theta=-72.0, sweep_fwd=0.35, sweep_k={0: 3.0, 45: 2.2, 90: 1.0, 135: 0.5, 180: 0.3},
        gravity=0.9, flare_depth=0.022, wave=0.0015, width=(0.026, 0.034, 0.044), arch=0.5, clump=5.2,
        brow_fall=0.090, brow_fall_cov=0.10, guard_slope=0.06, cover_sign=-1, jitter=0.09, sway_crown=0.35,
    ),
    # ref_face_male.jpg: short cut, faded nape, fringe swept to the side above the brows
    "quiff_short": dict(
        sex="M", seed=23, color_root=(0.036, 0.023, 0.015), color_tip=(0.056, 0.036, 0.023),
        hairline={0: 34, 30: 39, 55: 54, 80: 67, 100: 79, 125: 110, 150: 128, 180: 131},
        shell_thick=0.0058, volume=0.95, shell_boost=dict(k=2.6, theta0=15.0, theta1=60.0),
        fall={0: 0.072, 45: 0.078, 90: 0.088, 135: 0.105, 180: 0.115}, side=(1.0, 1.0),
        max_len={0: 0.20, 45: 0.20, 90: 0.14, 135: 0.14, 180: 0.14},
        sweep_theta=75.0, sweep_fwd=0.5, sweep_k={0: 3.0, 45: 2.2, 90: 0.8, 135: 0.4, 180: 0.2},
        gravity=0.8, flare_depth=0.008, wave=0.0010, width=(0.020, 0.027, 0.036), arch=0.5, clump=5.0,
        brow_fall=0.080, brow_fall_cov=0.080, guard_slope=0.045, cover_sign=0, jitter=0.16, sway_crown=0.20,
    ),
}


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def node_val(table, theta_deg):
    a = abs((theta_deg + 180.0) % 360.0 - 180.0)
    ks = sorted(table)
    return float(np.interp(a, ks, [table[k] for k in ks]))


def side_mul(style, theta_deg):
    t = (theta_deg + 180.0) % 360.0 - 180.0
    l, r = style["side"]
    k = smoothstep(-25, 25, t)
    return r + (l - r) * float(k)


# --------------------------------------------------------------------------------------------------------------------------------------
class Ctx:
    pass


def load_scene(sex):
    """Head (face.fbx, metres) + body (her/his_rig.blend) for collision and the preview."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    fbx = ROOT / "unreal" / "Source_models" / ("dice" if sex == "F" else "dice_male") / "face.fbx"
    bpy.ops.import_scene.fbx(filepath=str(fbx))
    face = [o for o in bpy.data.objects if o.type == "MESH" and len(o.data.polygons) > 1000][0]
    arm_src = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    grow = Matrix.Scale(0.01, 4)
    face.parent = None
    face.modifiers.clear()
    face.matrix_world = Matrix.Identity(4)
    face.data.transform(grow)
    face.data.update()
    face.name = "head_ref"
    bones = {}
    for n in SKEL[1:] + ["clavicle_l"]:
        b = arm_src.data.bones.get(n)
        if b:
            bones[n] = (Vector(b.head_local) * 0.01, Vector(b.tail_local) * 0.01, b.matrix_local.to_3x3().copy())
    for o in list(bpy.data.objects):
        if o is not face:
            bpy.data.objects.remove(o, do_unlink=True)
    rig_blend = ROOT / "models" / ("dice" if sex == "F" else "dice_male") / ("her_rig.blend" if sex == "F" else "his_rig.blend")
    body_name = "her_skin" if sex == "F" else "his_skin"
    with bpy.data.libraries.load(str(rig_blend), link=False) as (src, dst):
        dst.objects = [body_name]
    body = dst.objects[0]
    sc.collection.objects.link(body)
    body.modifiers.clear()
    body.parent = None
    body.matrix_world = Matrix.Identity(4)
    body.name = "body_ref"
    if face.name not in sc.collection.objects:
        sc.collection.objects.link(face)

    c = Ctx()
    c.sex, c.face, c.body, c.bones = sex, face, body, bones
    me = face.data
    me.calc_loop_triangles()
    tris = [t.vertices[:] for t in me.loop_triangles if me.polygons[t.polygon_index].material_index == 0]
    vs = [v.co.copy() for v in me.vertices]
    c.head_bvh = BVHTree.FromPolygons(vs, tris, epsilon=0.0)
    # lock collider: the same head with the ears flattened to the skull side (hair passes over an ear, it does not pile up on it)
    zt = max(v.z for v in vs)
    vs2 = []
    for v in vs:
        w = v.copy()
        if abs(w.x) > 0.062 and zt - 0.20 < w.z < zt - 0.075 and -0.045 < w.y < 0.065:
            w.x = math.copysign(0.062, w.x)
        vs2.append(w)
    c.coll_bvh = BVHTree.FromPolygons(vs2, tris, epsilon=0.0)
    c.shell_bvh = None
    used = sorted({i for t in tris for i in t})
    pts = np.array([vs[i] for i in used])
    c.z_top = float(pts[:, 2].max())
    top = pts[pts[:, 2] > c.z_top - 0.05]
    c.c = Vector((0.0, float(pts[pts[:, 2] > c.z_top - 0.12][:, 1].mean()) + 0.004, c.z_top - 0.125))
    fr = pts[(pts[:, 1] < -0.062) & (abs(pts[:, 0]) < 0.03) & (pts[:, 2] > c.z_top - 0.36)]
    c.chin_z = c.z_top - 0.285  # the chin tip (the head mesh has no clean landmark; measured on the render)
    mb = body.data
    mb.calc_loop_triangles()
    bvs = [v.co.copy() for v in mb.vertices]
    c.body_bvh = BVHTree.FromPolygons(bvs, [t.vertices[:] for t in mb.loop_triangles], epsilon=0.0)
    # length steps: metres below the crown at which each step ends
    c.cuts = {
        "Buzz": 0.0,
        "Short": c.z_top - (c.chin_z + 0.140),
        "Chin": c.z_top - c.chin_z,
        "Shoulder": c.z_top - (c.chin_z - 0.075),
        "Long": c.z_top - (c.chin_z - 0.215),
    }
    c.H = c.cuts["Long"]
    return c


def nearest_collider(c, p):
    best = None
    for bvh in (c.shell_bvh, c.coll_bvh, c.body_bvh):
        if bvh is None:
            continue
        loc, nrm, idx, dist = bvh.find_nearest(p)
        if loc is None:
            continue
        if best is None or dist < best[3]:
            best = (loc, nrm, idx, dist)
    return best


# --------------------------------------------------------------------------------------------------------------------------------------
def dir_from(theta_deg, phi_deg):
    th, ph = math.radians(theta_deg), math.radians(phi_deg)
    return Vector((math.sin(th) * math.sin(ph), -math.cos(th) * math.sin(ph), math.cos(ph)))


def build_shell_grid(c, style, A, R):
    """Smooth sculpted scalp shell: rays from the skull centre on a (theta, phi) polar grid; offset along the smoothed normal."""
    H = np.zeros((R + 1, A, 3))
    thetas = [360.0 * j / A for j in range(A)]
    th_arr = np.array(thetas)
    phis_h = np.array([node_val(style["hairline"], t) for t in thetas])
    # smooth the hairline around the circle
    for _ in range(2):
        phis_h = (np.roll(phis_h, 1) + 2 * phis_h + np.roll(phis_h, -1)) / 4.0
    rng = np.random.default_rng(style["seed"])
    for i in range(R + 1):
        t = i / R
        for j in range(A):
            ph = t * phis_h[j]
            d = dir_from(thetas[j], max(ph, 0.001))
            hit = c.head_bvh.ray_cast(c.c, d, 1.0)
            if hit[0] is None:  # miss: fall back to the nearest surface point on a 12 cm sphere
                nn = c.head_bvh.find_nearest(c.c + d * 0.1)
                H[i, j] = nn[0]
            else:
                H[i, j] = hit[0]
    H[0, :] = H[0].mean(axis=0)
    # smooth the hit points (the head mesh is faceted at the pores/brow level)
    for _ in range(5):
        Hn = H.copy()
        Hn[1:-1] = 0.5 * H[1:-1] + 0.25 * (np.roll(H, 1, axis=1)[1:-1] + np.roll(H, -1, axis=1)[1:-1])
        Hn[1:-1] = 0.6 * Hn[1:-1] + 0.2 * (H[:-2] + H[2:])
        Hn[0, :] = H[0, 0]
        H = Hn
    H[0, :] = H[0, 0]
    # normals from finite differences
    dth = (np.roll(H, -1, axis=1) - np.roll(H, 1, axis=1))
    dt = np.zeros_like(H)
    dt[1:-1] = H[2:] - H[:-2]
    dt[0] = H[1] - H[0]
    dt[-1] = H[-1] - H[-2]
    N = np.cross(dth, dt)
    N[0] = np.array([0.0, 0.0, 1.0])
    ln = np.linalg.norm(N, axis=2, keepdims=True)
    N = N / np.maximum(ln, 1e-9)
    radial = H - np.array(c.c)
    flip = (N * radial).sum(axis=2) < 0
    N[flip] *= -1
    N[0] = np.array([0.0, 0.0, 1.0])
    # offsets: thicker on the crown, feathered to ~0 at the hairline border
    tt = (np.arange(R + 1) / R)[:, None] * np.ones((1, A))
    th = style["shell_thick"] * style["volume"]
    off = th * (0.55 + 0.85 * np.sqrt(np.clip(1 - tt, 0, 1))) * (1 - smoothstep(0.62, 1.0, tt)) + 0.0014
    # a touch more volume at the back, flatter over the forehead (theta 0)
    vol = 1.0 + 0.25 * (1 - np.cos(np.radians(th_arr)))[None, :] * 0.5
    off = off * vol
    bk = style.get("shell_boost")
    if bk:  # thicker short hair on the sides and back (the cut's 15-30 mm), feathered to the border
        bump = smoothstep(0.05, 0.35, tt) * (1 - smoothstep(0.72, 0.97, tt))
        mask = smoothstep(bk.get("theta0", 20.0), bk.get("theta1", 70.0), np.abs((th_arr[None, :] + 180.0) % 360.0 - 180.0))
        off = off * (1.0 + (bk["k"] - 1.0) * bump * mask)
    P = H + N * off[:, :, None]
    feather = 1.0 - smoothstep(0.86, 1.0, tt)  # B channel
    return dict(P=P, N=N, t=tt, theta=np.array(thetas), phis_h=phis_h, H=H, feather=feather, A=A, R=R, off=off)


def surface_at_cap(c, shell, theta_deg, t):
    """Position and normal of the shell at (theta, t) by bilinear lookup."""
    A, R = shell["A"], shell["R"]
    jf = (theta_deg % 360.0) / 360.0 * A
    j0 = int(math.floor(jf)) % A
    j1 = (j0 + 1) % A
    fj = jf - math.floor(jf)
    rf = float(np.clip(t, 0, 1)) * R
    r0 = min(int(math.floor(rf)), R - 1)
    fr = rf - r0
    def lk(arr):
        a = arr[r0, j0] * (1 - fj) + arr[r0, j1] * fj
        b = arr[r0 + 1, j0] * (1 - fj) + arr[r0 + 1, j1] * fj
        return a * (1 - fr) + b * fr
    p = lk(shell["P"])
    n = lk(shell["N"])
    n = n / max(np.linalg.norm(n), 1e-9)
    return Vector(p), Vector(n)


def tangent_down(c, theta_deg, phi_deg, n):
    th, ph = math.radians(theta_deg), math.radians(phi_deg)
    m = Vector((math.cos(ph) * math.sin(th), -math.cos(ph) * math.cos(th), -math.sin(ph)))
    m = m - n * m.dot(n)
    return m.normalized() if m.length > 1e-6 else Vector((0, 0, -1))


def build_shell_bvh(c, shell):
    """Collider of the cap itself, so locks lie 3-8 mm above the CAP (not the skin) and never sink into it."""
    sh = shell_mesh(c, None, shell)
    verts = [Vector(v) for v in sh["pos"]]
    tris = []
    for t in sh["tris"]:
        a, b, d = (verts[i] for i in t)
        n = (b - a).cross(d - a)
        if n.dot((a + b + d) / 3.0 - c.c) < 0:
            t = (t[0], t[2], t[1])
        tris.append(tuple(int(i) for i in t))
    c.shell_bvh = BVHTree.FromPolygons(verts, tris, epsilon=0.0)


def tangent_proj(v, n):
    w = v - n * v.dot(n)
    return w.normalized() if w.length > 1e-6 else None


def grow_lock(c, style, p0, n0, flow, z_end, max_len, clear_root, width, wave_amp, wave_ph, rng, grav_scale=1.0):
    """Walk one lock over the cap: hug the surface (offset `clear`), follow the flow, sag with gravity, never rise, stop at the cut level."""
    ds = 0.007
    p = p0 + n0 * clear_root
    d = flow
    pts = [p.copy()]
    s_len = 0.0
    g = Vector((0, 0, -1))
    lat_prev = 0.0
    z0 = p.z
    guard_jit = rng.uniform(-0.012, 0.006)
    z_floor = False
    for k in range(200):
        tprog = min(s_len / max(max_len, 1e-6), 1.0)
        zfrac = float(np.clip((z0 - p.z) / max(z0 - z_end, 1e-3), 0.0, 1.0))
        hit = nearest_collider(c, p)
        near_head = hit is not None and hit[3] < 0.05
        if near_head:
            nrm = hit[1]
            dT = tangent_proj(d, nrm) or d
            gp = g - nrm * g.dot(nrm)
        else:
            nrm = None
            dT, gp = d, g
        gk = style["gravity"] * grav_scale * (0.25 + 1.3 * zfrac ** 1.4)
        d = (dT + gp * gk).normalized()
        wv = math.sin(s_len / 0.14 * 2 * math.pi + wave_ph) * wave_amp * min(1.0, s_len / 0.05)
        lat = d.cross(Vector((0, 0, 1)))
        lat = lat.normalized() if lat.length > 1e-5 else Vector((1, 0, 0))
        pn = p + d * ds + lat * (wv - lat_prev)
        lat_prev = wv
        pn.z = min(pn.z, p.z)  # hair never climbs
        hit = nearest_collider(c, pn)
        if hit is not None and hit[3] < 0.06:
            loc, nrm2, _, dist = hit
            below = float(smoothstep(0.0, 1.0, (c.z_top - pn.z - 0.13) / 0.10))
            target = clear_root + (0.008 - clear_root) * float(smoothstep(0.0, 0.04, s_len)) + style["flare_depth"] * below
            pn = loc + nrm2 * max(target, 0.0)
        elif hit is not None:
            loc, nrm2, _, dist = hit
            if (pn - loc).dot(nrm2) < 0.004:
                pn = loc + nrm2 * 0.004
        dn = pn - p
        if dn.length < 1e-6:
            break
        d = (d * 0.4 + dn.normalized() * 0.6).normalized()
        seg = dn.length
        p_prev, p = p, pn
        # face guard: above the brow on the clear side, a little lower on the covered side; the lock holds that height and keeps sweeping
        if p.y < c.c.y - 0.03 and abs(p.x) < 0.085 and k > 1:
            covered = style["cover_sign"] != 0 and (p.x - style_part(style)) * style["cover_sign"] > 0
            lim = (style["brow_fall_cov"] if covered else style["brow_fall"]) + guard_jit
            # diagonal fringe edge: hair stays higher on the far side of the sweep, lower on the near side
            sx = 1.0 if style["sweep_theta"] > 0 else -1.0
            lim -= style["guard_slope"] * (0.5 + 0.5 * float(np.clip(-p.x * sx / 0.06, -1.0, 1.0)))
            if p.z < c.z_top - lim:
                p.z = c.z_top - lim
                z_floor = True
        if p.z <= z_end and k > 1:
            dz = p_prev.z - p.z
            a = float(np.clip((p_prev.z - z_end) / dz, 0, 1)) if dz > 1e-6 else 1.0
            pts.append(p_prev.lerp(p, a))
            break
        pts.append(p.copy())
        s_len += seg
        if s_len >= max_len or (z_floor and s_len > 0.5 * max_len + 0.03):
            break
    return np.array([[q.x, q.y, q.z] for q in pts])


def style_part(style):
    return -0.012 if style["sex"] == "F" else 0.012


def make_locks(c, style, shell, n_locks):
    """Locks come in CLUMPS of 3-6 neighbours that share a direction. Order = round-robin over clumps, so any prefix is an even sample (LOD subsets)."""
    rng = np.random.default_rng(style["seed"] + 1)
    build_shell_bvh(c, shell)
    gold = 0.6180339887
    n_clumps = max(8, int(round(n_locks / style["clump"])))
    sizes = [5, 6, 4, 5, 3, 5, 4, 6]
    clumps = []
    for ci in range(n_clumps):
        theta = (ci * gold * 360.0 + 20.0 + rng.uniform(-5, 5)) % 360.0
        thd = (theta + 180.0) % 360.0 - 180.0
        front = abs(thd) < 55.0
        top = (ci % 2 == 0)
        t = rng.uniform(0.06, 0.28) if front else (rng.uniform(0.12, 0.42) if top else rng.uniform(0.55, 0.9))
        if front and not top:
            t = rng.uniform(0.18, 0.36)
        if ci in (1, 4) and not front:
            t = rng.uniform(0.0, 0.07)  # crown clumps: no bare spot at the whorl
        p0, n = surface_at_cap(c, shell, theta, t)
        phi_here = t * float(np.interp(theta, np.r_[shell["theta"], 360.0], np.r_[shell["phis_h"], shell["phis_h"][0]]))
        m = tangent_down(c, theta, phi_here, n)
        sk = node_val(style["sweep_k"], thd) * (1.0 - 0.4 * t) * (0.35 if t < 0.1 and not front else 1.0)
        sdir = Vector((math.sin(math.radians(style["sweep_theta"])), -math.cos(math.radians(style["sweep_theta"])) * style["sweep_fwd"], 0.0)).normalized()
        sdir_t = tangent_proj(sdir, n) or m
        swirl = rng.uniform(-0.45, 0.45)
        flow = (m + sdir_t * sk).normalized()
        flow = (flow + tangent_proj(flow.cross(n), n) * swirl).normalized() if tangent_proj(flow.cross(n), n) else flow
        flow = tangent_proj(flow, n) or m
        side = tangent_proj(flow.cross(n), n) or Vector((1, 0, 0))
        fall0 = node_val(style["fall"], thd) * side_mul(style, thd) * (1.0 + rng.uniform(-1, 1) * style["jitter"] * 1.5)
        mlen0 = node_val(style["max_len"], thd) * (side_mul(style, thd) if style["sex"] == "F" else 1.0)
        wbase = style["width"][int(rng.integers(0, 3))] * rng.uniform(0.9, 1.15)
        size = sizes[ci % len(sizes)]
        members = []
        for j in range(size):
            off = (j - (size - 1) / 2.0) * wbase * 0.62
            q = p0 + side * off
            loc, nrm, _, _ = c.shell_bvh.find_nearest(q)
            if loc is None:
                continue
            ang = rng.uniform(-1, 1) * style["jitter"] * 2.0
            fl = (flow + side * ang).normalized()
            lead = 1.0 - (0.0 if j == 0 else rng.uniform(0.0, 0.16))
            fall = fall0 * (1.0 + rng.uniform(-style["jitter"], style["jitter"])) * (0.86 + 0.14 * lead)
            z_end = c.z_top - fall
            clear_root = 0.003 + 0.0010 * j + rng.uniform(0, 0.0007)  # layering inside a clump: 3..8 mm over the cap
            pts = grow_lock(c, style, loc, nrm, fl, z_end, mlen0 * lead, clear_root, wbase, style["wave"] * rng.uniform(0.4, 1.4),
                            rng.uniform(0, 2 * math.pi), rng, grav_scale=0.55 if front else 1.0)
            if len(pts) < 4:
                continue
            for _ in range(5):
                pts[1:-1] = 0.25 * pts[:-2] + 0.5 * pts[1:-1] + 0.25 * pts[2:]
            L = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
            if L < 0.025:
                continue
            members.append(dict(i=ci * 10 + j, theta=thd, t=t, top=bool(t < 0.5), pts=pts, L=L, width=wbase * rng.uniform(0.88, 1.12), group=None,
                                rid=float(rng.uniform(0.1, 1.0)), strip=int(rng.integers(0, 4)), twist=float(rng.uniform(-0.15, 0.15)), root=np.array(loc)))
        clumps.append(members)
    locks = []
    for r in range(max(len(m) for m in clumps)):
        for m in clumps:
            if r < len(m):
                locks.append(m[r])
    locks = locks[:n_locks]
    for lk in locks:
        a = abs(lk["theta"])
        lk["group"] = "fringe" if (a < 38 and not lk["top"]) or (a < 20) else ("back" if a > 125 else ("side_l" if lk["theta"] > 0 else "side_r"))
        lk["sway"] = style["sway_crown"] if lk["top"] else 1.0
    return locks


# --------------------------------------------------------------------------------------------------------------------------------------
# WAVE 2: guide curves. tools/P155_Hair_WaveThree/hair/guides/<style>.json holds 8-14 hand-placed guides; the locks are grown around them.
GUIDE_DIR = ROOT / "tools" / "P155_Hair_WaveThree" / "hair" / "guides"


def load_guides(style_name):
    f = GUIDE_DIR / f"{style_name}.json"
    if not f.exists():
        return None
    return json.loads(f.read_text(encoding="utf-8"))["guides"]


def catmull(P, sub=14):
    """Uniform Catmull-Rom through the points P (n x 3), end points doubled."""
    P = np.asarray(P, dtype=float)
    Q = np.vstack([P[0] + (P[0] - P[1]) * 0.0, P, P[-1]])
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
        for k in range(sub):
            t = k / sub
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return np.array(out)


def guide_world(c, pt):
    """Authoring frame -> world: [x (+ character's left), y (negative = front), dz (metres below the crown; negative = above)]."""
    return np.array([pt[0], pt[1], c.z_top - pt[2]])


def push_out(c, P, cmin, only_near=0.07, cling=False):
    """Shrink-wrap: lift every sample that is nearer than cmin to the cap / head / body surface onto cmin."""
    Q = P.copy()
    O = np.zeros_like(P)
    for i, p in enumerate(P):
        hit = c.shell_bvh.find_nearest(Vector(p)) if (cling and c.shell_bvh is not None) else nearest_collider(c, Vector(p))
        if hit is not None and hit[0] is not None and hit[3] < only_near:
            loc, nrm = hit[0], hit[1]
            d = (Vector(p) - loc).dot(nrm)
            if d < cmin or (cling and d < 0.05):  # cling: short hair lies ON the cap, so pull samples down as well as out
                Q[i] = np.array(loc + nrm * cmin)
            O[i] = np.array(nrm)
        else:
            O[i] = (0.0, 0.0, 0.0)
    return Q, O


def guide_path(c, g, ds=0.004):
    pts = np.array([guide_world(c, g["root"])] + [guide_world(c, q) for q in g["ctrl"]])
    # the root sits on the cap
    loc, nrm, _, _ = c.shell_bvh.find_nearest(Vector(pts[0]))
    pts[0] = np.array(loc + nrm * 0.0035)
    curve = catmull(pts)
    for _ in range(3):  # keep clear of the head, then relax the kinks the push makes
        curve, _ = push_out(c, curve, g.get("clear", 0.007), cling=bool(g.get("cling")))
        for _ in range(4):
            curve[1:-1] = 0.25 * curve[:-2] + 0.5 * curve[1:-1] + 0.25 * curve[2:]
    curve, _ = push_out(c, curve, g.get("clear", 0.007), cling=bool(g.get("cling")))
    return resample(curve, max(int(np.linalg.norm(np.diff(curve, axis=0), axis=1).sum() / ds), 6))


def make_locks_guided(c, style, shell, guides, n_locks):
    """Locks follow their guide curve: same path, fanned sideways over the clump width (converging a little toward the tip),
    short stagger on the length, small waves and a splayed tip. Order = round-robin over guides (centre lock first), so any
    prefix is an even sample (the LOD subsets)."""
    rng = np.random.default_rng(style["seed"] + 1)
    build_shell_bvh(c, shell)
    per_guide = []
    for gi, g in enumerate(guides):
        G = guide_path(c, g)
        Lg = float(np.linalg.norm(np.diff(G, axis=0), axis=1).sum())
        T = np.gradient(G, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        O = np.zeros_like(G)
        prev = Vector((0, -1, 0))
        for i in range(len(G)):
            hit = nearest_collider(c, Vector(G[i]))
            if hit is not None and hit[3] < 0.09:
                o = Vector(G[i]) - hit[0]
                o = o.normalized() if o.length > 1e-6 else hit[1]
            else:
                o = Vector((G[i][0] - c.c.x, G[i][1] - c.c.y, 0.3)).normalized()
            O[i] = np.array(o)
        for _ in range(8):
            O[1:-1] = 0.25 * O[:-2] + 0.5 * O[1:-1] + 0.25 * O[2:]
        O /= np.maximum(np.linalg.norm(O, axis=1, keepdims=True), 1e-9)
        S = np.cross(T, O)
        S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
        n = int(g["n"])
        lw = float(g.get("lw", 0.032))
        order = sorted(range(n), key=lambda j: (abs(j - (n - 1) / 2.0), j))  # centre first
        locks = []
        arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=1))]
        for rank, j in enumerate(order):
            fan = g.get("fan", [-1.0, 1.0])  # offset range as fractions of half the clump width; + = the side of (tangent x outward)
            off = (fan[0] + (fan[1] - fan[0]) * (j / (n - 1.0))) * 0.5 * g["width"] if n > 1 else 0.0
            off += rng.uniform(-0.12, 0.12) * g["width"] / max(n, 1)
            lead = 1.0 - (0.0 if rank == 0 else rng.uniform(0.0, g.get("stagger", 0.14)))
            L = Lg * lead
            m = max(int(L / 0.004), 8)
            u = np.linspace(0, L, m)
            idx = np.clip(np.searchsorted(arc, u), 0, len(G) - 1)
            base = G[idx]
            uu = (u / Lg)[:, None]
            conv = 1.0 - g.get("converge", 0.30) * uu ** 2
            splay = (1.0 + g.get("splay", 0.6) * rng.uniform(0.2, 1.0) * uu ** 3)
            wph = rng.uniform(0, 2 * math.pi)
            wave = np.sin(u / 0.12 * 2 * math.pi + wph)[:, None] * style["wave"] * rng.uniform(0.4, 1.4) * np.clip(uu * 4, 0, 1)
            lstep = float(g.get("layer_step", 0.0010))
            layer = (rank % 4) * lstep + rng.uniform(0, 0.0006)
            path = base + S[idx] * (off * conv * splay + wave) + O[idx] * (layer * np.clip(uu * 6, 0, 1))
            cmin = float(g.get("cmin0", 0.0032)) + (rank % 4) * lstep + rng.uniform(0, 0.0006)
            path, _ = push_out(c, path, cmin, cling=bool(g.get("cling")))
            for _ in range(4):
                path[1:-1] = 0.25 * path[:-2] + 0.5 * path[1:-1] + 0.25 * path[2:]
                path, _ = push_out(c, path, cmin, cling=bool(g.get("cling")))  # smoothing must not sink the lock back into the cap
            Lp = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
            thd = (math.degrees(math.atan2(path[0][0] - c.c.x, -(path[0][1] - c.c.y))) + 180.0) % 360.0 - 180.0
            wmul = float(g.get("lw_mul", 1.0))
            locks.append(dict(i=gi * 100 + j, theta=thd, t=0.3, top=bool(g.get("top", False)), pts=resample(path, 16), L=Lp,
                              width=lw * wmul * rng.uniform(0.9, 1.1), group=g["group"], rid=float(rng.uniform(0.1, 1.0)),
                              strip=int(rng.integers(0, 4)), twist=float(rng.uniform(-0.15, 0.15)), root=np.array(path[0]),
                              sway=float(g.get("sway", 1.0)), guide=g["id"], blunt=float(g.get("blunt", 2.0)),
                              arch=g.get("arch"), fade=float(g.get("fade", 0.0))))
        per_guide.append(locks)
    out = []
    for r in range(max(len(m) for m in per_guide)):
        for m in per_guide:
            if r < len(m):
                out.append(m[r])
    return out[:n_locks]


def resample(pts, n):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    s = np.linspace(0, d[-1], n)
    return np.stack([np.interp(s, d, pts[:, k]) for k in range(3)], axis=1)


def taper(u, blunt=2.0):
    """width factor: grows from the root, holds, tapers to 0 at the tip (blunt > 2: a fuller, rounder tip for short hair)."""
    u = np.asarray(u, dtype=float)
    return (0.45 + 0.55 * smoothstep(0.0, 0.22, u)) * np.power(np.clip(1 - np.power(u, blunt), 0, 1), 0.7)


def ribbon(c, style, lock, rows, cols, wmul, step_cuts):
    """Vertices/faces of one tapered, arched lock ribbon. Returns dict of per-vertex arrays + triangles (local indices)."""
    P = resample(lock["pts"], rows + 1)
    U = np.linspace(0, 1, rows + 1)
    T = np.gradient(P, axis=0)
    T = T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    nr = len(P)
    # outward reference: from the nearest collider surface (or radial from the head axis)
    O = np.zeros_like(P)
    prev = None
    for i in range(nr):
        hit = nearest_collider(c, Vector(P[i]))
        if hit is not None and hit[3] < 0.06:
            o = (Vector(P[i]) - hit[0])
            o = o.normalized() if o.length > 1e-6 else hit[1]
        else:
            o = Vector((P[i][0] - c.c.x, P[i][1] - c.c.y, 0.0))
            o = o.normalized() if o.length > 1e-6 else (prev if prev is not None else Vector((0, -1, 0)))
        O[i] = o
        prev = o
    for _ in range(6):
        O[1:-1] = 0.25 * O[:-2] + 0.5 * O[1:-1] + 0.25 * O[2:]
    O /= np.maximum(np.linalg.norm(O, axis=1, keepdims=True), 1e-9)
    Svec = np.cross(T, O)
    Svec /= np.maximum(np.linalg.norm(Svec, axis=1, keepdims=True), 1e-9)
    Nvec = np.cross(Svec, T)
    Nvec /= np.maximum(np.linalg.norm(Nvec, axis=1, keepdims=True), 1e-9)
    # small twist along the length
    tw = lock["twist"] * 0.6 * U
    Sx = Svec * np.cos(tw)[:, None] + Nvec * np.sin(tw)[:, None]
    Nx = Nvec * np.cos(tw)[:, None] - Svec * np.sin(tw)[:, None]
    w = lock["width"] * wmul * taper(U, lock.get("blunt", 2.0))
    arch = style["arch"] if lock.get("arch") is None else lock["arch"]  # flat short locks: ~0.1 (they lie on the cap)
    verts, uv0, uv1, col, rows_info = [], [], [], [], []
    xs = np.linspace(-1, 1, cols + 1)
    last_single = True
    pos_rows = []
    for i in range(nr):
        if i == nr - 1:
            pos = P[i] + Nx[i] * 0.0
            verts.append(pos)
            xs_i = [0.0]
        else:
            xs_i = xs
            for x in xs:
                verts.append(P[i] + Sx[i] * (w[i] * 0.5) * x + Nx[i] * (w[i] * 0.5) * arch * (1 - x * x))
        for x in xs_i:
            cross = 0.5 + 0.5 * x
            uv0.append((0.5 + 0.5 * (lock["strip"] + cross) / 4.0, U[i]))
            rows_info.append(i)
    verts = np.array(verts)
    ri = np.array(rows_info)
    Uv = U[ri]
    fall = np.clip((c.z_top - verts[:, 2]) / c.H, 0.0, 1.0)
    # step index per vertex: first of Short..Long whose cut holds this vertex (Buzz keeps the shell only)
    stp = np.full(len(verts), 4)
    for k, name in reversed(list(enumerate(STEPS))):
        if k == 0:
            continue
        stp = np.where((c.z_top - verts[:, 2]) <= step_cuts[name] + 1e-4, k, stp)
    feather = 1.0 - lock.get("fade", 0.0) * smoothstep(0.5, 1.0, Uv)  # B: short flat locks fade out into the cap at their tips
    col = np.stack([Uv, fall, feather, np.full_like(Uv, lock["rid"])], axis=1)
    uv1 = np.stack([(stp + 0.5) / 5.0, np.full_like(Uv, lock["rid"])], axis=1)
    # triangles
    tris = []
    ncol = cols + 1
    for i in range(nr - 2):
        for k in range(cols):
            a, b, c2, d2 = i * ncol + k, i * ncol + k + 1, (i + 1) * ncol + k, (i + 1) * ncol + k + 1
            tris += [(a, c2, b), (b, c2, d2)]
    base = (nr - 2) * ncol
    tip = base + ncol
    for k in range(cols):
        tris.append((base + k, tip, base + k + 1))
    return dict(pos=verts, uv0=np.array(uv0), uv1=uv1, col=col, tris=np.array(tris, dtype=int), U=Uv, rows=nr - 1, step=stp)


def shell_mesh(c, style, shell):
    A, R = shell["A"], shell["R"]
    P = shell["P"]
    verts = [P[0, 0]] + [P[i, j] for i in range(1, R + 1) for j in range(A)]

    def vid(i, j):
        return 0 if i == 0 else 1 + (i - 1) * A + (j % A)

    tris = []
    for j in range(A):
        tris.append((vid(0, 0), vid(1, j + 1), vid(1, j)))
    for i in range(1, R):
        for j in range(A):
            a, b, c2, d2 = vid(i, j), vid(i, j + 1), vid(i + 1, j), vid(i + 1, j + 1)
            tris += [(a, b, c2), (b, d2, c2)]
    verts = np.array(verts)
    tt, th = [0.0], [0.0]
    feather = [1.0]
    for i in range(1, R + 1):
        for j in range(A):
            tt.append(i / R)
            th.append(360.0 * j / A)
            feather.append(float(shell["feather"][i, j]))
    tt, th, feather = np.array(tt), np.radians(np.array(th)), np.array(feather)
    uv0 = np.stack([0.5 * (0.5 + 0.5 * tt * np.sin(th)), 0.5 - 0.5 * tt * np.cos(th)], axis=1)
    fall = np.clip((c.z_top - verts[:, 2]) / c.H, 0, 1)
    col = np.stack([np.zeros_like(tt), fall, feather, np.zeros_like(tt)], axis=1)
    uv1 = np.stack([np.full_like(tt, 0.5 / 5.0), np.full_like(tt, 0.5)], axis=1)
    return dict(pos=verts, uv0=uv0, uv1=uv1, col=col, tris=np.array(tris, dtype=int), U=np.zeros_like(tt), rows=0, step=np.zeros(len(tt), int),
                t=tt, theta=th)


# --------------------------------------------------------------------------------------------------------------------------------------
def tune_rows(c, style, locks, cols, wmul, budget, step_cuts):
    """Pick the row length so the lock triangles hit `budget`."""
    def count(seg):
        return sum(2 * cols * (max(3, int(round(l["L"] / seg))) - 1) + cols for l in locks)
    lo, hi = 0.002, 0.2
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if count(mid) > budget:
            lo = mid
        else:
            hi = mid
    seg = hi
    return seg


def build_lod(c, style, lod, locks_all, step_cuts, shell_cache):
    sp = LOD_SPEC[lod]
    shell = build_shell_grid(c, style, sp["A"], sp["R"])
    sh = shell_mesh(c, style, shell)
    locks = locks_all[: sp["locks"]]
    budget = max(LOD_TARGETS[lod] - len(sh["tris"]), 60)
    seg = tune_rows(c, style, locks, sp["cols"], sp["wmul"], budget, step_cuts)
    parts = [dict(sh, kind="shell", lock=None)]
    for lk in locks:
        rows = max(3, int(round(lk["L"] / seg)))
        r = ribbon(c, style, lk, rows, sp["cols"], sp["wmul"], step_cuts)
        r["kind"] = "lock"
        r["lock"] = lk
        parts.append(r)
    return parts, shell


# --------------------------------------------------------------------------------------------------------------------------------------
def chain_bones(c, locks):
    """12 sway bones: per group, head positions at 0 / 1/3 / 2/3 of the mean lock, tail at the tip."""
    out = {}
    for g in BONE_CHAIN:
        ls = [l for l in locks if l["group"] == g and l["L"] > 0.05]
        if not ls:
            ls = [l for l in locks if l["L"] > 0.05]
        samples = np.mean([resample(l["pts"], 31) for l in ls], axis=0)
        for k in range(3):
            h = samples[int(round(30 * k / 3.0))]
            tl = samples[int(round(30 * (k + 1) / 3.0))]
            out[f"hair_{g}_{k + 1:02d}"] = (Vector(h), Vector(tl))
    return out


NODES = [("head", 0.0), ("b1", 0.22), ("b2", 0.52), ("b3", 0.86)]


def lock_weights(U, group, sway):
    """{bone: weight} for one lock vertex: head at the root, then the chain bones along U (two influences at most)."""
    names = ["head"] + [f"hair_{group}_{k:02d}" for k in (1, 2, 3)]
    ks = [n[1] for n in NODES]
    w = {n: 0.0 for n in names}
    if U <= ks[0]:
        w[names[0]] = 1.0
    elif U >= ks[-1]:
        w[names[-1]] = 1.0
    else:
        for k in range(len(ks) - 1):
            if ks[k] <= U <= ks[k + 1]:
                a = (U - ks[k]) / (ks[k + 1] - ks[k])
                w[names[k]] = 1 - a
                w[names[k + 1]] = a
                break
    if sway < 1.0:
        moved = 1.0 - w["head"]
        w["head"] += moved * (1 - sway)
        for n in names[1:]:
            w[n] *= sway
    return {n: v for n, v in w.items() if v > 1e-4}


def shell_weights(c, z):
    zh = c.bones["head"][0].z
    drop = zh - z
    a = float(smoothstep(0.045, 0.14, drop))
    w = {"head": 1.0 - 0.70 * a, "neck_02": 0.55 * a, "neck_01": 0.15 * a}
    return {n: v for n, v in w.items() if v > 1e-4}


def make_object(c, style, parts, name, bone_defs, mat):
    pos, tris = [], []
    uv0, uv1, col, W = [], [], [], []
    off = 0
    for p in parts:
        pos.append(p["pos"])
        tris.append(p["tris"] + off)
        uv0.append(p["uv0"])
        uv1.append(p["uv1"])
        col.append(p["col"])
        if p["kind"] == "shell":
            for z in p["pos"][:, 2]:
                W.append(shell_weights(c, z))
        else:
            lk = p["lock"]
            for u in p["U"]:
                W.append(lock_weights(float(u), lk["group"], lk["sway"]))
        off += len(p["pos"])
    pos = np.concatenate(pos)
    tris = np.concatenate(tris)
    uv0 = np.concatenate(uv0)
    uv1 = np.concatenate(uv1)
    col = np.concatenate(col)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in pos], [], [tuple(int(i) for i in t) for t in tris])
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    for nm, uv in (("UV0", uv0), ("UV1", uv1)):
        layer = me.uv_layers.new(name=nm)
        arr = np.array([uv[l.vertex_index] for l in me.loops], dtype=np.float32)
        layer.data.foreach_set("uv", arr.ravel())
    ca = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    arr = np.array([col[l.vertex_index] for l in me.loops], dtype=np.float32)
    ca.data.foreach_set("color", arr.ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    allb = ["head", "neck_01", "neck_02"] + HAIR_BONES
    vgs = {b: ob.vertex_groups.new(name=b) for b in allb}
    for vi, w in enumerate(W):
        tot = sum(w.values())
        for b, v in w.items():
            vgs[b].add([vi], v / tot, "REPLACE")
    ob["lod_tris"] = len(tris)
    return ob, W


def make_armature(c, bone_defs):
    arm = bpy.data.armatures.new("hair_skel")
    ob = bpy.data.objects.new("root", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    r = eb.new("root")
    r.head, r.tail = Vector((0, 0, 0)), Vector((0, 0, 0.1))
    prev = r
    for n in SKEL[1:]:
        h, t, m3 = c.bones[n]
        b = eb.new(n)
        b.head, b.tail = h, t
        if (t - h).length < 1e-5:
            b.tail = h + Vector((0, 0.02, 0))
        b.parent = prev if n != "head" else eb["neck_02"]
        prev = b
    for n, (h, t) in bone_defs.items():
        b = eb.new(n)
        b.head, b.tail = h, t
        if (t - h).length < 1e-4:
            b.tail = h + Vector((0, 0, -0.01))
        k = int(n[-2:])
        g = n[5:-3]
        b.parent = eb["head"] if k == 1 else eb[f"hair_{g}_{k - 1:02d}"]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def hair_material(style, name="M_HairA_Pilot"):
    """Parametric Blender preview material matching UE M_MAHair_Parametric controls:
    Value nodes on the node tree: hairMelanin, hairRedness, WhiteAmount, HairLength, TipFeather, FallFull, CrownTrim, ZombieRagged."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    def val(nm, v):
        n = nt.nodes.new("ShaderNodeValue")
        n.name = nm
        n.label = nm
        n.outputs[0].default_value = float(v)
        return n.outputs[0]

    mel = val("hairMelanin", style.get("melanin", 0.55))
    red = val("hairRedness", style.get("redness", 0.22))
    white = val("WhiteAmount", style.get("white", 0.0))
    hlen = val("HairLength", style.get("hair_length", 1.0))
    tfeath = val("TipFeather", style.get("tip_feather", 0.12))
    ffull = val("FallFull", style.get("fall_full", 0.60))
    ctrim = val("CrownTrim", style.get("crown_trim", 0.85))
    zrag = val("ZombieRagged", style.get("zombie_ragged", 0.0))

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    cattr = nt.nodes.new("ShaderNodeAttribute")
    cattr.attribute_name = "Col"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(cattr.outputs["Color"], sep.inputs["Color"])

    def math_op(op, a=None, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        if a is not None:
            if isinstance(a, (int, float)):
                n.inputs[0].default_value = float(a)
            else:
                nt.links.new(a, n.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                n.inputs[1].default_value = float(b)
            else:
                nt.links.new(b, n.inputs[1])
        return n.outputs[0]

    def mix_rgb(fac, c1, c2):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = float(fac)
        else:
            nt.links.new(fac, n.inputs[0])
        if isinstance(c1, tuple):
            n.inputs[6].default_value = c1 if len(c1) == 4 else c1 + (1.0,)
        else:
            nt.links.new(c1, n.inputs[6])
        if isinstance(c2, tuple):
            n.inputs[7].default_value = c2 if len(c2) == 4 else c2 + (1.0,)
        else:
            nt.links.new(c2, n.inputs[7])
        return n.outputs[2]

    # Lock switch: Col.A > 0.02 (0 on scalp shell, >0.1 on locks)
    is_lock = math_op("GREATER_THAN", cattr.outputs["Alpha"], 0.02)

    # Melanin + redness + WhiteAmount colour roll (or explicit style root/tip tint modulation)
    mel_curve = math_op("POWER", mel, 0.45, clamp=True)
    blond_to_dark = mix_rgb(mel_curve, (0.54, 0.37, 0.17, 1.0), (0.016, 0.011, 0.008, 1.0))
    red_tint = mix_rgb(mel_curve, (0.62, 0.19, 0.07, 1.0), (0.09, 0.022, 0.010, 1.0))
    red_fac = math_op("MULTIPLY", red, math_op("SUBTRACT", 1.0, math_op("MULTIPLY", mel, 0.55)), clamp=True)
    natural_col = mix_rgb(red_fac, blond_to_dark, red_tint)
    if "color_tip" in style and style.get("use_style_tint", False):
        natural_col = mix_rgb(math_op("POWER", sep.outputs["Red"], 0.8), style["color_root"], style["color_tip"])
    grey_col = mix_rgb(white, natural_col, (0.58, 0.56, 0.53, 1.0))

    # Root-to-tip darkening & shell mid-tone
    root_grad = math_op("ADD", 0.62, math_op("MULTIPLY", 0.38, math_op("MINIMUM", 1.0, math_op("DIVIDE", sep.outputs["Red"], 0.35))))
    shade_k = math_op("ADD", math_op("MULTIPLY", math_op("SUBTRACT", 1.0, is_lock), 0.84), math_op("MULTIPLY", is_lock, root_grad))
    shaded_col = mix_rgb(shade_k, (0.0, 0.0, 0.0, 1.0), grey_col)
    nt.links.new(shaded_col, bs.inputs["Base Color"])

    # Continuous length trim: max(Col.G / FallFull, Col.R * CrownTrim) vs HairLength
    norm_fall = math_op("DIVIDE", sep.outputs["Green"], math_op("MAXIMUM", ffull, 0.08), clamp=True)
    arc_trim = math_op("MULTIPLY", sep.outputs["Red"], ctrim)
    trim_coord = math_op("MAXIMUM", norm_fall, arc_trim)
    rag_shift = math_op("MULTIPLY", zrag, math_op("MULTIPLY", 0.28, cattr.outputs["Alpha"]))
    cut_edge = math_op("SUBTRACT", math_op("MULTIPLY", hlen, math_op("ADD", 1.0, tfeath)), rag_shift)
    len_keep = math_op("DIVIDE", math_op("SUBTRACT", cut_edge, trim_coord), math_op("MAXIMUM", tfeath, 0.01), clamp=True)
    lock_alpha = math_op("ADD", math_op("SUBTRACT", 1.0, is_lock), math_op("MULTIPLY", is_lock, len_keep), clamp=True)
    final_alpha = math_op("MULTIPLY", sep.outputs["Blue"], lock_alpha, clamp=True)

    bs.inputs["Roughness"].default_value = 0.46
    for k in ("Specular IOR Level",):
        if k in bs.inputs:
            bs.inputs[k].default_value = 0.25
    if "Anisotropic" in bs.inputs:
        bs.inputs["Anisotropic"].default_value = 0.55
    nt.links.new(final_alpha, bs.inputs["Alpha"])
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    m.use_backface_culling = False
    return m


def clay(color, rough=0.62):
    m = bpy.data.materials.new("clay")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color + (1,)
    b.inputs["Roughness"].default_value = rough
    return m


# --------------------------------------------------------------------------------------------------------------------------------------
def setup_preview(c, hair_ob, size=(736, 980)):
    sc = bpy.context.scene
    # clay look for head + body (eyes keep a darker material)
    skin = clay((0.62, 0.50, 0.44) if c.sex == "F" else (0.55, 0.43, 0.38))
    eye = clay((0.85, 0.85, 0.85), 0.2)
    c.face.data.materials.clear()
    c.face.data.materials.append(skin)
    for p in c.face.data.polygons:
        p.material_index = 0
    c.body.data.materials.clear()
    c.body.data.materials.append(clay((0.30, 0.30, 0.31), 0.8))
    for p in c.body.data.polygons:
        p.use_smooth = True
    for p in c.face.data.polygons:
        p.use_smooth = True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.view_settings.view_transform = "Standard"
    try:
        sc.eevee.taa_render_samples = 128
    except Exception:
        pass
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.20, 0.215, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.25
    sc.world = w
    for name, loc, energy, kind in (("key", (-0.9, -1.2, 2.3), 45, "AREA"), ("rim", (1.1, 1.0, 2.2), 40, "AREA"), ("fill", (1.0, -1.0, 1.7), 10, "AREA")):
        ld = bpy.data.lights.new(name, kind)
        ld.energy = energy
        ld.size = 1.2
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc) + Vector((0, 0, c.z_top - 1.7))
        sc.collection.objects.link(lo)
        tgt = bpy.data.objects.new(name + "_t", None)
        sc.collection.objects.link(tgt)
        tgt.location = Vector((0, c.c.y, c.c.z))
        tc = lo.constraints.new("TRACK_TO")
        tc.target = tgt
        tc.track_axis = "TRACK_NEGATIVE_Z"
        tc.up_axis = "UP_Y"
    cam = bpy.data.cameras.new("cam")
    cam.lens = 85
    cam.sensor_width = 36
    cam.sensor_fit = "VERTICAL"
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    return co


def aim(co, c, az_deg, dist=1.55, dz=-0.06, dx=0.0):
    az = math.radians(az_deg)
    tgt = Vector((dx, c.c.y, c.c.z + dz))
    co.location = tgt + Vector((math.sin(az) * dist, -math.cos(az) * dist, 0.02))
    d = tgt - co.location
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def render(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.context.scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def filter_step(ob, step):
    """Preview of a Mutable length step: drop triangles that touch a vertex of a longer step (UV1 u)."""
    me = ob.data
    uv1 = me.uv_layers["UV1"].data
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.loops.layers.uv["UV1"]
    kill = []
    for f in bm.faces:
        st = max(int(l[lay].uv[0] * 5.0) for l in f.loops)
        if st > step:
            kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(me)
    bm.free()


# --------------------------------------------------------------------------------------------------------------------------------------
def export_fbx(c, rig, obs, out_dir, tag):
    sc = bpy.context.scene
    grow = Matrix.Scale(100, 4)
    sc.unit_settings.scale_length = 0.01
    rig.data.transform(grow)
    for o in obs:
        o.data.transform(grow)
        o.parent = rig
        o.matrix_parent_inverse = Matrix.Identity(4)
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
    for i, o in enumerate(obs):
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        o.select_set(True)
        bpy.context.view_layer.objects.active = rig
        path = out_dir / f"SKM_Hair_{tag}_LOD{i}.fbx"
        bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                                 use_mesh_modifiers=False, mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE",
                                 colors_type="LINEAR", path_mode="COPY", embed_textures=False)
    return [out_dir / f"SKM_Hair_{tag}_LOD{i}.fbx" for i in range(len(obs))]


def main_blender(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--sex", default="F")
    ap.add_argument("--style", default=None)
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--top", action="store_true", help="also render a top view and a front close-up (debug)")
    ap.add_argument("--no-steps", action="store_true", help="skip the 5 length-step renders")
    a = ap.parse_args(argv)
    style_name = a.style or ("bob_sweep" if a.sex == "F" else "quiff_short")
    style = STYLES[style_name]
    out_dir = Path(a.out) / a.sex
    out_dir.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    c = load_scene(a.sex)
    print("HEAD", a.sex, "z_top %.3f chin %.3f centre" % (c.z_top, c.chin_z), tuple(round(x, 3) for x in c.c), "cuts", {k: round(v, 3) for k, v in c.cuts.items()})
    mat = hair_material(style)
    # grow once at LOD0 density; LOD subsets are prefixes of this list (low-discrepancy order)
    shell0 = build_shell_grid(c, style, LOD_SPEC[0]["A"], LOD_SPEC[0]["R"])
    guides = load_guides(style_name)
    if guides:
        locks_all = make_locks_guided(c, style, shell0, guides, LOD_SPEC[0]["locks"])
    else:
        locks_all = make_locks(c, style, shell0, LOD_SPEC[0]["locks"])
    print("LOCKS", len(locks_all), "mean length %.3f" % np.mean([l["L"] for l in locks_all]))
    bone_defs = chain_bones(c, locks_all)
    obs, report = [], {}
    for lod in range(4):
        parts, shell = build_lod(c, style, lod, locks_all, c.cuts, None)
        ob, W = make_object(c, style, parts, f"Hair_{style_name}_LOD{lod}", bone_defs, mat)
        obs.append(ob)
        report[f"LOD{lod}"] = dict(tris=len(ob.data.polygons), verts=len(ob.data.vertices), locks=sum(1 for p in parts if p["kind"] == "lock"),
                                   shell_tris=len(parts[0]["tris"]), max_influences=max(len(w) for w in W))
        print("LOD", lod, report[f"LOD{lod}"])
        ob.hide_render = lod != 0
        ob.hide_viewport = lod != 0
    # preview
    if not a.no_render:
        co = setup_preview(c, obs[0])
        for nm, az in (("a", 32), ("b", 148), ("c", 0), ("d", 90)):
            aim(co, c, az)
            render(WORK / f"{a.sex}_{nm}.png")
        if a.top:
            co.location = Vector((0.0, c.c.y - 0.15, c.z_top + 0.9))
            co.rotation_euler = (Vector((0.0, c.c.y, c.z_top)) - co.location).to_track_quat("-Z", "Y").to_euler()
            render(WORK / f"{a.sex}_top.png")
            aim(co, c, 0, dist=0.9, dz=-0.02)
            render(WORK / f"{a.sex}_close.png")
        # length steps (Mutable UV1 clip), 3/4 view
        for st in ([] if a.no_steps else range(5)):
            tmp = obs[0].copy()
            tmp.data = obs[0].data.copy()
            bpy.context.scene.collection.objects.link(tmp)
            obs[0].hide_render = True
            filter_step(tmp, st)
            aim(co, c, 148 if st >= 0 else 32, dist=1.5, dz=-0.10)
            tmp.hide_render = False
            render(WORK / f"{a.sex}_step{st}_back.png")
            aim(co, c, 32, dist=1.5, dz=-0.10)
            render(WORK / f"{a.sex}_step{st}_front.png")
            bpy.data.objects.remove(tmp, do_unlink=True)
            obs[0].hide_render = False
    if not a.no_export:
        rig = make_armature(c, bone_defs)
        for o in obs:
            o.hide_render = False
            o.hide_viewport = False
        # drop the reference head/body from the scene before export
        for o in (c.face, c.body):
            bpy.data.objects.remove(o, do_unlink=True)
        files = export_fbx(c, rig, obs, out_dir, f"{style_name}_{a.sex}")
        for f in files:
            print("FBX", f, f.stat().st_size)
    meta = dict(style=style_name, guides=[g["id"] for g in (guides or [])], sex=a.sex, crown_z_m=c.z_top, chin_z_m=c.chin_z, H_LONG_m=c.H,
                step_cut_fall_m={k: round(v, 4) for k, v in c.cuts.items()},
                step_cut_fall_G={k: round(v / c.H, 4) for k, v in c.cuts.items()},
                steps=STEPS, uv1="u=(step+0.5)/5", vertex_color="Col: R=rootToTip U, G=fallHeight (m below crown / H_LONG), B=feather, A=lock id (0 on shell)",
                bones=HAIR_BONES, lods=report, units_fbx="cm")
    (out_dir / "hair_meta.json").write_text(json.dumps(meta, indent=1))
    print("DONE", a.sex, json.dumps(report))


# --------------------------------------------------------------------------------------------------------------------------------------
def make_sheet():
    from PIL import Image, ImageDraw, ImageFont
    W, Hh = 736, 980
    refs = {"F": ROOT / "library" / "references" / "ref_face_female.jpg", "M": ROOT / "library" / "references" / "ref_face_male.jpg"}
    sheet = Image.new("RGB", (W * 3, Hh * 2), (30, 30, 30))
    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except Exception:
        font = ImageFont.load_default()
    for r, sx in enumerate("FM"):
        for cidx, (src, lab) in enumerate(((refs[sx], "reference"), (WORK / f"{sx}_a.png", "pilot front 3/4"), (WORK / f"{sx}_b.png", "pilot back 3/4"))):
            im = Image.open(src).convert("RGB").resize((W, Hh))
            sheet.paste(im, (cidx * W, r * Hh))
            d = ImageDraw.Draw(sheet)
            d.text((cidx * W + 14, r * Hh + 10), f"{'female' if sx == 'F' else 'male'} · {lab}", fill=(235, 235, 235), font=font)
    GATED.mkdir(parents=True, exist_ok=True)
    sheet.save(GATED / "pilot_blender_3x2.png")
    print("sheet", GATED / "pilot_blender_3x2.png")
    # length steps 5x2
    w2, h2 = 600, 800
    s2 = Image.new("RGB", (w2 * 5, h2 * 2), (30, 30, 30))
    for r, sx in enumerate("FM"):
        for k in range(5):
            f = WORK / f"{sx}_step{k}_back.png"
            if f.exists():
                s2.paste(Image.open(f).convert("RGB").resize((w2, h2)), (k * w2, r * h2))
                ImageDraw.Draw(s2).text((k * w2 + 10, r * h2 + 10), f"{sx} · {STEPS[k]}", fill=(235, 235, 235), font=font)
    s2.save(GATED / "pilot_lengths_5x2.png")
    print("sheet", GATED / "pilot_lengths_5x2.png")


if __name__ == "__main__":
    if bpy is not None and "--" in sys.argv:
        main_blender(sys.argv[sys.argv.index("--") + 1:])
    elif "--sheet" in sys.argv:
        make_sheet()
