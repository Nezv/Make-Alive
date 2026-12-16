"""Outskirts mountain horizon ring (P147, FOL-07 / S057 / SPECS 6.5): one 360-degree, collision-free background mesh.

    python tools/night/turn.py -- powershell -ExecutionPolicy Bypass -File tools/blender.ps1 -b --factory-startup --python-exit-code 1 --python tools/P141_Foliage_WaveOne/foliage/build_mountain_vista.py -- build
    ... same, last word `render`  -> tiles into work/gated/S057/vista/tiles (street level and a 10-storey rooftop, north-west / north-east / south)
    python tools/P141_Foliage_WaveOne/foliage/build_mountain_vista.py compose     (PIL: tiles -> work/gated/S057/vista/vista_ring_3x2.png)

Model -> assets/foliage/vista/mountain_vista.glb (+ vista.json): ONE drawn mesh, glTF Y up, street metres, origin at the
street's (0,0) so it is placed at identity (Unreal: (x, z, y) * 100, yaw 0). No collision, no UVs, no textures:
the look is the vertex colour (COLOR_0, linear): forest green, rock above the tree line, a sun-lit side, and a haze
that grows with distance (lighter and bluer; the ridges layer into silhouettes). The sea sector (south of the base,
`z > ~330`) is a flat dark sea at WATER_Y fading to the horizon haze, with a few distant headlands across the bay.
The ring does not depend on the water carving (P131): its inner edge is the base rectangle of tools/P242_City_WaveFour/buildings/city_layout.py
(BASE) minus 12 m, 0.25 m below the forest floor, so nothing shows between the two; it ends at radius 2400 m.
Tri budget 14,000 (LOD0, the whole ring).
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "assets" / "foliage" / "vista"
GATED = ROOT / "work" / "gated" / "S057" / "vista"
TILES = GATED / "tiles"

BASE_MIN, BASE_MAX = (-555.0, -588.0), (549.0, 318.0)   # city_layout.BASE
CENTRE = ((BASE_MIN[0] + BASE_MAX[0]) / 2, (BASE_MIN[1] + BASE_MAX[1]) / 2)
R_OUT = 2400.0
FLOOR_Y, WATER_Y = -0.05, -1.60
AN, RN = 288, 25                                   # 288 * 24 * 2 = 13,824 tris

try:
    import bpy
    import numpy as np
    from mathutils import Vector
except ImportError:
    bpy = None
    import numpy as np  # noqa


# ---------------------------------------------------------------- noise
def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def hash2(ix, iz, seed):
    h = (ix * 374761393 + iz * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, z, seed):
    ix, iz = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    fx, fz = x - ix, z - iz
    fx, fz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    a, b = hash2(ix, iz, seed), hash2(ix + 1, iz, seed)
    c, d = hash2(ix, iz + 1, seed), hash2(ix + 1, iz + 1, seed)
    return (a * (1 - fx) + b * fx) * (1 - fz) + (c * (1 - fx) + d * fx) * fz


def fbm(x, z, seed, octaves=4):
    v, amp, f, tot = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        v = v + amp * vnoise(x * f, z * f, seed + o * 17)
        tot += amp
        amp *= 0.5
        f *= 2.03
    return v / tot


def ridged(x, z, seed, octaves=4):
    v, amp, f, tot = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(2.0 * vnoise(x * f, z * f, seed + o * 31) - 1.0)
        v = v + amp * n * n
        tot += amp
        amp *= 0.5
        f *= 2.1
    return v / tot


def ang_noise(theta, seed, harmonics=(2, 3, 5, 7, 11, 17, 23)):
    """Periodic in theta (so the ring closes), roughly 0..1."""
    rng = np.random.default_rng(seed)
    v = np.zeros_like(theta)
    tot = 0.0
    for h in harmonics:
        a = 1.0 / (h ** 0.6)
        v += a * np.sin(h * theta + rng.uniform(0, 2 * math.pi))
        tot += a
    return 0.5 + 0.5 * v / tot * 1.6


# ---------------------------------------------------------------- terrain
def rect_edge_dist(theta):
    """Distance from CENTRE to the base rectangle (minus 12 m) along theta."""
    dx, dz = np.cos(theta), np.sin(theta)
    hx, hz = (BASE_MAX[0] - BASE_MIN[0]) / 2, (BASE_MAX[1] - BASE_MIN[1]) / 2
    t = np.minimum(hx / np.maximum(np.abs(dx), 1e-6), hz / np.maximum(np.abs(dz), 1e-6))
    return t - 12.0


BANDS = [  # centre radius, half width, height (m): foothills, then three ridgelines, then the far range
    (820.0, 170.0, 85.0), (1240.0, 230.0, 230.0), (1720.0, 300.0, 420.0), (2250.0, 380.0, 700.0)]
HEADLANDS = [  # x, z, half length x, half depth z, height: dark coastal silhouettes across the bay (south)
    (-900.0, 1250.0, 420.0, 60.0, 90.0), (-300.0, 1650.0, 520.0, 80.0, 150.0), (650.0, 1450.0, 380.0, 55.0, 105.0),
    (1250.0, 1900.0, 620.0, 90.0, 190.0), (-1500.0, 1950.0, 560.0, 85.0, 170.0), (150.0, 2250.0, 700.0, 70.0, 130.0)]


def terrain(x, z, theta, r):
    d = r - rect_edge_dist(theta)
    h = 70.0 * smooth(0.0, 520.0, d) ** 1.3 * (0.55 + 0.9 * fbm(x / 260, z / 260, 5))
    h = np.maximum(h, 0.05 * np.minimum(d, 1300.0) * (0.7 + 0.6 * fbm(x / 300, z / 300, 8)))   # rising foothill apron: no sky wedge at the base
    for k, (rk, wk, hk) in enumerate(BANDS):
        rk = rk + 140.0 * (ang_noise(theta, 40 + k) - 0.5)
        mass = 0.45 + 0.55 * ang_noise(theta * 1.0, 60 + k, (3, 5, 8, 13, 21, 29))
        prof = np.exp(-(((r - rk) / wk) ** 2))
        h = np.maximum(h, hk * mass * prof * (0.75 + 0.5 * ridged(x / 330, z / 330, 80 + k)))
    env = smooth(120.0, 1900.0, d)
    h = h + env * (90.0 * ridged(x / 520, z / 520, 9) + 30.0 * fbm(x / 90, z / 90, 3))
    h = h * smooth(0.0, 160.0, d) ** 0.8                         # meets the base at the forest floor (no cliff at the inner edge)
    h = h + 3.5 * (vnoise(x / 11.0, z / 11.0, 77) - 0.5) * smooth(300, 1200, d)       # tree-top serration
    # land -> sea: the coast sits south of the base; the east and west shores run down to it
    coast = 345.0 + 150.0 * (fbm(x / 500, 0 * z + 1.0, 21) - 0.5) * 2
    land = 1.0 - smooth(coast - 40.0, coast + 330.0, z)
    y = np.where(land > 0.0, (FLOOR_Y - 0.2) + h * land, 0.0) + (1.0 - land) * WATER_Y
    y = np.where(land >= 1.0, FLOOR_Y - 0.2 + h, y)
    sea_h = np.zeros_like(y)
    for hx, hz, lx, lz, hh in HEADLANDS:
        sea_h = np.maximum(sea_h, hh * np.exp(-(((x - hx) / lx) ** 2 + ((z - hz) / lz) ** 2)
                                              ) * (0.7 + 0.5 * vnoise(x / 70, z / 70, 4)))
    y = y + sea_h * (1.0 - land)
    return y, land


def build_arrays():
    th = np.arange(AN) * (2 * math.pi / AN)
    t = np.linspace(0.0, 1.0, RN)
    rr = (t ** 1.35)[None, :]
    r_in = rect_edge_dist(th)[:, None]
    r = r_in + (R_OUT - r_in) * rr
    T = th[:, None] + 0 * r
    x = CENTRE[0] + r * np.cos(T)
    z = CENTRE[1] + r * np.sin(T)
    y, land = terrain(x, z, T, r)
    return x, z, y, land, r


def srgb2lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def vertex_colours(x, z, y, land, r):
    P = np.stack([x, y, z], -1)                                       # (AN, RN, 3) street axes
    ta = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    tr = np.gradient(P, axis=1)
    n = np.cross(tr, ta)
    n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    n = np.where(n[..., 1:2] < 0, -n, n)
    sun = np.array([-0.55, 0.62, 0.55]); sun /= np.linalg.norm(sun)    # high, from the south-west
    lam = np.clip((n * sun).sum(-1), 0.0, 1.0)
    light = 0.50 + 0.62 * lam
    hgt = y - FLOOR_Y
    noise = fbm(x / 40, z / 40, 11, 3)
    lo = np.array([0.062, 0.105, 0.060]); hi = np.array([0.085, 0.130, 0.078])
    forest = lo + (hi - lo) * noise[..., None]
    forest = forest * (0.85 + 0.35 * fbm(x / 9, z / 9, 5, 2))[..., None]
    rock = np.array([0.255, 0.245, 0.230]) * (0.8 + 0.4 * noise[..., None])
    line = 560.0 + 160.0 * (fbm(x / 420, z / 420, 13) - 0.5)
    rockf = smooth(line, line + 140.0, hgt)[..., None]
    scree = np.array([0.11, 0.105, 0.095])
    col = forest * (1 - rockf) + rock * rockf
    col = col * (1 - 0.25 * smooth(0.1, 0.45, 1.0 - n[..., 1])[..., None]) + scree * 0.0
    col = col * light[..., None]
    # sea
    d_sea = np.clip((r - 500.0) / (R_OUT - 500.0), 0, 1)
    sea = np.array([0.030, 0.052, 0.066]) + (np.array([0.20, 0.27, 0.34]) - np.array([0.030, 0.052, 0.066])) * (d_sea ** 1.6)[..., None]
    shore = smooth(-0.05, 0.9, land)[..., None]
    col = col * shore + sea * (1 - shore) + (1 - shore) * 0.0
    # headland sea-side rock/forest stays dark; the haze takes it
    haze_c = np.array([0.50, 0.60, 0.70])
    dist = np.hypot(x - CENTRE[0], z - CENTRE[1])
    fog = 1.0 - np.exp(-((dist / 2300.0) ** 1.25) * 1.55)
    fog = np.clip(fog + 0.18 * (1 - smooth(0, 260, hgt)) * smooth(900, 2000, dist), 0, 0.93)[..., None]
    col = col * (1 - fog) + haze_c * fog
    return srgb2lin(np.clip(col, 0, 1) ** 0.62)         # col was authored as a plain albedo; lift to sRGB-ish then linear


# ---------------------------------------------------------------- Blender
def make_mesh():
    x, z, y, land, r = build_arrays()
    col = vertex_colours(x, z, y, land, r)
    verts = np.stack([x, -z, y], -1).reshape(-1, 3)               # Blender: x east, y north (= -street z), z up
    idx = lambda i, j: (i % AN) * RN + j
    faces = []
    for i in range(AN):
        for j in range(RN - 1):
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            faces += [(a, b, c), (a, c, d)]
    v = verts
    f0 = faces[0]
    nz = np.cross(v[f0[1]] - v[f0[0]], v[f0[2]] - v[f0[0]])[2]
    if nz < 0:
        faces = [(f[0], f[2], f[1]) for f in faces]
    me = bpy.data.meshes.new("mountain_vista")
    me.from_pydata(verts.tolist(), [], faces)
    me.update()
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    flat = np.concatenate([col.reshape(-1, 3), np.ones((AN * RN, 1))], 1)
    ca.data.foreach_set("color", flat.ravel().astype(np.float32))
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("mountain_vista", me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("vista_vertex")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    node = nt.nodes.new("ShaderNodeVertexColor")
    node.layer_name = "Col"
    nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 1.0
    me.materials.append(mat)
    return ob, len(faces), float(y.max()), float(y.min())


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob, tris, ymax, ymin = make_mesh()
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=str(OUT / "mountain_vista.glb"), export_format="GLB", use_selection=True,
                              export_yup=True, export_apply=True)
    info = {"id": "mountain_vista", "tris": tris, "verts": AN * RN, "collision": False,
            "centre_m": [round(CENTRE[0], 2), round(CENTRE[1], 2)], "radius_out_m": R_OUT,
            "inner_edge": "base rectangle minus 12 m", "height_range_m": [round(ymin, 2), round(ymax, 1)],
            "origin": "street (0,0), place at identity; glTF Y up, street metres", "vertex_colour": "COLOR_0 linear"}
    (OUT / "vista.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("built", info, flush=True)


def render():
    TILES.mkdir(parents=True, exist_ok=True)
    views = [("street", 1.7), ("roof", 35.0)]
    dirs = [("nw", 315.0), ("ne", 45.0), ("s", 180.0)]     # compass yaw: 0 = north, clockwise
    for hname, hz in views:
        for dname, yaw in dirs:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            ob, tris, _, _ = make_mesh()
            sc = bpy.context.scene
            # the base: a flat forest-floor slab so the ring's inner edge has something to meet (render only)
            bm = bpy.data.meshes.new("base")
            w0, w1 = BASE_MIN, BASE_MAX
            bm.from_pydata([(w0[0], -w0[1], FLOOR_Y), (w1[0], -w0[1], FLOOR_Y), (w1[0], -w1[1], FLOOR_Y), (w0[0], -w1[1], FLOOR_Y)],
                           [], [(0, 1, 2, 3)])
            bo = bpy.data.objects.new("base", bm)
            sc.collection.objects.link(bo)
            sc.render.engine = "CYCLES"          # Workbench crashes the GPU driver in -b; Cycles CPU shows the flat vertex colours
            sc.cycles.device = "CPU"
            sc.cycles.samples = 4
            sc.cycles.use_denoising = False
            for m in (ob.data.materials[0],):
                nt = m.node_tree
                nt.nodes.clear()
                vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
                em = nt.nodes.new("ShaderNodeEmission")
                outn = nt.nodes.new("ShaderNodeOutputMaterial")
                nt.links.new(vc.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs[0], outn.inputs[0])
            bmat = bpy.data.materials.new("baseflat"); bmat.use_nodes = True
            bmat.node_tree.nodes.clear()
            e2 = bmat.node_tree.nodes.new("ShaderNodeEmission"); e2.inputs["Color"].default_value = (0.012, 0.022, 0.010, 1)
            o2 = bmat.node_tree.nodes.new("ShaderNodeOutputMaterial"); bmat.node_tree.links.new(e2.outputs[0], o2.inputs[0])
            bm.materials.append(bmat)
            sc.render.film_transparent = True
            sc.view_settings.view_transform = "Standard"
            sc.render.resolution_x, sc.render.resolution_y = 960, 480
            cd = bpy.data.cameras.new("cam")
            cd.lens = 20.0
            cd.clip_start, cd.clip_end = 0.5, 6000.0
            cam = bpy.data.objects.new("cam", cd)
            sc.collection.objects.link(cam)
            sc.camera = cam
            cam.location = (CENTRE[0], -CENTRE[1], hz)
            cam.rotation_euler = (math.radians(90.0 + (-1.0 if hz < 5 else 1.5)), 0.0, math.radians(-yaw))
            sc.render.filepath = str(TILES / f"{hname}_{dname}.png")
            bpy.ops.render.render(write_still=True)
            print("rendered", hname, dname, flush=True)


def compose():
    from PIL import Image, ImageDraw, ImageFont
    names = [("street", "street level (1.7 m)"), ("roof", "10-storey roof (35 m)")]
    dirs = [("nw", "north-west"), ("ne", "north-east"), ("s", "south: sea and headlands")]
    tw, th, pad, hdr, lbl = 960, 480, 10, 56, 30
    W, H = 3 * tw + 4 * pad, hdr + 2 * (th + lbl) + 3 * pad
    cv = Image.new("RGB", (W, H), (16, 18, 22))
    d = ImageDraw.Draw(cv)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
    except OSError:
        f = ImageFont.load_default()
    d.text((pad, 8), f"P147 mountain horizon ring - {json.loads((OUT / 'vista.json').read_text())['tris']} tris, one mesh, no collision, vertex-colour haze", fill=(235, 238, 242), font=f)
    d.text((pad, 32), "Flat vertex colours over a sky gradient; a flat slab marks the base; muted wave 1", fill=(158, 166, 178), font=f)
    for r, (hn, hl) in enumerate(names):
        for c, (dn, dl) in enumerate(dirs):
            im = Image.open(TILES / f"{hn}_{dn}.png").convert("RGBA")
            sky = Image.new("RGBA", im.size)
            px = sky.load()
            for yy in range(im.size[1]):
                t = yy / im.size[1]
                col = (int(120 + 70 * (1 - t) * 0.0 + (150 - 120) * t), int(150 + 20 * t), int(190 + 25 * t), 255) if False else \
                      (int(92 + 96 * min(1, t * 1.7)), int(124 + 74 * min(1, t * 1.7)), int(172 + 52 * min(1, t * 1.7)), 255)
                for xx in range(im.size[0]):
                    px[xx, yy] = col
            sky.alpha_composite(im)
            x, y = pad + c * (tw + pad), hdr + pad + r * (th + lbl + pad)
            cv.paste(sky.convert("RGB"), (x, y))
            d.text((x + 6, y + th + 4), f"{hl} - {dl}", fill=(228, 232, 238), font=f)
    GATED.mkdir(parents=True, exist_ok=True)
    cv.save(GATED / "vista_ring_3x2.png")
    print("wrote", GATED / "vista_ring_3x2.png")


if __name__ == "__main__":
    mode = sys.argv[-1]
    if mode == "compose":
        compose()
    elif bpy is None:
        sys.exit("run inside Blender")
    elif mode == "build":
        build()
    elif mode == "render":
        render()
