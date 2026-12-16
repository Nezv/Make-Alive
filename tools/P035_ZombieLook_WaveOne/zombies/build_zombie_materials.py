"""P036 (ZOM-02): necrotic zombie skin. Masters + instances in Unreal, textures made here.

Three runtimes, one file:
  python tools/P035_ZombieLook_WaveOne/zombies/build_zombie_materials.py all
      1. Blender (through the slots): per sex, from assets/zombies/body/ZombieBody_<S>.npz (P037):
           T_ZombieCavity_<S>_Body / _Head   R groove (ribs, tendons), G sunken (cheeks, belly), B ridge (bones), in the body's
                                             DiffuseUV (tile 1002 folded to 0..1) / the head's UV
           T_ZombieMouthEyeDark_<S>          head UV: R hollow eye sockets, G dark mouth and lips, B dried blood from the mouth
           SM_ZombiePreview_<S>.fbx          the zombie posed like ref_body_zombie.jpg, all keys on, slots Body/Head/Eye/Mouth/Teeth
      2. plain Python: tiling T_ZombieVeins_Mottled (R veins, G livor mottling, B fine grain), T_ZombieWoundBlood (R splatter,
         G dried/fresh, B drips)
      3. the live editor (tools/unreal/live.py): imports, M_ZombieSkin (static switch Head) -> MI_ZombieSkin_F/M (body) and
         MI_ZombieSkinHead_F/M, derived from the survivors' smooth skin (same baked textures, Normal Flatten, Dirt/Blood),
         scalars DecayStage 0..1 and FreshBlood 0..1; then the night pictures (15 m, flashlight) into work/gated/zombies/skin/
  ... bake | tiles | ue | sheet  run one stage.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TEX = os.path.join(ROOT, "assets", "zombies", "textures")
BODY = os.path.join(ROOT, "assets", "zombies", "body")
OUTG = os.path.join(ROOT, "work", "gated", "zombies", "skin")
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}
PLAIN = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
BLENDER = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "blender-5.3.0-windows-x64", "blender.exe")
HEAD_SKIN = (33040, 44565)
MOUTH_BAG = (32460, 33040)
INNER = (44574, 48345)
EYEBALLS = (48345, 49117)
LASHES = 49117


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def raster(tri_uv, tri_val, px, dilate=4):
    """tri_uv (T,3,2) in 0..1, tri_val (T,3,C): barycentric fill of a px x px image (v up), then edge padding."""
    C = tri_val.shape[2]
    img = np.zeros((px, px, C), np.float32)
    cov = np.zeros((px, px), bool)
    P = tri_uv * px - 0.5
    for t in range(len(P)):
        a, b, c = P[t]
        x0, x1 = int(max(0, math.floor(min(a[0], b[0], c[0])))), int(min(px - 1, math.ceil(max(a[0], b[0], c[0]))))
        y0, y1 = int(max(0, math.floor(min(a[1], b[1], c[1])))), int(min(px - 1, math.ceil(max(a[1], b[1], c[1]))))
        if x1 < x0 or y1 < y0:
            continue
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        l0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den
        l1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den
        l2 = 1 - l0 - l1
        m = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
        if not m.any():
            continue
        v = l0[..., None] * tri_val[t, 0] + l1[..., None] * tri_val[t, 1] + l2[..., None] * tri_val[t, 2]
        img[ys[m], xs[m]] = v[m]
        cov[ys[m], xs[m]] = True
    for _ in range(dilate):   # pad the islands so mips and bilinear never fetch black
        grow = np.zeros_like(img)
        cnt = np.zeros((px, px), np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(np.roll(img * cov[..., None], dy, 0), dx, 1)
            sc = np.roll(np.roll(cov, dy, 0), dx, 1)
            grow += sh
            cnt += sc
        new = (~cov) & (cnt > 0)
        img[new] = grow[new] / cnt[new, None]
        cov = cov | new
    return img[::-1]   # row 0 = v 1


def save_png(arr, path):
    from PIL import Image
    a = np.clip(arr, 0, 1)
    if a.shape[2] == 3:
        Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGB").save(path)
    else:
        Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGBA").save(path)


# =====================================================================================================================
# 1. Blender: UV bakes + the posed preview mesh
# =====================================================================================================================
def blender_bake():
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.kdtree import KDTree

    sys.stdout.reconfigure(line_buffering=True)
    sex = os.environ.get("SEX", "F")
    os.makedirs(TEX, exist_ok=True)
    zb = np.load(os.path.join(BODY, f"ZombieBody_{sex}.npz"))
    rep = json.load(open(os.path.join(BODY, f"ZombieBody_{sex}_report.json")))
    lm = rep["landmarks"]
    rest = zb["rest"].astype(float)
    gaunt, jaw, teeth = zb["gaunt"].astype(float), zb["jaw"].astype(float), zb["teeth"].astype(float)
    n_body = int(zb["body_points"])
    bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
    skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
    me = skin.data
    me.calc_loop_triangles()
    btri = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get("vertices", btri)
    btri = btri.reshape(-1, 3)
    bloops = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get("loops", bloops)
    buv = np.empty(len(me.loops) * 2)
    me.uv_layers["DiffuseUV"].data.foreach_get("uv", buv)
    buv = buv.reshape(-1, 2)[bloops.reshape(-1, 3)]
    buv[..., 0] -= np.floor(buv[..., 0].mean(1, keepdims=True))   # tile 1002 -> 0..1
    with bpy.data.libraries.load(PLAIN[sex]) as (src, dst):
        dst.meshes = list(src.meshes)
    pm = max(dst.meshes, key=lambda m: len(m.vertices))
    pm.calc_loop_triangles()
    ftri = np.empty(len(pm.loop_triangles) * 3, int)
    pm.loop_triangles.foreach_get("vertices", ftri)
    ftri = ftri.reshape(-1, 3)
    floops = np.empty(len(pm.loop_triangles) * 3, int)
    pm.loop_triangles.foreach_get("loops", floops)
    fuv = np.empty(len(pm.loops) * 2)
    pm.uv_layers[0].data.foreach_get("uv", fuv)
    fuv = fuv.reshape(-1, 2)[floops.reshape(-1, 3)]
    hsel = ((ftri >= HEAD_SKIN[0]) & (ftri < HEAD_SKIN[1])).all(1)
    htri, huv = ftri[hsel], fuv[hsel]
    NP = len(rest)

    # normals of the zombie rest (welded across UV seams), signed gaunt displacement
    fn = np.cross(rest[ftri[:, 1]] - rest[ftri[:, 0]], rest[ftri[:, 2]] - rest[ftri[:, 0]])
    vn = np.zeros_like(rest)
    for c in range(3):
        np.add.at(vn, ftri[:, c], fn)
    key = np.round(rest * 2e4).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    acc = np.zeros((inv.max() + 1, 3))
    np.add.at(acc, inv, vn)
    N = acc[inv]
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    s = np.einsum("ij,ij->i", gaunt, N) * 1000.0      # mm, + out, - in
    skin_ids = np.r_[0:n_body, HEAD_SKIN[0]:HEAD_SKIN[1]]
    kd = KDTree(len(skin_ids))
    for i in skin_ids:
        kd.insert(Vector(rest[i]), int(i))
    kd.balance()
    smooth = np.zeros(NP)
    for i in skin_ids:
        found = kd.find_range(Vector(rest[i]), 0.016)
        w = [math.exp(-(d * d) / (2 * 0.008 ** 2)) for _, _, d in found]
        smooth[i] = sum(s[j] * ww for (_, j, _), ww in zip(found, w)) / max(sum(w), 1e-9)
    hp = s - smooth                                   # the small-scale part: grooves (-) and ridges (+)
    groove = np.clip(-hp / 3.0, 0, 1)
    sunken = np.clip(-smooth / 14.0, 0, 1)
    ridge = np.clip(hp / 2.5, 0, 1)
    cav = np.stack([groove, sunken, ridge], 1)
    body_img = raster(buv, cav[btri], 2048)
    save_png(body_img, os.path.join(TEX, f"T_ZombieCavity_{sex}_Body.png"))
    head_img = raster(huv, cav[htri], 1024)
    save_png(head_img, os.path.join(TEX, f"T_ZombieCavity_{sex}_Head.png"))
    print("cavity", sex, "groove mean", float(groove[skin_ids].mean()), "sunken mean", float(sunken[skin_ids].mean()))

    # eye sockets, mouth, the blood run from the mouth (head UV)
    P = rest
    eyes = [np.array(e) for e in lm["eye"]]
    corners = [np.array(c) for c in lm["corners"]]
    mouth = 0.5 * (corners[0] + corners[1])
    mw = 0.5 * abs(corners[0][0] - corners[1][0])
    d_eye = np.minimum(np.linalg.norm(P - eyes[0], axis=1), np.linalg.norm(P - eyes[1], axis=1))
    socket = np.exp(-(d_eye ** 2) / (2 * 0.017 ** 2)) * (1 - 0.35 * np.exp(-(d_eye ** 2) / (2 * 0.008 ** 2)))
    socket *= ss(-0.01, 0.02, P[:, 2] - (eyes[0][2] - 0.035))
    dx = np.maximum(np.abs(P[:, 0] - mouth[0]) - mw * 0.75, 0)
    dz = np.abs(P[:, 2] - mouth[2])
    lips = np.exp(-(dx ** 2 + (dz * 0.8) ** 2) / (2 * 0.009 ** 2)) * (P[:, 1] < mouth[1] + 0.03)
    rng = np.random.default_rng(3 if sex == "F" else 4)
    run = np.zeros(NP)
    for k in range(5):        # dried runs from the lower lip down the chin and the throat
        x0 = mouth[0] + rng.uniform(-mw * 0.9, mw * 0.9)
        wdt = rng.uniform(0.0025, 0.0055)
        top = mouth[2] - 0.006
        length = rng.uniform(0.03, 0.09)
        wob = 0.004 * np.sin((top - P[:, 2]) * rng.uniform(80, 160) + rng.uniform(0, 6))
        along = ss(0.0, 0.004, top - P[:, 2]) * (1 - ss(length * 0.7, length, top - P[:, 2]))
        run = np.maximum(run, np.exp(-((P[:, 0] - x0 - wob) ** 2) / (2 * wdt ** 2)) * along * (P[:, 1] < mouth[1] + 0.02))
    run = np.maximum(run, 0.8 * lips * ss(0.0, 0.006, mouth[2] - P[:, 2]))
    face = np.stack([socket, lips, run], 1)
    save_png(raster(huv, face[htri], 1024), os.path.join(TEX, f"T_ZombieMouthEyeDark_{sex}.png"))
    print("face masks", sex)

    # the preview mesh: P037's FBX (rig + body / head) posed like the reference, keys at 1, applied
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = {}
    for part in ("Body", "Head"):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(BODY, f"ZombieBody_{sex}_{part}.fbx"), automatic_bone_orientation=False, ignore_leaf_bones=True)
        new = set(bpy.data.objects) - before
        arm = [o for o in new if o.type == "ARMATURE"][0]
        mesh = [o for o in new if o.type == "MESH"][0]
        objs[part] = (arm, mesh)
    vl = bpy.context.view_layer

    def pose(arm):
        pb = arm.pose.bones
        X = (1, 0, 0)

        def rot(name, axis, deg):
            b = pb[name]
            vl.update()
            hd = arm.matrix_world.inverted() @ (arm.matrix_world @ b.head)
            R = Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized())
            b.matrix = Matrix.Translation(hd) @ R @ Matrix.Translation(-hd) @ b.matrix
            vl.update()
        for n, d in (("spine_01", 10), ("spine_02", 10), ("spine_03", 12), ("spine_04", 8), ("spine_05", 4), ("neck_01", -16), ("neck_02", -14), ("head", -16)):
            rot(n, X, d)
        rot("head", (0, 0, 1), -18)
        for sg, sd in ((1, "l"), (-1, "r")):
            rot(f"clavicle_{sd}", (0, 1, 0), sg * 4)
            rot(f"upperarm_{sd}", X, -36 if sd == "r" else -22)
            rot(f"upperarm_{sd}", (0, 1, 0), sg * -12)
            rot(f"lowerarm_{sd}", X, -42 if sd == "r" else -24)
            for f in ("index", "middle", "ring", "pinky"):
                for seg, deg in (("01", 28), ("02", 34), ("03", 24)):
                    n = f"{f}_{seg}_{sd}"
                    vl.update()
                    b = pb[n]
                    nxt = {"01": "02", "02": "03"}.get(seg)
                    d = (pb[n.replace(seg, nxt)].head - b.head) if nxt else (b.head - pb[n.replace(seg, "02")].head)
                    axv = d.cross(Vector((-sg, -0.3, 0.0)))
                    if axv.length > 1e-6:
                        rot(n, axv, -deg)
            rot(f"thigh_{sd}", X, -34)
            rot(f"calf_{sd}", X, 52)
            rot(f"foot_{sd}", X, -18)

    out_objs = []
    for part, (arm, mesh) in objs.items():
        arm.data.pose_position = "POSE"
        pose(arm)
        if mesh.data.shape_keys:
            for kb in mesh.data.shape_keys.key_blocks[1:]:
                kb.value = 1.0
        vl.update()
        dg = bpy.context.evaluated_depsgraph_get()
        nm = bpy.data.meshes.new_from_object(mesh.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        ob = bpy.data.objects.new(f"SM_ZombiePreview_{sex}_{part}", nm)
        ob.matrix_world = mesh.matrix_world.copy()
        bpy.context.scene.collection.objects.link(ob)
        keep = "DiffuseUV" if part == "Body" else nm.uv_layers[0].name
        for uvl in [u for u in nm.uv_layers if u.name != keep]:
            nm.uv_layers.remove(uvl)
        nm.materials.clear()
        if part == "Body":
            nm.materials.append(bpy.data.materials.new("Body"))
            for p in nm.polygons:
                p.material_index = 0
        else:
            for nmn in ("Head", "Eye", "Mouth", "Teeth"):
                nm.materials.append(bpy.data.materials.new(nmn))
            # head object vertex k = plain point n_body + k
            base = n_body
            dead = []
            for p in nm.polygons:
                g = min(p.vertices) + base
                if HEAD_SKIN[0] <= g < HEAD_SKIN[1]:
                    p.material_index = 0
                elif EYEBALLS[0] <= g < EYEBALLS[1]:
                    p.material_index = 1
                elif MOUTH_BAG[0] <= g < MOUTH_BAG[1]:
                    p.material_index = 2
                elif INNER[0] <= g < INNER[1]:
                    p.material_index = 3
                else:
                    dead.append(p.index)   # lashes, lids' cards: the zombie has none
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(nm)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[i] for i in dead], context="FACES")
            bm.to_mesh(nm)
            bm.free()
        for p in nm.polygons:
            p.use_smooth = True
        out_objs.append(ob)
    for o in bpy.data.objects:
        o.select_set(o in out_objs)
    bpy.context.view_layer.objects.active = out_objs[0]
    for o in out_objs:
        print("preview part", o.name, "verts", len(o.data.vertices), "bbox z", min(v.co.z for v in o.data.vertices), max(v.co.z for v in o.data.vertices))
    bpy.ops.export_scene.fbx(filepath=os.path.join(TEX, f"SM_ZombiePreview_{sex}.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                             apply_unit_scale=True, use_tspace=False, bake_anim=False)
    print("DONE", sex)


# =====================================================================================================================
# 2. tiling textures (plain Python)
# =====================================================================================================================
def tile_noise(rng, size, cells, octs=5, persistence=0.55):
    """tileable value noise: sum of bicubic-upsampled periodic random grids."""
    out = np.zeros((size, size))
    amp, tot = 1.0, 0.0
    for o in range(octs):
        n = cells * (2 ** o)
        g = rng.random((n, n))
        xs = np.arange(size) * n / size
        i0 = np.floor(xs).astype(int)
        f = xs - i0
        f = f * f * (3 - 2 * f)
        i1 = (i0 + 1) % n
        row = g[:, i0] * (1 - f) + g[:, i1] * f
        layer = row[i0, :] * (1 - f)[:, None] + row[i1, :] * f[:, None]
        out += layer * amp
        tot += amp
        amp *= persistence
    return out / tot


def ridged(rng, size, cells, octs=4):
    out = np.zeros((size, size))
    amp, tot = 1.0, 0.0
    for o in range(octs):
        n = tile_noise(rng, size, cells * 2 ** o, 1)
        out += (1 - np.abs(2 * n - 1)) ** 6 * amp
        tot += amp
        amp *= 0.5
    return out / tot


def tiles():
    os.makedirs(TEX, exist_ok=True)
    rng = np.random.default_rng(36)
    S = 1024
    # veins: thin ridged noise lines, warped; livor: soft low-frequency blotches; grain: fine noise
    warp = tile_noise(rng, S, 4, 3)
    v1 = ridged(rng, S, 3, 3)
    v2 = ridged(rng, S, 6, 2)
    sh = (warp * 40).astype(int)
    v = np.maximum(v1, 0.6 * np.roll(v2, 17, 1))
    v = np.take_along_axis(v, (np.arange(S)[None, :] + sh) % S, axis=1)
    veins = np.clip((v - 0.10) * 3.2, 0, 1)
    livor = ss(0.42, 0.70, tile_noise(rng, S, 3, 4))
    grain = tile_noise(rng, S, 64, 3)
    save_png(np.stack([veins, livor, grain], 2), os.path.join(TEX, "T_ZombieVeins_Mottled.png"))
    # blood: splatter blobs and specks, dried vs fresh variation, vertical drips
    base = tile_noise(rng, S, 5, 5)
    specks = tile_noise(rng, S, 48, 2)
    splat = np.maximum(ss(0.58, 0.66, base), ss(0.80, 0.86, specks) * ss(0.45, 0.6, base))
    dry = tile_noise(rng, S, 8, 4)
    drips = np.zeros((S, S))
    for _ in range(40):
        x0 = rng.integers(0, S)
        y0 = rng.integers(0, S)
        L = rng.integers(40, 220)
        w = rng.uniform(1.5, 4.0)
        xs = np.arange(S)
        dxp = np.minimum(np.abs(xs - x0), S - np.abs(xs - x0))
        col = np.exp(-(dxp ** 2) / (2 * w * w))
        ys = (y0 + np.arange(L)) % S
        taper = np.linspace(1, 0.2, L)
        drips[ys] = np.maximum(drips[ys], col[None, :] * taper[:, None])
    save_png(np.stack([splat, dry, np.clip(drips, 0, 1)], 2), os.path.join(TEX, "T_ZombieWoundBlood.png"))
    print("tiles written")


# =====================================================================================================================
# plain-Python driver
# =====================================================================================================================
def run_bake(sex):
    os.makedirs(OUTG, exist_ok=True)
    log = os.path.join(OUTG, f"bake_{sex}.log")
    with open(log, "w", encoding="utf-8") as fh:
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "night", "turn.py"), "--", BLENDER, "-b", "--python", os.path.abspath(__file__)],
                       env=dict(os.environ, SEX=sex, ZSTAGE="bake"), stdout=fh, stderr=subprocess.STDOUT)
    ok = f"DONE {sex}" in open(log, encoding="utf-8", errors="replace").read()
    print("bake", sex, "ok" if ok else "FAILED: " + log)
    return ok


def run_ue():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "unreal", "live.py"), "run", os.path.join(HERE, "ue_zombie_skin.py"), "--timeout", "30"])
    return r.returncode == 0


if __name__ == "__main__":
    if "bpy" in sys.modules:
        blender_bake()
    else:
        st = sys.argv[1] if len(sys.argv) > 1 else "all"
        ok = True
        if st in ("all", "bake"):
            ok = all([run_bake(s) for s in ("F", "M")]) and ok
        if st in ("all", "tiles"):
            tiles()
        if st in ("all", "ue"):
            ok = run_ue() and ok
        sys.exit(0 if ok else 1)
