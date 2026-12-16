"""Five ground-cover clump kits (P144, FOL-04 / S051) -> assets/foliage/groundcover/<id>[_lod1].glb + groundcover.json.

  blender -b --factory-startup --python tools/P141_Foliage_WaveOne/foliage/build_groundcover.py -- build  [--only a,b]
  blender -b --factory-startup --python tools/P141_Foliage_WaveOne/foliage/build_groundcover.py -- render
  python tools/P141_Foliage_WaveOne/foliage/build_groundcover.py compose          (PIL: tiles -> work/gated/S051_bushes/groundcover_*.png)
Run Blender through tools/night/turn.py (see tools/foliage.ps1 for the bushes' pattern).

A clump is a fan of ARCHED ribbon blades (3-4 rows, tip is one vertex, 5-7 tris a blade), not billboards: every blade
leans out of the root and bends over, so the high third-person camera sees them as curved strands. Flat opaque colour,
no alpha texture: low overdraw, no masked cards. Blades face outward from the clump; the normals blend the blade normal
with +Z (0.45 : 0.9) so a clump shades as one soft tuft that follows the ground normal.

Vertex colour COLOR_0 "WindWeights" (same channels as the bushes, P141):
  R = sway radial weight (horizontal distance from the root axis / clump radius, ^1.2)
  G = flutter weight (0.15 at the blade base -> 1.0 at the tip; stiff stalks/heads keep it low)
  B = height above the ground / clump height
  A = baked AO (1 open, ~0.35 deep inside and at the roots)
Coordinates in Blender: metres, Z up, root axis at (0, 0, 0); exported Y up. Materials are double sided.
"""
import json
import math
import random
import sys
from pathlib import Path

try:
    import bpy
    from mathutils import Vector, Quaternion
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT_DIR = ROOT / "assets" / "foliage" / "groundcover"
GATED = ROOT / "work" / "gated" / "S051_bushes"
TILES = GATED / "tiles_groundcover"

SLOTS = {  # natural, desaturated (linear rgb, roughness)
    "grass_dark": ((0.040, 0.066, 0.026), 0.90),
    "grass_light": ((0.105, 0.140, 0.052), 0.86),
    "dry": ((0.215, 0.185, 0.100), 0.90),
    "flower": ((0.400, 0.330, 0.085), 0.70),
    "cattail": ((0.060, 0.036, 0.024), 0.85),
}
SLOT_LIST = list(SLOTS)
GD, GL, DRY, FLW, CAT = range(5)

# kind: 'blade' = tapered arched ribbon; counts are LOD0, LOD1 keeps every `thin`-th blade and widens it.
SPEC = {
    "wild_meadow_grass": dict(
        nice="Wild meadow grass", seed=1441, radius=0.20, height=0.40, tris=(90, 220), tris1=(36, 80),
        blades=24, k=3, k1=3, hrange=(0.55, 1.0), w0=(0.011, 0.016), lean=(0.10, 0.50), bend=(0.55, 1.15),
        mats=((GD, 0.45), (GL, 0.40), (DRY, 0.15)), ears=3, ear_len=0.07),
    "tall_verge_grass": dict(
        nice="Tall verge grass", seed=2441, radius=0.24, height=0.54, tris=(90, 220), tris1=(36, 80),
        blades=22, k=3, k1=3, hrange=(0.60, 1.0), w0=(0.012, 0.018), lean=(0.08, 0.42), bend=(0.65, 1.30),
        mats=((GD, 0.35), (GL, 0.40), (DRY, 0.25)), ears=5, ear_len=0.11),
    "cracked_asphalt_weeds": dict(
        nice="Cracked-asphalt weeds", seed=3441, radius=0.24, height=0.30, tris=(90, 220), tris1=(36, 80),
        blades=0, k=3, k1=3, hrange=(0.5, 1.0), w0=(0.02, 0.03), lean=(0.9, 1.35), bend=(0.35, 0.8),
        mats=((GD, 0.5), (GL, 0.5)), ears=0, ear_len=0.0, rosette=16, upright=6, flowers=4),
    "coastal_dune_grass": dict(
        nice="Coastal dune grass", seed=4441, radius=0.26, height=0.46, tris=(90, 220), tris1=(36, 80),
        blades=24, k=3, k1=3, hrange=(0.55, 1.0), w0=(0.010, 0.014), lean=(0.04, 0.34), bend=(0.30, 0.80),
        mats=((GL, 0.35), (DRY, 0.45), (GD, 0.20)), ears=4, ear_len=0.09),
    "riverbank_reeds_cattails": dict(
        nice="Riverbank reeds & cattails", seed=5441, radius=0.30, height=1.30, tris=(90, 220), tris1=(36, 80),
        blades=14, k=4, k1=3, hrange=(0.60, 1.0), w0=(0.016, 0.022), lean=(0.04, 0.26), bend=(0.35, 0.85),
        mats=((GD, 0.40), (GL, 0.40), (DRY, 0.20)), ears=0, ear_len=0.0, cattails=3),
}


# ----------------------------------------------------------------------------------------------- geometry
class Mesh:
    def __init__(self, height, radius):
        self.v, self.f, self.m, self.n, self.col = [], [], [], [], []
        self.H, self.R = height, radius

    def vert(self, p, normal, g, ao_base=1.0):
        h = math.hypot(p.x, p.y)
        r = min(1.0, h / self.R) ** 1.2
        b = max(0.0, min(1.0, p.z / self.H))
        a = max(0.30, min(1.0, ao_base * (0.38 + 0.62 * b ** 0.55) * (0.78 + 0.22 * min(1.0, h / self.R))))
        self.v.append(tuple(p))
        self.n.append(tuple(normal.normalized()))
        self.col.append((r, g, b, a))
        return len(self.v) - 1

    def tri(self, a, b, c, mat):
        self.f.append((a, b, c))
        self.m.append(mat)


def blade(M, az, root, L, lean, bend, w0, k, mat, twist=0.0, flutter=1.0, wscale=1.0, stiff=False):
    """Arched ribbon. `lean` = angle of the first segment from vertical, `bend` = extra angle by the tip (rad)."""
    ca, sa = math.cos(az), math.sin(az)
    out = Vector((ca, sa, 0.0))
    perp = Vector((-sa, ca, 0.0))
    pos = Vector(root)
    pts, tans = [Vector(pos)], []
    for i in range(k):
        s = (i + 0.5) / k
        th = lean + bend * s ** 1.25
        d = Vector((math.sin(th) * ca, math.sin(th) * sa, math.cos(th)))
        tans.append(d)
        pos = pos + d * (L / k)
        pts.append(Vector(pos))
    tans.append(tans[-1])
    rows = []
    for i in range(k + 1):
        s = i / k
        w = w0 * wscale * (1.0 - s ** 1.6) if i < k else 0.0
        side = Quaternion(tans[i], twist * s) @ perp
        side = (side - tans[i] * side.dot(tans[i])).normalized()
        nf = side.cross(tans[i])
        rows.append((pts[i], side, w, nf, s))
    flip = rows[0][3].dot(out) < 0.0  # make the geometric face look outward
    ids = []
    for i, (p, side, w, nf, s) in enumerate(rows):
        n = (nf if not flip else -nf) * 0.45 + Vector((0, 0, 0.9))
        g = 0.15 + 0.85 * s ** 1.3 if not stiff else 0.10 + 0.25 * s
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
    return pts[-1]


def disc(M, c, radius, mat, tilt_az=0.0, tilt=0.3, n=6):
    """Flower head: a hexagon fan tilted toward the camera-ish direction (n tris)."""
    nrm = Vector((math.sin(tilt) * math.cos(tilt_az), math.sin(tilt) * math.sin(tilt_az), math.cos(tilt)))
    u = nrm.cross(Vector((0, 0, 1))) if abs(nrm.z) < 0.99 else Vector((1, 0, 0))
    u.normalize()
    v = nrm.cross(u)
    ctr = M.vert(c, nrm, 0.35)
    ring = [M.vert(c + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * radius, nrm, 0.45)
            for i in range(n)]
    for i in range(n):
        M.tri(ctr, ring[i], ring[(i + 1) % n], mat)


def cattail_head(M, base, length, radius, mat, sides, rings):
    """Brown spike: tapered prism standing on `base` (z up), `sides` x `rings` quads + cone tip."""
    prof = [(0.0, 0.0)] + [(0.04 + 0.92 * i / max(1, rings - 1), 1.0) for i in range(rings)] + [(1.0, 0.0)]
    ids = []
    for j, (t, rf) in enumerate(prof):
        z = base.z + length * t
        if rf == 0.0:
            ids.append([M.vert(Vector((base.x, base.y, z)), Vector((0, 0, 1 if t else -1)), 0.2)])
            continue
        rr = radius * rf * (0.85 + 0.15 * math.sin(math.pi * t))
        ring = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            p = Vector((base.x + math.cos(a) * rr, base.y + math.sin(a) * rr, z))
            ring.append(M.vert(p, Vector((math.cos(a), math.sin(a), 0.2)), 0.2))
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


def pick(rng, weights):
    x, acc = rng.random(), 0.0
    for m, w in weights:
        acc += w
        if x <= acc:
            return m
    return weights[-1][0]


def build_clump(sid, lod):
    sp = SPEC[sid]
    rng = random.Random(sp["seed"])
    M = Mesh(sp["height"], sp["radius"])
    H, R = sp["height"], sp["radius"]
    thin = 2 if lod else 1
    wsc = 1.55 if lod else 1.0
    k = sp["k1"] if lod else sp["k"]

    def root_at(az_hint=None):
        a = rng.uniform(0, 2 * math.pi)
        rr = R * 0.55 * math.sqrt(rng.random())
        return Vector((math.cos(a) * rr, math.sin(a) * rr, -0.01)), (a if az_hint is None else az_hint)

    def spec_blade(i, n, lrange=None, **kw):
        root, a = root_at()
        az = math.atan2(root.y, root.x) + rng.uniform(-0.9, 0.9) if root.length > 0.02 else a
        Lh = rng.uniform(*sp["hrange"])
        keep = (i % thin == 0)
        args = dict(L=H * Lh * 1.08, lean=rng.uniform(*sp["lean"]), bend=rng.uniform(*sp["bend"]),
                    w0=rng.uniform(*sp["w0"]), mat=pick(rng, sp["mats"]), twist=rng.uniform(-1.0, 1.0))
        args.update(kw)
        if keep:
            if lod:
                args["L"] *= 0.97
            blade(M, az, root, k=args.pop("k", k), wscale=wsc, **args)

    if "rosette" in sp:  # weeds: low broad leaves + a few upright blades + flower stalks
        for i in range(sp["rosette"]):
            root, a = root_at()
            az = (2 * math.pi * i / sp["rosette"]) + rng.uniform(-0.25, 0.25)
            if i % thin == 0:
                blade(M, az, root * 0.4, rng.uniform(0.15, 0.30) * (0.95 if lod else 1.0), rng.uniform(*sp["lean"]),
                      rng.uniform(*sp["bend"]), rng.uniform(*sp["w0"]), 3, pick(rng, sp["mats"]), rng.uniform(-0.6, 0.6),
                      wscale=wsc * 1.15, flutter=0.7)
        for i in range(sp["upright"]):
            root, a = root_at()
            if i % thin == 0:
                blade(M, a, root, rng.uniform(0.16, 0.26), rng.uniform(0.12, 0.40), rng.uniform(0.5, 0.9), 0.010,
                      3, GD, rng.uniform(-1, 1), wscale=wsc)
        nfl = sp["flowers"] if not lod else 2
        for i in range(nfl):
            root, a = root_at()
            a = math.atan2(root.y, root.x)
            tip = blade(M, a, root * 0.3, rng.uniform(0.24, 0.31), rng.uniform(0.05, 0.22), rng.uniform(0.2, 0.5), 0.006,
                        2, GD, 0.0, flutter=0.4, wscale=wsc, stiff=True)
            disc(M, tip + Vector((0, 0, 0.008)), 0.020 + (0.004 if lod else 0), FLW, a, 0.25, 6 if not lod else 5)
        return M
    if "cattails" in sp:
        for i in range(sp["blades"]):
            spec_blade(i, sp["blades"])
        nct = sp["cattails"] if not lod else 1
        for i in range(nct):
            root, a = root_at()
            a = math.atan2(root.y, root.x)
            top = rng.uniform(1.12, 1.26)
            # stiff nearly-straight stalk: one ribbon, head standing on its tip
            tip = blade(M, a, root * 0.5, top - 0.12, rng.uniform(0.02, 0.07), rng.uniform(0.04, 0.12), 0.010, 2, DRY,
                        0.0, flutter=0.4, wscale=1.0, stiff=True)
            cattail_head(M, tip + Vector((0, 0, -0.01)), 0.13, 0.021, CAT, 5, 2 if not lod else 1)
        return M
    nb = sp["blades"]
    for i in range(nb):
        spec_blade(i, nb)
    for i in range(sp["ears"] if not lod else sp["ears"] // 2):
        root, a = root_at()
        a = math.atan2(root.y, root.x)
        L = H * rng.uniform(0.88, 1.15)
        tip = blade(M, a, root * 0.4, L, rng.uniform(0.06, 0.20), rng.uniform(0.3, 0.7), 0.005, 2, DRY, 0.0,
                    flutter=0.5, wscale=1.0, stiff=True)
        d = Vector((math.cos(a) * 0.35, math.sin(a) * 0.35, 1.0)).normalized()
        # seed ear: narrow arched ribbon continuing the stalk
        ear = Vector(tip)
        blade(M, a, ear, sp["ear_len"], 0.35, 0.35, 0.012 * (1.4 if lod else 1.0), 2, DRY, 0.0, flutter=0.9,
              wscale=1.0, stiff=False)
    return M


# ----------------------------------------------------------------------------------------------- blender side
def make_mats(display=False):
    mats = {}
    for name, (rgb, rough) in SLOTS.items():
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


def to_object(M, name, mats):
    me = bpy.data.meshes.new(name)
    me.from_pydata(M.v, [], M.f)
    me.update()
    attr = me.color_attributes.new(name="WindWeights", type="FLOAT_COLOR", domain="POINT")
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = 0
    for i, c in enumerate(M.col):
        attr.data[i].color = c
    for sl in SLOT_LIST:
        me.materials.append(mats[sl])
    for pl, mi in zip(me.polygons, M.m):
        pl.material_index = mi
        pl.use_smooth = True
    me.normals_split_custom_set_from_vertices(M.n)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def export_glb(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
        export_normals=True, export_texcoords=False, export_vertex_color="ACTIVE",
        export_active_vertex_color_when_no_material=True, export_materials="EXPORT", export_image_format="AUTO",
        export_extras=False, export_cameras=False, export_lights=False, export_animations=False,
        export_skins=False, export_morph=False)


def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"only": None}
    for k, v in zip(a[1::2], a[2::2]):
        if k == "--only":
            opt["only"] = v.split(",")
    return (a[0] if a else "build"), opt


def mode_build(opt):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jf = OUT_DIR / "groundcover.json"
    meta = {e["id"]: e for e in json.loads(jf.read_text(encoding="utf-8"))} if jf.exists() else {}
    bad = []
    for sid, sp in SPEC.items():
        if opt["only"] and sid not in opt["only"]:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = make_mats()
        entry = {"id": sid, "name": sp["nice"], "height_m": sp["height"], "lods": {}}
        for lod in (0, 1):
            M = build_clump(sid, lod)
            lo, hi = sp["tris1"] if lod else sp["tris"]
            n = len(M.f)
            used = sorted(set(M.m))
            xs = [p[0] for p in M.v]
            ys = [p[1] for p in M.v]
            zs = [p[2] for p in M.v]
            if not lo <= n <= hi:
                bad.append(f"{sid} lod{lod}: {n} tris not in {lo}-{hi}")
            name = sid + ("_lod1" if lod else "")
            ob = to_object(M, name, mats)
            export_glb(ob, OUT_DIR / f"{name}.glb")
            entry["lods"][f"lod{lod}"] = {"triangles": n, "vertices": len(M.v), "draw_calls": len(used),
                                          "materials": [SLOT_LIST[i] for i in used]}
            entry["bounds"] = {"x_m": [round(min(xs), 3), round(max(xs), 3)], "y_m": [round(min(ys), 3), round(max(ys), 3)],
                               "height_m": round(max(zs), 3)} if lod == 0 else entry["bounds"]
            print(f"BUILT {name}: {n} tris, {len(M.v)} verts, mats {[SLOT_LIST[i] for i in used]}, h {max(zs):.2f}", flush=True)
        meta[sid] = entry
    ordered = [meta[k] for k in SPEC if k in meta]
    jf.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8", newline="\n")
    if bad:
        print("BUDGET FAIL: " + "; ".join(bad))
        sys.exit(1)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def render_scene(path, eye, target, lens, size=(720, 720)):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_end = 100.0
    cam = bpy.data.objects.new("cam", cd)
    cam.location = Vector(eye)
    sc.collection.objects.link(cam)
    sc.camera = cam
    look_at(cam, target)
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def studio(figure):
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_bushes", HERE / "build_bushes.py")
    bb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bb)  # read-only reuse of the bushes' studio / figure
    bb.studio(figure)


def mode_render(opt):
    TILES.mkdir(parents=True, exist_ok=True)
    clumps = list(SPEC)
    for sid in clumps:  # human scale
        studio(True)
        mats = make_mats(True)
        ob = to_object(build_clump(sid, 0), sid, mats)
        ob.rotation_euler = (0, 0, 0.4)
        bpy.context.view_layer.update()
        render_scene(TILES / f"{sid}.png", (0.6, -3.0, 1.1), (0.6, 0, 0.82), 42.0)
        print("RENDERED", sid, flush=True)
    studio(False)  # close-up, all five
    mats = make_mats(True)
    for i, sid in enumerate(clumps):
        ob = to_object(build_clump(sid, 0), sid, mats)
        ob.location = ((i - 2) * 0.62, 0, 0)
        ob.rotation_euler = (0, 0, 0.4 * i)
    bpy.context.view_layer.update()
    render_scene(TILES / "closeup.png", (0.0, -2.9, 1.0), (0, 0, 0.45), 40.0)
    # 4x4 m patches: 30-60 clumps, LOD0, slight scale and rotation scatter, camera like the high 3rd-person view
    counts = {"wild_meadow_grass": 52, "tall_verge_grass": 40, "cracked_asphalt_weeds": 36, "coastal_dune_grass": 40,
              "riverbank_reeds_cattails": 34}
    for sid in clumps:
        studio(True)
        mats = make_mats(True)
        base = to_object(build_clump(sid, 0), sid, mats)
        rng = random.Random(77)
        me = base.data
        for i in range(counts[sid]):
            ob = bpy.data.objects.new(f"{sid}_{i}", me)
            bpy.context.scene.collection.objects.link(ob)
            s = rng.uniform(0.8, 1.25)
            ob.location = (rng.uniform(-2, 2), rng.uniform(-2, 2), 0)
            ob.rotation_euler = (0, 0, rng.uniform(0, 6.283))
            ob.scale = (s, s, s * rng.uniform(0.85, 1.15))
        base.location = (rng.uniform(-2, 2), rng.uniform(-2, 2), 0)
        bpy.context.view_layer.update()
        render_scene(TILES / f"patch_{sid}.png", (0.0, -7.5, 5.6), (0.2, 0.0, 0.35), 40.0)
        print("RENDERED patch", sid, flush=True)


# ----------------------------------------------------------------------------------------------- compose (PIL)
def mode_compose():
    from PIL import Image, ImageDraw, ImageFont
    meta = {e["id"]: e for e in json.loads((OUT_DIR / "groundcover.json").read_text(encoding="utf-8"))}

    def font(sz):
        for p in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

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

    def lab(sid):
        l = meta[sid]["lods"]
        return (f"{SPEC[sid]['nice']} · {meta[sid]['bounds']['height_m']:.2f} m · "
                f"{l['lod0']['triangles']} / {l['lod1']['triangles']} tris")

    t = [Image.open(TILES / f"{s}.png").convert("RGB") for s in SPEC] + [Image.open(TILES / "closeup.png").convert("RGB")]
    l = [f"{i + 1}. {lab(s)}" for i, s in enumerate(SPEC)] + ["6. All five side by side, close-up"]
    grid(t, l, 3, 2, GATED / "groundcover_5types_3x2.png",
         "Make Alive · P144 / S051 ground cover · human scale (1.75 m figure at the right)",
         "Arched ribbon blades, flat opaque colour, no alpha cards · label = LOD0 / LOD1 triangles")
    t = [Image.open(TILES / f"patch_{s}.png").convert("RGB") for s in SPEC] + [Image.open(TILES / "closeup.png").convert("RGB")]
    n = {"wild_meadow_grass": 52, "tall_verge_grass": 40, "cracked_asphalt_weeds": 36, "coastal_dune_grass": 40,
         "riverbank_reeds_cattails": 34}
    l = [f"{i + 1}. {SPEC[s]['nice']} · 4x4 m, {n[s]} clumps" for i, s in enumerate(SPEC)] + ["6. Close-up (clump detail)"]
    grid(t, l, 3, 2, GATED / "groundcover_patches_3x2.png",
         "Make Alive · P144 / S051 ground cover as 4 x 4 m patches (high third-person view)",
         "30-60 LOD0 clumps per patch, random yaw and 0.8-1.25x scale")


if __name__ == "__main__":
    if IN_BLENDER:
        md, op = parse_args()
        {"build": mode_build, "render": mode_render}[md](op)
    else:
        mode_compose()
