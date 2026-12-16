"""Barkhead farm belt kit (P145, FOL-05 / S059) -> assets/foliage/farms/<id>[_lod1|_lod2].glb + farms.json.

  blender -b --factory-startup --python tools/P141_Foliage_WaveOne/foliage/build_farm_kit.py -- build  [--only a,b]
  blender -b --factory-startup --python tools/P141_Foliage_WaveOne/foliage/build_farm_kit.py -- verify     (re-imports the .glbs: tris, hulls, channels)
  blender -b --factory-startup --python tools/P141_Foliage_WaveOne/foliage/build_farm_kit.py -- render     (tiles into work/gated/S059/tiles)
  python tools/P141_Foliage_WaveOne/foliage/build_farm_kit.py compose                                      (PIL: farm_kit_4x2.png, farm_hulls_3x2.png)
Run Blender through tools/night/turn.py (see tools/foliage.ps1 for the pattern).

Two families, both Blender-only (Z up, metres, origin on the ground; the .glb is Y up):

CROPS (crop_cornstalk_row 2.0 x 0.76 m tile, crop_wheat_patch 1 x 1 m, furrowed_soil_strip 3 x 1.5 m) follow the bush and
ground-cover conventions (P141/P144): flat opaque colour per slot, no alpha cards, no UVs, vertex colour COLOR_0 "WindWeights":
  R = sway radial weight (horizontal distance from the plant's own root axis / plant radius, ^1.2)
  G = flutter weight (stalks stiff, leaf and ear tips free)
  B = height above the ground / the crop's height
  A = baked AO (1 open, ~0.3 deep in the canopy and at the roots)
  Soil carries R = G = B = 0 and only the AO.

PROPS (hay_bale_round, hay_bale_square_stack, wooden_post_rail_fence + _broken, farm_gate, wooden_trough, rusted_farm_tractor)
follow the street-cover convention (P030): ONE mesh, material slots by surface (wood, metal, ... = MP2_<slot> in Unreal),
UVs in metres (box projection), simple collision hulls `UCX_<id>_NN` (<= 5 convex, flat tops where a player stands),
empties for the interact/vault points, LOD1 and LOD2 (collapse decimation) beside the .glb. Colours are natural and muted.
"""
import json
import math
import random
import sys
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Quaternion, Vector
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT_DIR = ROOT / "assets" / "foliage" / "farms"
GATED = ROOT / "work" / "gated" / "S059"
TILES = GATED / "tiles"

# ----------------------------------------------------------------------------------------------- budgets
BUDGET = {  # id: (LOD0 tris max, LOD1 tris max)
    "crop_cornstalk_row": (1800, 800),
    "crop_wheat_patch": (1500, 650),
    "furrowed_soil_strip": (400, 150),
}
PROP_MAX_TRIS = 3500
MAX_HULLS = 5

# ----------------------------------------------------------------------------------------------- crop colours
CROP_SLOTS = {  # natural, desaturated dry crops (linear rgb, roughness)
    "corn_stalk": ((0.205, 0.165, 0.085), 0.85),
    "corn_leaf": ((0.140, 0.128, 0.060), 0.88),
    "corn_leaf_dry": ((0.245, 0.200, 0.108), 0.88),
    "corn_husk": ((0.300, 0.250, 0.140), 0.85),
    "corn_kernel": ((0.360, 0.255, 0.060), 0.60),
    "wheat_stem": ((0.290, 0.235, 0.120), 0.85),
    "wheat_head": ((0.400, 0.310, 0.140), 0.80),
    "wheat_leaf": ((0.195, 0.170, 0.085), 0.88),
    "soil": ((0.040, 0.029, 0.021), 0.97),
    "soil_dry": ((0.095, 0.072, 0.048), 0.97),
}
CROP_USE = {
    "crop_cornstalk_row": ["corn_stalk", "corn_leaf", "corn_leaf_dry", "corn_husk", "corn_kernel"],
    "crop_wheat_patch": ["wheat_stem", "wheat_head", "wheat_leaf"],
    "furrowed_soil_strip": ["soil", "soil_dry"],
}
CROP_META = {
    "crop_cornstalk_row": dict(nice="Cornstalk row", height=2.15, radius=0.55, size="2.0 x 0.76 m tile, 8 plants (LOD1: 5)"),
    "crop_wheat_patch": dict(nice="Wheat patch", height=0.95, radius=0.30, size="1 x 1 m tile, 81 stems"),
    "furrowed_soil_strip": dict(nice="Furrowed soil strip", height=0.16, radius=1.0, size="3.0 x 1.5 m, two ridges"),
}


# ----------------------------------------------------------------------------------------------- crop geometry
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


class CMesh:
    """Triangle soup with the WindWeights channels. `root`/`R` are the current plant's axis and radius."""

    def __init__(self, height, radius):
        self.v, self.f, self.m, self.n, self.col = [], [], [], [], []
        self.H, self.R = height, radius
        self.root = Vector((0, 0, 0))

    def vert(self, p, normal, g, ao=1.0):
        h = math.hypot(p.x - self.root.x, p.y - self.root.y)
        r = min(1.0, h / self.R) ** 1.2
        b = clamp(p.z / self.H)
        a = clamp(ao * (0.34 + 0.66 * b ** 0.5) * (0.80 + 0.20 * min(1.0, h / self.R)), 0.30, 1.0)
        self.v.append(tuple(p))
        self.n.append(tuple(normal.normalized()))
        self.col.append((r, g, b, a))
        return len(self.v) - 1

    def tri(self, a, b, c, mat):
        self.f.append((a, b, c))
        self.m.append(mat)


def blade(M, az, root, L, lean, bend, w0, k, mat, twist=0.0, flutter=1.0, wscale=1.0, stiff=False, wprof=None, bpow=1.25):
    """Arched ribbon, tip is one vertex. `lean` = angle of the first segment from vertical, `bend` = extra angle by the tip."""
    ca, sa = math.cos(az), math.sin(az)
    out = Vector((ca, sa, 0.0))
    perp = Vector((-sa, ca, 0.0))
    pos = Vector(root)
    pts, tans = [Vector(pos)], []
    for i in range(k):
        s = (i + 0.5) / k
        th = lean + bend * s ** bpow
        d = Vector((math.sin(th) * ca, math.sin(th) * sa, math.cos(th)))
        tans.append(d)
        pos = pos + d * (L / k)
        pts.append(Vector(pos))
    tans.append(tans[-1])
    if wprof is None:
        wprof = [1.0 - (i / k) ** 1.6 for i in range(k)] + [0.0]
    rows = []
    for i in range(k + 1):
        w = w0 * wscale * wprof[i] if i < k else 0.0
        side = Quaternion(tans[i], twist * i / k) @ perp
        side = (side - tans[i] * side.dot(tans[i])).normalized()
        rows.append((pts[i], side, w, side.cross(tans[i]), i / k))
    flip = rows[0][3].dot(out) < 0.0
    ids = []
    for i, (p, side, w, nf, s) in enumerate(rows):
        n = (nf if not flip else -nf) * 0.45 + Vector((0, 0, 0.9))
        g = (0.15 + 0.85 * s ** 1.3) if not stiff else (0.10 + 0.25 * s)
        g *= flutter
        if i < k:
            ids.append((M.vert(p - side * w * 0.5, n, g), M.vert(p + side * w * 0.5, n, g)))
        else:
            ids.append((M.vert(p, n, g),))
    for i in range(k - 1):
        l0, r0 = ids[i]
        l1, r1 = ids[i + 1]
        for t in ((l0, r0, r1), (l0, r1, l1)):
            M.tri(*(t if not flip else t[::-1]), mat)
    l, r = ids[k - 1]
    t = ids[k][0]
    M.tri(*((l, r, t) if not flip else (t, r, l)), mat)
    return pts[-1], tans[-1]


def spike(M, base, d, length, radius, sides, mat, prof, g=0.2):
    """Tapered prism along direction d; prof = [(t, radius factor)], a factor 0 closes into a point."""
    d = Vector(d).normalized()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u)
    ids = []
    for t, rf in prof:
        c = Vector(base) + d * (length * t)
        if rf == 0.0:
            ids.append([M.vert(c, d * (1.0 if t > 0 else -1.0), g)])
            continue
        ring = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            o = u * math.cos(a) + v * math.sin(a)
            ring.append(M.vert(c + o * radius * rf, o + d * 0.25, g))
        ids.append(ring)
    for j in range(len(prof) - 1):
        a, b = ids[j], ids[j + 1]
        for i in range(sides):
            i2 = (i + 1) % sides
            if len(a) == 1:
                M.tri(a[0], b[i2], b[i], mat)
            elif len(b) == 1:
                M.tri(a[i], a[i2], b[0], mat)
            else:
                M.tri(a[i], a[i2], b[i2], mat)
                M.tri(a[i], b[i2], b[i], mat)


def az_lean(d):
    d = Vector(d).normalized()
    return math.atan2(d.y, d.x), math.acos(clamp(d.z, -1.0, 1.0))


# --- corn
CS, CL, CD, CH, CK = range(5)  # stalk, leaf, leaf dry, husk, kernel


def corn_plant(M, rng, x, y, lod, sc):
    M.root = Vector((x, y, 0.0))
    top = rng.uniform(1.82, 1.86) * sc
    tx, ty = rng.uniform(-0.025, 0.025), rng.uniform(-0.025, 0.025)
    d = Vector((tx, ty, 1.0)).normalized()
    pyaw = rng.uniform(-0.3, 0.3)

    def P(h):
        return Vector((x + tx * h, y + ty * h, h))

    r0 = 0.021 * sc * (1.3 if lod else 1.0)
    prof = [(0, 1.0), (0.5, 0.7), (1.0, 0.45)] if lod else [(0, 1.0), (0.30, 0.80), (0.65, 0.60), (1.0, 0.38)]
    spike(M, Vector((x, y, -0.01)), d, top, r0, 3 if lod else 4, CS, prof, g=0.12)
    tp = Vector((x + tx * top, y + ty * top, top))
    spike(M, tp, d, 0.28 * sc, r0 * 0.40, 3 if lod else 4, CH, [(0, 1.0), (1.0, 0.0)], g=0.7)
    n_leaf, k = (7, 3) if lod else (8, 4)
    ws = 1.5 if lod else 1.0
    for idx in range(n_leaf):
        t = idx / (n_leaf - 1)
        h = 0.22 + t * (top * 0.84 - 0.22)
        az = (math.pi / 2 if idx % 2 else -math.pi / 2) + pyaw + rng.uniform(-0.5, 0.5)
        out = Vector((math.cos(az), math.sin(az), 0))
        L = (1.0 - 0.42 * t ** 1.2) * rng.uniform(0.92, 1.08) * 0.98 * sc * (1.05 if lod else 1.0)
        lean = 0.80 - 0.50 * t + rng.uniform(-0.10, 0.10)
        bend = 1.65 - 0.65 * t + rng.uniform(-0.15, 0.15)
        wp = [0.55, 0.95, 1.0, 0.0] if k == 3 else [0.55, 0.95, 1.0, 0.70, 0.0]
        wp = wp[:k] + [0.0]
        mat = CD if rng.random() < 0.72 - 0.5 * t else CL
        blade(M, az, P(h) + out * 0.014, L, lean, bend, 0.088 * sc * rng.uniform(0.86, 1.14), k, mat,
              twist=rng.uniform(-0.7, 0.7), wscale=ws, wprof=wp, bpow=1.5)
    # ears: a kernel spike inside a husk cone, loose husk flaps and a silk tuft
    for j in range(1 if (lod or rng.random() < 0.7) else 2):
        h = (1.08 + 0.34 * j + rng.uniform(-0.08, 0.08)) * sc
        az = pyaw + (math.pi / 2 if j == 0 else -math.pi / 2) + rng.uniform(-0.35, 0.35)
        out = Vector((math.cos(az), math.sin(az), 0))
        ae = rng.uniform(0.62, 0.82)
        de = Vector((out.x * math.sin(ae), out.y * math.sin(ae), math.cos(ae)))
        base = P(h) + out * 0.025
        elen = 0.22 * sc
        spike(M, base, de, elen, 0.032, 4 if lod else 5, CK,
              [(0, 0.8), (0.6, 1.0), (1.0, 0.0)] if lod else [(0, 0.7), (0.5, 1.0), (0.9, 0.78), (1.0, 0.0)], g=0.3)
        spike(M, base - de * 0.01, de, elen * 0.80, 0.043, 4, CH,
              [(0, 1.0), (1.0, 0.58)] if lod else [(0, 1.0), (0.55, 1.1), (1.0, 0.58)], g=0.3)
        if not lod:
            tipc = base + de * elen * 0.78
            a2, l2 = az_lean(de)
            for off in (-0.55, 0.55):
                blade(M, a2 + off, tipc + Vector((-math.sin(a2), math.cos(a2), 0)) * 0.012 * (1 if off > 0 else -1),
                      0.17 * sc, l2 + 0.05, 0.9, 0.040, 2, CH, wscale=1.0, wprof=[0.8, 0.9, 0.0], flutter=0.8)
            blade(M, a2, base + de * elen * 0.97, 0.05, l2, 0.3, 0.014, 1, CS, wprof=[1.0, 0.0], flutter=1.0)
    # tassel: thin spikes arching out of the top
    for i in range(3 if lod else 5):
        a = 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / (3 if lod else 5) + pyaw
        blade(M, a, tp + d * 0.05 * sc, rng.uniform(0.20, 0.28) * sc, rng.uniform(0.35, 0.8), rng.uniform(0.7, 1.1),
              0.011 * (1.5 if lod else 1.0), 2, CH, flutter=1.0, wprof=[1.0, 0.7, 0.0])


def build_corn(lod):
    M = CMesh(2.15, 0.55)
    rng = random.Random(5901)
    n = 5 if lod else 8
    step = 2.0 / n
    for i in range(n):
        x = -1.0 + step * (i + 0.5) + rng.uniform(-0.03, 0.03)
        corn_plant(M, rng, x, rng.uniform(-0.035, 0.035), lod, rng.uniform(0.94, 1.0))
    return M


# --- wheat
WS, WH, WL = range(3)


def build_wheat(lod):
    M = CMesh(0.95, 0.30)
    rng = random.Random(5902)
    g = 6 if lod else 9
    for gi in range(g):
        for gj in range(g):
            x = -0.5 + (gi + 0.5) / g + rng.uniform(-0.45, 0.45) / g
            y = -0.5 + (gj + 0.5) / g + rng.uniform(-0.45, 0.45) / g
            M.root = Vector((x, y, 0))
            az = rng.uniform(0, 2 * math.pi)
            L = rng.uniform(0.70, 0.84)
            tip, td = blade(M, az, Vector((x, y, -0.01)), L, rng.uniform(0.02, 0.14), rng.uniform(0.15, 0.55),
                            0.0075, 2, WS, flutter=0.55, wscale=2.0 if lod else 1.0, stiff=True,
                            wprof=[1.0, 0.9, 0.0])
            # the head droops a little past the stem tip
            hd = (td + Vector((math.cos(az) * 0.30, math.sin(az) * 0.30, -0.15))).normalized()
            hl = rng.uniform(0.085, 0.10)
            spike(M, tip - td * 0.01, hd, hl, 0.0125 * (1.4 if lod else 1.0), 3, WH,
                  [(0, 0.5), (0.45, 1.0), (1.0, 0.0)], g=0.75)
            if not lod:
                a2, l2 = az_lean(hd)
                te = tip + hd * hl
                for off in (-0.35, 0.35):
                    blade(M, a2 + off, te - hd * 0.012, 0.055, l2 + 0.05, 0.25, 0.005, 1, WH, wprof=[1.0, 0.0], flutter=1.0)
                if rng.random() < 0.55:  # flag leaf
                    blade(M, az + rng.choice([-1, 1]) * rng.uniform(0.6, 1.4), Vector((x, y, 0.30)), 0.27,
                          rng.uniform(0.4, 0.7), rng.uniform(0.9, 1.4), 0.014, 3, WL, twist=rng.uniform(-0.6, 0.6),
                          flutter=0.9, wprof=[0.8, 1.0, 0.6, 0.0])
    for i in range(6 if lod else 12):  # low basal leaves
        x, y = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)
        M.root = Vector((x, y, 0))
        blade(M, rng.uniform(0, 6.283), Vector((x, y, 0)), rng.uniform(0.30, 0.42), rng.uniform(0.3, 0.6),
              rng.uniform(0.9, 1.3), 0.016 * (1.6 if lod else 1.0), 3, WL, twist=rng.uniform(-0.6, 0.6),
              wprof=[0.8, 1.0, 0.6, 0.0])
    return M


# --- soil
def build_soil(lod):
    M = CMesh(0.16, 1.0)
    rng = random.Random(5903)
    nx, ny = (5, 8) if lod else (10, 16)
    X, Y = 3.0, 1.5
    per = 0.75

    def hgt(x, y):
        crest = 0.075 * (1.0 - math.cos(2 * math.pi * y / per))
        n = (math.sin(x * 7.3 + y * 3.1) * 0.5 + math.sin(x * 15.1 - y * 9.7) * 0.5) * 0.012 + \
            0.016 * math.sin(x * 2.4 + 1.3) * math.sin(2 * math.pi * y / per) ** 2
        return max(0.0, crest + n)

    grid = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = -X / 2 + X * i / nx, -Y / 2 + Y * j / ny
            e = 0.01
            hx = (hgt(x + e, y) - hgt(x - e, y)) / (2 * e)
            hy = (hgt(x, y + e) - hgt(x, y - e)) / (2 * e)
            z = hgt(x, y)
            ao = clamp(0.50 + 0.50 * (z / 0.16) ** 0.7)
            r = M.root
            M.root = Vector((x, y, 0))
            grid[(i, j)] = M.vert(Vector((x, y, z)), Vector((-hx, -hy, 1.0)), 0.0, ao=1.0)
            M.col[-1] = (0.0, 0.0, 0.0, ao)
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]
            zc = sum(M.v[q][2] for q in (a, b, c, d)) / 4
            mat = 1 if zc > 0.085 else 0
            M.tri(a, b, c, mat)
            M.tri(a, c, d, mat)
    return M


CROP_BUILDERS = {"crop_cornstalk_row": build_corn, "crop_wheat_patch": build_wheat, "furrowed_soil_strip": build_soil}


# ----------------------------------------------------------------------------------------------- blender helpers (crops)
def make_crop_mats(slots, display=False):
    mats = {}
    for name in slots:
        rgb, rough = CROP_SLOTS[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = False
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = rough
        if display:  # bake the AO channel (A) into the colour for the sheets only
            nt = m.node_tree
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_name, at.attribute_type = "WindWeights", "GEOMETRY"
            ao = nt.nodes.new("ShaderNodeMath")
            ao.operation = "MULTIPLY_ADD"
            ao.inputs[1].default_value, ao.inputs[2].default_value = 0.65, 0.35
            nt.links.new(at.outputs["Alpha"], ao.inputs[0])
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            mix.inputs[6].default_value = (*rgb, 1.0)
            g = nt.nodes.new("ShaderNodeCombineColor")
            for i in range(3):
                nt.links.new(ao.outputs["Value"], g.inputs[i])
            nt.links.new(g.outputs["Color"], mix.inputs[7])
            nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        else:
            b.inputs["Base Color"].default_value = (*rgb, 1.0)
        mats[name] = m
    return mats


def crop_object(M, name, slots, mats):
    me = bpy.data.meshes.new(name)
    me.from_pydata(M.v, [], M.f)
    me.update()
    attr = me.color_attributes.new(name="WindWeights", type="FLOAT_COLOR", domain="POINT")
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = 0
    for i, c in enumerate(M.col):
        attr.data[i].color = c
    for sl in slots:
        me.materials.append(mats[sl])
    for pl, mi in zip(me.polygons, M.m):
        pl.material_index = mi
        pl.use_smooth = True
    me.normals_split_custom_set_from_vertices(M.n)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def export_crop(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
        export_normals=True, export_texcoords=False, export_vertex_color="ACTIVE",
        export_active_vertex_color_when_no_material=True, export_materials="EXPORT", export_image_format="AUTO",
        export_extras=False, export_cameras=False, export_lights=False, export_animations=False,
        export_skins=False, export_morph=False)


def build_crop(cid):
    slots = CROP_USE[cid]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_crop_mats(slots)
    info = {"id": cid, "family": "crop", "name": CROP_META[cid]["nice"], "size_note": CROP_META[cid]["size"],
            "slots": slots, "wind": "COLOR_0 WindWeights: R sway, G flutter, B height/crop height, A AO", "lods": {}}
    for lod in (0, 1):
        M = CROP_BUILDERS[cid](lod)
        name = cid + ("_lod1" if lod else "")
        ob = crop_object(M, name, slots, mats)
        export_crop(ob, OUT_DIR / f"{name}.glb")
        used = sorted(set(M.m))
        xs, ys, zs = [p[0] for p in M.v], [p[1] for p in M.v], [p[2] for p in M.v]
        info["lods"][f"lod{lod}"] = {"file": f"{name}.glb", "triangles": len(M.f), "vertices": len(M.v),
                                     "draw_calls": len(used), "materials": [slots[i] for i in used]}
        if lod == 0:
            info["bounds_m"] = {"x": [round(min(xs), 3), round(max(xs), 3)], "y": [round(min(ys), 3), round(max(ys), 3)],
                                "height": round(max(zs), 3)}
            info["height_m"] = round(max(zs), 3)
    b0, b1 = BUDGET[cid]
    t0, t1 = info["lods"]["lod0"]["triangles"], info["lods"]["lod1"]["triangles"]
    info["pass"] = {"lod0_in_budget": t0 <= b0, "lod1_in_budget": t1 <= b1, "lods_descend": t1 < t0}
    info["pass"]["all"] = all(info["pass"].values())
    print(f"BUILT {cid}: LOD {t0}/{t1} tris, h {info['height_m']}, pass {info['pass']['all']}", flush=True)
    return info


# ----------------------------------------------------------------------------------------------- prop kit
def jit(*key):
    h = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(key)) + 78.233) * 43758.5453
    return h - math.floor(h)


def box_pts(x0, x1, y0, y1, z0, z1):
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def tpts(M, pts):
    return [tuple(M @ Vector(p)) for p in pts]


class Soup:
    """Closed pieces gathered into one mesh, a material slot name on every face; `self.M` places a piece."""

    def __init__(self, slots):
        self.bm = bmesh.new()
        self.slots = list(slots)
        self.M = Matrix.Identity(4)

    def at(self, M):
        """Context: everything made inside is placed by M (on top of the current placement)."""
        soup = self

        class _Ctx:
            def __enter__(s):
                s.old = soup.M
                soup.M = s.old @ M
                return soup

            def __exit__(s, *a):
                soup.M = s.old
        return _Ctx()

    def _v(self, p):
        return self.bm.verts.new(self.M @ Vector(p))

    def _close(self, faces):
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)

    def loft(self, stations, mat, face_mat=None, caps=True, loop=False):
        rings = [[self._v(p) for p in s] for s in stations]
        n = len(rings[0])
        faces = []
        pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if loop else [])
        for k, (a, b) in enumerate(pairs):
            for i in range(n):
                j = (i + 1) % n
                f = self.bm.faces.new((a[i], a[j], b[j], b[i]))
                f.material_index = self.slots.index(face_mat(k, i) if face_mat else mat)
                faces.append(f)
        if caps and not loop:
            for ring in (rings[0], rings[-1]):
                f = self.bm.faces.new(ring)
                f.material_index = self.slots.index(mat)
                faces.append(f)
        self._close(faces)

    def hexa(self, bottom, top, mat):
        self.loft([list(bottom), list(top)], mat)

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        self.hexa([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
                  [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], mat)

    def rod(self, p0, p1, r0, r1, n, mat, caps=True):
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u)
        rings = []
        for p, r in ((p0, r0), (p1, r1)):
            rings.append([tuple(p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r) for i in range(n)])
        self.loft(rings, mat, caps=caps)

    def cyl(self, centre, axis, r, length, n, mat):
        c = Vector(centre)
        a = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}[axis]
        self.rod(c - a * length / 2, c + a * length / 2, r, r, n, mat)


def ring_pts(axis, a, centre, rs, n, phase=0):
    """n points around `axis` at position `a` along it; rs = radius or a function of the index."""
    cx, cy, cz = centre
    out = []
    for i in range(n):
        r = rs(i + phase) if callable(rs) else rs
        t = 2 * math.pi * i / n
        c, s = math.cos(t) * r, math.sin(t) * r
        out.append({"x": (a, cy + c, cz + s), "y": (cx + c, a, cz + s), "z": (cx + c, cy + s, a)}[axis])
    return out


class Model:
    def __init__(self, mid, slots, group, ratios=(0.5, 0.22)):
        self.id, self.slots, self.group, self.ratios = mid, slots, group, ratios
        self.s = Soup(slots)
        self.hulls = []     # lists of world points
        self.anchors = {}
        self.notes = {}


# ---- hay
def hay_round():
    m = Model("hay_bale_round", ["straw", "twine"], "farm cover", ratios=(0.5, 0.2))
    s = m.s
    R, hw, n = 0.75, 0.60, 20
    zc = R * 0.99
    st = [(-hw + 0.025, 0.05, None), (-hw + 0.018, 0.30, None), (-hw + 0.004, 0.62, None), (-hw, 0.86, None),
          (-hw + 0.012, 0.975, None), (-hw + 0.04, 1.0, None)]
    body = [-0.40, -0.25]
    for b, yb in enumerate((-0.33, -0.11, 0.11, 0.33)):
        body += [yb - 0.012, yb + 0.012]
    body += [0.25, 0.40]
    body.sort()
    for y in body:
        band = next((bi for bi, yb in enumerate((-0.33, -0.11, 0.11, 0.33)) if abs(abs(y - yb) - 0.012) < 1e-6), None)
        st.append((y, 1.0 + (0.014 if band is not None else 0.0), band))
    st += [(hw - 0.04, 1.0, None), (hw - 0.012, 0.975, None), (hw, 0.86, None), (hw - 0.004, 0.62, None),
           (hw - 0.018, 0.30, None), (hw - 0.025, 0.05, None)]
    stations = []
    for k, (y, rf, band) in enumerate(st):
        stations.append(ring_pts("y", y, (0, 0, zc), lambda i, k=k, rf=rf: R * rf * (1.0 + 0.016 * (jit(k, i % n, 3) - 0.5)), n))

    def fm(k, i):
        return "twine" if st[k][2] is not None and st[k][2] == st[k + 1][2] else "straw"
    s.loft(stations, "straw", face_mat=fm)
    m.hulls = [[(math.cos(2 * math.pi * i / 16) * R * 0.99, y, zc + math.sin(2 * math.pi * i / 16) * R * 0.99)
                for i in range(16) for y in (-hw, hw)]]
    m.anchors = {"front": (0.0, -1.3, 0.0), "interact": (0.0, 0.0, 1.5)}
    m.notes = {"cover_height_m": 1.5, "kind": "solid bullet cover; the top is not a vault (1.5 m)"}
    return m


def bale_oct(s, centre, axis, size, rot=0.0, seed=0):
    """A small square bale: rounded box along `axis` (x|y), 8 sides, two twine straps."""
    L, W, Hh = size            # length along the axis, width, height
    cx, cy, cz = centre
    ch = 0.045
    pts = [(-W / 2 + ch, -Hh / 2), (W / 2 - ch, -Hh / 2), (W / 2, -Hh / 2 + ch), (W / 2, Hh / 2 - ch),
           (W / 2 - ch, Hh / 2), (-W / 2 + ch, Hh / 2), (-W / 2, Hh / 2 - ch), (-W / 2, -Hh / 2 + ch)]
    sts = [(-L / 2, 0.93, None), (-L / 2 + 0.03, 1.0, None), (-0.255, 1.0, 0), (-0.235, 1.03, 0), (-0.215, 1.0, 0),
           (0.0, 1.0, None), (0.215, 1.0, 1), (0.235, 1.03, 1), (0.255, 1.0, 1), (L / 2 - 0.03, 1.0, None),
           (L / 2, 0.93, None)]
    rings = []
    for k, (a, f, band) in enumerate(sts):
        ring = []
        for i, (u, v) in enumerate(pts):
            j = 1.0 + 0.02 * (jit(seed, k, i) - 0.5)
            u2, v2 = u * f * j, v * f * j
            ring.append((u2, a, v2) if axis == "y" else (a, u2, v2))
        rings.append(ring)

    def fm(k, i):
        return "twine" if sts[k][2] is not None and sts[k][2] == sts[k + 1][2] else "straw"
    with s.at(Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(rot, 4, "Z")):
        s.loft(rings, "straw", face_mat=fm)


def hay_stack():
    m = Model("hay_bale_square_stack", ["straw", "twine"], "farm cover", ratios=(0.5, 0.2))
    s = m.s
    L, W, Hh = 0.90, 0.46, 0.36
    sd = 0
    for x in (-W, 0.0, W):                      # bottom row: three bales, long axis y
        sd += 1
        bale_oct(s, (x, 0.0, Hh / 2), "y", (L, W, Hh), rot=(jit(sd) - 0.5) * 0.05, seed=sd)
    for y in (-W / 2, W / 2):                   # middle: two bales across, long axis x
        sd += 1
        bale_oct(s, (0.0, y, Hh * 1.5), "x", (L, W, Hh), rot=(jit(sd) - 0.5) * 0.04, seed=sd)
    sd += 1
    bale_oct(s, (0.0, 0.0, Hh * 2.5), "y", (L, W, Hh), rot=(jit(sd) - 0.5) * 0.05, seed=sd)
    m.hulls = [box_pts(-0.69, 0.69, -0.45, 0.45, 0.0, 0.36), box_pts(-0.45, 0.45, -0.46, 0.46, 0.36, 0.72),
               box_pts(-0.23, 0.23, -0.45, 0.45, 0.72, 1.08)]
    m.anchors = {"front": (0.0, -1.2, 0.0), "interact": (0.0, 0.0, 1.08)}
    m.notes = {"cover_height_m": 1.08, "kind": "stepped stack: 3 hulls, one per layer; the 0.36 m steps are climbable"}
    return m


# ---- fences
def post(s, x, y, h=0.96, r=0.07, mat="wood", lean=0.0, seed=0):
    n = 8
    sts = []
    for k, (z, f) in enumerate(((-0.05, 1.0), (h - 0.07, 0.95), (h - 0.02, 0.80), (h, 0.45))):
        sts.append([(math.cos(2 * math.pi * i / n + 0.39) * r * f * (1.0 + 0.05 * (jit(seed, k, i) - 0.5)),
                     math.sin(2 * math.pi * i / n + 0.39) * r * f * (1.0 + 0.05 * (jit(seed, k, i, 9) - 0.5)), z)
                    for i in range(n)])
    with s.at(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(lean, 4, "Y")):
        s.loft(sts, mat)


def board(s, x0, x1, yc, zc, th=0.045, ht=0.11, sag=0.0, seed=0, mat="wood", tilt=0.0):
    j = lambda *k: (jit(seed, *k) - 0.5) * 0.012
    bot = [(x0, yc - th / 2, zc - ht / 2 + j(1) + sag), (x1, yc - th / 2, zc - ht / 2 + j(2)),
           (x1, yc + th / 2, zc - ht / 2 + j(3)), (x0, yc + th / 2, zc - ht / 2 + j(4) + sag)]
    top = [(x0, yc - th / 2, zc + ht / 2 + j(5) + sag), (x1, yc - th / 2, zc + ht / 2 + j(6)),
           (x1, yc + th / 2, zc + ht / 2 + j(7)), (x0, yc + th / 2, zc + ht / 2 + j(8) + sag)]
    s.hexa(bot, top, mat)


def nail(s, x, y, z, front=-1):
    s.box(x - 0.011, x + 0.011, y + front * 0.0, y + front * 0.008, z - 0.011, z + 0.011, "metal")


def fence(broken=False):
    mid = "wooden_post_rail_fence_broken" if broken else "wooden_post_rail_fence"
    m = Model(mid, ["wood", "metal"], "farm cover")
    s = m.s
    px = (-1.5, 0.0, 1.5)
    yf = -(0.07 + 0.0225)
    rz = (0.38, 0.64, 0.895)
    if not broken:
        for i, x in enumerate(px):
            post(s, x, 0.0, seed=i)
        for k, z in enumerate(rz):
            board(s, -1.56, -0.005, yf, z, seed=10 + k, sag=-0.004 if k == 2 else 0.0)
            board(s, 0.005, 1.56, yf, z, seed=20 + k)
            for x in px:
                nail(s, x, yf - 0.0225, z)
        m.hulls = [box_pts(-1.57, 1.57, -0.116, 0.07, 0.0, 0.95)]
        m.anchors = {"front": (0.0, -1.0, 0.0), "interact": (0.0, 0.0, 0.95), "vault_top": (0.0, 0.0, 0.95)}
        m.notes = {"vault_height_m": 0.95, "kind": "vaultable: flat 0.95 m top"}
        return m
    # broken: the middle post snapped, the top rail of the right span down, the middle rail gone, the right post leaning
    post(s, px[0], 0.0, seed=0)
    post(s, px[2], 0.0, lean=0.11, seed=2)
    stump_top = [(-0.07, -0.07, 0.36), (0.07, -0.07, 0.28), (0.07, 0.07, 0.41), (-0.07, 0.07, 0.30)]
    s.hexa([(-0.07, -0.07, -0.05), (0.07, -0.07, -0.05), (0.07, 0.07, -0.05), (-0.07, 0.07, -0.05)], stump_top, "wood")
    with s.at(Matrix.Translation((0.62, -0.30, 0.07)) @ Matrix.Rotation(0.42, 4, "Z") @ Matrix.Rotation(math.radians(86), 4, "Y")):
        s.box(-0.065, 0.065, -0.065, 0.065, 0.0, 0.55, "wood")
        s.box(-0.04, 0.04, -0.04, 0.04, 0.55, 0.62, "wood")
    for k, z in enumerate(rz):
        board(s, -1.56, -0.005, yf, z, seed=10 + k)            # left span intact
        for x in (px[0],):
            nail(s, x, yf - 0.0225, z)
    # right span: bottom rail slumped, middle gone, top rail hanging by its right end
    board(s, 0.15, 1.52, yf, rz[0], seed=31, sag=-0.03)
    nail(s, 1.50, yf - 0.0225, rz[0])
    piv = Vector((1.46, yf, rz[2]))
    ang = -math.asin(0.80 / 1.4)
    Mt = Matrix.Translation(piv) @ Matrix.Rotation(0.30, 4, "Z") @ Matrix.Rotation(ang, 4, "Y")
    with s.at(Mt):
        board(s, -1.40, 0.04, 0.0, 0.0, seed=33)
    nail(s, 1.50, yf - 0.0225, rz[2])
    # a loose stub of the middle rail on the ground
    with s.at(Matrix.Translation((-0.45, -0.34, 0.03)) @ Matrix.Rotation(-0.5, 4, "Z")):
        board(s, -0.32, 0.32, 0.0, 0.0, th=0.11, ht=0.045, seed=37)
    Rz = Matrix.Rotation(0.30, 4, "Z")
    fall = tpts(Mt, box_pts(-1.40, 0.04, -0.0225, 0.0225, -0.055, 0.055))
    m.hulls = [box_pts(-1.57, -0.0, -0.116, 0.07, 0.0, 0.95),             # left span with the stump
               [tuple(Matrix.Rotation(0.11, 4, "Y") @ Vector(p)) for p in box_pts(1.43, 1.57, -0.116, 0.07, 0.0, 0.96)],
               fall]
    m.hulls[1] = [(x, y, max(0.0, z)) for x, y, z in m.hulls[1]]
    m.anchors = {"front": (0.0, -1.0, 0.0), "interact": (0.0, 0.0, 0.95), "gap": (0.75, 0.0, 0.0)}
    m.notes = {"kind": "broken variant: a gap between the stump (0.4 m) and the leaning right post; walkable",
               "vault_height_m": 0.95}
    return m


# ---- farm gate
def gate():
    m = Model("farm_gate", ["wood", "metal"], "farm cover")
    s = m.s
    PX = 1.80
    for sx in (-1, 1):  # posts with a hipped cap
        s.box(sx * PX - 0.10, sx * PX + 0.10, -0.10, 0.10, -0.05, 1.50, "wood")
        s.hexa([(sx * PX - 0.10, -0.10, 1.50), (sx * PX + 0.10, -0.10, 1.50), (sx * PX + 0.10, 0.10, 1.50), (sx * PX - 0.10, 0.10, 1.50)],
               [(sx * PX - 0.04, -0.04, 1.58), (sx * PX + 0.04, -0.04, 1.58), (sx * PX + 0.04, 0.04, 1.58), (sx * PX - 0.04, 0.04, 1.58)], "wood")
    hinge = Vector((-1.62, 0, 0.70))
    sag = Matrix.Translation(hinge) @ Matrix.Rotation(0.017, 4, "Y") @ Matrix.Translation(-hinge)
    with s.at(sag):
        for x0, x1 in ((-1.64, -1.56), (1.56, 1.64)):          # stiles
            s.box(x0, x1, -0.030, 0.030, 0.14, 1.34, "wood")
        for k, (z, h) in enumerate(((0.20, 0.09), (0.42, 0.09), (0.68, 0.09), (0.96, 0.10), (1.28, 0.12))):
            board(s, -1.62, 1.62, -0.0, z, th=0.045, ht=h, seed=40 + k)
        # diagonal brace: low at the hinge, high at the latch
        a, b = Vector((-1.56, -0.045, 0.22)), Vector((1.56, -0.045, 1.26))
        d = b - a
        ang = math.atan2(d.z, d.x)
        with s.at(Matrix.Translation(a) @ Matrix.Rotation(-ang, 4, "Y")):
            s.box(0.0, d.length, -0.012, 0.012, -0.045, 0.045, "wood")
        for z in (0.42, 1.12):                                 # strap hinges
            s.box(-1.66, -1.18, -0.052, -0.040, z - 0.030, z + 0.030, "metal")
        s.box(1.40, 1.62, -0.052, -0.040, 0.92, 0.97, "metal")  # latch bar
    for z in (0.42, 1.12):                                     # pintles on the post
        s.cyl((-1.70, 0.0, z), "z", 0.017, 0.14, 6, "metal")
    s.box(1.70, 1.78, -0.060, 0.060, 0.90, 0.99, "metal")       # keeper
    lc = tpts(sag, box_pts(-1.64, 1.64, -0.035, 0.035, 0.14, 1.34))
    m.hulls = [lc, box_pts(-PX - 0.10, -PX + 0.10, -0.10, 0.10, 0.0, 1.58), box_pts(PX - 0.10, PX + 0.10, -0.10, 0.10, 0.0, 1.58)]
    m.anchors = {"front": (0.0, -1.5, 0.0), "interact": (1.50, -0.08, 0.95), "hinge": (-1.62, 0.0, 0.14)}
    m.notes = {"kind": "closed five-bar gate between two posts; swing about the `hinge` empty (the leaf is part of the mesh)",
               "leaf_top_m": 1.34}
    return m


# ---- trough
def trough():
    m = Model("wooden_trough", ["wood", "metal"], "farm cover", ratios=(0.55, 0.3))
    s = m.s
    X, th = 0.95, 0.045
    yb, yt, zb, zt = 0.21, 0.31, 0.24, 0.58
    zm = 0.41

    def ypos(z):
        return yb + (yt - yb) * (z - zb) / (zt - zb)
    for sg in (-1, 1):
        for k, (za, zb2) in enumerate(((zb, zm - 0.004), (zm + 0.004, zt))):
            ya, yb2 = ypos(za), ypos(zb2)
            bot = [(-X, sg * ya, za), (X, sg * ya, za), (X, sg * (ya - th), za), (-X, sg * (ya - th), za)]
            top = [(-X, sg * yb2, zb2), (X, sg * yb2, zb2), (X, sg * (yb2 - th), zb2), (-X, sg * (yb2 - th), zb2)]
            s.hexa(bot, top, "wood")
    for sx in (-1, 1):                                           # end boards
        s.hexa([(sx * X, -yb, zb), (sx * (X - th), -yb, zb), (sx * (X - th), yb, zb), (sx * X, yb, zb)],
               [(sx * X, -yt, zt), (sx * (X - th), -yt, zt), (sx * (X - th), yt, zt), (sx * X, yt, zt)], "wood")
        for yy in (-0.12, 0.12):                                 # iron straps over the end board
            s.box(sx * X - 0.006 if sx > 0 else sx * X - 0.012, sx * X + 0.012 if sx > 0 else sx * X + 0.006,
                  yy - 0.022, yy + 0.022, zb + 0.01, zt - 0.01, "metal")
    s.box(-X + th, X - th, -yb + 0.01, yb - 0.01, zb, zb + th, "wood")      # floor
    for sx in (-0.66, 0.66):                                       # legs (splayed A frame) and a stretcher
        for sy in (-1, 1):
            s.hexa([(sx - 0.035, sy * 0.20 - 0.035 + sy * 0.0, -0.0), (sx + 0.035, sy * 0.20 - 0.035, 0.0),
                    (sx + 0.035, sy * 0.20 + 0.035, 0.0), (sx - 0.035, sy * 0.20 + 0.035, 0.0)],
                   [(sx - 0.035, sy * 0.16 - 0.035, zb + 0.01), (sx + 0.035, sy * 0.16 - 0.035, zb + 0.01),
                    (sx + 0.035, sy * 0.16 + 0.035, zb + 0.01), (sx - 0.035, sy * 0.16 + 0.035, zb + 0.01)], "wood")
        s.box(sx - 0.025, sx + 0.025, -0.20, 0.20, 0.10, 0.145, "wood")
    m.hulls = [[(sx * X, sy * yt, zt) for sx in (-1, 1) for sy in (-1, 1)] +
               [(sx * X, sy * yb, zb) for sx in (-1, 1) for sy in (-1, 1)] +
               [(sx * 0.70, sy * 0.235, 0.0) for sx in (-1, 1) for sy in (-1, 1)]]
    m.anchors = {"front": (0.0, -1.0, 0.0), "interact": (0.0, 0.0, zt)}
    m.notes = {"kind": "plank trough on legs, 0.58 m rim (low cover; the hull fills the inside)", "rim_height_m": zt}
    return m


# ---- tractor
def tractor():
    m = Model("rusted_farm_tractor", ["paint", "metal", "rubber"], "farm cover", ratios=(0.5, 0.22))
    s = m.s
    RR, RF = 0.72, 0.40            # rear / front tyre radius
    XR, XF = 0.80, 0.62
    YR, YF = -0.45, 1.45
    flat = 0.80                    # the front left tyre is flat: this fraction of its height
    # transmission and engine (rusted metal), a belly pan, drawbar
    s.hexa([(-0.26, -0.72, 0.46), (0.26, -0.72, 0.46), (0.22, 0.56, 0.46), (-0.22, 0.56, 0.46)],
           [(-0.26, -0.72, 1.00), (0.26, -0.72, 1.00), (0.22, 0.56, 1.00), (-0.22, 0.56, 1.00)], "metal")
    s.box(-0.20, 0.20, 0.50, 1.62, 0.42, 0.62, "metal")                                  # engine block under the hood
    s.box(-0.07, 0.07, -1.10, -0.60, 0.40, 0.46, "metal")                                # drawbar
    # hood
    def sect(y, hw, top, z0=0.58):
        zs = z0 + 0.55 * (top - z0)
        return [(-hw, y, z0), (hw, y, z0), (hw, y, zs), (hw * 0.72, y, top), (-hw * 0.72, y, top), (-hw, y, zs)]
    s.loft([sect(0.56, 0.25, 1.17), sect(1.00, 0.235, 1.23), sect(1.50, 0.215, 1.17), sect(1.80, 0.20, 1.08)], "paint")
    # radiator, grille bars and head lamps
    s.box(-0.19, 0.19, 1.80, 1.87, 0.50, 1.06, "metal")
    for gx in (-0.12, -0.06, 0.0, 0.06, 0.12):
        s.box(gx - 0.012, gx + 0.012, 1.87, 1.905, 0.56, 1.00, "metal")
    for sx in (-1, 1):
        s.rod((sx * 0.22, 1.74, 1.04), (sx * 0.22, 1.83, 1.04), 0.055, 0.050, 10, "metal")
    # fuel tank + cap, behind the hood on the cowl
    s.rod((0.0, 0.02, 1.20), (0.0, 0.56, 1.20), 0.185, 0.185, 10, "paint")
    s.cyl((0.0, 0.30, 1.40), "z", 0.035, 0.05, 6, "metal")
    # steering column and wheel
    s.rod((0.0, -0.06, 1.00), (0.0, -0.22, 1.52), 0.025, 0.02, 6, "metal")
    cw = Vector((0.0, -0.24, 1.55))
    nrm = Vector((0.0, -0.22 + 0.06, 1.52 - 1.00)).normalized()
    u = Vector((1, 0, 0))
    v = nrm.cross(u)
    nseg = 10
    torus = []
    for i in range(nseg):
        a = 2 * math.pi * i / nseg
        ctr = cw + (u * math.cos(a) + v * math.sin(a)) * 0.19
        rad = (u * math.cos(a) + v * math.sin(a))
        torus.append([tuple(ctr + rad * 0.014 * math.cos(b) + nrm * 0.014 * math.sin(b)) for b in (0, 1.57, 3.14, 4.71)])
    s.loft(torus, "metal", loop=True)
    for a in (0.0, 2.09, 4.19):
        s.rod(tuple(cw), tuple(cw + (u * math.cos(a) + v * math.sin(a)) * 0.19), 0.011, 0.011, 4, "metal")
    # seat on its stalk
    s.box(-0.03, 0.03, -0.70, -0.64, 1.00, 1.12, "metal")
    s.cyl((0.0, -0.66, 1.15), "z", 0.17, 0.035, 12, "metal")
    with s.at(Matrix.Translation((0.0, -0.81, 1.28)) @ Matrix.Rotation(0.22, 4, "X")):
        s.box(-0.15, 0.15, -0.02, 0.02, -0.09, 0.09, "metal")
    # rear axle, final drives, front axle (the flat side hangs low), steering links
    s.cyl((0.0, YR, RR), "x", 0.065, 1.40, 8, "metal")
    for sx in (-1, 1):
        s.cyl((sx * 0.50, YR, RR), "x", 0.11, 0.22, 10, "metal")
    s.hexa([(-0.60, YF - 0.05, 0.36), (0.60, YF - 0.05, 0.36 - 0.0), (0.60, YF + 0.05, 0.36), (-0.60, YF + 0.05, 0.36)],
           [(-0.60, YF - 0.05, 0.46 - 0.06), (0.60, YF - 0.05, 0.46), (0.60, YF + 0.05, 0.46), (-0.60, YF + 0.05, 0.46 - 0.06)], "metal")
    s.box(-0.07, 0.07, YF - 0.09, YF + 0.09, 0.44, 0.60, "metal")
    # exhaust: stack, rain cap, muffler
    s.rod((-0.14, 1.28, 1.15), (-0.14, 1.28, 1.88), 0.030, 0.026, 7, "metal")
    s.rod((-0.14, 1.28, 1.20), (-0.14, 1.28, 1.52), 0.050, 0.050, 8, "metal")
    with s.at(Matrix.Translation((-0.14, 1.28, 1.90)) @ Matrix.Rotation(0.65, 4, "X")):
        s.cyl((0.0, 0.0, 0.0), "z", 0.052, 0.012, 8, "metal")
    # rear fenders over the tyres
    for sx in (-1, 1):
        stn = []
        for i in range(9):
            th = math.radians(-8 + 176 * i / 8)
            ri, ro = RR + 0.07, RR + 0.09
            xs0, xs1 = sx * XR - 0.23, sx * XR + 0.23
            stn.append([(xs0, YR + math.cos(th) * ri, RR + math.sin(th) * ri), (xs1, YR + math.cos(th) * ri, RR + math.sin(th) * ri),
                        (xs1, YR + math.cos(th) * ro, RR + math.sin(th) * ro), (xs0, YR + math.cos(th) * ro, RR + math.sin(th) * ro)])
        s.loft(stn, "paint")
    # rear tyres: herringbone lugs; hubs
    n = 24
    tstat = [(-0.19, 0.40, 0), (-0.185, 0.66, 0), (-0.17, 0.90, 0), (-0.12, 1.0, 0), (0.0, 1.0, 1), (0.12, 1.0, 0),
             (0.17, 0.90, 0), (0.185, 0.66, 0), (0.19, 0.40, 0)]
    for sx in (-1, 1):
        st = []
        for (a, rf, ph) in tstat:
            if rf == 1.0:
                st.append(ring_pts("x", sx * XR + a, (0, YR, RR), lambda i, ph=ph: RR * (1.0 if (i % 2 == 0) else 0.93), n, phase=ph))
            else:
                st.append(ring_pts("x", sx * XR + a, (0, YR, RR), RR * rf, n))
        s.loft(st, "rubber")
        s.cyl((sx * (XR + 0.19), YR, RR), "x", 0.30, 0.03, 12, "metal")                 # rim disc
        s.cyl((sx * (XR + 0.215), YR, RR), "x", 0.075, 0.07, 8, "metal")                # hub cap
    # front tyres with three ribs; the left one flat
    n2 = 16
    fst = [(-0.065, 0.55, 0), (-0.062, 0.92, 0), (-0.045, 1.0, 0), (-0.020, 1.0, 0), (-0.012, 0.94, 0), (0.012, 0.94, 0),
           (0.020, 1.0, 0), (0.045, 1.0, 0), (0.062, 0.92, 0), (0.065, 0.55, 0)]
    for sx in (-1, 1):
        fl = (sx == -1)
        zc = RF if not fl else RF * flat
        st = []
        for (a, rf, ph) in fst:
            pts = ring_pts("x", sx * XF + a, (0, YF, RF), RF * rf, n2)
            if fl:   # squash toward the ground: the flat tyre bulges wider and sits low
                pts = [(x + sx * 0.0 + (a * 0.8), y, z * flat if z < RF else RF + (z - RF) * flat) for x, y, z in pts]
            st.append(pts)
        s.loft(st, "rubber")
        s.cyl((sx * (XF + 0.07), YF, RF - (0.06 if fl else 0.0)), "x", 0.20, 0.025, 10, "metal")
        s.cyl((sx * (XF + 0.085), YF, RF - (0.06 if fl else 0.0)), "x", 0.05, 0.04, 6, "metal")
    # hulls: body, two rear wheels, two front wheels
    body = [(sx * 0.26, y, z) for sx in (-1, 1) for y, z in ((-0.72, 0.42), (-0.72, 1.00))] + \
           [(sx * 0.24, 0.56, z) for sx in (-1, 1) for z in (0.42, 1.24)] + \
           [(sx * 0.20, 1.88, z) for sx in (-1, 1) for z in (0.45, 1.08)]
    wheel = lambda sx0, y, zc0, r, hw, k: [(sx0 + sg * hw, y + math.cos(2 * math.pi * i / k) * r, zc0 + math.sin(2 * math.pi * i / k) * r)
                                           for i in range(k) for sg in (-1, 1)]
    flatc = [(x, y, z * flat if z < RF else RF + (z - RF) * flat) for x, y, z in wheel(-XF, YF, RF, RF * 0.98, 0.075, 10)]
    m.hulls = [body, wheel(-XR, YR, RR, RR * 0.97, 0.195, 12), wheel(XR, YR, RR, RR * 0.97, 0.195, 12),
               flatc, wheel(XF, YF, RF, RF * 0.98, 0.075, 10)]
    m.anchors = {"front": (0.0, 3.0, 0.0), "interact": (0.0, -0.66, 1.18)}
    m.notes = {"kind": "old cab-less tractor wreck: faded paint, rusted metal, front left tyre flat",
               "forward": "+y in Blender (glTF +z... mirrored by the exporter)", "top_m": 1.90}
    return m


PROP_BUILDERS = {
    "hay_bale_round": hay_round,
    "hay_bale_square_stack": hay_stack,
    "wooden_post_rail_fence": lambda: fence(False),
    "wooden_post_rail_fence_broken": lambda: fence(True),
    "farm_gate": gate,
    "wooden_trough": trough,
    "rusted_farm_tractor": tractor,
}

PROP_SLOTS = {  # name: (linear rgb, roughness, metallic, Unreal instance)
    "wood": ((0.105, 0.088, 0.070), 0.92, 0.0, "MP2_wood"),
    "metal": ((0.115, 0.066, 0.042), 0.70, 0.55, "MP2_metal"),
    "straw": ((0.300, 0.235, 0.115), 0.95, 0.0, "MP2_fabric"),
    "twine": ((0.145, 0.105, 0.060), 0.90, 0.0, "MP2_fabric"),
    "paint": ((0.200, 0.052, 0.040), 0.62, 0.15, "MP2_enamel"),
    "rubber": ((0.020, 0.019, 0.018), 0.90, 0.0, "MP2_plastic"),
}


def convex_hull(points):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
    dead = {v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(dead), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.05), verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def hull_object(name, points):
    bm = convex_hull(points)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.display_type = "WIRE"
    bpy.context.scene.collection.objects.link(ob)
    return ob


def check_hull(ob):
    me = ob.data
    c = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
    worst, inward = 0.0, 0
    for p in me.polygons:
        n, q = p.normal, me.vertices[p.vertices[0]].co
        worst = max(worst, max((n.dot(v.co - q) for v in me.vertices), default=0.0))
        if n.dot(c - q) > 1e-6:
            inward += 1
    bm = bmesh.new()
    bm.from_mesh(me)
    open_edges = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return {"verts": len(me.vertices), "faces": len(me.polygons), "worst_excess_m": round(worst, 6),
            "inward_faces": inward, "open_edges": open_edges,
            "ok": worst < 1e-4 and inward == 0 and open_edges == 0 and len(me.vertices) <= 64}


def make_prop_mats(slots):
    out = {}
    for name in slots:
        rgb, rough, metal, _ = PROP_SLOTS[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        out[name] = m
    return out


def finish(bm, name, slots, mats, ratio):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for sl in slots:
        me.materials.append(mats[sl])
    if ratio < 1.0:
        mod = ob.modifiers.new("lod", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.delimit = {"MATERIAL"}
        mod.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear()
        old = ob.data
        ob.data = new
        bpy.data.meshes.remove(old)
        me = new
        me.name = name
        me.validate(verbose=False)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(40))
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][a]
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[u], co[v])
    return ob


def export_prop(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_normals=True, export_texcoords=True,
                              export_vertex_color="NONE", export_materials="EXPORT", export_image_format="NONE",
                              export_extras=False, export_cameras=False, export_lights=False,
                              export_animations=False, export_skins=False, export_morph=False)


def bounds(ob):
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def build_prop(mid):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model = PROP_BUILDERS[mid]()
    mats = make_prop_mats(model.slots)
    info = {"id": mid, "family": "prop", "group": model.group, "slots": model.slots,
            "unreal_materials": {sl: PROP_SLOTS[sl][3] for sl in model.slots}, "notes": model.notes, "lods": {}}
    lods = {}
    for lod, ratio in enumerate((1.0,) + tuple(model.ratios)):
        bm = model.s.bm.copy()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        ob = finish(bm, mid if lod == 0 else f"{mid}_lod{lod}", model.slots, mats, ratio)
        bm.free()
        lods[lod] = ob
        ob.data.calc_loop_triangles()
        info["lods"][f"lod{lod}"] = {"file": f"{mid}.glb" if lod == 0 else f"{mid}_lod{lod}.glb",
                                     "triangles": len(ob.data.loop_triangles)}
    lo, hi = bounds(lods[0])
    info["size_m"] = [round(hi[i] - lo[i], 3) for i in range(3)]
    info["min_z_m"] = round(lo[2], 4)
    info["bounds_m"] = {"min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi]}
    hulls = [hull_object(f"UCX_{mid}_{i:02d}", pts) for i, pts in enumerate(model.hulls)]
    info["hulls"] = [dict(name=h.name, **check_hull(h)) for h in hulls]
    info["hull_count"] = len(hulls)
    empties = []
    for name, at in model.anchors.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.1
        e.location = at
        bpy.context.scene.collection.objects.link(e)
        empties.append(e)
    info["anchors"] = {e.name: [round(v, 3) for v in e.location] for e in empties}
    export_prop([lods[0]] + hulls + empties, OUT_DIR / f"{mid}.glb")
    for lod in (1, 2):
        export_prop([lods[lod]], OUT_DIR / f"{mid}_lod{lod}.glb")
    t = [info["lods"][f"lod{i}"]["triangles"] for i in range(3)]
    info["pass"] = {"lod0_tris_le_3500": t[0] <= PROP_MAX_TRIS, "hulls_1_to_5": 1 <= len(hulls) <= MAX_HULLS,
                    "hulls_convex": all(h["ok"] for h in info["hulls"]),
                    "grounded": abs(lo[2]) < 0.06 and lo[2] < 0.005, "lods_descend": t[0] > t[1] > t[2]}
    info["pass"]["all"] = all(info["pass"].values())
    print(f"BUILT {mid}: LOD {t[0]}/{t[1]}/{t[2]} tris, {len(hulls)} hulls, size {info['size_m']}, min z {info['min_z_m']}, "
          f"pass {info['pass']['all']}", flush=True)
    return info


# ----------------------------------------------------------------------------------------------- modes
def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"only": None}
    for k, v in zip(a[1::2], a[2::2]):
        if k == "--only":
            opt["only"] = v.split(",")
    return (a[0] if a else "build"), opt


ORDER = list(CROP_BUILDERS) + list(PROP_BUILDERS)


def mode_build(opt):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jf = OUT_DIR / "farms.json"
    meta = {e["id"]: e for e in json.loads(jf.read_text(encoding="utf-8"))} if jf.exists() else {}
    bad = []
    for cid in ORDER:
        if opt["only"] and cid not in opt["only"]:
            continue
        e = build_crop(cid) if cid in CROP_BUILDERS else build_prop(cid)
        meta[cid] = e
        if not e["pass"]["all"]:
            bad.append(cid)
    jf.write_text(json.dumps([meta[k] for k in ORDER if k in meta], indent=2) + "\n", encoding="utf-8", newline="\n")
    if bad:
        print("BUDGET FAIL: " + ", ".join(bad))
        sys.exit(1)


def mode_verify(opt):
    """Re-import every .glb: triangles, hulls, bounds and the wind channel, straight from the files."""
    res = {}
    for stem in ORDER:
        for suf in ("", "_lod1", "_lod2"):
            p = OUT_DIR / f"{stem}{suf}.glb"
            if not p.exists():
                continue
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(p))
            meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("UCX_")]
            hulls = [o for o in bpy.data.objects if o.name.startswith("UCX_")]
            tris = 0
            zmax, zmin = -1e9, 1e9
            ch = None
            for o in meshes:
                me = o.data
                me.calc_loop_triangles()
                tris += len(me.loop_triangles)
                for v in me.vertices:
                    z = (o.matrix_world @ v.co).z
                    zmax, zmin = max(zmax, z), min(zmin, z)
                if me.color_attributes:
                    ca = me.color_attributes[0]
                    cols = [tuple(d.color) for d in ca.data]
                    ch = [round(min(c[i] for c in cols), 2) for i in range(4)] + [round(max(c[i] for c in cols), 2) for i in range(4)]
            res[f"{stem}{suf}"] = {"tris": tris, "z": [round(zmin, 3), round(zmax, 3)], "hulls": len(hulls),
                                   "channels_min_max_RGBA": ch, "meshes": len(meshes)}
            print("VERIFY", stem + suf, res[f"{stem}{suf}"], flush=True)
    (GATED).mkdir(parents=True, exist_ok=True)
    (GATED / "verify.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")


# ----------------------------------------------------------------------------------------------- pictures
def load_mod(name, rel):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, HERE / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # read-only reuse of the bushes' studio / figure
    return mod


def new_scene(figure_at=None, bb=None):
    MESH_CACHE.clear()
    bb.studio(False)
    if figure_at:
        before = set(bpy.data.objects)
        bb.add_figure()
        for o in set(bpy.data.objects) - before:
            o.location.x += figure_at[0] - 1.2
            o.location.y += figure_at[1]


MESH_CACHE = {}


def put_crop(cid, lod, mats, loc, yaw=0.0):
    key = (cid, lod)
    me = MESH_CACHE.get(key)
    if me is None:
        slots = CROP_USE[cid]
        ob = crop_object(CROP_BUILDERS[cid](lod), f"{cid}_{lod}", slots, mats[cid])
        me = ob.data
        MESH_CACHE[key] = me
        bpy.data.objects.remove(ob)
    ob = bpy.data.objects.new(f"{cid}_i", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (0, 0, yaw)
    return ob


def crop_mats():
    return {cid: make_crop_mats(CROP_USE[cid], True) for cid in CROP_USE}


def corn_block(mats, rows=8, tiles=3, cut_front=0, lod=0, seed=11):
    rng = random.Random(seed)
    for r in range(rows):
        if r < cut_front:
            continue
        y = (r - (rows - 1) / 2) * 0.76
        for t in range(tiles):
            x = (t - (tiles - 1) / 2) * 2.0
            put_crop("crop_cornstalk_row", lod, mats, (x + rng.uniform(-0.04, 0.04), y + rng.uniform(-0.02, 0.02), 0),
                     yaw=0.0 if rng.random() < 0.5 else math.pi)


def import_glb(stem, loc, hulls=False, rot_z=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT_DIR / f"{stem}.glb"))
    got = set(bpy.data.objects) - before
    for o in got:
        if o.parent is None:
            o.location.x += loc[0]
            o.location.y += loc[1]
            o.location.z += loc[2] if len(loc) > 2 else 0.0
        if o.name.startswith("UCX_"):
            if hulls:
                mt = bpy.data.materials.new("hull")
                mt.use_nodes = True
                nt = mt.node_tree
                nt.nodes.clear()
                out = nt.nodes.new("ShaderNodeOutputMaterial")
                em = nt.nodes.new("ShaderNodeEmission")
                em.inputs["Color"].default_value = (0.1, 1.0, 0.25, 1)
                em.inputs["Strength"].default_value = 3.0
                nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
                o.data.materials.clear()
                o.data.materials.append(mt)
                wf = o.modifiers.new("wf", "WIREFRAME")
                wf.thickness = 0.014
                wf.use_replace = True
            else:
                o.hide_render = True
        elif o.type == "EMPTY":
            o.hide_render = True
    return got


def mode_render(opt):
    TILES.mkdir(parents=True, exist_ok=True)
    bb = load_mod("build_bushes", "build_bushes.py")
    gc = load_mod("build_groundcover", "build_groundcover.py")
    R = gc.render_scene

    # 1 corn row at human scale
    new_scene((1.55, 0.2), bb)
    mats = crop_mats()
    put_crop("crop_cornstalk_row", 0, mats, (0, 0, 0))
    bpy.context.view_layer.update()
    R(TILES / "t1_corn_row.png", (0.5, -4.6, 1.4), (0.5, 0, 1.05), 42.0, (720, 540))
    print("RENDERED t1", flush=True)
    # 2 6x6 m block, the figure inside, high third-person view
    new_scene((0.4, 0.0), bb)
    mats = crop_mats()
    corn_block(mats)
    bpy.context.view_layer.update()
    R(TILES / "t2_corn_block_high.png", (0.0, -8.6, 6.4), (0.0, 0.0, 1.0), 40.0, (720, 540))
    print("RENDERED t2", flush=True)
    # 3 eye level inside the block, looking along a row gap at a figure 3.4 m away
    new_scene((2.6, 0.0), bb)
    mats = crop_mats()
    corn_block(mats)
    bpy.context.view_layer.update()
    R(TILES / "t3_corn_eye_level.png", (-2.0, 0.0, 1.62), (2.6, 0.0, 1.55), 50.0, (720, 540))
    print("RENDERED t3", flush=True)
    # 4 wheat patch 3x3 m + furrowed soil strip + figure
    new_scene((2.1, 0.9), bb)
    mats = crop_mats()
    rng = random.Random(4)
    for i in range(3):
        for j in range(3):
            put_crop("crop_wheat_patch", 0, mats, (-1.0 + i + rng.uniform(-0.02, 0.02), -0.5 + j * 1.0 + 0.0, 0), yaw=rng.choice([0, 1.57, 3.14, 4.71]))
    put_crop("furrowed_soil_strip", 0, mats, (0.0, -2.9, 0.0))
    bpy.context.view_layer.update()
    R(TILES / "t4_wheat_soil.png", (0.9, -7.4, 3.1), (0.3, -1.2, 0.35), 40.0, (720, 540))
    print("RENDERED t4", flush=True)
    # 5 hay
    new_scene((1.5, -1.9), bb)
    import_glb("hay_bale_round", (-1.4, 0, 0))
    import_glb("hay_bale_square_stack", (1.0, 1.3, 0))
    bpy.context.view_layer.update()
    R(TILES / "t5_hay.png", (0.2, -6.4, 2.6), (0.0, 0.2, 0.7), 42.0, (720, 540))
    print("RENDERED t5", flush=True)
    # 6 fences + gate
    new_scene((-0.9, -1.4), bb)
    import_glb("wooden_post_rail_fence", (-3.9, 0, 0))
    import_glb("farm_gate", (0.0, 0, 0))
    import_glb("wooden_post_rail_fence_broken", (3.9, 0, 0))
    bpy.context.view_layer.update()
    R(TILES / "t6_fence_gate.png", (0.6, -9.6, 2.6), (0.4, 0, 0.8), 42.0, (720, 540))
    print("RENDERED t6", flush=True)
    # 7 tractor + trough
    new_scene((-1.9, 2.6), bb)
    import_glb("rusted_farm_tractor", (0.0, 0, 0))
    import_glb("wooden_trough", (3.6, -0.6, 0))
    bpy.context.view_layer.update()
    R(TILES / "t7_tractor_trough.png", (-3.6, 6.2, 2.6), (0.9, 0.2, 0.8), 40.0, (720, 540))
    print("RENDERED t7", flush=True)
    # 8 LOD0 | LOD1 corn rows
    new_scene((1.55, 0.2), bb)
    mats = crop_mats()
    put_crop("crop_cornstalk_row", 0, mats, (-1.2, 0, 0))
    put_crop("crop_cornstalk_row", 1, mats, (1.3, 0, 0))
    bpy.context.view_layer.update()
    R(TILES / "t8_corn_lods.png", (0.2, -6.4, 1.5), (0.2, 0, 1.05), 40.0, (720, 540))
    print("RENDERED t8", flush=True)
    # extras: corn plant close-up
    new_scene(None, bb)
    mats = crop_mats()
    put_crop("crop_cornstalk_row", 0, mats, (0, 0, 0))
    bpy.context.view_layer.update()
    R(TILES / "x_corn_closeup.png", (0.3, -2.2, 1.35), (0.3, 0, 1.2), 55.0, (900, 900))
    # hull views
    hv = [("h1_bale_round", [("hay_bale_round", (0, 0, 0))], (0.0, -4.2, 1.6), (0, 0, 0.8), None),
          ("h2_bale_stack", [("hay_bale_square_stack", (0, 0, 0))], (1.0, -3.6, 1.8), (0, 0, 0.5), None),
          ("h3_fence", [("wooden_post_rail_fence", (-1.8, 0, 0)), ("wooden_post_rail_fence_broken", (1.8, 0, 0))],
           (0.0, -5.6, 2.0), (0, 0, 0.5), None),
          ("h4_gate_trough", [("farm_gate", (0, 0, 0)), ("wooden_trough", (0, -2.0, 0))], (0.4, -7.0, 2.6), (0, -1.0, 0.7), None),
          ("h5_tractor", [("rusted_farm_tractor", (0, 0, 0))], (-3.6, 5.2, 2.6), (0, 0.5, 0.8), None)]
    for name, parts, eye, tgt, _ in hv:
        new_scene(None, bb)
        for stem, loc in parts:
            import_glb(stem, loc, hulls=True)
        bpy.context.view_layer.update()
        R(TILES / f"{name}.png", eye, tgt, 40.0, (720, 540))
    print("RENDERED hulls", flush=True)


# ----------------------------------------------------------------------------------------------- compose (PIL)
def mode_compose():
    from PIL import Image, ImageDraw, ImageFont
    meta = {e["id"]: e for e in json.loads((OUT_DIR / "farms.json").read_text(encoding="utf-8"))}

    def font(sz):
        for p in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    def tri(i):
        l = meta[i]["lods"]
        return " / ".join(str(l[k]["triangles"]) for k in sorted(l))

    def grid(tiles, labels, cols, rows, path, title, sub):
        tw, th = tiles[0].size
        pad, hdr, lh = 12, 66, 34
        W = cols * tw + (cols + 1) * pad
        H = hdr + rows * (th + lh) + (rows + 1) * pad
        cv = Image.new("RGB", (W, H), (16, 18, 22))
        d = ImageDraw.Draw(cv)
        d.text((pad, 10), title, fill=(235, 238, 242), font=font(22))
        d.text((pad, 40), sub, fill=(158, 166, 178), font=font(14))
        for i, (im, tx) in enumerate(zip(tiles, labels)):
            r, c = divmod(i, cols)
            x, y = pad + c * (tw + pad), hdr + pad + r * (th + lh + pad)
            cv.paste(im, (x, y))
            d.rectangle([x, y + th, x + tw, y + th + lh], fill=(24, 28, 34))
            d.text((x + 10, y + th + 7), tx, fill=(220, 224, 232), font=font(15))
        path.parent.mkdir(parents=True, exist_ok=True)
        cv.save(path)
        print("SHEET", path)

    names = ["t1_corn_row", "t2_corn_block_high", "t3_corn_eye_level", "t4_wheat_soil", "t5_hay", "t6_fence_gate",
             "t7_tractor_trough", "t8_corn_lods"]
    labels = [
        f"1. crop_cornstalk_row 2.15 m, 1.75 m figure · {meta['crop_cornstalk_row']['lods']['lod0']['triangles']} tris",
        "2. 6x6 m cornfield, figure inside (high 3rd-person view)",
        "3. same field at eye height: figure 4.6 m ahead along a gap",
        f"4. crop_wheat_patch 0.95 m (3x3 m) + furrowed_soil_strip · {meta['crop_wheat_patch']['lods']['lod0']['triangles']} / {meta['furrowed_soil_strip']['lods']['lod0']['triangles']} tris",
        f"5. hay_bale_round 1.5 m ({meta['hay_bale_round']['lods']['lod0']['triangles']}) + square stack ({meta['hay_bale_square_stack']['lods']['lod0']['triangles']} tris)",
        f"6. fence 0.95 m, farm_gate, broken fence · {meta['wooden_post_rail_fence']['lods']['lod0']['triangles']}/{meta['farm_gate']['lods']['lod0']['triangles']}/{meta['wooden_post_rail_fence_broken']['lods']['lod0']['triangles']} tris",
        f"7. rusted_farm_tractor ({meta['rusted_farm_tractor']['lods']['lod0']['triangles']}) + wooden_trough ({meta['wooden_trough']['lods']['lod0']['triangles']} tris)",
        f"8. corn row LOD0 ({meta['crop_cornstalk_row']['lods']['lod0']['triangles']}) | LOD1 ({meta['crop_cornstalk_row']['lods']['lod1']['triangles']} tris)",
    ]
    tiles = [Image.open(TILES / f"{n}.png").convert("RGB") for n in names]
    grid(tiles, labels, 4, 2, GATED / "farm_kit_4x2.png", "Make Alive · P145 / S059 Barkhead farm kit (wave 1: natural muted colour)",
         "Crops carry the wind channels (R sway, G flutter, B height, A AO); props carry UCX_ hulls and MP2 slot names")
    hn = ["h1_bale_round", "h2_bale_stack", "h3_fence", "h4_gate_trough", "h5_tractor"]
    if all((TILES / f"{n}.png").exists() for n in hn):
        hl = [f"{i + 1}. {t} · {sum(meta[x]['hull_count'] for x in ids)} hulls" for i, (t, ids) in enumerate([
            ("hay_bale_round", ["hay_bale_round"]), ("hay_bale_square_stack", ["hay_bale_square_stack"]),
            ("fence + broken fence", ["wooden_post_rail_fence", "wooden_post_rail_fence_broken"]),
            ("farm_gate + trough", ["farm_gate", "wooden_trough"]), ("rusted_farm_tractor", ["rusted_farm_tractor"])])]
        ht = [Image.open(TILES / f"{n}.png").convert("RGB") for n in hn]
        ht.append(Image.open(TILES / "x_corn_closeup.png").convert("RGB").resize(ht[0].size))
        hl.append("6. corn plant close-up (ear, husk, tassel)")
        grid(ht, hl, 3, 2, GATED / "farm_hulls_3x2.png", "Make Alive · P145 / S059 collision hulls (green wire) and corn close-up",
             "UCX_ hulls: convex, <= 5 per model, flat tops where a player stands")


if __name__ == "__main__":
    if IN_BLENDER:
        md, op = parse_args()
        {"build": mode_build, "verify": mode_verify, "render": mode_render}[md](op)
    else:
        mode_compose()
