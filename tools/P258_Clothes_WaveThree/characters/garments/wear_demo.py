"""The `wear` parameter (0 to 1: days survived) shown on one character (S100), inside Blender.

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/wear_demo.py -- <build> <sex> <out prefix> [garments] [wear values]

Clothes: fabric texture (UV_flat, tiled by the fabric's size) x dye colour; with wear: faded colour, dirt (fold cavity from the
baked AO, free-edge nearness and height from the baked wear map, noise), dried-blood stains, torn holes (wear above the
per-vertex threshold in the wear map's blue). Skin: dirt on hands and face, dark circles under the eyes, chapped lips,
sweat shine. The same formulas are the Unreal material's (see NOTES.md); this is the Blender copy used for the pictures.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import bpy
import numpy as np
import body as B
import sim
import view

FIN = os.path.join(ROOT, "models", "garments", "finished")
FABS = os.path.join(ROOT, "models", "garments", "fabrics")
DYE = {"tee": (0.80, 0.80, 0.78), "shirt": (0.88, 0.88, 0.90), "jeans": (0.34, 0.45, 0.62), "skirt": (0.45, 0.50, 0.52),
       "hoodie": (0.55, 0.25, 0.22), "jacket_leather": (0.55, 0.40, 0.30), "jacket_work": (0.55, 0.50, 0.35), "boots": (0.30, 0.22, 0.17)}


def N(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def img(path, nonc=False):
    im = bpy.data.images.load(path)
    if nonc:
        im.colorspace_settings.name = 'Non-Color'
    return im


def clothes_mat(name, pat, build, wear, fab):
    f = fab[pat_fabric[pat]]
    mt = bpy.data.materials.new(f"{name}_{wear}")
    mt.use_nodes = True
    mt.surface_render_method = 'DITHERED'
    nt = mt.node_tree
    nt.nodes.clear()
    out = N(nt, 'ShaderNodeOutputMaterial')
    bsdf = N(nt, 'ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    uvf = N(nt, 'ShaderNodeUVMap', uv_map="UV_flat")
    mp = N(nt, 'ShaderNodeMapping')
    s = 1.0 / f['tile_m']
    mp.inputs['Scale'].default_value = (s, s, s)
    nt.links.new(uvf.outputs[0], mp.inputs[0])
    tid = f['texture']
    col = N(nt, 'ShaderNodeTexImage', image=img(os.path.join(FABS, tid, f"{tid}_1K-JPG_Color.jpg")))
    rgh = N(nt, 'ShaderNodeTexImage', image=img(os.path.join(FABS, tid, f"{tid}_1K-JPG_Roughness.jpg"), True))
    nrm = N(nt, 'ShaderNodeTexImage', image=img(os.path.join(FABS, tid, f"{tid}_1K-JPG_NormalGL.jpg"), True))
    for t in (col, rgh, nrm):
        nt.links.new(mp.outputs[0], t.inputs[0])
    # dye: the fabric's colour desaturated, times the dye
    hsv = N(nt, 'ShaderNodeHueSaturation')
    hsv.inputs['Saturation'].default_value = 0.0
    hsv.inputs['Value'].default_value = 1.6 if pat in ("jeans", "jacket_leather", "boots") else 1.0
    nt.links.new(col.outputs[0], hsv.inputs['Color'])
    dye = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    dye.inputs[0].default_value = 1.0
    nt.links.new(hsv.outputs[0], dye.inputs[6])
    dye.inputs[7].default_value = (*DYE[pat], 1)
    # baked maps (UV_atlas)
    uva = N(nt, 'ShaderNodeUVMap', uv_map="UV_atlas")
    ao = N(nt, 'ShaderNodeTexImage', image=img(os.path.join(FIN, build, f"{build}_{pat}_ao.png"), True))
    wm = N(nt, 'ShaderNodeTexImage', image=img(os.path.join(FIN, build, f"{build}_{pat}_wear.png"), True))
    nm = N(nt, 'ShaderNodeTexImage', image=img(os.path.join(FIN, build, f"{build}_{pat}_normal.png"), True))
    for t in (ao, wm, nm):
        nt.links.new(uva.outputs[0], t.inputs[0])
    sep = N(nt, 'ShaderNodeSeparateColor')
    nt.links.new(wm.outputs[0], sep.inputs[0])
    texc = N(nt, 'ShaderNodeTexCoord')
    nz = N(nt, 'ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 14.0
    nz.inputs['Detail'].default_value = 6.0
    nt.links.new(texc.outputs['Object'], nz.inputs['Vector'])
    nz2 = N(nt, 'ShaderNodeTexNoise')
    nz2.inputs['Scale'].default_value = 5.0
    nt.links.new(texc.outputs['Object'], nz2.inputs['Vector'])

    def M(op, a=None, b=None, c=None):
        n = N(nt, 'ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    w = float(wear)
    cavity = M('SUBTRACT', 1.0, ao.outputs[0])
    t = M('MULTIPLY', cavity, 1.4)
    t = M('ADD', t, M('MULTIPLY', sep.outputs[0], 0.9))
    t = M('ADD', t, M('MULTIPLY', sep.outputs[1], 0.25))
    t = M('ADD', t, M('MULTIPLY', nz.outputs[0], 0.35))
    t = M('SUBTRACT', t, 1.25 - 0.5 * w)
    dirt = M('MINIMUM', M('MAXIMUM', M('MULTIPLY', t, w * 1.3), 0.0), 1.0)
    stain = M('MULTIPLY', M('MINIMUM', M('MAXIMUM', M('MULTIPLY', M('SUBTRACT', nz2.outputs[0], 0.86 - 0.16 * w), 14.0), 0.0), 1.0),
              0.0 if w < 0.3 else min(0.8, (w - 0.3) * 1.2))
    fade = N(nt, 'ShaderNodeHueSaturation')
    fade.inputs['Saturation'].default_value = 1.0 - 0.45 * w
    fade.inputs['Value'].default_value = 1.0 - 0.12 * w
    nt.links.new(dye.outputs[2], fade.inputs['Color'])
    m1 = N(nt, 'ShaderNodeMix', data_type='RGBA')
    nt.links.new(dirt, m1.inputs[0])
    nt.links.new(fade.outputs[0], m1.inputs[6])
    m1.inputs[7].default_value = (0.11, 0.085, 0.06, 1)
    m2 = N(nt, 'ShaderNodeMix', data_type='RGBA')
    nt.links.new(stain, m2.inputs[0])
    nt.links.new(m1.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = (0.20, 0.015, 0.012, 1)
    nt.links.new(m2.outputs[2], bsdf.inputs['Base Color'])
    nt.links.new(M('MINIMUM', M('ADD', rgh.outputs[0], M('MULTIPLY', dirt, 0.35)), 1.0), bsdf.inputs['Roughness'])
    # normals: baked folds + fabric weave
    nmap = N(nt, 'ShaderNodeNormalMap', uv_map="UV_atlas")
    nt.links.new(nm.outputs[0], nmap.inputs['Color'])
    nmap2 = N(nt, 'ShaderNodeNormalMap', uv_map="UV_flat")
    nmap2.inputs['Strength'].default_value = 0.7
    nt.links.new(nrm.outputs[0], nmap2.inputs['Color'])
    nt.links.new(nmap.outputs[0], nmap2.inputs['Normal'] if False else bsdf.inputs['Normal'])
    # tears: alpha 0 where wear exceeds the threshold (a ragged edge from the noise)
    thr = M('ADD', sep.outputs[2], M('MULTIPLY', M('SUBTRACT', nz.outputs[0], 0.5), 0.12))
    torn = M('GREATER_THAN', w, thr)
    nt.links.new(M('SUBTRACT', 1.0, torn), bsdf.inputs['Alpha'])
    return mt


def skin_mat(body, wear):
    mt = bpy.data.materials.new(f"skin_{wear}")
    mt.use_nodes = True
    nt = mt.node_tree
    nt.nodes.clear()
    out = N(nt, 'ShaderNodeOutputMaterial')
    bsdf = N(nt, 'ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    at = N(nt, 'ShaderNodeAttribute', attribute_name="skinwear")
    sep = N(nt, 'ShaderNodeSeparateColor')
    nt.links.new(at.outputs['Color'], sep.inputs[0])
    texc = N(nt, 'ShaderNodeTexCoord')
    nz = N(nt, 'ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 60.0
    nz.inputs['Detail'].default_value = 8.0
    nt.links.new(texc.outputs['Object'], nz.inputs['Vector'])
    w = float(wear)

    def M(op, a=None, b=None):
        n = N(nt, 'ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    base = (0.66, 0.50, 0.42, 1)
    pale = (0.58, 0.50, 0.46, 1)
    mA = N(nt, 'ShaderNodeMix', data_type='RGBA')
    mA.inputs[0].default_value = 0.5 * w
    mA.inputs[6].default_value = base
    mA.inputs[7].default_value = pale
    dirt = M('MINIMUM', M('MULTIPLY', M('MULTIPLY', sep.outputs[0], M('ADD', nz.outputs[0], 0.4)), w * 1.0), 1.0)
    mB = N(nt, 'ShaderNodeMix', data_type='RGBA')
    nt.links.new(dirt, mB.inputs[0])
    nt.links.new(mA.outputs[2], mB.inputs[6])
    mB.inputs[7].default_value = (0.16, 0.115, 0.085, 1)
    mC = N(nt, 'ShaderNodeMix', data_type='RGBA')
    nt.links.new(M('MULTIPLY', sep.outputs[1], w * 0.9), mC.inputs[0])
    nt.links.new(mB.outputs[2], mC.inputs[6])
    mC.inputs[7].default_value = (0.26, 0.17, 0.2, 1)           # dark circles
    mD = N(nt, 'ShaderNodeMix', data_type='RGBA')
    nt.links.new(M('MULTIPLY', sep.outputs[2], 0.3 + 0.6 * w), mD.inputs[0])
    nt.links.new(mC.outputs[2], mD.inputs[6])
    mD.inputs[7].default_value = (0.36, 0.20, 0.18, 1)          # chapped lips
    nt.links.new(mD.outputs[2], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.55 - 0.25 * w       # sweat shine
    try:
        bsdf.inputs['Subsurface Weight'].default_value = 0.25
    except KeyError:
        pass
    return mt


def skin_attribute(bd, bo, sex):
    """R: dirt (hands and forearms, face), G: dark circles under the eyes, B: lips. All from the body's own landmarks."""
    V = bd.v
    top = V[:, 2].max()
    head = V[:, 2] > top - 0.215
    eyes = [o for o in bpy.data.objects if 'eye' in o.name]
    ec = [np.mean([o.matrix_world @ v.co for v in o.data.vertices], axis=0) if False else np.array(o.matrix_world.translation) for o in eyes]
    R = np.zeros(len(V))
    arm = (np.abs(V[:, 0]) > 0.19) & (V[:, 2] < bd.m['underarm'] - 0.28) & (V[:, 2] > 0.55)
    hand = (V[:, 2] < 0.9) & (np.abs(V[:, 0]) > 0.24) & (V[:, 2] > 0.55)
    R[arm] = 0.55
    R[hand] = 1.0
    R[head] = 0.3
    R[V[:, 2] < 0.12] = 0.9                                        # bare feet
    G = np.zeros(len(V))
    Bl = np.zeros(len(V))
    for c in ec:
        dx = (V[:, 0] - c[0]) / 0.024
        dz = (V[:, 2] - (c[2] - 0.014)) / 0.011
        G += np.exp(-(dx ** 2 + dz ** 2)) * (V[:, 1] < c[1] + 0.03)
    ez = np.mean([c[2] for c in ec]) if ec else top - 0.1
    mz = ez - 0.072
    front = V[:, 1] < (V[head, 1].min() + 0.05)
    Bl += np.exp(-(((V[:, 0]) / 0.021) ** 2 + ((V[:, 2] - mz) / 0.007) ** 2)) * front
    ca = bo.data.color_attributes.new("skinwear", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", np.column_stack([R, np.clip(G, 0, 1), np.clip(Bl, 0, 1), np.ones(len(V))]).ravel())


pat_fabric = {}


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    build, sex, prefix = a[:3]
    garments = a[3].split(",") if len(a) > 3 else ["shirt", "jeans", "boots"]
    waves = [float(x) for x in a[4].split(",")] if len(a) > 4 else [0.0, 0.5, 1.0]
    fab = json.load(open(os.path.join(HERE, "fabrics.json")))
    import panels as P
    for p in ("tee", "shirt", "jeans", "skirt", "hoodie", "jacket_leather", "jacket_work"):
        pat_fabric[p] = P.load_pattern(os.path.join(HERE, p + ".json"))['fabric']
    pat_fabric['boots'] = 'leather'
    k = {'woman': 'regular', 'man': 'regular', 'broad': 'broad'}[build]
    os.environ['GARMENT_BUILD'] = k
    bd = B.Body.load(os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), 1, sex)
    eyes_src = [(o.name, np.array(o.matrix_world.translation)) for o in bpy.data.objects if 'eye' in o.name]
    bo = sim.mk_object("bodyshow", bd.v, bd.t)
    for p in bo.data.polygons:
        p.use_smooth = True
    # eyes: spheres at their centres, for the dark circles' placement
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, location=(0, 0, 0))
    tmpl = bpy.context.active_object
    for nm, loc in eyes_src:
        o = tmpl.copy()
        o.data = tmpl.data.copy()
        o.name = nm
        o.location = loc * (1.15 if k == 'broad' else 1.0) if False else loc
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = False
    bpy.data.objects.remove(tmpl)
    skin_attribute(bd, bo, sex)
    objs = []
    for g in garments:
        bl = os.path.join(FIN, build, f"{build}_{g}_master.blend")
        with bpy.data.libraries.load(bl) as (src, dst):
            dst.objects = [n for n in src.objects if n.endswith("_game")]
        o = dst.objects[0]
        bpy.context.scene.collection.objects.link(o)
        objs.append((g, o))
    cx = bd.v[:, 1].mean()
    # layering: what is worn over another garment is lifted 2.5% about the body's axis
    over = {"shirt": 1.03, "tee": 1.03, "hoodie": 1.035, "jacket_leather": 1.05, "jacket_work": 1.05}
    for g, o in objs:
        if g in over:
            for v in o.data.vertices:
                v.co.x *= over[g]
                v.co.y = (v.co.y - cx) * over[g] + cx
        for p in o.data.polygons:
            p.use_smooth = True
    lo = min(v.co.z for o in [bo] for v in o.data.vertices)
    shots = []
    for w in waves:
        bo.data.materials.clear()
        bo.data.materials.append(skin_mat(bd, w))
        for g, o in objs:
            o.data.materials.clear()
            o.data.materials.append(clothes_mat(f"{build}_{g}", g, build, w, fab))
        view.shoot([bo] + [o for _, o in objs] + [x for x in bpy.data.objects if 'eye' in x.name], f"{prefix}_w{w}", views=("front", "three"), size=620, engine='BLENDER_EEVEE')
        ez = max(c[2] for _, c in eyes_src)
        view.shoot([bo] + [x for x in bpy.data.objects if 'eye' in x.name], f"{prefix}_face_w{w}", views=("front",), size=620,
                   focus=((0, -0.02, ez - 0.03), 0.30))
        shots.append(w)
    print("SHOTS", shots)


if __name__ == "__main__":
    main()
