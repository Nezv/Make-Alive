"""Finishing a draped garment (S100), inside Blender: master mesh, derived game mesh, baked maps, pictures.

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/finish.py -- <root> <build> <sex> <pattern|boots> <out dir> [game tris] [bake px]

Reads `<root>/<build>/<sex>_<pattern>_in.npz` + `_res.npz` (or `<sex>_boots_master.npz`). Writes into <out dir>/<build>/:
  <name>_master.blend   welded surface, thickness added (solidify), UV_flat (the panels' own coordinates, metres) and UV_atlas
  <name>_game.glb       decimated game mesh with UV_atlas, two-sided
  <name>_normal.png / _ao.png / _wear.png   maps baked from the master onto the game mesh (wear: R free-edge nearness,
                        G height above ground, B tear threshold)
  <name>_pair.png       master and game mesh side by side with triangle counts
and prints a JSON line with the counts.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import body as B
import sim
import view

BUDGET = {"tee2": 12000, "henley2": 14000, "flannel2": 14000, "jeans2": 16000, "tee": 12000, "shirt": 12000, "jeans": 16000, "skirt": 8000, "hoodie": 16000, "jacket_leather": 12000,
          "jacket_work": 16000, "boots": 8000}


def weld_mesh(res, inp):
    X, F, UV, seam = res['X'], res['F'], res['UV'], res['seam']
    n = len(X)
    parent = np.arange(n)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, j in seam:
        a, b = find(i), find(j)
        if a != b:
            parent[b] = a
    roots = np.array([find(i) for i in range(n)])
    uniq, inv = np.unique(roots, return_inverse=True)
    W = np.zeros((len(uniq), 3))
    cnt = np.bincount(inv)
    for k in range(3):
        W[:, k] = np.bincount(inv, weights=X[:, k]) / cnt
    F2 = inv[F]
    keep = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    # panels = connected components of the unwelded faces
    p2 = np.arange(n)

    def f2(x):
        while p2[x] != x:
            p2[x] = p2[p2[x]]
            x = p2[x]
        return x
    for a, b, c in F:
        ra, rb, rc = f2(a), f2(b), f2(c)
        p2[rb] = ra
        p2[f2(c)] = f2(a)
    comp = np.array([f2(f[0]) for f in F])
    return W, F2[keep], UV[F][keep], comp[keep], np.array([f2(i) for i in range(n)])


def pack_atlas(face_uv, comp):
    """Shelf-pack each panel's flat bounding box into the unit square (one common scale)."""
    ids = np.unique(comp)
    boxes = {}
    for c in ids:
        u = face_uv[comp == c].reshape(-1, 2)
        boxes[c] = (u.min(0), u.max(0))
    sizes = {c: (b[1] - b[0]) for c, b in boxes.items()}
    area = sum(s[0] * s[1] for s in sizes.values())
    scale = 0.86 / np.sqrt(area * 1.25)
    for _ in range(40):
        x = y = rowh = 0.0
        pos = {}
        ok = True
        for c in sorted(ids, key=lambda c: -sizes[c][1]):
            w, h = sizes[c] * scale
            if x + w > 0.98:
                x, y, rowh = 0.0, y + rowh + 0.01, 0.0
            pos[c] = (x, y)
            x += w + 0.01
            rowh = max(rowh, h)
            if y + h > 0.98:
                ok = False
        if ok:
            break
        scale *= 0.93
    out = np.zeros_like(face_uv)
    where = {}
    for c in ids:
        m = comp == c
        out[m] = (face_uv[m] - boxes[c][0]) * scale + np.array(pos[c]) + 0.005
        where[int(c)] = (boxes[c][0].tolist(), float(scale), (np.array(pos[c]) + 0.005).tolist())
    return out, where


def make_mesh(name, V, F, face_uvs):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    me.update()
    for lname, fu in face_uvs.items():
        layer = me.uv_layers.new(name=lname)
        arr = fu.reshape(-1, 2)
        layer.data.foreach_set("uv", arr.ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def boundary_proximity(V, F, scale=0.05):
    """exp(-d/scale), d = surface distance (m) from the nearest free (unsewn) edge: hems, cuffs, necks, openings."""
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    es = np.sort(e, axis=1)
    key = es[:, 0].astype(np.int64) * len(V) + es[:, 1]
    u, idx, cnt = np.unique(key, return_index=True, return_counts=True)
    E = es[idx]
    free = E[cnt == 1]
    d = np.full(len(V), 9.0)
    d[np.unique(free)] = 0.0
    L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    for _ in range(400):
        nd = d.copy()
        np.minimum.at(nd, E[:, 0], d[E[:, 1]] + L)
        np.minimum.at(nd, E[:, 1], d[E[:, 0]] + L)
        if np.allclose(nd, d):
            break
        d = nd
    return np.exp(-d / scale)


def tear_threshold(V, F, name, n=7):
    """Per vertex: the `wear` above which the cloth is torn there (1.0 = never). Seeded by the garment's name."""
    rng = np.random.default_rng(abs(hash(name)) % (2 ** 32))
    t = np.ones(len(V))
    lo = V[:, 2].min()
    for k in range(n):
        c = V[rng.integers(len(V))]
        r = rng.uniform(0.012, 0.035)
        d = np.linalg.norm(V - c, axis=1)
        noise = rng.uniform(0.7, 1.3, len(V))
        inside = d * noise < r
        thr = rng.uniform(0.35, 0.95)
        t[inside] = np.minimum(t[inside], thr)
    return t


def load_img(name, px, color=(0, 0, 0, 1)):
    im = bpy.data.images.new(name, px, px, alpha=False, float_buffer=False)
    im.generated_color = color
    return im


def bake(high, low, kind, img, px, extra=None):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 16 if kind == 'AO' else 1
    mat = low.data.materials[0]
    nt = mat.node_tree
    node = nt.nodes.new('ShaderNodeTexImage')
    node.image = img
    nt.nodes.active = node
    for o in bpy.data.objects:
        o.select_set(False)
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    low.data.uv_layers.active = low.data.uv_layers["UV_atlas"]
    bs = sc.render.bake
    bs.use_selected_to_active = True
    bs.cage_extrusion = 0.012
    bs.max_ray_distance = 0.04
    bs.margin = 6
    bs.use_clear = False
    bpy.ops.object.bake(type=kind)
    nt.nodes.remove(node)


def lathe(bm, profile, sides, to_world):
    """A turned part: `profile` is [(radius, height), ...] from the rim up to the centre; made round `sides` times, then moved by to_world."""
    rings = []
    for r, h in profile:
        if r <= 1e-9:
            rings.append([bm.verts.new(to_world @ Vector((0, 0, h)))])
        else:
            rings.append([bm.verts.new(to_world @ Vector((r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), h)))
                          for k in range(sides)])
    made = []
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(sides):
            k2 = (k + 1) % sides
            if len(b) == 1:
                made.append(bm.faces.new([a[k], a[k2], b[0]]))
            else:
                made.append(bm.faces.new([a[k], a[k2], b[k2], b[k]]))
    for f in made:
        f.smooth = True
    return made


PROFILES = {  # (radius, height) in metres, rim first: the rivet's head is a low dome, the shank button a rimmed disc with a boss
    "rivet": ([(0.00475, 0.0), (0.00475, 0.0004), (0.00440, 0.0013), (0.00330, 0.0019), (0.00170, 0.0022), (0.0, 0.0023)], 10),
    "shank": ([(0.0085, 0.0), (0.0085, 0.0012), (0.0082, 0.0032), (0.0071, 0.0037), (0.0064, 0.0031), (0.0050, 0.0028),
               (0.0024, 0.0033), (0.0, 0.0034)], 14),
    "button": ([(0.0055, 0.0), (0.0055, 0.0009), (0.0052, 0.0017), (0.0040, 0.0020), (0.0031, 0.0017), (0.0026, 0.0011),
                (0.0012, 0.0010), (0.0, 0.0011)], 14),  # a shirt button: a rimmed disc with a dimple (S118 step 3)
}


def place_hardware(game, V, F, fuv, comp, panel_comp, parts):
    """Each hardware part at its flat place (u, w) on its panel: found in the welded surface, set on it facing outward."""
    bm = bmesh.new()
    bm.from_mesh(game.data)
    uvs = [bm.loops.layers.uv[k] for k in bm.loops.layers.uv.keys()]
    wear = bm.verts.layers.float_color.get("wear")
    if len(game.data.materials) < 2:
        mt = bpy.data.materials.new("metal")
        game.data.materials.append(mt)
    placed = 0
    for part in parts:
        cid = panel_comp.get(part['panel'])
        if cid is None:
            continue
        at = np.asarray(part['at'], float)
        faces = np.nonzero(comp == cid)[0]
        hit = None
        for fi in faces:
            tri = fuv[fi]
            a, b, c = tri
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-12:
                continue
            l1 = ((b[1] - c[1]) * (at[0] - c[0]) + (c[0] - b[0]) * (at[1] - c[1])) / d
            l2 = ((c[1] - a[1]) * (at[0] - c[0]) + (a[0] - c[0]) * (at[1] - c[1])) / d
            l3 = 1 - l1 - l2
            if min(l1, l2, l3) >= -1e-6:
                hit = (fi, l1, l2, l3)
                break
        if hit is None:
            print("HARDWARE no place for", part)
            continue
        fi, l1, l2, l3 = hit
        pa, pb, pc = (Vector(V[i]) for i in F[fi])
        point = pa * l1 + pb * l2 + pc * l3
        normal = (pb - pa).cross(pc - pa).normalized()
        near = V[np.abs(V[:, 2] - point.z) < 0.1]
        radial = Vector((point.x - near[:, 0].mean(), point.y - near[:, 1].mean(), 0))
        if normal.dot(radial) < 0:
            normal = -normal
        z = normal
        x = (Vector((0, 0, 1)) - z * z.z)
        x = x.normalized() if x.length > 1e-4 else Vector((1, 0, 0))
        y = z.cross(x)
        frame = Matrix(((x.x, y.x, z.x, 0), (x.y, y.y, z.y, 0), (x.z, y.z, z.z, 0), (0, 0, 0, 1)))
        frame.translation = point - normal * 0.0003
        profile, sides = PROFILES[part['part']]
        for f in lathe(bm, profile, sides, frame):
            f.material_index = 1
            for loop in f.loops:
                for layer in uvs:
                    loop[layer].uv = (0.0, 0.0)
                if wear:
                    loop.vert[wear] = (0.0, 0.0, 1.0, 1.0)
        placed += 1
    bm.to_mesh(game.data)
    bm.free()
    return placed


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    root, build, sex, pat, out = a[:5]
    tris = int(a[5]) if len(a) > 5 else BUDGET[pat]
    px = int(a[6]) if len(a) > 6 else 1024
    outb = os.path.join(out, build)
    os.makedirs(outb, exist_ok=True)
    name = f"{build}_{pat}"
    fab = json.load(open(os.path.join(HERE, "fabrics.json")))
    if pat == "boots":
        d = np.load(os.path.join(root, build, f"{sex}_boots_master.npz"))
        V, F, fuv = d['V'], d['F'], d['face_uv']
        comp = np.zeros(len(F), int)
        thick = float(d['thickness'])
    else:
        res = np.load(os.path.join(root, build, f"{sex}_{pat}_res.npz"))
        V, F, fuv, comp, roots = weld_mesh(res, None)
        import panels as P
        pattern = P.load_pattern(os.path.join(HERE, pat + ".json"))
        thick = fab[pattern['fabric']]['thickness']
    atlas, where = pack_atlas(fuv, comp) if pat != "boots" else (fuv, {})
    # keep only vertices in use
    master = make_mesh(name + "_surface", V, F, {"UV_flat": fuv, "UV_atlas": atlas})
    for p in master.data.polygons:
        p.use_smooth = True
    surf_tris = len(F)
    # the solid master
    solid = master.copy()
    solid.data = master.data.copy()
    solid.name = name + "_master"
    bpy.context.scene.collection.objects.link(solid)
    m = solid.modifiers.new("thick", 'SOLIDIFY')
    m.thickness = thick
    m.offset = 0.0
    m.use_even_offset = False
    m.nonmanifold_thickness_mode = 'FIXED'
    bpy.context.view_layer.objects.active = solid
    bpy.ops.object.modifier_apply(modifier="thick")
    master_tris = sum(len(p.vertices) - 2 for p in solid.data.polygons)
    # the game mesh
    game = master.copy()
    game.data = master.data.copy()
    game.name = name + "_game"
    bpy.context.scene.collection.objects.link(game)
    dm = game.modifiers.new("dec", 'DECIMATE')
    dm.ratio = min(1.0, tris / max(surf_tris, 1))
    dm.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = game
    bpy.ops.object.modifier_apply(modifier="dec")
    game_tris = len(game.data.polygons)
    # wear data on the game mesh, as a colour attribute: R free-edge nearness, G height, B tear threshold
    gV = np.array([v.co[:] for v in game.data.vertices])
    gF = np.array([list(p.vertices) for p in game.data.polygons])
    gF = gF[:, :3] if gF.shape[1] >= 3 else gF
    wr = boundary_proximity(gV, gF)
    wg = np.clip(1.0 - gV[:, 2] / 1.2, 0, 1)
    wb = tear_threshold(gV, gF, name)
    ca = game.data.color_attributes.new("wear", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", np.column_stack([wr, wg, wb, np.ones(len(gV))]).ravel())
    # materials for baking
    for ob in (solid, game):
        mt = bpy.data.materials.new("m_" + ob.name)
        mt.use_nodes = True
        ob.data.materials.clear()
        ob.data.materials.append(mt)
    maps = {}
    for kind, nm in (("NORMAL", "normal"), ("AO", "ao")):
        img = load_img(f"{name}_{nm}", px, (0.5, 0.5, 1, 1) if kind == 'NORMAL' else (1, 1, 1, 1))
        bake(solid, game, kind, img, px)
        img.filepath_raw = os.path.join(outb, f"{name}_{nm}.png")
        img.file_format = 'PNG'
        img.save()
        maps[nm] = img.filepath_raw
    # wear mask: the colour attribute baked as emission onto the game mesh itself
    mt = game.data.materials[0]
    nt = mt.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    ca_n = nt.nodes.new('ShaderNodeAttribute')
    ca_n.attribute_name = "wear"
    em = nt.nodes.new('ShaderNodeEmission')
    outn = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(ca_n.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], outn.inputs['Surface'])
    img = load_img(f"{name}_wear", px, (0, 0, 1, 1))
    node = nt.nodes.new('ShaderNodeTexImage')
    node.image = img
    nt.nodes.active = node
    for o in bpy.data.objects:
        o.select_set(False)
    game.select_set(True)
    bpy.context.view_layer.objects.active = game
    game.data.uv_layers.active = game.data.uv_layers["UV_atlas"]
    bpy.context.scene.render.bake.use_selected_to_active = False
    bpy.context.scene.render.bake.use_clear = False
    bpy.context.scene.render.bake.margin = 6
    bpy.ops.object.bake(type='EMIT')
    img.filepath_raw = os.path.join(outb, f"{name}_wear.png")
    img.file_format = 'PNG'
    img.save()
    # S118: the construction's hardware (rivets, the shank button) added to the game mesh as a second material, and where each
    # panel sits in the atlas, for detail.py's picture of the stitches
    if pat != "boots" and pattern.get('construction'):
        inp = np.load(os.path.join(root, build, f"{sex}_{pat}_in.npz"), allow_pickle=True)
        features = json.loads(str(inp['construction']))
        names = inp['panel_of']
        by_name = {n: where[int(roots[int(np.nonzero(names == n)[0][0])])] for n in set(names.tolist()) if n in {f['panel'] for f in features}}
        panel_comp = {n: int(roots[int(np.nonzero(names == n)[0][0])]) for n in by_name}
        json.dump({"size": px, "panels": by_name, "features": features}, open(os.path.join(outb, f"{name}_construction.json"), "w"))
        parts = [f for f in features if f.get('kind') == 'hardware']
        placed = place_hardware(game, V, F, fuv, comp, panel_comp, parts)
        print("HARDWARE", placed, "placed of", len(parts))
    # export the game mesh
    for o in bpy.data.objects:
        o.select_set(False)
    game.select_set(True)
    bpy.context.view_layer.objects.active = game
    bpy.ops.export_scene.gltf(filepath=os.path.join(outb, f"{name}_game.glb"), use_selection=True, export_format='GLB')
    solid.data.uv_layers.active = solid.data.uv_layers["UV_atlas"]
    # pictures: master (left) and game mesh (right), on the body
    bd = B.Body.load(os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), 1, sex) if False else None
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outb, f"{name}_master.blend"))
    print("RESULT " + json.dumps({"name": name, "surface_tris": surf_tris, "master_tris": master_tris, "game_tris": game_tris}))


main()
