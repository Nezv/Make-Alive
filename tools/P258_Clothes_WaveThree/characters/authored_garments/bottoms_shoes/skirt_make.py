"""P163 / S127-M2: the pleated knee-length A-line skirt (female only) end to end, inside Blender.

  blender -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/bottoms_shoes/skirt_make.py -- [px] [--nobake]

Not simulated: a pleated skirt is a regular shape, so it is lofted from rings. The rings follow the body's outer hull (rays shot
inwards at each height, smoothed round the waist) with a little ease at the waist and a growing A-line flare below the hips; knife
pleats are a radial sawtooth in the angle, stitched down at the band and opening to full depth below the hip. The waistband is a
closed tailored band with one button; the hem has a narrow return. UV1 is a plain cylinder cut at the centre back, so the pleats
bake into a clean normal map. The high mesh has rounded folds.

Out (assets/garments/wave3/leggings_skirt/): skirt_F_master.blend, SKM_skirt_F_LOD0..3.fbx, T_skirt_F_{N,AO,Wear}.png, skirt_F_report.json,
skirt_F_pairing.json (the opaque-tights and bare-leg variants)
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = os.path.join(HERE, "..", "lower")
GAR = os.path.join(HERE, "..", "..", "garments")
sys.path.insert(0, HERE)
sys.path.insert(0, LOWER)
sys.path.insert(0, GAR)
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import body as B
import bootbuild as BB
import kit
import pipeline as PL

A = kit.args()
SEX = "F"
PX = int(next((a for a in A if a.isdigit()), 2048))
BAKE = "--nobake" not in A
OUT = os.path.join(kit.OUT_ASSETS, "leggings_skirt")
os.makedirs(OUT, exist_ok=True)
LOD_TRIS = [None, 3000, 1400, 600]
NP = 28           # pleats
KV = 3            # ring vertices per pleat (low)
CLOTH = (0.105, 0.105, 0.110)     # charcoal wool
BAND = (0.075, 0.075, 0.080)
METAL = (0.55, 0.55, 0.57)
TILE = 0.14
TWO_PI = 2 * math.pi


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gauss_circ(a, sigma_bins):
    n = a.shape[-1]
    k = np.arange(-int(3 * sigma_bins) - 1, int(3 * sigma_bins) + 2)
    w = np.exp(-0.5 * (k / sigma_bins) ** 2)
    w /= w.sum()
    out = np.zeros_like(a)
    for kk, ww in zip(k, w):
        out += ww * np.roll(a, kk, axis=-1)
    return out


def arm_vertices(sk):
    """Indices of the body's vertices that belong to the arms and hands (dominant weight), which hang beside the hips."""
    names = {g.index: g.name for g in sk.vertex_groups}
    arm = ("upperarm", "lowerarm", "hand", "clavicle", "wrist", "thumb", "index", "middle", "ring", "pinky")
    return {v.index for v in sk.data.vertices if v.groups and names[max(v.groups, key=lambda g: g.weight).group].startswith(arm)}


class Hull:
    """Outer radius of the body from the vertical axis at (cx, cy), by angle and height, from rays shot inwards."""

    def __init__(self, sk, cx, cy, nth=180):
        me = sk.data
        mw = sk.matrix_world
        V = [mw @ v.co for v in me.vertices]
        skip = arm_vertices(sk)
        self.tree = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(p.vertices) for p in me.polygons if not (set(p.vertices) & skip)])
        self.cx, self.cy, self.nth = cx, cy, nth
        self.th = np.arange(nth) * (TWO_PI / nth)

    def ring(self, z):
        out = np.zeros(self.nth)
        c = Vector((self.cx, self.cy, z))
        for i, t in enumerate(self.th):
            d = Vector((math.cos(t), math.sin(t), 0.0))
            loc, _n, _f, _dist = self.tree.ray_cast(c + d * 0.7, -d, 0.7)
            out[i] = (loc - c).dot(d) if loc is not None else 0.0
        bad = out < 0.03
        if bad.any() and not bad.all():
            idx = np.arange(self.nth)
            out[bad] = np.interp(idx[bad], idx[~bad], out[~bad], period=self.nth)
        return self.convex(out)

    def convex(self, r):
        """The ring's radius with its dents filled (the gap between the thighs): the radius of the convex hull of the points."""
        from scipy.spatial import ConvexHull
        pts = np.column_stack([r * np.cos(self.th), r * np.sin(self.th)])
        eq = ConvexHull(pts).equations                                 # n.x + b <= 0 inside
        d = np.column_stack([np.cos(self.th), np.sin(self.th)])
        nd = d @ eq[:, :2].T                                           # (nth, nedges)
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.where(nd > 1e-9, -eq[:, 2][None, :] / nd, np.inf)
        return t.min(axis=1)


def pleat_profile(hi):
    """(u, f): the positions along one pleat 0..1 and the fold's depth 0 (outer fold) .. 1 (inner fold)."""
    if not hi:
        return np.array([0.0, 0.36, 0.72]), np.array([0.0, 0.30, 1.0])
    u = np.linspace(0, 1, 15, endpoint=False)
    f = np.where(u < 0.72, (u / 0.72) ** 1.15, ((1 - u) / 0.28))
    return u, smoothstep(-0.04, 1.04, np.clip(f, 0, 1))


# ------------------------------------------------------------------------------------------------------------ geometry
def skirt_surface(hull, m, hi):
    """Rows of ring radii: returns dict with ang (ring angles), zs, R (rows x ring), and the key heights."""
    z_w = m["waist"]
    z_band_top, z_band_bot = z_w + 0.012, z_w - 0.034
    z_hip, z_hem = m["hip"], m["knee_z"] + 0.02
    zs_h = np.linspace(z_hem - 0.03, z_band_top + 0.02, 44)
    Rh_tab = np.array([gauss_circ(hull.ring(z)[None], 4.0)[0] for z in zs_h])     # (z, theta)

    def hull_at(z, ang):
        i = np.clip(np.searchsorted(zs_h, z) - 1, 0, len(zs_h) - 2)
        t = (z - zs_h[i]) / (zs_h[i + 1] - zs_h[i])
        row = Rh_tab[i] * (1 - t) + Rh_tab[i + 1] * t
        return np.interp(ang % TWO_PI, hull.th, row, period=TWO_PI)

    u, f = pleat_profile(hi)
    ang = ((np.arange(NP)[:, None] + u[None, :]).ravel()) * (TWO_PI / NP) + math.pi / 2     # centre back (+Y) is the seam
    fk = np.tile(f, NP)
    Rhip_mean = float(np.mean(hull_at(z_hip, hull.th)))
    rows = 118 if hi else 29
    zs = np.linspace(z_band_bot + 0.006, z_hem, rows)
    R = np.zeros((rows, len(ang)))
    for j, z in enumerate(zs):
        Rb = hull_at(z, ang)
        Rhh = hull_at(z_hip, ang)
        t_hip = float(np.clip((z_hip - z) / (z_hip - z_hem), 0, 1))
        if z >= z_hip:
            s = float(np.clip((z - z_hip) / (z_band_bot - z_hip), 0, 1))     # 0 at the hip, 1 at the band
            base = Rb + 0.010 - 0.006 * s
        else:
            w = t_hip ** 0.92
            ell = (Rhh + 0.008) * (1 + 0.36 * w)
            circ = Rhip_mean * (1 + 0.38 * w) + 0.010
            base = 0.65 * ell + 0.35 * circ if w > 0 else Rhh + 0.010
            base = (1 - w) * (Rhh + 0.010) + w * base
        dz = float(np.clip((z_band_bot - z) / (z_band_bot - z_hip), 0, 1))
        depth = 0.002 + 0.019 * float(smoothstep(0.0, 1.0, dz)) + 0.005 * t_hip
        R[j] = np.maximum(base, Rb + 0.006 + depth) - depth * fk
    return dict(ang=ang, zs=zs, R=R, hull_at=hull_at, z_band_top=z_band_top, z_band_bot=z_band_bot, z_hip=z_hip, z_hem=z_hem, f=fk)


class Soup:
    """Faces with corner UVs and a material per face, built from rings."""

    def __init__(self):
        self.V, self.F, self.M, self.UV0, self.UV1 = [], [], [], [], []
        self.stitch = []

    def grid(self, X, ucol, mat, v1_rng, vrows_uv0, closed=True, flip=False):
        """X (J,N,3) vertices (rows j, ring k). ucol (J,N+1): UV0 u per row of the ring incl. the wrap. UV1 v per row from v1_rng.
        Returns the base index."""
        J, N, _ = X.shape
        base = len(self.V)
        self.V.extend(X.reshape(-1, 3).tolist())
        v1 = np.linspace(v1_rng[0], v1_rng[1], J) if not isinstance(v1_rng, np.ndarray) else v1_rng
        for j in range(J - 1):
            for k in range(N):
                k2 = (k + 1) % N
                q = [base + j * N + k, base + j * N + k2, base + (j + 1) * N + k2, base + (j + 1) * N + k]
                uv1 = [(k / N, v1[j]), ((k + 1) / N, v1[j]), ((k + 1) / N, v1[j + 1]), (k / N, v1[j + 1])]
                uv0 = [(ucol[j, k], vrows_uv0[j]), (ucol[j, k + 1], vrows_uv0[j]), (ucol[j + 1, k + 1], vrows_uv0[j + 1]), (ucol[j + 1, k], vrows_uv0[j + 1])]
                if flip:
                    q, uv1, uv0 = q[::-1], uv1[::-1], uv0[::-1]
                self.F.append(q)
                self.M.append(mat)
                self.UV0.append(uv0)
                self.UV1.append(uv1)
        return base


def orient_shell(soup, first, last):
    """Flip the faces [first, last) of the soup so that their signed volume is positive (a closed shell facing out)."""
    V = np.array(soup.V)
    vol = 0.0
    for fi in range(first, last):
        f = soup.F[fi]
        for k in range(1, len(f) - 1):
            vol += np.dot(V[f[0]], np.cross(V[f[k]], V[f[k + 1]])) / 6.0
    if vol < 0:
        for fi in range(first, last):
            soup.F[fi] = soup.F[fi][::-1]
            soup.UV0[fi] = soup.UV0[fi][::-1]
            soup.UV1[fi] = soup.UV1[fi][::-1]


def assemble(hull, m, cx, cy, hi):
    s = skirt_surface(hull, m, hi)
    ang, zs, R = s["ang"], s["zs"], s["R"]
    N = len(ang)
    soup = Soup()
    # ---- the skirt sheet: pleated rows, the hem edge, and the hem's return inside
    rows_x = [np.column_stack([cx + R[j] * np.cos(ang), cy + R[j] * np.sin(ang), np.full(N, zs[j])]) for j in range(len(zs))]
    z_hem = s["z_hem"]
    rb_in = R[-1] - 0.0016
    rows_x.append(np.column_stack([cx + rb_in * np.cos(ang), cy + rb_in * np.sin(ang), np.full(N, z_hem + 0.0012)]))
    ret_h = 0.016
    jr = int(np.argmin(np.abs(zs - (z_hem + ret_h))))
    rc = R[jr] - 0.0016
    rows_x.append(np.column_stack([cx + rc * np.cos(ang), cy + rc * np.sin(ang), np.full(N, z_hem + ret_h)]))
    X = np.array(rows_x)
    J = len(X)
    # arclength of each row's ring (for the fabric tile) and of the path down the sheet
    seg = np.linalg.norm(np.diff(np.concatenate([X, X[:, :1]], axis=1), axis=1), axis=2)       # (J, N)
    ucol = np.concatenate([np.zeros((J, 1)), np.cumsum(seg, axis=1)], axis=1) / TILE
    path = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(X.mean(1), axis=0), axis=1) + 0.0)])
    vuv0 = path / TILE
    v1 = 0.012 + 0.70 * path / path[-1]
    base = soup.grid(X, ucol, 0, v1, vuv0)
    nf_sheet = len(soup.F)
    # outward for the sheet: the first quad's normal against the radial direction
    f0 = soup.F[0]
    Vs = np.array(soup.V)
    n0 = np.cross(Vs[f0[1]] - Vs[f0[0]], Vs[f0[3]] - Vs[f0[0]])
    rad = np.array([Vs[f0[0]][0] - cx, Vs[f0[0]][1] - cy, 0.0])
    if np.dot(n0, rad) < 0:
        for fi in range(nf_sheet):
            soup.F[fi] = soup.F[fi][::-1]
            soup.UV0[fi] = soup.UV0[fi][::-1]
            soup.UV1[fi] = soup.UV1[fi][::-1]
    # stitch lines: the pleats stitched down to the hip (edge-stitch along every outer fold) and the hem's return
    j_hip = int(np.argmin(np.abs(zs - s["z_hip"])))
    ker = 1 if hi else KV
    ST = []
    if not hi:
        for k in range(0, N, KV):
            for j in range(0, j_hip):
                ST.append((base + j * N + k, base + (j + 1) * N + k))
        for k in range(N):
            ST.append((base + (J - 1) * N + k, base + (J - 1) * N + (k + 1) % N))
    # ---- the waistband: a closed band, three rows each side
    z_top, z_bot = s["z_band_top"], s["z_band_bot"]
    nb = 84 if not hi else 168
    ab = np.arange(nb) * (TWO_PI / nb) + math.pi / 2
    zb = np.array([z_top, 0.5 * (z_top + z_bot), z_bot])
    Rb_out = np.array([s["hull_at"](z, ab) + 0.0048 for z in zb])
    Rb_in = Rb_out - 0.0024
    xo = np.array([np.column_stack([cx + Rb_out[j] * np.cos(ab), cy + Rb_out[j] * np.sin(ab), np.full(nb, zb[j])]) for j in range(3)])
    xi = np.array([np.column_stack([cx + Rb_in[j] * np.cos(ab), cy + Rb_in[j] * np.sin(ab), np.full(nb, zb[j])]) for j in range(3)])
    first = len(soup.F)
    seg_b = np.linalg.norm(np.diff(np.concatenate([xo, xo[:, :1]], axis=1), axis=1), axis=2)
    ub = np.concatenate([np.zeros((3, 1)), np.cumsum(seg_b, axis=1)], axis=1) / TILE
    vb = -zb / TILE
    bo = soup.grid(xo, ub, 1, (0.78, 0.84), vb)
    bi = soup.grid(xi, ub, 1, (0.86, 0.92), vb, flip=True)
    cap_t = np.array([xo[0], xi[0]])
    cap_b = np.array([xi[2], xo[2]])
    soup.grid(cap_t, ub[:2], 1, (0.935, 0.95), vb[:2])
    soup.grid(cap_b, ub[:2], 1, (0.955, 0.97), vb[:2])
    orient_shell(soup, first, len(soup.F))
    if not hi:
        for k in range(nb):
            ST.append((bo + k, bo + (k + 1) % nb))
            ST.append((bo + 2 * nb + k, bo + 2 * nb + (k + 1) % nb))
    # ---- the button, front left of the band
    th_b = math.radians(270 - 7)
    zc = 0.5 * (z_top + z_bot)
    rb = float(np.interp(th_b % TWO_PI, hull.th, s["hull_at"](zc, hull.th))) + 0.0048
    cb = np.array([cx + rb * math.cos(th_b), cy + rb * math.sin(th_b), zc])
    dr = np.array([math.cos(th_b), math.sin(th_b), 0.0])
    t1 = np.array([-math.sin(th_b), math.cos(th_b), 0.0])
    t2 = np.array([0, 0, 1.0])
    ns = 8 if not hi else 14
    ring_o, ring_i = [], []
    for k in range(ns):
        a = TWO_PI * k / ns
        ring_o.append(cb + dr * 0.0006 + (t1 * math.cos(a) + t2 * math.sin(a)) * 0.0078)
        ring_i.append(cb + dr * 0.0036 + (t1 * math.cos(a) + t2 * math.sin(a)) * 0.0066)
    cen = cb + dr * 0.0040
    v0 = len(soup.V)
    soup.V.extend([list(p) for p in ring_o + ring_i] + [list(cen), list(cb + dr * 0.0004)])
    first = len(soup.F)
    uvq = lambda i: (0.972 + 0.02 * math.cos(TWO_PI * i / ns), 0.972 + 0.02 * math.sin(TWO_PI * i / ns))
    for k in range(ns):
        k2 = (k + 1) % ns
        for q in ([v0 + k, v0 + k2, v0 + ns + k2, v0 + ns + k], [v0 + ns + k, v0 + ns + k2, v0 + 2 * ns]):
            soup.F.append(q)
            soup.M.append(2)
            soup.UV0.append([(0.0, 0.0)] * len(q))
            soup.UV1.append([uvq(k)] * len(q))
        soup.F.append([v0 + k2, v0 + k, v0 + 2 * ns + 1])
        soup.M.append(2)
        soup.UV0.append([(0.0, 0.0)] * 3)
        soup.UV1.append([uvq(k)] * 3)
    orient_shell(soup, first, len(soup.F))
    info = dict(s)
    info.update(nb=nb, N=N, z_hem=z_hem, J=J, sheet_faces=nf_sheet, st=ST, button=cb.tolist())
    return soup, info


def to_object(name, soup):
    V = np.array(soup.V)
    ob = kit.mesh_from(name, V, soup.F, uv=np.array([c for f in soup.UV0 for c in f], float), smooth=True)
    me = ob.data
    lay = me.uv_layers.new(name="UV1")
    lay.data.foreach_set("uv", np.array([c for f in soup.UV1 for c in f], np.float32).ravel())
    for c, n, r, mt in ((CLOTH, "MI_SkirtWool", 0.92, 0.0), (BAND, "MI_SkirtBand", 0.85, 0.0), (METAL, "MI_Hardware", 0.35, 1.0)):
        me.materials.append(kit.make_mat(n, c, r, mt))
    for p, mi in zip(me.polygons, soup.M):
        p.material_index = mi
    return ob


def set_attrs(ob, crotch, z_hem):
    P = np.array([v.co[:] for v in ob.data.vertices])
    z, x = P[:, 2], P[:, 0]
    hem = np.clip((z_hem + 0.16 - z) / 0.16, 0, 1) ** 1.4
    left = np.clip(0.5 + x / 0.04, 0, 1)
    legs = np.clip((crotch + 0.02 - z) / 0.10, 0, 1)
    pelvis = np.clip((z - (crotch - 0.10)) / 0.12, 0, 1)
    wear = ob.data.color_attributes.new("wear", 'FLOAT_COLOR', 'POINT')
    wear.data.foreach_set("color", np.column_stack([np.zeros(len(P)), hem, np.zeros(len(P)), np.ones(len(P))]).ravel())
    tz = ob.data.color_attributes.new("TearZone", 'FLOAT_COLOR', 'POINT')
    tz.data.foreach_set("color", np.column_stack([legs * left, legs * (1 - left), pelvis, hem]).ravel())


def main():
    kit.log("skirt", SEX)
    bd = B.Body.load(os.path.join(kit.ROOT, "models", "dice", "her.blend"), 1, "female")
    m = {k: float(v) for k, v in bd.m.items() if isinstance(v, (int, float))}
    bpy.ops.wm.open_mainfile(filepath=kit.RIGS[SEX])
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    sk = next(o for o in bpy.data.objects if o.type == 'MESH')
    kit.log("measures", {k: round(m[k], 3) for k in ("waist", "hip", "crotch", "knee_z")})
    Pb = np.array([sk.matrix_world @ v.co for v in sk.data.vertices])
    sel = (Pb[:, 2] > m["hip"] - 0.05) & (Pb[:, 2] < m["hip"] + 0.05)
    sel[list(arm_vertices(sk))] = False
    cx, cy = float(Pb[sel, 0].mean()), float(Pb[sel, 1].mean())
    hull = Hull(sk, cx, cy)
    soup, info = assemble(hull, m, cx, cy, False)
    lod0 = to_object(f"SKM_skirt_{SEX}_LOD0", soup)
    BB.shade(lod0, 50)
    kit.log("LOD0 tris", kit.tri_count(lod0), "stitch edges", len(info["st"]), "hem", round(info["z_hem"], 3), "band", round(info["z_band_bot"], 3), round(info["z_band_top"], 3))
    kit.transfer_weights(sk, lod0)
    kit.limit_and_normalize(lod0)
    set_attrs(lod0, m["crotch"], info["z_hem"])
    shi, ihi = assemble(hull, m, cx, cy, True)
    high = to_object(f"skirt_{SEX}_high", shi)
    kit.only([high])
    BB.shade(high, 70)
    kit.log("high faces", len(high.data.polygons))
    files = {}
    if BAKE:
        prefix = os.path.join(OUT, f"T_skirt_{SEX}")
        files = PL.bake_maps(high, lod0, PX, prefix, stitch_edges=info["st"], extrusion=0.008, ray=0.03, ao_high=False)
        kit.log("baked", files)
        PL.hook_textures(lod0, files)
    lods = [lod0]
    for i, tgt in enumerate(LOD_TRIS):
        if tgt is not None:
            l = PL.make_lod(lod0, f"SKM_skirt_{SEX}_LOD{i}", tgt)
            lods.append(l)
    for o in lods + [high]:
        o.parent = rig
        o.matrix_parent_inverse = o.matrix_parent_inverse.__class__.Identity(4)
        if not any(md.type == 'ARMATURE' for md in o.modifiers):
            o.modifiers.new("rig", "ARMATURE").object = rig
    high.hide_viewport = True
    rep = {"sex": SEX, "px": PX, "pleats": NP, "lods": {}, "z_hem": info["z_hem"], "z_band": [info["z_band_bot"], info["z_band_top"]]}
    for i, o in enumerate(lods):
        r = kit.mesh_report(o)
        r["groups"] = sorted(g.name for g in o.vertex_groups)
        r["materials"] = [mm.name for mm in o.data.materials]
        r["uv"] = [u.name for u in o.data.uv_layers]
        r["attributes"] = [a.name for a in o.data.color_attributes]
        rep["lods"][f"LOD{i}"] = r
        kit.log(f"LOD{i}", r["tris"], "tris")
    # the pairing: opaque dark tights = the leggings mesh with this material; bare legs = the skin's own range, nothing hidden
    pair = {
        "tights": {"mesh": "leggings F (SKM_leggings_F_LODn)", "material": "MI_Tights", "colour": [0.022, 0.022, 0.025], "roughness": 0.78,
                   "opaque": True, "hem_z_m": None, "note": "ankle-tucked; the skirt hem is above the leggings' knee seam, so nothing shows between them"},
        "bare_leg": {"skin_hide_z_m": [info["z_band_bot"] - 0.004, info["z_band_top"] + 0.002], "note": "only the belly strip under the waistband is hidden; below it the skirt keeps >=5 mm from the thighs, so no clip mask is needed on the legs",
                     "hem_z_m": info["z_hem"], "skin_visible_below_m": info["z_hem"]},
    }
    json.dump(pair, open(os.path.join(OUT, "skirt_F_pairing.json"), "w"), indent=1)
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o is not high and o not in lods and o is not sk:
            bpy.data.objects.remove(o)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"skirt_{SEX}_master.blend"), compress=True)
    PL.to_centimetres(rig, lods)
    for i, o in enumerate(lods):
        PL.export_fbx(rig, [o], os.path.join(OUT, f"SKM_skirt_{SEX}_LOD{i}.fbx"))
    json.dump(rep, open(os.path.join(OUT, f"skirt_{SEX}_report.json"), "w"), indent=1)
    kit.log("DONE skirt", SEX)


if not os.environ.get("SKIRT_NO_MAIN"):
    main()
