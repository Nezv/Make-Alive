"""P041 [ZOM-07 / S047]: tattered hem/sleeve strips + ragged zombie hair meshes (Blender only, no cloth sim, no strand hair).

Run:  python tools\\night\\turn.py -- <blender.exe> -b -P tools\\P035_ZombieLook_WaveOne\\zombies\\build_zombie_tatter_hair.py -- [build|sheet|all]
      python tools\\P035_ZombieLook_WaveOne\\zombies\\build_zombie_tatter_hair.py --compose        (plain Python + Pillow: the 3x2 sheet)

Space: the zombie head/body FBX space (metres, Z up, the face looks toward -Y). Hair meshes sit on the head at identity (attach at
bone `head`). Strips are built hanging along local -Z from a ring at z=0 (axis = local Z); `place` in strips.json gives, per sex,
the socket bone, ring centre and axis measured on the zombie body (Mutable / the outfit pipeline puts the strip there).

TATTER STRIPS (4 per sex, skinned, <= 300 tris, 1 draw call, zero Chaos Cloth):
  TatterHem_Waist   torn waist edge (2 layers of rag tongues)      socket spine_01
  TatterHem_Shirt   long ragged shirt tail, back longer             socket spine_01
  TatterCuff_Sleeve torn sleeve edge                                socket lowerarm_l (mirror for _r)
  TatterHem_Trouser torn trouser-leg edge                           socket calf_l   (mirror for _r)
  Rings are open underneath and hang straight down, flaring a little: nothing wraps between the legs.
  Bones: root + 4 sector chains (front, right, back, left) x 2 bones = 9 bones. Vertex colour: R = height mask 0 (seam) -> 1 (tip)
  for WPO flutter, G = per-tongue random phase, B = grime, A = 1.  UV0: u around the ring, v down the strip.

ZOMBIE HAIR (4 styles per sex, LOD0 <= 2,400 tris, LOD1 <= 1,100, LOD2 <= 450, LOD3 = 0 tris): a patchy scalp shell with real bald
holes + tapered ribbon locks that hang with gravity and rest on the skull. LOD3 is no mesh at all: the baked scalp smudge texture
T_ZHair_<Style>_<S>_Smudge.png (RGB = matted hair colour, A = where hair is) goes in the head material at distance.
  UV0 shell: top-down planar (same mapping as the smudge texture); UV0 locks: u across, v root -> tip.
  Vertex colour: R = root(0) -> tip(1), G = per-lock random, B = grime, A = 1.  Material slots: 0 MI_ZHair_Scalp, 1 MI_ZHair_Locks.
Outputs: assets/zombies/tatter_hair/*, work/gated/zombies/zombie_hair_tatter_3x2.png + zombie_hair_tatter_report.md.
"""
import json
import math
import os
import sys
import time

import numpy as np

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:
    bpy = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUTA = os.path.join(ROOT, "assets", "zombies", "tatter_hair")
OUTG = os.path.join(ROOT, "work", "gated", "zombies")
WORK = os.path.join(OUTG, "work_tatter")
BODY = os.path.join(ROOT, "assets", "zombies", "body")
SEXES = ("F", "M")
CAPS = (2400, 1100, 450, 0)

STRIPS = {  # key: ring params. rx/ry/center are replaced by measurements of the body where noted
    "Waist":   dict(K=18, L=0.17, flare=0.20, layers=2, socket="spine_01", fit="waist", pad=0.012, seed=11),
    "Shirt":   dict(K=22, L=0.26, flare=0.16, layers=1, socket="spine_01", fit="waist", pad=0.020, seed=12, back_long=1.35),
    "Sleeve":  dict(K=9, L=0.10, flare=0.30, layers=2, socket="lowerarm_l", fit="arm", pad=0.012, seed=13),
    "Trouser": dict(K=13, L=0.15, flare=0.22, layers=2, socket="calf_l", fit="leg", pad=0.012, seed=14),
}


# ------------------------------------------------------------------------------------------------------ mesh builder
class MB:
    def __init__(self):
        self.v, self.f, self.uv, self.col, self.mat = [], [], [], [], []

    def vert(self, p, uv=(0, 0), col=(0, 0, 0, 1)):
        self.v.append(tuple(float(x) for x in p))
        self.uv.append(uv)
        self.col.append(col)
        return len(self.v) - 1

    def tri(self, a, b, c, m=0):
        self.f.append((a, b, c))
        self.mat.append(m)

    def quad(self, a, b, c, d, m=0):      # a-b-c-d counter-clockwise
        self.tri(a, b, c, m)
        self.tri(a, c, d, m)


def to_object(name, mb, mats):
    me = bpy.data.meshes.new(name)
    me.from_pydata(mb.v, [], mb.f)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    cols = []
    uvs = []
    for p in me.polygons:
        p.use_smooth = True
        p.material_index = mb.mat[p.index]
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            uvs.extend(mb.uv[vi])
            cols.extend(mb.col[vi])
    uvl.data.foreach_set("uv", uvs)
    ca.data.foreach_set("color", cols)
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.visible_shadow = True
    return ob


def flat_mat(name, rgb, rough=0.8, vcol=True, strength=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    if vcol:
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        mix.inputs[6].default_value = (*rgb, 1)
        # grime = blue channel darkens the base colour
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(at.outputs["Color"], sep.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs[3].default_value = 1.0
        mr.inputs[4].default_value = 0.45
        nt.links.new(sep.outputs["Blue"], mr.inputs[0])
        dark = nt.nodes.new("ShaderNodeMix")
        dark.data_type = "RGBA"
        dark.blend_type = "MULTIPLY"
        dark.inputs[0].default_value = 1.0
        dark.inputs[6].default_value = (*rgb, 1)
        gray = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(mr.outputs[0], gray.inputs[0])
        nt.links.new(mr.outputs[0], gray.inputs[1])
        nt.links.new(mr.outputs[0], gray.inputs[2])
        nt.links.new(gray.outputs[0], dark.inputs[7])
        nt.links.new(dark.outputs[2], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*rgb, 1)
    m.use_backface_culling = False
    return m


# ------------------------------------------------------------------------------------------------------ body access
def body_arrays(sex):
    z = np.load(os.path.join(BODY, f"ZombieBody_{sex}.npz"), allow_pickle=True)
    names = [str(n) for n in z["bone_names"]]
    heads = {n: h.astype(float) for n, h in zip(names, z["heads"])}
    return (z["rest"] + z["gaunt"]).astype(float), heads


def ring_fit(P, point, axis, tol=0.014, side=None, rmax=0.16):
    """Section of the body mesh around `axis` at `point`: (centre offset in the plane, radius) from the nearby verts."""
    axis = axis / np.linalg.norm(axis)
    d = P - point
    along = d @ axis
    perp = d - np.outer(along, axis)
    pd = np.linalg.norm(perp, axis=1)
    m = (abs(along) < tol) & (pd < rmax)
    if side is not None:
        m &= P[:, 0] * side > 0.02
    return perp[m], pd[m]


def measure(sex):
    P, H = body_arrays(sex)
    out = {}
    zw = 1.0 if sex == "F" else 1.04
    m = (abs(P[:, 2] - zw) < 0.012) & (abs(P[:, 0]) < 0.2)
    xs, ys = P[m, 0], P[m, 1]
    out["waist"] = dict(z=zw, cx=0.0, cy=float((ys.max() + ys.min()) / 2), rx=float((xs.max() - xs.min()) / 2), ry=float((ys.max() - ys.min()) / 2))
    a0, a1 = H["lowerarm_l"], H["hand_l"]
    p = a0 + 0.55 * (a1 - a0)
    ax = a1 - a0
    perp, pd = ring_fit(P, p, ax, tol=0.012, rmax=0.09, side=1)
    out["arm"] = dict(point=p.tolist(), axis=(ax / np.linalg.norm(ax)).tolist(), r=float(np.percentile(pd, 92)))
    c0, c1 = H["calf_l"], H["foot_l"]
    p = c0 + 0.68 * (c1 - c0)
    ax = c1 - c0
    perp, pd = ring_fit(P, p, ax, tol=0.012, rmax=0.13, side=1)
    out["leg"] = dict(point=p.tolist(), axis=(ax / np.linalg.norm(ax)).tolist(), r=float(np.percentile(pd, 92)))
    return out, H


# ------------------------------------------------------------------------------------------------------ tatter strips
def sector_weights(a):
    w = np.array([max(0.0, math.cos(a - s)) ** 2 for s in (-math.pi / 2, 0.0, math.pi / 2, math.pi)])  # front(-Y), right(+X), back, left
    return w / w.sum()


def build_strip(key, ring, sex):
    """ring: dict(rx, ry, cy). Returns (MeshBuilder, info)."""
    sp = STRIPS[key]
    rng = np.random.default_rng(sp["seed"] * 7 + (0 if sex == "F" else 3))
    mb = MB()
    L0 = sp["L"] * (1.0 if sex == "F" else 1.06)
    rows_z = (0.0, 0.42, 0.78, 1.0)
    rows_w = (1.0, 0.90, 0.58)
    band = 0.012

    def pt(a, f, z, rr=0.0):
        return (ring["cx"] + (ring["rx"] + rr) * f * math.cos(a), ring["cy"] + (ring["ry"] + rr) * f * math.sin(a), z)

    def vc(h, ph, gr):
        return (h, ph, gr, 1.0)

    for layer in range(sp["layers"]):
        K = sp["K"]
        rr = 0.011 * layer
        phase = layer * (math.pi / K)
        lenmul = 1.0 if layer == 0 else 0.62
        # continuous seam band (the torn waist edge itself)
        top, low = [], []
        for i in range(K):
            a = phase + 2 * math.pi * i / K
            top.append(mb.vert(pt(a, 1.0, 0.0, rr), (i / K, 0.0), vc(0.0, 0.0, 0.1)))
            low.append(mb.vert(pt(a, 1.02, -band, rr), (i / K, 0.05), vc(0.04, 0.0, 0.15)))
        for i in range(K):
            j = (i + 1) % K
            mb.quad(top[i], low[i], low[j], top[j])
        for i in range(K):
            a_c = phase + 2 * math.pi * (i + 0.5) / K
            span = 2 * math.pi / K
            ph = float(rng.random())
            # tongue length: a few long rags, many short stubs
            u = rng.random()
            Lk = L0 * lenmul * (0.30 + 0.85 * u ** 1.4)
            if key == "Shirt":
                back = max(0.0, math.sin(a_c))
                Lk *= 1.0 + (sp["back_long"] - 1.0) * back
            wfrac = 0.52 + 0.40 * rng.random()
            hw = 0.5 * span * wfrac
            jit = (rng.random() - 0.5) * 0.35 * span
            sway = (rng.random() - 0.5) * 0.5 * span
            fl = sp["flare"] * (0.8 + 0.5 * rng.random())
            grime = 0.25 + 0.5 * rng.random()
            vs = []
            for r in range(3):
                zf = rows_z[r]
                fr = 1.0 + fl * (zf ** 1.1)
                w = hw * rows_w[r] * (0.85 + 0.3 * rng.random())
                zz = -band - (Lk - band) * zf if r else -band
                ac = a_c + jit * zf + sway * zf * zf
                vs.append((mb.vert(pt(ac - w, fr, zz, rr), (i / K, zf * 0.9), vc(zf, ph, grime * (0.4 + zf))),
                           mb.vert(pt(ac + w, fr, zz, rr), ((i + 1) / K, zf * 0.9), vc(zf, ph, grime * (0.4 + zf)))))
            fr = 1.0 + fl * 1.15
            ac = a_c + jit + sway + (rng.random() - 0.5) * 0.4 * span
            tip = mb.vert(pt(ac, fr, -Lk, rr), ((i + 0.5) / K, 1.0), vc(1.0, ph, 0.9))
            (a0, b0), (a1, b1), (a2, b2) = vs
            # winding: normal points outward from the ring (counter-clockwise seen from outside)
            mb.quad(a0, a1, b1, b0)
            mb.quad(a1, a2, b2, b1)
            mb.tri(a2, tip, b2)
    return mb


def skin_strip(ob, ring_cy, rx, ry, cx, L):
    """Armature + weights: root + 4 sector chains x 2 bones."""
    arm_d = bpy.data.armatures.new(ob.name + "_arm")
    arm = bpy.data.objects.new("Armature_" + ob.name, arm_d)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_d.edit_bones
    root = eb.new("root")
    root.head = (cx, ring_cy, 0.0)
    root.tail = (cx, ring_cy, -0.03)
    names = ["root"]
    for si, s in enumerate(("front", "right", "back", "left")):
        a = (-math.pi / 2, 0.0, math.pi / 2, math.pi)[si]
        x, y = cx + rx * math.cos(a), ring_cy + ry * math.sin(a)
        ba = eb.new(f"hem_{s}_a")
        ba.head = (x, y, -0.01)
        ba.tail = (x, y, -L * 0.42)
        ba.parent = root
        bb = eb.new(f"hem_{s}_b")
        bb.head = ba.tail
        bb.tail = (x, y, -L * 1.0)
        bb.parent = ba
        bb.use_connect = True
        names += [ba.name, bb.name]
    bpy.ops.object.mode_set(mode="OBJECT")
    for n in names:
        ob.vertex_groups.new(name=n)
    me = ob.data
    for v in me.vertices:
        x, y, z = v.co
        h = min(1.0, max(0.0, -z / L))
        a = math.atan2((y - ring_cy) / max(ry, 1e-4), (x - cx) / max(rx, 1e-4))
        ws = sector_weights(a)
        wroot = min(1.0, max(0.0, 1.0 - h / 0.22))
        rest = 1.0 - wroot
        bs = min(1.0, max(0.0, (h - 0.35) / 0.4))
        bs = bs * bs * (3 - 2 * bs)
        ob.vertex_groups["root"].add([v.index], wroot, "REPLACE")
        for si, s in enumerate(("front", "right", "back", "left")):
            wa = rest * (1 - bs) * ws[si]
            wb = rest * bs * ws[si]
            if wa > 1e-4:
                ob.vertex_groups[f"hem_{s}_a"].add([v.index], wa, "REPLACE")
            if wb > 1e-4:
                ob.vertex_groups[f"hem_{s}_b"].add([v.index], wb, "REPLACE")
    ob.parent = arm
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = arm
    return arm


def export_fbx(objs, path):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH", "ARMATURE"}, add_leaf_bones=False,
                             use_mesh_modifiers=False, mesh_smooth_type="EDGE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE",
                             colors_type="LINEAR")


# ------------------------------------------------------------------------------------------------------ hair
def head_probe(sex):
    """Imports the zombie head; returns the object and the skull model (centre, radial envelope function)."""
    bpy.ops.import_scene.fbx(filepath=os.path.join(BODY, f"ZombieBody_{sex}_Head.fbx"))
    me = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    V = np.array([(me.matrix_world @ v.co)[:] for v in me.data.vertices])
    top = V[:, 2].max()
    C = np.array([0.0, float(V[V[:, 2] > top - 0.2][:, 1].mean()) + 0.004, top - 0.098])
    d = V - C
    r = np.linalg.norm(d, axis=1)
    az = np.arctan2(d[:, 1], d[:, 0])
    el = np.arcsin(np.clip(d[:, 2] / r, -1, 1))
    NA, NE = 48, 22
    E = np.zeros((NA, NE))
    ai = ((az + math.pi) / (2 * math.pi) * NA).astype(int) % NA
    ei = np.clip(((el + math.radians(45)) / math.radians(135) * NE).astype(int), 0, NE - 1)
    for a, e, rr in zip(ai, ei, r):
        if rr > E[a, e]:
            E[a, e] = rr
    # fill empty bins from neighbours, smooth the maxima so tiny spikes (ear rims, lashes) do not push the hair
    for _ in range(4):
        for a in range(NA):
            for e in range(NE):
                if E[a, e] == 0:
                    nb = [E[(a + da) % NA, min(NE - 1, max(0, e + de))] for da in (-1, 0, 1) for de in (-1, 0, 1)]
                    nb = [x for x in nb if x > 0]
                    if nb:
                        E[a, e] = np.mean(nb)
    S = E.copy()
    for a in range(NA):
        for e in range(NE):
            nb = [E[(a + da) % NA, min(NE - 1, max(0, e + de))] for da in (-1, 0, 1) for de in (-1, 0, 1)]
            S[a, e] = 0.5 * E[a, e] + 0.5 * np.mean(nb)

    def env(azv, elv):
        fa = ((azv + math.pi) / (2 * math.pi) * NA - 0.5) % NA
        fe = min(NE - 1.001, max(0.0, (elv + math.radians(45)) / math.radians(135) * NE - 0.5))
        a0 = int(fa)
        e0 = int(fe)
        ta, te = fa - a0, fe - e0
        a1 = (a0 + 1) % NA
        return (S[a0, e0] * (1 - ta) * (1 - te) + S[a1, e0] * ta * (1 - te) + S[a0, e0 + 1] * (1 - ta) * te + S[a1, e0 + 1] * ta * te)
    return me, C, env, top


STYLES = ["Patchy", "Matted", "Cropped", "Wisps"]


def bald_field_fn(style, sex):
    rng = np.random.default_rng({"Patchy": 5, "Matted": 6, "Cropped": 7, "Wisps": 8}[style] * 13 + (0 if sex == "F" else 4))
    nb = {"Patchy": 6, "Matted": 3, "Cropped": 3, "Wisps": 7}[style]
    amp = {"Patchy": 0.85, "Matted": 0.7, "Cropped": 0.8, "Wisps": 0.8}[style]
    base = {"Patchy": 0.16, "Matted": 0.05, "Cropped": 0.0, "Wisps": 0.28}[style]
    cen = rng.uniform(-0.75, 0.75, (nb, 2))
    sz = rng.uniform(0.22, 0.45, nb)
    ph = rng.uniform(0, 6.28, (4, 3))
    k = rng.uniform(2.5, 6.0, (4, 2))

    def f(x, y):          # x, y normalised -1..1 (top-down); 0 = hair, 1 = bald
        b = np.zeros_like(x) + base
        for (cx, cy), s in zip(cen, sz):
            b = b + amp * 0.7 * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * s * s))
        n = sum(np.sin(k[i, 0] * x + k[i, 1] * y + ph[i, 0]) for i in range(4)) / 4.0
        return np.clip(b + 0.22 * n, 0, 1)
    return f


def hair_style_params(style, sex):
    long_m = 1.35 if sex == "F" else 1.0
    return {
        "Patchy": dict(shell=(26, 7), locks=120, S=7, L=(0.05, 0.13), W=(0.010, 0.016), stray=16, strayL=(0.16, 0.26), strayW=(0.005, 0.008),
                       lift=0.2, clump=1, lean=0.0, thr=0.5),
        "Matted": dict(shell=(28, 7), locks=105, S=8, L=(0.13 * long_m, 0.26 * long_m), W=(0.014, 0.024), stray=0, strayL=(0, 0), strayW=(0, 0),
                       lift=0.1, clump=3, lean=0.0, thr=0.55),
        "Cropped": dict(shell=(30, 8), locks=230, S=4, L=(0.018, 0.05), W=(0.009, 0.015), stray=0, strayL=(0, 0), strayW=(0, 0),
                        lift=0.75, clump=1, lean=0.0, thr=0.5),
        "Wisps": dict(shell=(22, 6), locks=34, S=8, L=(0.12 * long_m, 0.20 * long_m), W=(0.008, 0.012), stray=26, strayL=(0.20 * long_m, 0.34 * long_m),
                      strayW=(0.004, 0.007), lift=0.12, clump=1, lean=0.8, thr=0.5),
    }[style]


def build_hair(sex, style, head, lod, scale=1.0):
    """lod 0..2: (MeshBuilder, tris). Same seeds at every LOD; lower LODs thin out the locks and coarsen the shell."""
    me, C, env, top = head
    P = dict(hair_style_params(style, sex))
    P["locks"] = max(2, int(P["locks"] * scale))
    P["stray"] = int(P["stray"] * scale)
    rng = np.random.default_rng({"Patchy": 21, "Matted": 22, "Cropped": 23, "Wisps": 24}[style] * 31 + (0 if sex == "F" else 9))
    field = bald_field_fn(style, sex)
    R = 0.125 if sex == "F" else 0.14
    mb = MB()
    na, ne = P["shell"]
    shell_scale = (1.0, 0.72, 0.46)[lod]
    na = max(10, int(na * shell_scale))
    ne = max(3, int(round(ne * (1.0, 0.8, 0.55)[lod])))

    def el0(az):
        return math.radians(22.0 - 16.0 * math.sin(az))

    def surf(az, el, off=0.004):
        r = env(az, el) + off
        return C + r * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])

    def tex(p):
        return (0.5 + (p[0] - C[0]) / (2 * R), 0.5 + (p[1] - C[1]) / (2 * R))
    grid = {}
    for i in range(na):
        az = -math.pi + 2 * math.pi * i / na
        for j in range(ne):
            el = el0(az) + (math.pi / 2 - el0(az)) * j / ne
            p = surf(az, el, 0.004 + 0.003 * float(rng.random()))
            grid[i, j] = p
    pole = surf(0, math.pi / 2, 0.006)
    # bald holes: remove the cell where the patch field says bald (+ a ragged edge)
    rows_hairy = {}

    def cell_hair(i, j):
        i2 = (i + 1) % na
        pc = (grid[i, j] + grid[i2, j] + (grid[i, j + 1] if j + 1 < ne else pole) + (grid[i2, j + 1] if j + 1 < ne else pole)) / 4
        x, y = (pc[0] - C[0]) / R, (pc[1] - C[1]) / R
        bv = float(field(np.array([x]), np.array([y]))[0])
        return bv + 0.12 * (rng.random() - 0.5) < P["thr"]
    keep = {(i, j): cell_hair(i, j) for i in range(na) for j in range(ne)}
    vid = {}

    def gv(key):
        if key not in vid:
            p = pole if key == "pole" else grid[key]
            u, v = tex(p)
            vid[key] = mb.vert(p, (u, v), (0.0, float(rng.random()), 0.35 + 0.3 * float(rng.random()), 1.0))
        return vid[key]
    for i in range(na):
        i2 = (i + 1) % na
        for j in range(ne):
            if not keep[i, j]:
                continue
            if j + 1 < ne:
                a, b, c, d = gv((i, j)), gv((i2, j)), gv((i2, j + 1)), gv((i, j + 1))
                mb.quad(a, b, c, d, 0)
            else:
                mb.tri(gv((i, j)), gv((i2, j)), gv("pole"), 0)
    shell_tris = len(mb.f)

    # --- locks: roots on kept cells, lean vector for Wisps
    keep_cells = [k for k, v in keep.items() if v] or [k for k in keep if k[1] < ne // 2]   # a bald shell still grows stray wisps

    def lock(root_az, root_el, L, W, S, grime, lean, lift, ph):
        pos = surf(root_az, root_el, 0.003)
        out = pos - C
        out /= np.linalg.norm(out)
        vel = out * (0.35 + lift) + np.array([0, 0, -1.0]) * (0.65 - lift * 0.5) + np.array([lean * 0.5, lean * 0.15, 0.0])
        vel /= np.linalg.norm(vel)
        step = L / (S - 1)
        pts = [pos.copy()]
        for s in range(S - 1):
            vel = vel + np.array([0, 0, -0.55]) * (0.4 + 0.6 * (s / S)) + (rng.random(3) - 0.5) * 0.45
            vel[0] += lean * 0.18
            vel /= np.linalg.norm(vel)
            q = pts[-1] + vel * step
            dq = q - C
            r = np.linalg.norm(dq)
            azq = math.atan2(dq[1], dq[0])
            elq = math.asin(max(-1, min(1, dq[2] / r)))
            rmin = env(azq, max(elq, math.radians(-40))) + 0.004 + 0.002 * s
            if r < rmin and elq > math.radians(-40):
                q = C + dq / r * rmin
            if q[2] < top - 0.22:      # below the head: stay clear of the neck / shoulders
                zn = top - 0.22
                nx, ny = q[0], q[1] - (C[1] - 0.01)
                rr = math.hypot(nx, ny)
                rneed = 0.060 + (zn - q[2]) * 1.1
                if rr < rneed:
                    k = rneed / max(rr, 1e-5)
                    q[0], q[1] = nx * k, ny * k + (C[1] - 0.01)
            pts.append(q)
        rad = [np.array(p) - C for p in pts]
        rad = [r / np.linalg.norm(r) for r in rad]
        ids = []
        tw0 = (rng.random() - 0.5) * 1.2
        for s, p in enumerate(pts):
            t = s / (S - 1)
            T = (pts[min(s + 1, S - 1)] - pts[max(s - 1, 0)])
            T /= np.linalg.norm(T) + 1e-9
            bn = np.cross(T, rad[s])
            bn /= np.linalg.norm(bn) + 1e-9
            tw = tw0 + 0.9 * math.sin(3.0 * t + ph)
            wd = bn * math.cos(tw) + rad[s] * math.sin(tw)
            w = W * (1.0 - 0.82 * t ** 1.3) * (0.9 + 0.2 * math.sin(7 * t + ph * 3))
            col = (t, ph / 6.28, min(1.0, grime + 0.4 * t), 1.0)
            if s == S - 1:
                ids.append((mb.vert(p, (0.5, 1.0), col),))
            else:
                ids.append((mb.vert(p - wd * w * 0.5, (0.0, t), col), mb.vert(p + wd * w * 0.5, (1.0, t), col)))
        for s in range(S - 1):
            if s == S - 2:
                (a, b), (c,) = ids[s], ids[s + 1]
                mb.tri(a, b, c, 1)
            else:
                (a, b), (c, d) = ids[s], ids[s + 1]
                mb.quad(a, b, d, c, 1)

    nl = max(6, int(P["locks"] * (1.0, 0.55, 0.3)[lod]))
    S = max(3, P["S"] - (0, 2, 4)[lod]) if P["S"] > 4 else max(3, P["S"] - (0, 1, 2)[lod])
    order = rng.permutation(len(keep_cells))
    clumps = P["clump"]
    made = 0
    for idx in order:
        if made >= nl:
            break
        i, j = keep_cells[idx]
        az = -math.pi + 2 * math.pi * (i + rng.random()) / na
        el = el0(az) + (math.pi / 2 - el0(az)) * (j + rng.random()) / ne
        if style == "Wisps":      # all hair comes from the sides and the back: drapes across
            pass
        Lc = rng.uniform(*P["L"]) * (0.85 if lod else 1.0)
        for k in range(clumps):
            if made >= nl:
                break
            lock(az + 0.05 * (k - 1) * (rng.random() + 0.5), el + 0.03 * (k - 1) * rng.random(), Lc * (0.75 + 0.5 * rng.random()),
                 rng.uniform(*P["W"]), S, 0.25 + 0.5 * rng.random(), P["lean"] * (rng.random() * 0.6 + 0.7), P["lift"], float(rng.random() * 6.28))
            made += 1
    if P["stray"]:
        for k in range(max(3, int(P["stray"] * (1.0, 0.5, 0.25)[lod]))):
            if not keep_cells:
                break
            i, j = keep_cells[int(rng.integers(len(keep_cells)))]
            az = -math.pi + 2 * math.pi * (i + rng.random()) / na
            el = el0(az) + (math.pi / 2 - el0(az)) * (j + rng.random()) / ne
            lock(az, el, rng.uniform(*P["strayL"]), rng.uniform(*P["strayW"]), max(4, S), 0.4, P["lean"] * (0.6 + 0.8 * rng.random()), P["lift"] * 0.5,
                 float(rng.random() * 6.28))
    # budget: drop the thinnest/last locks until the cap holds is handled by the caller via nl scaling
    return mb, shell_tris, field, R


def write_smudge(sex, style, field, R, size=256):
    ys, xs = np.mgrid[0:size, 0:size]
    x = (xs + 0.5) / size * 2 - 1
    y = (ys + 0.5) / size * 2 - 1
    # mapping: u = 0.5 + dx/(2R) -> x = dx/R in -1..1; image row v up
    b = field(x, y)
    alpha = 1.0 - np.clip((b - 0.35) / 0.3, 0, 1)
    rng = np.random.default_rng(3 + (0 if sex == "F" else 1))
    n = np.zeros((size, size))
    for k in (4, 9, 21):
        g = rng.random((k, k))
        up = np.kron(g, np.ones((size // k + 1, size // k + 1)))[:size, :size]
        n += up / 3
    n = np.clip(n, 0, 1)
    base = np.array({"Patchy": (0.20, 0.17, 0.14), "Matted": (0.12, 0.11, 0.10), "Cropped": (0.16, 0.14, 0.12), "Wisps": (0.30, 0.28, 0.25)}[style])
    rgb = base[None, None, :] * (0.55 + 0.9 * n[..., None])
    img = bpy.data.images.new(f"T_ZHair_{style}_{sex}_Smudge", size, size, alpha=True)
    px = np.dstack([rgb, alpha])
    img.pixels.foreach_set(px.ravel().astype(np.float32))
    path = os.path.join(OUTA, f"T_ZHair_{style}_{sex}_Smudge.png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


# ------------------------------------------------------------------------------------------------------ looking
def studio(res):
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.045, 0.045, 0.05, 1)
    bg.inputs[1].default_value = 1.0


def shoot(path, target, az, el, dist, lens=70):
    sc = bpy.context.scene
    target = Vector(target)
    d = Vector((math.cos(math.radians(el)) * math.cos(math.radians(az)), math.cos(math.radians(el)) * math.sin(math.radians(az)), math.sin(math.radians(el))))
    eye = target + d * dist
    cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if cam.name not in bpy.context.collection.objects:
        bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.01, 20
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
    for nm, off, en, sz in (("key", right * -0.45 + up * 0.55 + d * 0.15, 40, 0.35), ("fill", right * 0.6 + up * 0.1 + d * 0.1, 14, 0.5),
                            ("rim", right * 0.1 + up * 0.5 - d * 0.5, 34, 0.3)):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = en * (dist / 0.35) ** 2 * 0.2
        ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = target + off * (dist / 0.35)
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    for attempt in range(6):
        try:
            bpy.ops.render.render(write_still=True)
            break
        except RuntimeError:
            if attempt == 5:
                raise
            time.sleep(1.5)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_all_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


# ------------------------------------------------------------------------------------------------------ main passes
def run_hair(sex, mode):
    clear_scene()
    head = head_probe(sex)
    me, C, env, top = head
    skin = flat_mat("zskin", (0.52, 0.45, 0.40), 0.6, vcol=False)
    set_all_mat(me, skin)
    for o in bpy.context.scene.objects:
        if o.type == "ARMATURE":
            o.hide_render = True
    scalp = flat_mat("MI_ZHair_Scalp", (0.17, 0.15, 0.13), 0.75)
    locks = flat_mat("MI_ZHair_Locks", (0.20, 0.17, 0.14), 0.55)
    info = {}
    os.makedirs(WORK, exist_ok=True)
    studio((520, 520))
    hair_objs = {}
    for style in STYLES:
        for lod in range(3):
            mb = None
            # budget: shrink the lock count until the LOD cap holds (the shell stays)
            scale = 1.0
            for _ in range(12):
                mb, shell_tris, field, R = build_hair(sex, style, head, lod, scale)
                if len(mb.f) <= CAPS[lod]:
                    break
                scale *= 0.9
            name = f"SM_ZHair_{style}_{sex}_LOD{lod}"
            ob = to_object(name, mb, [scalp, locks])
            info[f"{style}/{lod}"] = len(mb.f)
            if lod == 0:
                info[f"{style}/shell"] = shell_tris
            if mode in ("build", "all"):
                export_fbx([ob], os.path.join(OUTA, name + ".fbx"))
            if lod == 0:
                hair_objs[style] = ob
            elif lod == 1 and style == "Matted":
                hair_objs["Matted_LOD1"] = ob
            elif lod == 2 and style == "Matted":
                hair_objs["Matted_LOD2"] = ob
            if not (lod == 0 or (style == "Matted" and lod <= 2)):
                bpy.data.objects.remove(ob)
        if mode in ("build", "all"):
            write_smudge(sex, style, field, R)
    if mode in ("sheet", "all"):
        for o in hair_objs.values():
            o.hide_render = True
        tz = top - 0.07
        T = (0.0, C[1] - 0.005, tz)
        for style in STYLES:
            o = hair_objs[style]
            o.hide_render = False
            for tag, az, el in (("q", -55, 12), ("b", 90, 10), ("s", 0, 6), ("t", -100, 52)):
                shoot(os.path.join(WORK, f"hair_{sex}_{style}_{tag}.png"), T, az, el, 0.62, lens=70)
            o.hide_render = True
        for lod, key in ((0, "Matted"), (1, "Matted_LOD1"), (2, "Matted_LOD2")):
            o = hair_objs[key]
            o.hide_render = False
            shoot(os.path.join(WORK, f"hairlod_{sex}_{lod}.png"), T, -55, 12, 0.62, lens=70)
            o.hide_render = True
    return info


def run_strips(sex, mode):
    clear_scene()
    meas, H = measure(sex)
    w = meas["waist"]
    rings = {
        "Waist": dict(cx=0.0, cy=w["cy"], rx=w["rx"] + STRIPS["Waist"]["pad"], ry=w["ry"] + STRIPS["Waist"]["pad"]),
        "Shirt": dict(cx=0.0, cy=w["cy"], rx=w["rx"] + STRIPS["Shirt"]["pad"], ry=w["ry"] + STRIPS["Shirt"]["pad"]),
        "Sleeve": dict(cx=0.0, cy=0.0, rx=meas["arm"]["r"] + STRIPS["Sleeve"]["pad"], ry=meas["arm"]["r"] + STRIPS["Sleeve"]["pad"]),
        "Trouser": dict(cx=0.0, cy=0.0, rx=meas["leg"]["r"] + STRIPS["Trouser"]["pad"], ry=meas["leg"]["r"] + STRIPS["Trouser"]["pad"]),
    }
    mat = flat_mat("MI_ZTatter_Cloth", (0.33, 0.30, 0.25), 0.9)
    mat.use_backface_culling = False
    objs, info, place = {}, {}, {}
    for key in STRIPS:
        mb = build_strip(key, rings[key], sex)
        name = f"SK_TatterStrip_{key}_{sex}"
        ob = to_object(name, mb, [mat])
        arm = skin_strip(ob, rings[key]["cy"], rings[key]["rx"], rings[key]["ry"], rings[key]["cx"], STRIPS[key]["L"])
        info[key] = len(mb.f)
        assert len(mb.f) <= 300, (key, len(mb.f))
        objs[key] = (ob, arm)
        pl = dict(socket=STRIPS[key]["socket"], rx=rings[key]["rx"], ry=rings[key]["ry"], cy=rings[key]["cy"], L=STRIPS[key]["L"], tris=len(mb.f))
        if key in ("Waist", "Shirt"):
            pl.update(point=[0.0, w["cy"], w["z"]], axis=[0, 0, -1])
        elif key == "Sleeve":
            pl.update(point=meas["arm"]["point"], axis=meas["arm"]["axis"])
        else:
            pl.update(point=meas["leg"]["point"], axis=meas["leg"]["axis"])
        place[key] = pl
        if mode in ("build", "all"):
            export_fbx([arm, ob], os.path.join(OUTA, name + ".fbx"))
    if mode in ("sheet", "all"):
        studio((520, 520))
        # close-ups: one strip at a time over a grey ring-sized dummy
        for key, (ob, arm) in objs.items():
            for k2, (o2, a2) in objs.items():
                o2.hide_render = k2 != key
            r = rings[key]
            Lk = STRIPS[key]["L"]
            tgt = (r["cx"], r["cy"], -Lk * 0.45)
            for tag, az, el in (("q", -50, 18), ("s", 0, 8)):
                shoot(os.path.join(WORK, f"strip_{sex}_{key}_{tag}.png"), tgt, az, el, max(0.6, Lk * 2.8 + r["rx"] * 2), lens=70)
        for o2, a2 in objs.values():
            o2.hide_render = False
        # in context on the zombie body
        bpy.ops.import_scene.fbx(filepath=os.path.join(BODY, f"ZombieBody_{sex}_Body.fbx"))
        skin = flat_mat("zskin", (0.50, 0.44, 0.39), 0.6, vcol=False)
        for o in bpy.context.scene.objects:
            if o.type == "MESH" and o.name not in [x[0].name for x in objs.values()]:
                set_all_mat(o, skin)
            if o.type == "ARMATURE" and o.name.startswith("root"):
                o.hide_render = True
        for key, (ob, arm) in objs.items():
            pl = place[key]
            ax = Vector(pl["axis"]).normalized()
            q = (-Vector((0, 0, 1))).rotation_difference(ax)
            Mx = Matrix.Translation(Vector(pl["point"])) @ q.to_matrix().to_4x4()
            arm.matrix_world = Mx
            # a left strip for the right limb too
            if key in ("Sleeve", "Trouser"):
                m = bpy.data.objects.new(ob.name + "_R", ob.data)
                bpy.context.collection.objects.link(m)
                a2 = arm.copy()
                bpy.context.collection.objects.link(a2)
                m.parent = a2
                m.modifiers.new("Armature", "ARMATURE").object = a2
                p = Vector(pl["point"])
                ax2 = Vector((-ax.x, ax.y, ax.z))
                q2 = (-Vector((0, 0, 1))).rotation_difference(ax2)
                a2.matrix_world = Matrix.Translation(Vector((-p.x, p.y, p.z))) @ q2.to_matrix().to_4x4()
        # shirt tail hangs from the waist; show it in a second render with the waist layer hidden
        W = meas["waist"]
        zc = 0.9 if sex == "F" else 0.95
        studio((520, 520))
        objs["Shirt"][0].hide_render = False
        for tag, az, el, dist, tz in (("front", -62, 8, 3.4, 0.82), ("back", 125, 8, 3.4, 0.82), ("side", 0, 4, 3.4, 0.82)):
            for k in ("Waist", "Shirt"):
                objs[k][0].hide_render = False
            shoot(os.path.join(WORK, f"ctx_{sex}_{tag}_all.png"), (0, -0.02, tz), az, el, dist, lens=60)
        objs["Shirt"][0].hide_render = True
        for tag, az, el in (("front", -62, 8), ("side", 0, 4)):
            shoot(os.path.join(WORK, f"ctx_{sex}_{tag}_waist.png"), (0, -0.02, 0.85), az, el, 2.6, lens=60)
    return info, place


def build_main(mode):
    os.makedirs(OUTA, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    data = {"strips": {}, "hair": {}, "place": {}}
    for sex in SEXES:
        si, pl = run_strips(sex, mode)
        data["strips"][sex] = si
        data["place"][sex] = pl
        data["hair"][sex] = run_hair(sex, mode)
    with open(os.path.join(WORK, "data.json"), "w") as fh:
        json.dump(data, fh, indent=1)
    if mode in ("build", "all"):
        with open(os.path.join(OUTA, "strips.json"), "w") as fh:
            json.dump({"place": data["place"], "tris": data["strips"], "hair_tris": data["hair"], "lod_caps": CAPS,
                       "hair_lod3": "0 tris: bake T_ZHair_<Style>_<S>_Smudge.png into the head material"}, fh, indent=1)
    print("DONE", mode, json.dumps(data["strips"]), json.dumps(data["hair"]))


# ------------------------------------------------------------------------------------------------------ sheet (plain Python)
def compose():
    from PIL import Image, ImageDraw, ImageFont

    def font(sz, bold=False):
        for f in (("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"), "C:/Windows/Fonts/arial.ttf"):
            if os.path.exists(f):
                return ImageFont.truetype(f, sz)
        return ImageFont.load_default()
    data = json.load(open(os.path.join(WORK, "data.json")))
    PW, TOP = 800, 56
    sheet = Image.new("RGB", (PW * 3, (PW + TOP) * 2 + 40), (14, 14, 17))
    dr = ImageDraw.Draw(sheet)
    dr.text((18, 8), "P041 · ragged zombie hair (4 styles per sex, LOD0 <= 2,400 tris) + bone-driven tattered hem strips (<= 300 tris, no cloth sim)", fill=(210, 214, 222), font=font(20, True))

    def tile(path, size):
        return Image.open(path).convert("RGB").resize(size, Image.LANCZOS)

    def panel(i):
        col, row = i % 3, i // 3
        return col * PW, 40 + row * (PW + TOP)

    def head(i, title, sub):
        ox, oy = panel(i)
        dr.text((ox + 14, oy + 8), title, fill=(235, 238, 245), font=font(24, True))
        dr.text((ox + 14, oy + 34), sub, fill=(150, 156, 168), font=font(14))
        return ox, oy + TOP
    # 1, 2: four hair styles, 3/4 view + top view
    for i, sex in enumerate(SEXES):
        ox, oy = head(i, f"{'Female' if sex == 'F' else 'Male'} · Patchy / Matted / Cropped / Wisps",
                      "LOD0 " + " · ".join(f"{s} {data['hair'][sex][s + '/0']}" for s in STYLES) + " tris")
        for k, s in enumerate(STYLES):
            im = tile(os.path.join(WORK, f"hair_{sex}_{s}_q.png"), (400, 400))
            sheet.paste(im, (ox + (k % 2) * 400, oy + (k // 2) * 400))
            dr.text((ox + (k % 2) * 400 + 8, oy + (k // 2) * 400 + 6), s, fill=(255, 235, 150), font=font(16, True))
    # 3: reference + backs + LOD ladder
    ox, oy = head(2, "Reference · back views · LOD ladder (Matted F)", "LOD3 = 0 tris: baked scalp smudge texture on the head material")
    ref = Image.open(os.path.join(ROOT, "library", "references", "ref_body_zombie.jpg")).convert("RGB")
    ref = ref.resize((int(ref.width * 380 / ref.height), 380), Image.LANCZOS)
    sheet.paste(ref, (ox + 4, oy))
    for k, s in enumerate(("Matted", "Wisps")):
        sheet.paste(tile(os.path.join(WORK, f"hair_F_{s}_b.png"), (190, 190)), (ox + 4 + ref.width + 6 + (k % 2) * 196, oy + (k // 2) * 190))
    for k, s in enumerate(("Patchy", "Cropped")):
        sheet.paste(tile(os.path.join(WORK, f"hair_F_{s}_t.png"), (190, 190)), (ox + 4 + ref.width + 6 + (k % 2) * 196, oy + 190))
    for lod in range(3):
        im = tile(os.path.join(WORK, f"hairlod_F_{lod}.png"), (262, 262))
        sheet.paste(im, (ox + 4 + lod * 264, oy + 392))
        dr.text((ox + 10 + lod * 264, oy + 396), f"LOD{lod} · {data['hair']['F']['Matted/' + str(lod)]} tris", fill=(255, 235, 150), font=font(15, True))
    t = ["tris (F / M)   LOD0   LOD1   LOD2   LOD3"]
    for s in STYLES:
        t.append(f"{s:8s}  " + "  ".join(f"{data['hair']['F'][s + '/' + str(l)]}/{data['hair']['M'][s + '/' + str(l)]}" for l in range(3)) + "  0")
    for k, line in enumerate(t):
        dr.text((ox + 10, oy + 664 + k * 22), line, fill=(215, 220, 230), font=font(15, k == 0))
    # 4: strips in context (F): all-around 3 views
    ox, oy = head(3, "Tatter strips on the gaunt body (F)", "waist + shirt tail + sleeve + trouser rings hang free, open underneath · side view shows nothing between the legs")
    for k, tg in enumerate(("front", "back", "side")):
        im = tile(os.path.join(WORK, f"ctx_F_{tg}_all.png"), (400, 400))
        sheet.paste(im, (ox + (k % 2) * 400, oy + (k // 2) * 400))
        dr.text((ox + (k % 2) * 400 + 8, oy + (k // 2) * 400 + 6), tg, fill=(255, 235, 150), font=font(16, True))
    im = tile(os.path.join(WORK, "ctx_M_front_all.png"), (400, 400))
    sheet.paste(im, (ox + 400, oy + 400))
    dr.text((ox + 408, oy + 406), "male front", fill=(255, 235, 150), font=font(16, True))
    # 5: strip close-ups
    ox, oy = head(4, "The four strips (F)", " · ".join(f"{k} {data['strips']['F'][k]} tris" for k in STRIPS) + " · F / M mirrored per limb")
    for k, key in enumerate(STRIPS):
        im = tile(os.path.join(WORK, f"strip_F_{key}_q.png"), (400, 400))
        sheet.paste(im, (ox + (k % 2) * 400, oy + (k // 2) * 400))
        dr.text((ox + (k % 2) * 400 + 8, oy + (k // 2) * 400 + 6), f"TatterStrip_{key}", fill=(255, 235, 150), font=font(16, True))
    # 6: male strips + side views
    ox, oy = head(5, "Male strips + side views", " · ".join(f"{k} {data['strips']['M'][k]}" for k in STRIPS) + " tris")
    for k, (p, lab) in enumerate((("strip_M_Waist_q.png", "Waist (M)"), ("strip_M_Shirt_s.png", "Shirt tail side (M)"),
                                  ("hair_M_Matted_s.png", "Matted side (M)"), ("hair_M_Wisps_q.png", "Wisps (M)"))):
        sheet.paste(tile(os.path.join(WORK, p), (400, 400)), (ox + (k % 2) * 400, oy + (k // 2) * 400))
        dr.text((ox + (k % 2) * 400 + 8, oy + (k // 2) * 400 + 6), lab, fill=(255, 235, 150), font=font(16, True))
    out = os.path.join(OUTG, "zombie_hair_tatter_3x2.png")
    sheet.save(out)
    rep = ["# P041 report: zombie tatter strips + ragged hair\n", "| piece | F tris | M tris |", "|---|---|---|"]
    for k in STRIPS:
        rep.append(f"| TatterStrip_{k} (cap 300) | {data['strips']['F'][k]} | {data['strips']['M'][k]} |")
    for s in STYLES:
        for l in range(3):
            rep.append(f"| ZHair_{s} LOD{l} (cap {CAPS[l]}) | {data['hair']['F'][s + '/' + str(l)]} | {data['hair']['M'][s + '/' + str(l)]} |")
        rep.append(f"| ZHair_{s} LOD3 | 0 (smudge texture) | 0 (smudge texture) |")
    open(os.path.join(OUTG, "zombie_hair_tatter_report.md"), "w").write("\n".join(rep) + "\n")
    print(out)


if __name__ == "__main__":
    if bpy is None or "--compose" in sys.argv:
        compose()
    else:
        args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        build_main(args[0] if args else "all")
