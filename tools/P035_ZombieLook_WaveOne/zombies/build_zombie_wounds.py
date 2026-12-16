"""P037 (ZOM-03 / S047): ZombieGaunt morph + four localized exposed-bone wound inserts (SPECS 4.6, 5.34 / 20A). Blender only.

Run per sex through the slot manager (tools/night/turn.py):
    python tools/night/turn.py -- <blender.exe> -b --python tools/P035_ZombieLook_WaveOne/zombies/build_zombie_wounds.py     (env SEX=F|M)
or, from plain Python, `python tools/P035_ZombieLook_WaveOne/zombies/build_zombie_wounds.py all` (both sexes, then the sheets).

Reads  models/dice/her_rig.blend + her.blend (F), models/dice_male/his_rig.blend + his.blend (M):
       the rig's skin is the body (neck down); the head is the plain file's vertices from the body's count on.
Writes assets/zombies/wounds/  (FBX in centimetres like the polo: rig + mesh, one file per LOD)
    ZombieGaunt_<S>_Body.fbx / _Head.fbx   the skinned meshes with the `ZombieGaunt` shape key, ZombieGaunt_<S>_deltas.npz (all 51621 plain-mesh points)
    SKM_wound_<Name>_<S>_LOD0..3.fbx       the insert, skinned to the MetaHuman bones (<=4 influences), with its own `ZombieGaunt` key
    SM_wound_<Name>_<S>_ClipVolume.fbx     closed prism for Mutable's clip-with-mesh on the shirt
    T_wound_<Name>_{BC,N,ORM}.png          1K bakes (N is OpenGL/Blender green-up; ORM = R occlusion, G roughness, B 0)
    T_wound_<Name>_<S>_Clip.png            1K UV clip mask in the body's (or the head's) UV space: white = skin to cut
    wounds_<S>_report.json, wounds_<S>_inserts.blend
and work/gated/zombies/ pictures (the sheets are composed by `python ... sheet`).

Units metres, body faces -Y, Z up, the character's left is +X.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUTA = os.path.join(ROOT, "assets", "zombies", "wounds")
OUTG = os.path.join(ROOT, "work", "gated", "zombies")
WORK = os.path.join(OUTG, "work")
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}
PLAIN = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
BLENDER = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "blender-5.3.0-windows-x64", "blender.exe")
PX = 1024
LOD_RATIOS = (1.0, 0.5, 0.25, 0.12)
TRI_BUDGET = 900

# the wounds: kind drives the bone dressing; a/b are the footprint's half-lengths along/across the part (metres, female; male x1.08)
WOUNDS = {
    "Wound_Ribcage": dict(seed=11, a=0.056, b=0.043, depth=0.021, lip_out=1.30, kind="ribs"),
    "Wound_ForearmL": dict(seed=12, a=0.060, b=0.026, depth=0.027, lip_out=1.12, kind="forearm"),
    "Wound_ShinR": dict(seed=13, a=0.064, b=0.025, depth=0.024, lip_out=1.12, kind="shin"),
    "Wound_JawCheek": dict(seed=14, a=0.034, b=0.034, depth=0.034, lip_out=1.18, kind="jaw"),
}
# atlas of the 1K: skin lip | muscle (wall + floor) on top, bone | teeth + gum below (v up)
RECTS = {"skin": (0.0, 0.5, 0.5, 0.5), "muscle": (0.5, 0.5, 0.5, 0.5), "bone": (0.0, 0.0, 0.5, 0.5), "tooth": (0.5, 0.0, 0.5, 0.5)}
PAD = 0.012


# =====================================================================================================================================================
# numpy helpers (no bpy)
# =====================================================================================================================================================
def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def rect_uv(name, uu, vv, slot=0, slots=1, half=None):
    """(uu, vv) in 0..1 -> atlas UV inside rect `name`; the rect is cut into `slots` vertical stripes (slot i). half: 'L'/'R' left/right half of the rect."""
    u0, v0, du, dv = RECTS[name]
    if half == "L":
        du *= 0.5
    elif half == "R":
        u0 += du * 0.5
        du *= 0.5
    if slots > 1:
        w = du / slots
        u0 += w * slot
        du = w
    return (u0 + PAD * du + (1 - 2 * PAD) * du * np.asarray(uu), v0 + PAD * dv + (1 - 2 * PAD) * dv * np.asarray(vv))


class Part:
    """verts (n,3), tris (m,3), uv (n,2); concatenated into one insert."""

    def __init__(self, V, T, UV, tag=""):
        self.V, self.T, self.UV, self.tag = np.asarray(V, float), np.asarray(T, int), np.asarray(UV, float), tag

    def orient(self, ref_fn):
        """flip the winding so triangle normals face `ref_fn(centroid) -> outward direction` on average."""
        a, b, c = (self.V[self.T[:, i]] for i in range(3))
        nrm = np.cross(b - a, c - a)
        cen = (a + b + c) / 3
        s = np.sum(nrm * ref_fn(cen))
        if s < 0:
            self.T = self.T[:, ::-1].copy()
        return self


def join(parts):
    V, T, UV, off = [], [], [], 0
    for p in parts:
        V.append(p.V)
        UV.append(p.UV)
        T.append(p.T + off)
        off += len(p.V)
    return np.vstack(V), np.vstack(T), np.vstack(UV)


def grid_tris(rows, cols):
    """triangles of a (rows x cols) vertex grid, index = r*cols + c."""
    T = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            i = r * cols + c
            T.append((i, i + 1, i + cols))
            T.append((i + 1, i + cols + 1, i + cols))
    return np.array(T)


class AngNoise:
    """smooth periodic noise of theta, deterministic."""

    def __init__(self, rng, k=(2, 3, 5, 7, 11), amp=1.0):
        self.k = k
        self.ph = rng.uniform(0, 2 * math.pi, len(k))
        self.am = rng.uniform(0.4, 1.0, len(k)) * amp / np.sqrt(np.arange(1, len(k) + 1))

    def __call__(self, th):
        th = np.asarray(th, float)
        return sum(a * np.sin(k * th + p) for k, p, a in zip(self.k, self.ph, self.am)) / 1.5


class Frame:
    """a wound's place: centre c on the skin, outward normal n, tangents t1 (along) / t2 (across), irregular footprint radius R(theta)."""

    def __init__(self, c, n, t1_hint, a, b, rng):
        self.c = np.asarray(c, float)
        self.n = unit(n)
        t1 = np.asarray(t1_hint, float)
        t1 = unit(t1 - self.n * np.dot(t1, self.n))
        self.t1, self.t2 = t1, np.cross(self.n, t1)
        self.a, self.b = a, b
        self.jag = AngNoise(rng, amp=0.20)
        self.tooth_ph = rng.uniform(0, 6.28)

    def radius(self, th):
        th = np.asarray(th, float)
        ell = self.a * self.b / np.sqrt((self.b * np.cos(th)) ** 2 + (self.a * np.sin(th)) ** 2)
        tear = 0.085 * np.abs(np.sin(3.5 * th + self.tooth_ph)) - 0.04
        return ell * (1 + self.jag(th) + tear)

    def local(self, P):
        d = np.asarray(P, float) - self.c
        return d @ self.t1, d @ self.t2, d @ self.n

    def inside(self, P, scale=1.0, hmax=0.045):
        x, y, h = self.local(P)
        r = np.hypot(x, y)
        th = np.arctan2(y, x)
        return (r <= self.radius(th) * scale) & (np.abs(h) < hmax)

    def plane(self, x, y):
        return self.c + np.multiply.outer(x, self.t1) + np.multiply.outer(y, self.t2)


# =====================================================================================================================================================
# textures (procedural 1K bakes) and the UV clip mask (numpy + PIL, no bpy)
# =====================================================================================================================================================
def fbm(rng, size, cells, octs=4, aniso=(1.0, 1.0)):
    """tileless fractal noise in 0..1 (rows, cols)."""
    from PIL import Image
    out = np.zeros((size, size), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octs):
        cy, cx = max(2, int(cells * aniso[0] * 2 ** o)), max(2, int(cells * aniso[1] * 2 ** o))
        g = rng.random((cy, cx)).astype(np.float32)
        out += amp * np.asarray(Image.fromarray(g, "F").resize((size, size), Image.BICUBIC))
        tot += amp
        amp *= 0.5
    out /= tot
    return (out - out.min()) / max(out.max() - out.min(), 1e-6)


def paint_textures(seed, kind, tex_dir, wname):
    """BC / N / ORM at 1K. Rects: skin lip, muscle, bone, tooth+gum. Fibres run along v (down the image's rect rows)."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    S = PX
    h = S // 2
    BC = np.zeros((S, S, 3), np.float32)
    H = np.zeros((S, S), np.float32)
    ROUGH = np.zeros((S, S), np.float32)

    def put(rect, col, hgt, rough):
        u0, v0, du, dv = RECTS[rect]
        x0, y0 = int(u0 * S), int((1 - v0 - dv) * S)  # image rows run top-down, uv v up
        BC[y0:y0 + h, x0:x0 + h] = col
        H[y0:y0 + h, x0:x0 + h] = hgt
        ROUGH[y0:y0 + h, x0:x0 + h] = rough

    yy = np.linspace(0, 1, h)[:, None] * np.ones((1, h))  # image row 0 = v top
    # SKIN lip: v=0 outer (pale grey skin) .. v=1 the torn edge (bruised, then raw red). v up = image row up, so flip.
    t = yy[::-1]
    mott = fbm(rng, h, 9, 4)
    pores = fbm(rng, h, 90, 2)
    skin_a = np.array([0.50, 0.43, 0.38])
    bruise = np.array([0.33, 0.14, 0.17])
    raw = np.array([0.30, 0.04, 0.05])
    c = skin_a * (0.85 + 0.3 * mott[..., None])
    k1 = smoothstep(0.35, 0.75, t + 0.15 * (mott - 0.5))[..., None]
    c = c * (1 - k1) + bruise * k1
    k2 = smoothstep(0.80, 0.97, t + 0.1 * (pores - 0.5))[..., None]
    c = c * (1 - k2) + raw * k2
    put("skin", c, 0.35 * pores + 0.4 * mott - 0.5 * smoothstep(0.8, 1.0, t), 0.55 - 0.3 * k2[..., 0])
    # MUSCLE: dark wet red, fibres along v, fat/yellow near the top (the wall), clots
    fib = fbm(rng, h, 4, 3, aniso=(0.5, 16.0))
    fib2 = fbm(rng, h, 10, 4, aniso=(0.4, 30.0))
    clot = fbm(rng, h, 7, 3)
    base = np.array([0.30, 0.035, 0.04])
    light = np.array([0.55, 0.12, 0.10])
    c = base * (1 - fib[..., None]) + light * fib[..., None]
    c *= (0.75 + 0.5 * fib2[..., None])
    fat = smoothstep(0.55, 0.9, t)[..., None] * smoothstep(0.55, 0.7, clot)[..., None] * 0.0 + smoothstep(0.62, 0.8, 1 - t)[..., None] * smoothstep(0.5, 0.75, clot)[..., None]
    c = c * (1 - 0.7 * fat) + np.array([0.62, 0.50, 0.28]) * 0.7 * fat
    cl = smoothstep(0.62, 0.8, clot)[..., None]
    c = c * (1 - 0.8 * cl) + np.array([0.06, 0.005, 0.005]) * 0.8 * cl
    put("muscle", c, 0.55 * fib + 0.35 * fib2 + 0.3 * clot, 0.34 + 0.2 * clot)
    # BONE: wet ivory, streaks along v, brown stains, red periosteum scraps at the u edges
    st = fbm(rng, h, 3, 3, aniso=(0.4, 22.0))
    pit = fbm(rng, h, 110, 2)
    stain = fbm(rng, h, 5, 3)
    ivory = np.array([0.78, 0.71, 0.55])
    c = ivory * (0.82 + 0.28 * st[..., None])
    sm = smoothstep(0.62, 0.78, stain)[..., None]
    c = c * (1 - 0.6 * sm) + np.array([0.42, 0.28, 0.16]) * 0.6 * sm
    xx = np.linspace(0, 1, h)[None, :] * np.ones((h, 1))
    edge = (1 - smoothstep(0.0, 0.18, np.minimum(xx, 1 - xx) * 1.0))[..., None] * smoothstep(0.45, 0.65, stain)[..., None]
    c = c * (1 - 0.7 * edge) + np.array([0.40, 0.06, 0.06]) * 0.7 * edge
    put("bone", c, 0.22 * st + 0.12 * pit, 0.38 + 0.15 * stain)
    # TOOTH (left half) ivory-yellow + gum (right half) dark pink-red
    tt = fbm(rng, h, 6, 3)
    th_ = fbm(rng, h, 60, 2)
    c = np.zeros((h, h, 3), np.float32)
    ty = (1 - yy)  # 0 at crown (v top of rect row)
    tooth = np.array([0.80, 0.74, 0.58]) * (0.9 + 0.2 * tt[..., None])
    tooth = tooth * (1 - 0.35 * smoothstep(0.55, 1.0, 1 - ty)[..., None]) + np.array([0.45, 0.33, 0.20]) * 0.35 * smoothstep(0.55, 1.0, 1 - ty)[..., None]
    gum = np.array([0.46, 0.10, 0.12]) * (0.8 + 0.4 * tt[..., None])
    c[:, : h // 2] = tooth[:, : h // 2]
    c[:, h // 2:] = gum[:, h // 2:]
    put("tooth", c, 0.2 * th_ + 0.2 * tt, 0.28)
    # normal map (OpenGL, green up) from the height field
    Hs = np.asarray(Image.fromarray(H, "F").filter(ImageFilter_blur()) if False else H)
    gy, gx = np.gradient(Hs)
    strength = 1.6
    N = np.stack([-gx * strength * 12, gy * strength * 12, np.ones_like(Hs)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    N = N * 0.5 + 0.5
    ORM = np.stack([np.ones((S, S), np.float32), ROUGH, np.zeros((S, S), np.float32)], -1)
    os.makedirs(tex_dir, exist_ok=True)

    def save(arr, nm):
        Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(tex_dir, f"T_wound_{wname}_{nm}.png"))

    save(BC, "BC")
    save(N, "N")
    save(ORM, "ORM")
    return BC, N, ORM


def raster_clip(tri_pos, tri_uv, inside_fn, px=PX, dilate=3):
    """UV clip mask: for every triangle, pixels whose 3D point (barycentric) is inside the footprint are white."""
    from PIL import Image, ImageFilter
    img = np.zeros((px, px), np.uint8)
    for P3, UV in zip(tri_pos, tri_uv):
        uv = UV * px
        x0, y0 = np.floor(uv.min(0)).astype(int) - 1
        x1, y1 = np.ceil(uv.max(0)).astype(int) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, px - 1), min(y1, px - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        A = np.array([[uv[0, 0], uv[1, 0], uv[2, 0]], [uv[0, 1], uv[1, 1], uv[2, 1]], [1, 1, 1]])
        if abs(np.linalg.det(A)) < 1e-9:
            continue
        Ai = np.linalg.inv(A)
        bary = np.einsum("ij,jhw->ihw", Ai, np.stack([gx, gy, np.ones_like(gx)]))
        ok = (bary >= -0.02).all(0)
        pts = np.einsum("ihw,ik->hwk", bary, P3)
        m = ok & inside_fn(pts.reshape(-1, 3)).reshape(ok.shape)
        sub = img[y0:y1 + 1, x0:x1 + 1]
        sub[m] = 255
    out = Image.fromarray(img[::-1])  # uv v up
    if dilate:
        out = out.filter(ImageFilter.MaxFilter(2 * (dilate // 2) + 1))
    return out


def ImageFilter_blur():  # kept trivial: no blur of the height field
    return None


# =====================================================================================================================================================
# the Blender part
# =====================================================================================================================================================
def blender_main():
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    from PIL import Image, ImageFilter

    sys.stdout.reconfigure(line_buffering=True)
    sex = os.environ.get("SEX", "F")
    os.makedirs(OUTA, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    report = {"sex": sex, "wounds": {}}

    # ------------------------------------------------------------------ load: rig skin (body) + the plain mesh (body + head)
    bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
    sc = bpy.context.scene
    skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
    rig = bpy.data.objects["root"]
    rig.data.pose_position = "REST"
    me = skin.data
    n_body = len(me.vertices)
    co_body = np.empty(n_body * 3)
    me.vertices.foreach_get("co", co_body)
    co_body = co_body.reshape(-1, 3)
    with bpy.data.libraries.load(PLAIN[sex]) as (src, dst):
        dst.meshes = list(src.meshes)
    pm = max(dst.meshes, key=lambda m: len(m.vertices))
    for m in list(dst.meshes):
        if m is not pm:
            bpy.data.meshes.remove(m)
    NP = len(pm.vertices)
    full_co = np.empty(NP * 3)
    pm.vertices.foreach_get("co", full_co)
    full_co = full_co.reshape(-1, 3)
    assert np.allclose(full_co[:n_body], co_body, atol=2e-4), "plain mesh's first points are not the rig skin"
    # Rewire onto ZombieBody_<S>.npz (stretched proportions + ZombieGaunt + ZombieJaw + ZombieTeeth)
    zb_path = os.path.join(ROOT, "assets", "zombies", "body", f"ZombieBody_{sex}.npz")
    zb = np.load(zb_path)
    full_co = zb["rest"].astype(float)
    co_body = full_co[:n_body]
    gdelta = zb["gaunt"].astype(float)
    jdelta = zb["jaw"].astype(float)
    tdelta = zb["teeth"].astype(float)
    skin.data.vertices.foreach_set("co", co_body.astype(np.float32).ravel())
    skin.data.update()
    pm.vertices.foreach_set("co", full_co.astype(np.float32).ravel())
    pm.update()
    bnames_zb = [str(n) for n in zb["bone_names"]]
    heads_zb = zb["heads"]
    hmap = {n: heads_zb[i] for i, n in enumerate(bnames_zb)}
    bpy.context.view_layer.objects.active = rig
    for o in bpy.data.objects:
        o.select_set(o is rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in rig.data.edit_bones:
        if eb.name in hmap:
            d_ = Vector(hmap[eb.name]) - eb.head
            eb.head = Vector(hmap[eb.name])
            eb.tail = eb.tail + d_
    bpy.ops.object.mode_set(mode="OBJECT")
    full = bpy.data.objects.new("full_fit", pm)
    sc.collection.objects.link(full)
    full.hide_render = True
    pm.calc_loop_triangles()
    ftri = np.empty(len(pm.loop_triangles) * 3, int)
    pm.loop_triangles.foreach_get("vertices", ftri)
    ftri = ftri.reshape(-1, 3)
    ftri_loops = np.empty(len(pm.loop_triangles) * 3, int)
    pm.loop_triangles.foreach_get("loops", ftri_loops)
    ftri_loops = ftri_loops.reshape(-1, 3)
    fvn = np.empty(NP * 3)
    pm.vertex_normals.foreach_get("vector", fvn)
    fvn = fvn.reshape(-1, 3)
    fuv = np.empty(len(pm.loops) * 2)
    pm.uv_layers[0].data.foreach_get("uv", fuv)
    fuv = fuv.reshape(-1, 2)
    bvh = BVHTree.FromPolygons([tuple(v) for v in full_co], [tuple(t) for t in ftri])
    names = {g.index: g.name for g in skin.vertex_groups}
    J = {b.name: np.array(b.head_local[:]) for b in rig.data.bones}
    print("loaded", sex, n_body, NP, "head uv range", fuv[ftri_loops[ftri.min(1) >= n_body].ravel()].min(0), fuv[ftri_loops[ftri.min(1) >= n_body].ravel()].max(0))

    # body skin per-tri data (the rig's own DiffuseUV, which the game's body texture uses)
    me.calc_loop_triangles()
    btri = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get("vertices", btri)
    btri = btri.reshape(-1, 3)
    btri_loops = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get("loops", btri_loops)
    btri_loops = btri_loops.reshape(-1, 3)
    buv = np.empty(len(me.loops) * 2)
    me.uv_layers["DiffuseUV"].data.foreach_get("uv", buv)
    buv = buv.reshape(-1, 2)

    # does the plain mesh's body UV equal the rig skin's DiffuseUV? (the show mesh cuts the skin with the body masks)
    pv = {}
    for t, lo in zip(ftri, ftri_loops):
        for v, l in zip(t, lo):
            if v < n_body:
                pv.setdefault(int(v), fuv[l])
    diffs = [np.abs(pv[int(v)] - buv[l]).max() for t, lo in zip(btri[::50], btri_loops[::50]) for v, l in zip(t, lo) if int(v) in pv]
    print("body UV plain vs rig: max diff", float(np.max(diffs)), "mean", float(np.mean(diffs)))

    # ------------------------------------------------------------------ body weights as arrays: (vertex, [(bone, w)])
    def vg_weights(obj):
        out = []
        for v in obj.data.vertices:
            out.append([(names[g.group] if obj is skin else obj.vertex_groups[g.group].name, g.weight) for g in v.groups if g.weight > 1e-4])
        return out

    body_w = vg_weights(skin)
    kd_body = KDTree(n_body)
    for i, p in enumerate(co_body):
        kd_body.insert(Vector(p), i)
    kd_body.balance()
    kd_full = KDTree(NP)
    for i, p in enumerate(full_co):
        kd_full.insert(Vector(p), i)
    kd_full.balance()

    def clean_weights(ws, limit=4):
        d = {}
        for b, w in ws:
            d[b] = d.get(b, 0.0) + w
        items = sorted(d.items(), key=lambda kv: -kv[1])[:limit]
        tot = sum(w for _, w in items)
        return [(b, w / tot) for b, w in items if w / tot > 0.01]

    def idw_weights(P, k=3, src_w=None, kd=None):
        out = []
        for p in P:
            found = kd.find_n(Vector(p), k)
            acc = {}
            tw = 0.0
            for _, i, d in found:
                w = 1.0 / (d + 2e-3)
                tw += w
                for b, ww in src_w[i]:
                    acc[b] = acc.get(b, 0.0) + ww * w
            out.append(clean_weights([(b, v / tw) for b, v in acc.items()]))
        return out

    # ------------------------------------------------------------------ the head mesh (a skinned object of its own, rigid to head/neck with the neck blended into the body's weights)
    head_faces = [tuple(t) for t in ftri if t.min() >= n_body]
    head_ids = np.unique(np.array(head_faces).ravel())
    remap = {int(g): i for i, g in enumerate(head_ids)}
    hme = bpy.data.meshes.new(f"{sex}_head")
    hme.from_pydata([tuple(full_co[g]) for g in head_ids], [], [tuple(remap[int(i)] for i in t) for t in head_faces])
    hme.update()
    head = bpy.data.objects.new(f"{sex}_head", hme)
    sc.collection.objects.link(head)
    head.parent = rig
    hw = []
    for g in head_ids:
        p = full_co[g]
        t = float(smoothstep(1.43, 1.49, p[2]))
        wb = idw_weights([p], 3, body_w, kd_body)[0]
        acc = [(b, w * (1 - t)) for b, w in wb] + [("head", t)]
        hw.append(clean_weights(acc))
    for i, ws in enumerate(hw):
        for b, w in ws:
            vg = head.vertex_groups.get(b) or head.vertex_groups.new(name=b)
            vg.add([i], w, "REPLACE")
    md = head.modifiers.new("Armature", "ARMATURE")
    md.object = rig
    head_uv = hme.uv_layers.new(name="UVMap")
    for poly in hme.polygons:
        pass  # filled below from the plain mesh's loops
    # head loop UVs: from the plain mesh triangles' corners (every head triangle is a polygon of hme in the same order if the plain mesh is triangulated; else by position)
    lt = {}
    for t, lo in zip(ftri, ftri_loops):
        if t.min() >= n_body:
            for v, l in zip(t, lo):
                lt.setdefault((int(v)), fuv[l])
    for loop in hme.loops:
        head_uv.data[loop.index].uv = lt[int(head_ids[loop.vertex_index])]

    # ------------------------------------------------------------------ ZombieGaunt (deltas for all NP points)
    def gaunt():
        d = np.zeros((NP, 3))
        P = full_co
        N = fvn
        z = P[:, 2]
        male = sex == "M"
        ks = 1.15 if male else 1.0
        # landmarks from the head's own parts (same topology for both sexes)
        mouth = P[32460:33040].mean(0)
        eye_z = P[48345:49020, 2].mean()
        head_skin = np.zeros(NP, bool)
        head_skin[33040:44574] = True
        face = head_skin * (1 - smoothstep(-0.035, -0.005, P[:, 1]))
        # ref_body_zombie.jpg (12-12): skin tight over the bones: deep cheeks and temples, collarbones, sternum, every rib, neck tendons, a hollow belly
        for sgn in (1, -1):
            for (cx, cz, sig, amp, gate_axis) in ((0.060, mouth[2] + 0.030, 0.028, -0.025, "front"), (0.060, mouth[2] - 0.004, 0.026, -0.014, "front"),
                                                 (0.078, eye_z + 0.040, 0.032, -0.011, "side")):
                dx = P[:, 0] - sgn * cx
                dz = z - cz
                w = np.exp(-(dx * dx + dz * dz) / (2 * sig * sig))
                if gate_axis == "front":
                    gate = smoothstep(0.10, 0.45, sgn * N[:, 0]) * smoothstep(0.028, 0.045, np.abs(P[:, 0]))
                else:
                    gate = smoothstep(0.2, 0.7, sgn * N[:, 0])
                d += (face * w * gate * amp * ks)[:, None] * N

        def clav_line(sgn, t):
            x = sgn * (0.018 + t * (J["upperarm_l"][0] - 0.03))
            zc = J["clavicle_l"][2] + 0.002 + 0.006 * math.sin(t * math.pi)
            hit = bvh.ray_cast(Vector((x, -0.5, zc)), Vector((0, 1, 0)), 1.0)
            return np.array(hit[0][:]) if hit[0] is not None else None

        body = head_skin.copy()  # the head mesh overlaps the neck: one field for both
        body[:n_body] = True
        for sgn in (1, -1):
            pts = np.array([p for p in (clav_line(sgn, t) for t in np.linspace(0.05, 0.98, 14)) if p is not None])
            for amp, off, sig in ((0.0075, 0.0, 0.0085), (-0.0085, -0.026, 0.016), (-0.011, 0.032, 0.018)):
                sh = pts + np.array([0, 0, off])
                dd = np.min(np.linalg.norm(P[:, None, :] - sh[None, :, :], axis=2), axis=1)
                d += (body * np.exp(-(dd * dd) / (2 * sig * sig)) * amp * ks * (N[:, 1] < 0.3))[:, None] * N
            # neck tendons: sternocleidomastoid from behind the ear to the notch (ridge) with a gutter on the outer side
            tz = np.linspace(J["neck_01"][2] - 0.045, J["neck_02"][2] - 0.004, 8)
            tp = np.array([[sgn * (0.020 + 0.022 * (zz - tz[0]) / (tz[-1] - tz[0])), -0.04 - 0.012 * (1 - (zz - tz[0]) / (tz[-1] - tz[0])), zz] for zz in tz])
            near = (z > J["neck_01"][2] - 0.07) & (z < J["neck_02"][2] - 0.002) & (np.abs(P[:, 0]) < 0.07) & (P[:, 1] < 0.03)
            dd = np.min(np.linalg.norm(P[:, None, :2] - tp[None, :, :2], axis=2), axis=1) if False else np.min(np.linalg.norm(P[:, None, [0, 2]] - tp[None, :, [0, 2]], axis=2), axis=1)
            d += (near * np.exp(-(dd ** 2) / (2 * 0.0075 ** 2)) * 0.0050 * ks * smoothstep(-0.1, 0.4, -N[:, 1]))[:, None] * N
            d += (near * np.exp(-((np.abs(P[:, 0]) - 0.0) ** 2) / (2 * 0.010 ** 2)) * -0.0045 * ks * smoothstep(-0.1, 0.4, -N[:, 1]))[:, None] * N
        # sternum ridge with flanking gutters, ribs as bands over the whole chest, rib cage thinned
        torso = body & (np.abs(P[:, 0]) < 0.25) & (np.abs(N[:, 2]) < 0.7)
        zlo, zhi = 1.00, (1.285 if not male else 1.30)
        band = smoothstep(zlo - 0.02, zlo + 0.04, z) * (1 - smoothstep(zhi - 0.04, zhi + 0.01, z))
        ridge = 0.5 + 0.5 * np.cos(2 * math.pi * (z + 0.30 * np.abs(P[:, 0]) - 1.035) / 0.0305)  # ribs slope down towards the front
        front_side = smoothstep(-0.3, 0.45, -N[:, 1] * 0.8 + np.abs(N[:, 0]) * 0.8)
        d += (torso * band * front_side * (-0.0095 + 0.0105 * ridge - 0.003 * (np.abs(P[:, 0]) < 0.03)) * ks)[:, None] * N
        if not male:  # deflate the bust: the ribs show under it
            for sgn in (1, -1):
                bb = np.exp(-(((P[:, 0] - sgn * 0.085) ** 2) + (z - 1.215) ** 2) / (2 * 0.05 ** 2))
                d += (body * bb * smoothstep(0.0, 0.5, -N[:, 1]) * -0.016)[:, None] * N
        stern = torso * smoothstep(1.06, 1.12, z) * (1 - smoothstep(1.30, 1.34, z)) * smoothstep(0.2, 0.7, -N[:, 1])
        d += (stern * np.exp(-(P[:, 0] ** 2) / (2 * 0.011 ** 2)) * 0.0045 * ks)[:, None] * N
        d += (stern * np.exp(-((np.abs(P[:, 0]) - 0.034) ** 2) / (2 * 0.012 ** 2)) * -0.0035 * ks)[:, None] * N
        # hollow, drawn abdomen
        ab = torso * smoothstep(0.84, 0.98, z) * (1 - smoothstep(1.00, 1.12, z)) * smoothstep(0.1, 0.6, -N[:, 1]) * (np.abs(P[:, 0]) < 0.16)
        d += (ab * -0.030 * ks)[:, None] * N
        # arms, legs, neck: thinner, sinewy
        limb = (body & (np.abs(P[:, 0]) > 0.26)) | (body & (z < 0.88))
        d += (limb * -0.004 * ks)[:, None] * N
        # smooth the field over the mesh edges so shading stays clean
        edges = np.empty(len(pm.edges) * 2, int)
        pm.edges.foreach_get("vertices", edges)
        edges = edges.reshape(-1, 2)
        for _ in range(7):
            acc = np.zeros_like(d)
            cnt = np.zeros(NP)
            np.add.at(acc, edges[:, 0], d[edges[:, 1]])
            np.add.at(acc, edges[:, 1], d[edges[:, 0]])
            np.add.at(cnt, edges[:, 0], 1)
            np.add.at(cnt, edges[:, 1], 1)
            m = (cnt > 0)[:, None]
            d = np.where(m, 0.5 * d + 0.5 * acc / np.maximum(cnt, 1)[:, None], d)
        for sgn in (1, -1):  # the lids stay put with the eyes
            ec = np.array([sgn * 0.032, -0.08, eye_z])
            d *= (1 - 0.92 * np.exp(-np.sum((P - ec) ** 2, axis=1) / (2 * 0.017 ** 2)) * head_skin)[:, None]
        rest = np.arange(NP) >= 44574
        near_skin = [kd_full.find(Vector(P[i])) for i in np.where(rest & (z > 1.56))[0]]
        d[44574:] = 0.0  # eyes, teeth, tongue stay as they are
        for i, (_, gi, _) in zip(np.where(rest & (z > 1.56))[0], near_skin):  # lashes and lids follow the skin they sit on
            if gi < 44574:
                d[i] = d[gi]
        return d

    # ------------------------------------------------------------------ ZombieGaunt + ZombieJaw + ZombieTeeth (from ZombieBody_<S>.npz)
    print("gaunt max |delta| (mm)", float(np.abs(gdelta).max() * 1000), "mean nonzero", float(np.linalg.norm(gdelta[np.linalg.norm(gdelta, axis=1) > 1e-6], axis=1).mean() * 1000))
    np.savez_compressed(os.path.join(OUTA, f"ZombieGaunt_{sex}_deltas.npz"), delta=gdelta.astype(np.float32), body_points=n_body)
    report["gaunt"] = {"max_mm": float(np.abs(gdelta).max() * 1000), "points_moved": int((np.linalg.norm(gdelta, axis=1) > 1e-5).sum())}

    def add_gaunt_key(obj, global_ids=None, field=None):
        """shape keys ZombieGaunt, ZombieJaw, ZombieTeeth on an object."""
        obj.shape_key_add(name="Basis", from_mix=False)
        V = np.array([v.co[:] for v in obj.data.vertices])
        outD = None
        for kname, fld in (("ZombieGaunt", gdelta), ("ZombieJaw", jdelta), ("ZombieTeeth", tdelta)):
            k = obj.shape_key_add(name=kname, from_mix=False)
            k.value = 0.0
            if global_ids is not None:
                D = fld[global_ids]
            else:
                D = np.zeros_like(V)
                for i, p in enumerate(V):
                    f = kd_full.find_n(Vector(p), 4)
                    tw = 0.0
                    for _, gi, dist in f:
                        w = 1.0 / (dist + 1.5e-3)
                        D[i] += fld[gi] * w
                        tw += w
                    D[i] /= tw
            for i in range(len(V)):
                k.data[i].co = V[i] + D[i]
            if kname == "ZombieGaunt":
                outD = D
        return outD

    add_gaunt_key(skin, np.arange(n_body))
    add_gaunt_key(head, head_ids)

    # ------------------------------------------------------------------ surface queries
    def surf(p, n, up=0.2, dn=0.35):
        h = bvh.ray_cast(Vector(p + n * up), Vector(-n), up + dn)
        if h[0] is None:
            return np.array(p, float)
        return np.array(h[0][:])

    def anchor(kind):
        if kind == "ribs":
            axis = np.array([0.0, J["spine_03"][1] - 0.02, J["spine_03"][2] + 0.03])
            d = np.array([-0.79, -0.616, 0.0])
            org = axis + d * 0.5
            t1h = None
        elif kind == "forearm":
            a0, a1 = J["lowerarm_l"], J["hand_l"]
            axis = a0 + (a1 - a0) * 0.45
            ax = unit(a1 - a0)
            d = np.array([0.15, -1.0, 0.35])
            d = unit(d - ax * np.dot(d, ax))
            org = axis + d * 0.4
            t1h = ax
        elif kind == "shin":
            a0, a1 = J["calf_r"], J["foot_r"]
            axis = a0 + (a1 - a0) * 0.42
            ax = unit(a1 - a0)
            d = np.array([0.0, -1.0, 0.0])
            d = unit(d - ax * np.dot(d, ax))
            org = axis + d * 0.4
            t1h = ax
        else:  # jaw, left cheek
            mouth = full_co[32460:33040].mean(0)
            axis = np.array([0.0, mouth[1] + 0.014, mouth[2] - 0.006])
            d = unit(np.array([1.0, -0.12, 0.0]))
            org = axis + d * 0.3
            t1h = None
        h = bvh.ray_cast(Vector(org), Vector(-d), 1.0)
        c = np.array(h[0][:])
        # smooth normal: weighted vertex normals around the hit
        acc = np.zeros(3)
        for _, gi, dist in kd_full.find_range(Vector(c), 0.02):
            acc += fvn[gi]
        n = unit(acc)
        if kind == "ribs":
            hdir = unit(np.cross([0, 0, 1], n))
            if hdir[1] > 0:
                hdir = -hdir
            t1h = unit(hdir * math.cos(math.radians(20)) + np.array([0, 0, -1.0]) * math.sin(math.radians(20)))
        elif kind == "jaw":
            t1h = unit(np.cross([0, 0, 1], n))
            c = surf(c + t1h * 0.012, n)
        return c, n, t1h

    # ------------------------------------------------------------------ insert geometry
    def tube(path, radii, up, arc=math.radians(105), nrad=6, taper_ends=True, slot=0, slots=1, rect="bone", half=None, flat=None):
        """half-tube (arc about `up`) along path (m,3); returns Part with uv (u: arc, v: along)."""
        m = len(path)
        T = np.gradient(path, axis=0)
        T = np.array([unit(t) for t in T])
        V, UV = [], []
        for i in range(m):
            Nn = unit(up - T[i] * np.dot(up, T[i]))
            B = np.cross(T[i], Nn)
            s = i / (m - 1)
            r = radii[i] if hasattr(radii, "__len__") else radii
            for j in range(nrad + 1):
                phi = -arc + 2 * arc * j / nrad
                rr = r
                if flat is not None:
                    rr = r * (1 + flat * max(0.0, math.cos(phi)) ** 4)
                V.append(path[i] + rr * (math.cos(phi) * Nn + math.sin(phi) * B))
                uu, vv = rect_uv(rect, j / nrad, s, slot, slots, half)
                UV.append((float(uu), float(vv)))
        part = Part(V, grid_tris(m, nrad + 1), UV, "tube")
        ax0 = path.mean(0)
        part.orient(lambda cen: cen - ax0 - np.outer(np.einsum("ij,j->i", cen - ax0, unit(path[-1] - path[0])), unit(path[-1] - path[0])))
        return part

    def box_tooth(center, ax_w, ax_h, ax_d, w, h, d, slot, taper=0.78, tilt=0.0, rng=None):
        """a crown: 4 sides + a top (10 tris); base at center - ax_h*h/2."""
        base = center - ax_h * h / 2
        top = center + ax_h * h / 2
        sg = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        V = []
        for sw, sd in sg:
            V.append(base + ax_w * sw * w / 2 + ax_d * sd * d / 2)
        for sw, sd in sg:
            V.append(top + ax_w * sw * w / 2 * taper + ax_d * sd * d / 2 * taper + ax_w * tilt * h)
        V = np.array(V)
        T = []
        for i in range(4):
            j = (i + 1) % 4
            T.append((i, j, 4 + j))
            T.append((i, 4 + j, 4 + i))
        T.append((4, 5, 6))
        T.append((4, 6, 7))
        col, row = slot % 3, slot // 3
        UV = []
        for i, vtx in enumerate(V):
            uu = (col + (0.15 + 0.7 * (i % 4 in (1, 2)))) / 3
            vv = (row + (0.12 if i < 4 else 0.88)) / 3
            ru, rv = rect_uv("tooth", uu, vv, half="L")
            UV.append((float(ru), float(rv)))
        p = Part(V, np.array(T), UV, "tooth")
        p.orient(lambda cen: cen - center)
        return p

    def build_insert(name, fr, spec, nth, lod_scale=1.0):
        rng = np.random.default_rng(spec["seed"] + (0 if sex == "F" else 100))
        # same look for F and M: the noise fields are drawn from the F seed
        rng_s = np.random.default_rng(spec["seed"])
        n_lip, n_wall, n_floor = 4, 4, 4
        lo = spec["lip_out"] - 1.0
        lip_rho = [1 + lo, 1 + 0.62 * lo, 1 + 0.30 * lo, 1.0]
        lip_h = [0.0002, 0.0013, 0.0026, 0.0034]
        wall_rho = [1.0, 0.97, 0.93, 0.88]
        wall_d = [-0.0034, 0.0020, 0.0085, 0.0145]
        floor_rho = [0.72, 0.54, 0.34, 0.14]
        D = spec["depth"]
        D0 = wall_d[-1]
        nz1 = AngNoise(rng_s, k=(3, 5, 8), amp=0.5)
        nz2 = AngNoise(rng_s, k=(2, 4, 9), amp=0.5)
        nz3 = AngNoise(rng_s, k=(4, 6, 10), amp=0.5)
        cols = nth + 1
        ths = np.linspace(0, 2 * math.pi, cols)

        def pt(th, rho, depth, jr=0.0):
            R = fr.radius(th) * (rho + jr)
            p = fr.plane(R * math.cos(th), R * math.sin(th))
            s = surf(p, fr.n)
            return s - fr.n * depth

        # lip: skin that rolls up at the tear
        lipV, lipUV = [], []
        for r in range(n_lip):
            for c, th in enumerate(ths):
                jr = 0.035 * nz1(th) * (1 - r / (n_lip - 1)) if r < n_lip - 1 else 0.0
                hh = lip_h[r] * (1 + 0.35 * nz2(th))
                lipV.append(pt(th, lip_rho[r], -hh, jr))
                uu, vv = rect_uv("skin", c / (cols - 1), r / (n_lip - 1))
                lipUV.append((float(uu), float(vv)))
        lip = Part(lipV, grid_tris(n_lip, cols), lipUV, "lip").orient(lambda cen: np.tile(fr.n, (len(cen), 1)))
        # wall + floor
        rows_rho = wall_rho + floor_rho
        wV, wUV = [], []
        nrows = len(rows_rho)
        for r in range(nrows):
            for c, th in enumerate(ths):
                rho = rows_rho[r]
                if r < len(wall_rho):
                    dep = wall_d[r] * (1 + 0.15 * nz3(th) * (r > 0))
                else:
                    t = 1 - (rho / 0.88) ** 2
                    dep = D0 + (D - D0) * t ** 0.8
                    x, y = rho * fr.radius(th) * math.cos(th), rho * fr.radius(th) * math.sin(th)
                    if spec["kind"] == "ribs":
                        dep -= 0.0035 * math.cos(2 * math.pi * y / 0.027) * t
                    dep += 0.0016 * nz1(th * 2 + rho * 5.0) * t
                wV.append(pt(th, rho, dep))
                uu, vv = rect_uv("muscle", c / (cols - 1), r / (nrows - 1))
                wUV.append((float(uu), float(vv)))
        wall = Part(wV, grid_tris(nrows, cols), wUV, "wall").orient(lambda cen: np.tile(fr.n, (len(cen), 1)))
        # centre cap
        cap_c = surf(fr.c, fr.n) - fr.n * D
        capV = [cap_c] + [wV[(nrows - 1) * cols + c] for c in range(cols - 1)]
        capT = [(0, 1 + (c + 1) % (cols - 1), 1 + c) for c in range(cols - 1)]
        uu, vv = rect_uv("muscle", 0.5, 1.0)
        capUV = [(float(uu), float(vv))] + [wUV[(nrows - 1) * cols + c] for c in range(cols - 1)]
        cap = Part(capV, capT, capUV, "cap").orient(lambda cen: np.tile(fr.n, (len(cen), 1)))
        parts = [lip, wall, cap]

        # bones (and teeth)
        a, b = fr.a, fr.b
        nseg = max(6, int(round(12 * lod_scale)))
        if spec["kind"] == "ribs":
            for k, yk in enumerate((-0.027, 0.0, 0.027)):
                xs = np.linspace(-0.98 * a, 0.98 * a, nseg)
                path = []
                for x in xs:
                    p = fr.plane(x, yk)
                    dep = 0.0145 + 0.012 * (abs(x) / (0.98 * a)) ** 3
                    path.append(surf(p, fr.n) - fr.n * dep)
                taper = 1 - 0.35 * (np.abs(xs) / (0.98 * a)) ** 4
                parts.append(tube(np.array(path), 0.0066 * taper, fr.n, arc=math.radians(100), nrad=5, slot=k, slots=3))
        elif spec["kind"] == "forearm":
            for k, (yk, rad) in enumerate(((0.0085, 0.0068), (-0.0095, 0.0056))):
                xs = np.linspace(-0.98 * a, 0.98 * a, nseg)
                path = []
                for x in xs:
                    p = fr.plane(x, yk)
                    dep = 0.0165 + 0.010 * (abs(x) / (0.98 * a)) ** 3
                    path.append(surf(p, fr.n) - fr.n * dep)
                taper = 1 - 0.30 * (np.abs(xs) / (0.98 * a)) ** 4 + 0.12 * np.maximum(0, xs / a) ** 2
                parts.append(tube(np.array(path), rad * taper, fr.n, arc=math.radians(100), nrad=5, slot=k, slots=2))
        elif spec["kind"] == "shin":
            xs = np.linspace(-0.98 * a, 0.98 * a, nseg)
            path = []
            for x in xs:
                p = fr.plane(x, 0.0)
                dep = 0.0125 + 0.012 * (abs(x) / (0.98 * a)) ** 3
                path.append(surf(p, fr.n) - fr.n * dep)
            taper = 1 - 0.25 * (np.abs(xs) / (0.98 * a)) ** 4
            parts.append(tube(np.array(path), 0.0105 * taper, fr.n, arc=math.radians(105), nrad=6, flat=0.45))
        else:  # jaw: lower and upper teeth, gums, the mandible below
            dep_t = 0.019
            slot = 0
            for row, (ycen, sgn) in enumerate(((-0.0085, 1.0), (0.0085, -1.0))):
                for i, x in enumerate(np.linspace(-0.0215, 0.0215, 5)):
                    if row == 1 and i == 4:
                        continue  # a missing upper tooth
                    cen = surf(fr.plane(x, ycen), fr.n) - fr.n * dep_t
                    tl = rng_s.uniform(-0.12, 0.12)
                    parts.append(box_tooth(cen, fr.t1, fr.t2 * sgn, fr.n, 0.0078 + 0.0006 * (i % 2), 0.0105, 0.0095, slot, tilt=tl))
                    slot += 1
            for yk, rad, nm in ((0.0170, 0.0045, "gu"), (-0.0170, 0.0045, "gl")):
                xs = np.linspace(-0.026, 0.026, 8)
                path = [surf(fr.plane(x, yk), fr.n) - fr.n * 0.0200 for x in xs]
                parts.append(tube(np.array(path), rad, fr.n, arc=math.radians(100), nrad=4, rect="tooth", half="R", slot=0 if yk > 0 else 1, slots=2))
            xs = np.linspace(-0.030, 0.030, 9)
            path = [surf(fr.plane(x, -0.0275), fr.n) - fr.n * (0.0205 + 0.008 * (abs(x) / 0.03) ** 3) for x in xs]
            parts.append(tube(np.array(path), 0.0062, fr.n, arc=math.radians(110), nrad=5, slot=0, slots=1))
        V, T, UV = join(parts)
        return V, T, UV

    # ------------------------------------------------------------------ objects, weights, LODs
    mat_cache = {}

    def make_material(name):
        if name in mat_cache:
            return mat_cache[name]
        m = bpy.data.materials.new(f"MI_ZombieWound_{name}")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        mat_cache[name] = m
        return m

    def mesh_object(oname, V, T, UV, weights_fn=None, mat=None):
        mesh = bpy.data.meshes.new(oname)
        mesh.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, t)) for t in T])
        mesh.update()
        uvl = mesh.uv_layers.new(name="UVMap")
        for loop in mesh.loops:
            uvl.data[loop.index].uv = tuple(UV[loop.vertex_index])
        for p in mesh.polygons:
            p.use_smooth = True
        ob = bpy.data.objects.new(oname, mesh)
        sc.collection.objects.link(ob)
        if mat is not None:
            mesh.materials.append(mat)
        return ob

    def decimate(ob, ratio):
        m = ob.modifiers.new("dec", "DECIMATE")
        m.ratio = ratio
        m.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = ob
        for o in bpy.data.objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier="dec")

    def skin_object(ob, src="body"):
        """weights: nearest source points (body skin, or the head mesh for the jaw), <=4 influences; armature modifier + parent."""
        P = np.array([v.co[:] for v in ob.data.vertices])
        if src == "body":
            ws = idw_weights(P, 3, body_w, kd_body)
        else:
            kd_h = KDTree(len(head_ids))
            for i, g in enumerate(head_ids):
                kd_h.insert(Vector(full_co[g]), i)
            kd_h.balance()
            ws = idw_weights(P, 3, hw, kd_h)
        for i, w in enumerate(ws):
            for b, wt in w:
                vg = ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)
                vg.add([i], wt, "REPLACE")
        md = ob.modifiers.new("Armature", "ARMATURE")
        md.object = rig
        ob.parent = rig
        return ws

    # ------------------------------------------------------------------ run the wounds
    frames, inserts, clipvols = {}, {}, {}
    scale = 1.08 if sex == "M" else 1.0
    mat_main = None
    for wname, spec in WOUNDS.items():
        sp = dict(spec)
        c, n, t1h = anchor(sp["kind"])
        rng_f = np.random.default_rng(sp["seed"])
        fr = Frame(c, n, t1h, sp["a"] * scale, sp["b"] * scale, rng_f)
        frames[wname] = fr
        nth = 24
        for nth_try in (24, 22, 20, 18, 16):
            V, T, UV = build_insert(wname, fr, sp, nth_try)
            if len(T) <= TRI_BUDGET:
                nth = nth_try
                break
        print(wname, "tris", len(T), "verts", len(V), "nth", nth, "centre", np.round(c, 3), "normal", np.round(n, 2))
        mat = make_material(wname)
        objs = []
        for li, ratio in enumerate(LOD_RATIOS):
            ob = mesh_object(f"{wname}_{sex}_LOD{li}", V, T, UV, mat=mat)
            if ratio < 1:
                decimate(ob, ratio)
            ws = skin_object(ob, "head" if sp["kind"] == "jaw" else "body")
            add_gaunt_key(ob)
            objs.append(ob)
        inserts[wname] = objs
        report["wounds"][wname] = {"tris": [len(o.data.polygons) for o in objs], "verts": [len(o.data.vertices) for o in objs], "centre_m": [float(x) for x in c],
                                   "normal": [float(x) for x in n], "max_influences": max(len(ob.vertex_groups) and 4 for ob in objs)}
        # real weight audit on LOD0
        mx = 0
        sums = []
        for v in objs[0].data.vertices:
            gs = [g.weight for g in v.groups]
            mx = max(mx, len(gs))
            sums.append(sum(gs))
        report["wounds"][wname]["max_influences"] = mx
        report["wounds"][wname]["weight_sum_min_max"] = [float(min(sums)), float(max(sums))]
        bones = sorted({g.name for g in objs[0].vertex_groups})
        report["wounds"][wname]["bones"] = bones
        assert all(b in rig.data.bones for b in bones)

    json.dump({k: {"c": frames[k].c.tolist(), "n": frames[k].n.tolist(), "t1": frames[k].t1.tolist(), "t2": frames[k].t2.tolist()} for k in frames},
              open(os.path.join(WORK, f"frames_{sex}.json"), "w"))
    print("insert build done", {k: report["wounds"][k]["tris"] for k in report["wounds"]})
    # ================================================================== STAGE 2: textures, UV clip masks, clip volumes, materials, AO, pictures, exports
    tex_dir = OUTA
    first = sex == "F" or not os.path.exists(os.path.join(tex_dir, "T_wound_Wound_Ribcage_BC.png"))
    if os.environ.get("KEEPTEX"):
        first = False  # keep the painted + AO-baked textures on disk
    if first:
        for wname, spec in WOUNDS.items():
            paint_textures(spec["seed"], spec["kind"], tex_dir, wname)
        print("textures painted")

    # --- UV clip masks (body UV for three, the head's UV for the cheek)
    for wname, spec in WOUNDS.items():
        fr = frames[wname]
        if spec["kind"] == "jaw":
            sel = np.where(ftri.min(1) >= n_body)[0]
            pos, uvs = full_co[ftri[sel]], fuv[ftri_loops[sel]]
        else:
            sel = np.arange(len(btri))
            pos, uvs = co_body[btri], buv[btri_loops]
        uvs = uvs - np.stack([np.floor(uvs[:, :, 0].mean(1)), np.zeros(len(uvs))], 1)[:, None, :]  # the body's UV sits in tile 1002
        cen = pos.mean(1)
        vids = (ftri if spec["kind"] == "jaw" else btri)[sel]
        nf = fvn[vids].mean(1)
        keep = (np.linalg.norm(cen - fr.c, axis=1) < 0.14) & (nf @ fr.n > 0.15)
        img = raster_clip(pos[keep], uvs[keep], lambda P, fr=fr: fr.inside(P, 1.02, hmax=0.04))
        img.save(os.path.join(OUTA, f"T_wound_{wname}_{sex}_Clip.png"))
        report["wounds"][wname]["clip_mask_white_px"] = int((np.asarray(img) > 127).sum())
        print("clip", wname, report["wounds"][wname]["clip_mask_white_px"], "px")

    # --- clip volumes (closed prisms through the footprint: Mutable clips the shirt with them)
    for wname, spec in WOUNDS.items():
        fr = frames[wname]
        nv = 20
        ths = np.linspace(0, 2 * math.pi, nv, endpoint=False)
        ring = np.array([fr.plane(fr.radius(t) * 1.08 * math.cos(t), fr.radius(t) * 1.08 * math.sin(t)) for t in ths])
        lo_ = ring - fr.n * 0.03
        hi_ = ring + fr.n * 0.07
        V = np.vstack([lo_, hi_, [fr.c - fr.n * 0.03], [fr.c + fr.n * 0.07]])
        T = []
        for i in range(nv):
            j = (i + 1) % nv
            T += [(i, j, nv + j), (i, nv + j, nv + i), (2 * nv, j, i), (2 * nv + 1, nv + i, nv + j)]
        p = Part(V, T, np.zeros((len(V), 2)))
        p.orient(lambda cen, fr=fr: cen - (fr.c + fr.n * 0.02))
        mesh = bpy.data.meshes.new(f"{wname}_ClipVolume")
        mesh.from_pydata([tuple(v) for v in p.V], [], [tuple(int(i) for i in t) for t in p.T])
        mesh.update()
        ob = bpy.data.objects.new(f"{wname}_{sex}_ClipVolume", mesh)
        sc.collection.objects.link(ob)
        clipvols[wname] = ob

    # --- materials
    def load_img(nm, cs):
        im = bpy.data.images.load(os.path.join(tex_dir, f"T_wound_{nm}.png"), check_existing=False)
        im.colorspace_settings.name = cs
        return im

    for wname in WOUNDS:
        m = make_material(wname)
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "UVMap"
        tb = nt.nodes.new("ShaderNodeTexImage")
        tb.image = load_img(f"{wname}_BC", "sRGB")
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = load_img(f"{wname}_N", "Non-Color")
        to = nt.nodes.new("ShaderNodeTexImage")
        to.image = load_img(f"{wname}_ORM", "Non-Color")
        nm_ = nt.nodes.new("ShaderNodeNormalMap")
        sp_ = nt.nodes.new("ShaderNodeSeparateColor")
        for t_ in (tb, tn, to):
            nt.links.new(uvn.outputs["UV"], t_.inputs["Vector"])
        nt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tn.outputs["Color"], nm_.inputs["Color"])
        nt.links.new(nm_.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(to.outputs["Color"], sp_.inputs["Color"])
        nt.links.new(sp_.outputs["Green"], bsdf.inputs["Roughness"])
        bsdf.inputs["Specular IOR Level"].default_value = 0.6

    # --- the pictures' body: the plain mesh, its skin cut by the very UV clip masks that go to Mutable (body UV for the body, head UV for the head)
    show_me = pm.copy()
    show = bpy.data.objects.new("show", show_me)
    sc.collection.objects.link(show)
    for o in (skin, head):
        o.hide_render = True
        o.hide_viewport = True

    def clay_material(name, masks):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value = (0.30, 0.25, 0.22, 1)
        bs.inputs["Roughness"].default_value = 0.55
        out = nt.nodes["Material Output"]
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        acc = None
        for mk in masks:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = bpy.data.images.load(os.path.join(tex_dir, f"T_wound_{mk}_{sex}_Clip.png"), check_existing=False)
            tn.image.colorspace_settings.name = "Non-Color"
            tn.interpolation = "Closest"
            if acc is None:
                acc = tn.outputs["Color"]
            else:
                mx = nt.nodes.new("ShaderNodeMath")
                mx.operation = "MAXIMUM"
                nt.links.new(acc, mx.inputs[0])
                nt.links.new(tn.outputs["Color"], mx.inputs[1])
                acc = mx.outputs[0]
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        if masks:
            comb = nt.nodes.new("ShaderNodeMath")
            comb.operation = "GREATER_THAN"
            comb.inputs[1].default_value = 0.5
            if acc.node.type == "TEX_IMAGE":
                nt.links.new(acc, sep.inputs["Color"])
                nt.links.new(sep.outputs["Red"], comb.inputs[0])
            else:
                nt.links.new(acc, comb.inputs[0])
            nt.links.new(comb.outputs[0], mix.inputs["Fac"])
        else:
            mix.inputs["Fac"].default_value = 0.0  # plain clay: fully opaque (the default 0.5 made it half transparent)
        nt.links.new(bs.outputs["BSDF"], mix.inputs[1])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return m

    # the Math MAXIMUM chain takes colour sockets as floats (their average): masks are grey, so that is the mask
    clay_body = clay_material("clay_body", [k for k, sp_ in WOUNDS.items() if sp_["kind"] != "jaw"])
    clay_head = clay_material("clay_head", [k for k, sp_ in WOUNDS.items() if sp_["kind"] == "jaw"])
    clay = clay_material("clay_plain", [])
    show_me.materials.clear()
    show_me.materials.append(clay_body)
    show_me.materials.append(clay_head)
    pm_idx = np.array([1 if min(p.vertices) >= n_body else 0 for p in show_me.polygons], np.int32)
    show_me.polygons.foreach_set("material_index", pm_idx)
    for p in show_me.polygons:
        p.use_smooth = True

    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = 640
    sc.render.film_transparent = False
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.055, 1)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam

    def lights(center, kdir, up=(0, 0, 1), scale=1.0, energy=1.0):
        for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
            bpy.data.objects.remove(o)
        kdir = unit(kdir)
        side = unit(np.cross(kdir, up))
        for nm, off, en, size in (("key", kdir * 0.7 + side * -1.2 + np.array(up) * 0.9, 300, 0.7), ("fill", kdir * 1.0 + side * 1.1 + np.array(up) * 0.1, 40, 1.2),
                                   ("rim", -kdir * 0.8 + side * 0.4 + np.array(up) * 0.8, 160, 0.8)):
            ld = bpy.data.lights.new(nm, "AREA")
            ld.energy = en * energy * scale * scale
            ld.size = size * scale
            lo = bpy.data.objects.new(nm, ld)
            sc.collection.objects.link(lo)
            lo.location = Vector(center + off * scale)
            lo.rotation_euler = (Vector(center) - lo.location).to_track_quat("-Z", "Y").to_euler()

    def shoot(path, eye, target, lens, res=None):
        cam.data.lens = lens
        cam.data.clip_start, cam.data.clip_end = 0.01, 30
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        if res:
            sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = path
        sc.render.image_settings.file_format = "PNG"
        bpy.ops.render.render(write_still=True)

    # --- AO bake (once, on the F run): the insert occluded by the body around it
    if first and not os.environ.get("NOAO"):
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 24
        sc.world.light_settings.distance = 0.03
        for wname in WOUNDS:
            ob = inserts[wname][0]
            m = ob.data.materials[0]
            nt = m.node_tree
            img = bpy.data.images.new(f"ao_{wname}", PX, PX, alpha=False)
            img.generated_color = (1, 1, 1, 1)
            nd = nt.nodes.new("ShaderNodeTexImage")
            nd.image = img
            nt.nodes.active = nd
            for o in bpy.data.objects:
                o.select_set(False)
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            for o2 in inserts[wname][1:]:
                o2.hide_render = True
            bs = sc.render.bake
            bs.use_selected_to_active = False
            bs.margin = 8
            bs.use_clear = True
            try:
                bpy.ops.object.bake(type="AO")
                a = np.empty(PX * PX * 4, np.float32)
                img.pixels.foreach_get(a)
                a = a.reshape(PX, PX, 4)[::-1, :, 0]
                orm = np.asarray(Image.open(os.path.join(tex_dir, f"T_wound_{wname}_ORM.png"))).astype(np.float32) / 255
                orm[..., 0] = np.clip(0.2 + 0.8 * a, 0, 1)
                Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(tex_dir, f"T_wound_{wname}_ORM.png"))
                report["wounds"][wname]["ao_mean"] = float(a.mean())
                print("AO baked", wname, float(a.mean()))
            except Exception as e:  # noqa: BLE001
                print("AO bake failed", wname, e)
                report["wounds"][wname]["ao_mean"] = None
            nt.nodes.remove(nd)
            for o2 in inserts[wname][1:]:
                o2.hide_render = False
            # reload the ORM into the material so the pictures show it
            for n_ in nt.nodes:
                if n_.type == "TEX_IMAGE" and n_.image and n_.image.name.endswith("_ORM.png"):
                    n_.image.reload()
        sc.render.engine = "BLENDER_EEVEE"

    # --- insert pictures in situ
    for o in [o for objs in inserts.values() for o in objs[1:]] + list(clipvols.values()):
        o.hide_render = True
    for wname, spec in WOUNDS.items():
        fr = frames[wname]
        for wn2, objs in inserts.items():
            objs[0].hide_render = wn2 != wname
        dist = 0.30 if spec["kind"] != "jaw" else 0.24
        eye = fr.c + (fr.n * 0.93 + fr.t2 * 0.22 - fr.t1 * 0.2) * dist
        lights(fr.c, eye - fr.c, scale=dist / 0.3, energy=1.0)
        shoot(os.path.join(WORK, f"cell_{wname}_{sex}.png"), eye, fr.c - fr.n * 0.01, 50, (640, 640))
    for objs in inserts.values():
        objs[0].hide_render = True

    # --- gaunt pictures: base and ZombieGaunt, the plain mesh without holes
    full.hide_render = False
    full_me = pm
    base_co = full_co.copy()

    def set_co(arr):
        full_me.vertices.foreach_set("co", arr.astype(np.float32).ravel())
        full_me.update()

    full_me.materials.clear()
    full_me.materials.append(clay)
    show.hide_render = True
    for state, arr in (("base", base_co), ("gaunt", base_co + gdelta + jdelta + tdelta)):
        set_co(arr)
        full.hide_render = False
        top = 1.15 if sex == "F" else 1.2
        lights(np.array([0, 0, 1.0]), np.array([0.2, -1, 0.1]), scale=3.0, energy=0.45)
        shoot(os.path.join(WORK, f"gaunt_{sex}_front_{state}.png"), (0, -3.6, 0.95), (0, 0, 0.93), 50, (560, 760))
        lights(np.array([0, -0.05, 1.28]), np.array([0.25, -1, 0.15]), scale=1.1, energy=0.45)
        shoot(os.path.join(WORK, f"gaunt_{sex}_torso_{state}.png"), (0.45, -1.15, 1.34), (0, -0.03, 1.31), 50, (560, 760))
        lights(np.array([0, -0.06, 1.55]), np.array([0.5, -1, 0.1]), scale=0.8, energy=0.45)
        shoot(os.path.join(WORK, f"gaunt_{sex}_face_{state}.png"), (0.38, -0.62, 1.58), (0, -0.05, 1.56), 50, (560, 760))
    set_co(base_co)

    # --- exports (centimetres, like the polo: rig + mesh per file)
    for o in (full, show, cam):
        bpy.data.objects.remove(o, do_unlink=True)
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    for o in (skin, head):
        o.hide_render = False
        o.hide_viewport = False
    for objs in inserts.values():
        for o in objs:
            o.hide_render = False
    keep = set([rig, skin, head] + [o for objs in inserts.values() for o in objs] + list(clipvols.values()))
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTA, f"wounds_{sex}_inserts.blend"), copy=True)
    grow = Matrix.Scale(100, 4)
    sc.unit_settings.scale_length = 0.01
    rig.data.transform(grow)
    for o in keep:
        if o is not rig:
            o.data.transform(grow, shape_keys=True)
            o.matrix_parent_inverse = Matrix.Identity(4)

    def only(objs):
        for o in bpy.data.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[-1]

    def fbx(path, objs, armature=True):
        only(objs)
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"} if armature else {"MESH"}, add_leaf_bones=False,
                                 use_mesh_modifiers=False, mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE")

    fbx(os.path.join(OUTA, f"ZombieGaunt_{sex}_Body.fbx"), [rig, skin])
    fbx(os.path.join(OUTA, f"ZombieGaunt_{sex}_Head.fbx"), [rig, head])
    for wname, objs in inserts.items():
        for li, ob in enumerate(objs):
            fbx(os.path.join(OUTA, f"SKM_wound_{wname}_{sex}_LOD{li}.fbx"), [rig, ob])
        fbx(os.path.join(OUTA, f"SM_wound_{wname}_{sex}_ClipVolume.fbx"), [clipvols[wname]], armature=False)
    json.dump(report, open(os.path.join(OUTA, f"wounds_{sex}_report.json"), "w"), indent=1)
    print("DONE", sex, json.dumps({k: v["tris"] for k, v in report["wounds"].items()}))


def compose_sheets():
    """wounds_sheet_4x2.png (4 wounds x F/M in situ, the zombie reference as a side panel) and gaunt_sheet_4x2.png (base / gaunt, torso and face crops, F/M)."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("arial.ttf", 22)
        fbig = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font = fbig = ImageFont.load_default()
    ref = Image.open(os.path.join(ROOT, "library", "references", "ref_body_zombie.jpg")).convert("RGB")
    rep = {s: json.load(open(os.path.join(OUTA, f"wounds_{s}_report.json"))) for s in "FM"}

    def label(img, text, sub=None):
        d = ImageDraw.Draw(img)
        d.rectangle((0, 0, img.width, 34), fill=(18, 18, 20))
        d.text((8, 4), text, fill=(235, 235, 235), font=font)
        if sub:
            d.rectangle((0, img.height - 34, img.width, img.height), fill=(18, 18, 20))
            d.text((8, img.height - 30), sub, fill=(220, 220, 220), font=font)
        return img

    def sheet(cells, rows_labels, col_labels, name, cw, ch, subs=None):
        pw = int(ch * 2 * ref.width / ref.height)
        W, H = pw + cw * 4, ch * 2
        out = Image.new("RGB", (W, H), (24, 24, 26))
        r = ref.resize((pw, H), Image.LANCZOS)
        out.paste(r, (0, 0))
        label(out.crop((0, 0, pw, H)), "")
        d = ImageDraw.Draw(out)
        d.rectangle((0, 0, pw, 34), fill=(18, 18, 20))
        d.text((8, 4), "reference: ref_body_zombie.jpg", fill=(235, 235, 235), font=font)
        for ri in range(2):
            for ci in range(4):
                im = Image.open(cells[ri][ci]).convert("RGB").resize((cw, ch), Image.LANCZOS)
                label(im, f"{rows_labels[ri]} {col_labels[ci]}", subs[ri][ci] if subs else None)
                out.paste(im, (pw + ci * cw, ri * ch))
        out.save(os.path.join(OUTG, name))
        print("sheet", name, out.size)

    names = list(WOUNDS)
    cells = [[os.path.join(WORK, f"cell_{n}_{s}.png") for n in names] for s in "FM"]
    subs = [[f"LOD0 {rep[s]['wounds'][n]['tris'][0]} tris / LODs {rep[s]['wounds'][n]['tris'][1:]}" for n in names] for s in "FM"]
    sheet(cells, ["Female", "Male"], names, "wounds_sheet_4x2.png", 560, 560, subs)
    keys = ["front_base", "front_gaunt", "torso_gaunt", "face_gaunt"]
    cells = [[os.path.join(WORK, f"gaunt_{s}_{k}.png") for k in keys] for s in "FM"]
    sheet(cells, ["Female", "Male"], ["front base", "front ZombieGaunt", "torso ZombieGaunt", "face ZombieGaunt"], "gaunt_sheet_4x2.png", 520, 700)


def run_all():
    for sx in "FM":
        env = dict(os.environ, SEX=sx)
        subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "night", "turn.py"), "--", BLENDER, "-b", "--python", os.path.abspath(__file__)], env=env)
    compose_sheets()


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        blender_main()
    except ImportError:
        arg = sys.argv[1] if len(sys.argv) > 1 else "all"
        if arg == "sheet":
            compose_sheets()
        else:
            run_all()
