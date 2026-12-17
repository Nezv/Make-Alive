"""Background Blender: lower legs for the cut-off Tripo zombie (P318, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P035_ZombieLook_WaveFour/legs.py

The jeans go on from the cut to a torn hem at mid shin: their folds and colour are the thigh's own, mirrored downwards, so
there is no seam in shape or cloth. Below them are the lean shins and feet of the MetaHuman body (anatomy.py, WaveThree).
Reads cache/prep.blend; writes cache/legs.blend with `legs` added (vertex colours).
"""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'work/gated/zombie_w4/cache'
LEAN = ROOT / 'work/gated/zombie_mh/Lorenzo_lean.blend'
TO_KNEE, SHIN = 0.14, 0.41      # m, from the cut to the knee and from the knee to the ankle
HEM = 0.14                      # m of cloth below the cut: shorts, torn off above the knee
MIRROR = 0.09                   # m of thigh whose folds repeat downwards
AROUND = 360

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'prep.blend'))
work = bpy.data.objects['work']
me = work.data
me.calc_loop_triangles()
co = np.array([v.co[:] for v in me.vertices])
tris = np.array([t.vertices[:] for t in me.loop_triangles])
loops_of = np.array([t.loops[:] for t in me.loop_triangles])
uv = np.array([d.uv[:] for d in me.uv_layers[0].data])
tree = BVHTree.FromPolygons(co.tolist(), tris.tolist())
image = bpy.data.images['monster_character_3d_model_basecolor']
pixels = np.array(image.pixels, np.float32).reshape(image.size[1], image.size[0], 4)[:, :, :3]


def unit(v):
    return v / np.linalg.norm(v)


# colours come from the 5M original: decimating tore the atlas's thousands of small islands, so `work` reads it wrong
hm = bpy.data.objects['high'].data
h_co = np.empty(len(hm.vertices) * 3, np.float32)
hm.vertices.foreach_get('co', h_co)
h_co = h_co.reshape(-1, 3)
h_tri = np.empty(len(hm.loops), np.int32)
hm.loops.foreach_get('vertex_index', h_tri)
h_tri = h_tri.reshape(-1, 3)
h_uv = np.empty(len(hm.loops) * 2, np.float32)
hm.uv_layers[0].uv.foreach_get('vector', h_uv)
h_uv = h_uv.reshape(-1, 3, 2)


def part_of_high(chosen):
    """A ray-castable piece of the original and the function that reads its colour at a hit."""
    tri, tri_uv = h_tri[chosen], h_uv[chosen]
    used, compact = np.unique(tri, return_inverse=True)
    verts, compact = h_co[used].astype(float), compact.reshape(-1, 3)

    def colour_at(point, triangle):
        a, b, c = verts[compact[triangle]]
        v0, v1, v2 = b - a, c - a, point - a
        d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
        det = d00 * d11 - d01 * d01 or 1e-18
        v, w = (d11 * d20 - d01 * d21) / det, (d00 * d21 - d01 * d20) / det
        t = np.array([1 - v - w, v, w]) @ tri_uv[triangle]
        h, wide = pixels.shape[:2]
        return pixels[int(t[1] % 1 * (h - 1)), int(t[0] % 1 * (wide - 1))]
    return BVHTree.FromPolygons(verts.tolist(), compact.tolist()), colour_at, verts, compact


height = h_co[h_tri[:, 0], 2]
low_tree, low_colour, _, _ = part_of_high(height < co[:, 2].min() + 0.22)


def boundary_loops():
    count = {}
    for a, b, c in tris:
        for e in ((a, b), (b, c), (c, a)):
            count[e] = count.get(e, 0) + 1
    after = {a: b for a, b in count if (b, a) not in count}
    loops = []
    while after:
        start, loop = next(iter(after)), []
        at = start
        while at in after:
            loop.append(at)
            at = after.pop(at)
        loops.append(loop)
    return sorted(loops, key=len, reverse=True)[:2]


ANGLES = np.linspace(-math.pi, math.pi, AROUND, endpoint=False)
FRONT = np.array([0.0, -1.0, 0.0])


def ring_frame(normal):
    front = unit(FRONT - normal * (FRONT @ normal))
    return front, unit(np.cross(normal, front))


def cast_ring(centre, fallback=0.09, tree=tree):
    """Radius and hit of rays from the leg's axis outward, level."""
    front, across = ring_frame(np.array([0.0, 0.0, -1.0]))
    radius, hits = np.full(AROUND, np.nan), [None] * AROUND
    for j, a in enumerate(ANGLES):
        d = front * math.cos(a) + across * math.sin(a)
        hit = tree.ray_cast(Vector(centre), Vector(d), 0.2)
        if hit[0] is not None:
            radius[j], hits[j] = hit[3], (np.array(hit[0]), hit[2])
    radius[np.isnan(radius)] = np.nanmedian(radius) if (~np.isnan(radius)).any() else fallback
    return radius, hits, front, across


def cloth(colour_name, verts, faces, colours):
    mesh = bpy.data.meshes.new(colour_name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    layer = mesh.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
    for i, c in enumerate(colours):                       # sampled as sRGB, stored linear
        c = np.asarray(c, float)
        layer.data[i].color = (*np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92), 1.0)
    kind = colour_name.split('_')[0]
    mesh.materials.append(bpy.data.materials.get(kind) or bpy.data.materials.new(kind))
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(colour_name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mottled(base, p, amount):
    n = noise.noise(Vector(p) * 28) * 0.6 + noise.noise(Vector(p) * 110) * 0.4
    return np.clip(base * (1 + amount * n), 0, 1)


def skin_colour():
    """The arms' skin: what the basecolour holds where the surface is furthest out to the sides."""
    wide = np.abs(h_co[h_tri[:, 0], 0])
    far = np.where((wide > np.percentile(wide, 90)) & (height > co[:, 2].min() + 0.3))[0][::97]
    _, colour_at, verts, tri = part_of_high(far)
    return np.median([colour_at(verts[t].mean(0), i) for i, t in enumerate(tri)], axis=0)


def climb(loop):
    """The thigh's axis above the cut, and where the knee and ankle go."""
    edge = co[loop]
    start = edge.mean(0)
    z0 = start[2]
    # the thigh's axis, climbing from the cut
    centres = [start]
    for k in range(1, 16):
        level = centres[-1] + np.array([0, 0, 0.01])
        for _ in range(3):
            radius, _, front, across = cast_ring(level)
            hits = level + radius[:, None] * (np.cos(ANGLES)[:, None] * front + np.sin(ANGLES)[:, None] * across)
            level = np.array([*((hits.max(0) + hits.min(0))[:2] / 2), level[2]])
        centres.append(level)
    down = unit(centres[1] - centres[-1])
    down = unit(down * np.array([0.7, 0.7, 1.0]))
    knee = start + down * TO_KNEE
    x = 1.0 if start[0] > 0 else -1.0
    ankle = knee + unit(np.array([-0.06 * x, 0.24, -1.0])) * SHIN
    return centres, start, down, knee, ankle, x


def limb(loop):
    _, start, _, knee, ankle, x = climb(loop)
    return start, knee, ankle, x


def jeans(loop, label, skins):
    edge = co[loop]
    centres, start, down, knee, ankle, x = climb(loop)
    print(f'LEGS {label}: cut {start.round(3)} knee {knee.round(3)} ankle {ankle.round(3)}')

    table, shades = [], []
    for k in range(16):
        radius, hits, _, _ = cast_ring(centres[k] + np.array([0, 0, 0.004 if k == 0 else 0]), tree=low_tree)
        table.append(radius)
        shade = np.array([low_colour(*h) if h else (np.nan,) * 3 for h in hits])
        shade[np.isnan(shade)] = np.nanmedian(shade)
        shades.append(shade)
    table, shades = np.array(table), np.array(shades)
    front, across = ring_frame(np.array([0.0, 0.0, -1.0]))
    local = edge - start
    edge_angle = np.arctan2(local @ across, local @ front)
    edge_radius = np.hypot(local @ front, local @ across)
    order = np.argsort(edge_angle)
    first = np.interp(ANGLES, edge_angle[order], edge_radius[order], period=2 * math.pi)

    bend = np.array([knee - (knee - start) * 0.35, knee, knee + (ankle - knee) * 0.2])     # rounds the knee off

    def path(s):
        a, b = bend[0], bend[2]
        sa, sb = np.linalg.norm(a - start), np.linalg.norm(a - start) + 0.14
        if s <= sa:
            return start + down * s
        if s >= sb:
            return b + unit(ankle - knee) * (s - sb)
        t = (s - sa) / (sb - sa)
        return (1 - t) ** 2 * a + 2 * t * (1 - t) * bend[1] + t ** 2 * b

    # the hem: torn, ragged, a few long slits
    drop = np.array([noise.noise(Vector((a * 2.2, 7.0, x * 3))) * 0.030 + noise.noise(Vector((a * 11, 3.0, x))) * 0.012
                     for a in ANGLES])
    for centre_angle, depth in ((0.7 * x, 0.05), (-2.3, 0.035), (2.6, 0.03)):
        away = np.abs(np.angle(np.exp(1j * (ANGLES - centre_angle))))
        drop += depth * np.clip(1 - away / 0.22, 0, 1)
    cut_at = HEM - 0.04 - drop
    around = np.median(shades[0:7], axis=0)                 # the cloth's light and dark all the way round, level down the leg
    at_cut = shades[0]
    ROWS = 60
    rings, colours = [], []
    for k in range(1, ROWS + 1):
        ring, shade_ring = [], []
        for j, a in enumerate(ANGLES):
            s = cut_at[j] * k / ROWS
            ping = MIRROR - abs(s % (2 * MIRROR) - MIRROR)
            row = min(ping / 0.01, 14.999)
            i, f = int(row), row - int(row)
            shape = table[i] * (1 - f) + table[i + 1] * f
            shade = shades[i] * (1 - f) + shades[i + 1] * f
            mean = float(np.interp(s, [0.0, HEM], [first.mean(), 0.076]))
            near = min(1.0, s / 0.05)
            radius = first[j] * (1 - near) + mean * np.clip(shape[j] / shape.mean(), 0.82, 1.2) * near
            normal = unit(path(s + 0.004) - path(max(0.0, s - 0.004)))
            tilt = min(1.0, s / 0.07)
            normal = unit(np.array([0.0, 0.0, -1.0]) * (1 - tilt) + normal * tilt)
            f_axis, a_axis = ring_frame(normal)
            centre = path(s)
            d = f_axis * math.cos(a) + a_axis * math.sin(a)
            hit = skins.ray_cast(Vector(centre + d * 0.14), Vector(-d), 0.14)
            if hit[0] is not None:
                radius = max(radius, 0.14 - hit[3] + 0.007)
            behind = 0.0
            fold = noise.noise(Vector((a * 1.3, s * 55, x))) * 0.0035 * near
            fold += max(0.0, -math.cos(a)) * behind * 0.006 * math.sin(s * 260 + 3 * noise.noise(Vector((a, s * 9, x))))
            point = centre + d * (radius + fold)
            ring.append(point)
            # the thigh's light and dark, at the level of the cloth at the cut
            seam = max(0.0, 1 - s / 0.05)
            tone = around[j]
            shade_ring.append(mottled(tone * (1 - seam) + at_cut[j] * seam, point, 0.16 * (1 - seam)))
        rings.append(np.array(ring))
        colours.append(np.array(shade_ring))

    n = len(edge)
    verts = list(edge) + [p for r in rings for p in r]
    shade0 = [at_cut[int((a + math.pi) / (2 * math.pi) * AROUND) % AROUND] for a in edge_angle]
    cols = shade0 + [c for r in colours for c in r]
    faces = []
    # zip the cut's own vertices to the first ring, going round both by angle
    top = order.tolist()
    i = j = 0
    while i < n or j < AROUND:
        a_next = edge_angle[top[i % n]] + (2 * math.pi if i >= n else 0)
        b_next = ANGLES[j % AROUND] + (2 * math.pi if j >= AROUND else 0)
        if i < n and (j >= AROUND or a_next <= b_next):
            faces.append((top[i % n], top[(i + 1) % n], n + j % AROUND))
            i += 1
        else:
            faces.append((top[i % n], n + (j + 1) % AROUND, n + j % AROUND))
            j += 1
    for r in range(len(rings) - 1):
        base = n + r * AROUND
        for j in range(AROUND):
            k = (j + 1) % AROUND
            faces.append((base + j, base + k, base + AROUND + k, base + AROUND + j))
    obj = cloth(f'jeans_{label}', verts, faces, cols)
    return obj


def bare_legs(targets, skin):
    with bpy.data.libraries.load(str(LEAN)) as (src, dst):
        dst.objects = ['Lorenzo_body']
    body = dst.objects[0]
    verts = np.array([v.co[:] for v in body.data.vertices])
    faces = [list(p.vertices) for p in body.data.polygons]
    made, floor = [], []
    for start, knee, ankle, x in targets:
        k0, a0, h0 = np.array([0.116 * x, -0.016, 0.527]), np.array([0.135 * x, 0.001, 0.094]), np.array([0.095 * x, -0.025, 0.979])
        keep = (verts[:, 2] < k0[2] + 0.30) & (verts[:, 0] * x > 0)
        scale = np.linalg.norm(ankle - knee) / np.linalg.norm(a0 - k0)
        turn = np.array(Vector(a0 - k0).rotation_difference(Vector(ankle - knee)).to_matrix())
        lift = np.array(Vector(k0 - h0).rotation_difference(Vector(knee - start)).to_matrix())
        yaw = np.array(Matrix.Rotation(math.radians(14 * x), 3, 'Z'))          # toes turn out
        v = verts[keep]

        def smooth(t):
            t = np.clip(t, 0, 1)[:, None]
            return t * t * (3 - 2 * t)
        thigh = (v - k0) @ lift.T * scale + knee
        shin = (v - k0) @ turn.T * scale + knee
        foot = (v - a0) @ yaw.T * scale + ankle
        at_knee = smooth((v[:, 2] - (k0[2] - 0.05)) / 0.10)
        leg = shin * (1 - at_knee) + thigh * at_knee
        at_foot = smooth((v[:, 2] - a0[2]) / 0.09)
        out = foot * (1 - at_foot) + leg * at_foot
        up = unit(start - knee)                                                  # nothing above the shorts' top
        inside = (out - knee) @ up < np.linalg.norm(start - knee) - 0.015
        keep[np.where(keep)[0][~inside]] = False
        v = verts[keep]
        out = out[inside]
        index = -np.ones(len(verts), int)
        index[keep] = np.arange(keep.sum())
        chosen = [index[f].tolist() for f in faces if (index[f] >= 0).all()]
        grime = np.clip(1 - (v[:, 2] / 0.06), 0, 1)
        cols = [mottled(skin * (1 - 0.45 * g), p, 0.35) for p, g in zip(out, grime)]
        made.append(cloth(f'shin_{"l" if x > 0 else "r"}', out, chosen, cols))
        floor.append(out[:, 2].min())
    return made, float(min(floor))


skin = skin_colour()
print('LEGS skin colour', skin.round(3))
loops = boundary_loops()
targets = [limb(loop) for loop in loops]
bare, floor = bare_legs(targets, skin)
points, faces, at = [], [], 0
for o in bare:
    points += [v.co[:] for v in o.data.vertices]
    faces += [[at + i for i in p.vertices] for p in o.data.polygons]
    at = len(points)
skins = BVHTree.FromPolygons(points, faces)
parts = bare + [jeans(loop, 'l' if co[loop][:, 0].mean() > 0 else 'r', skins) for loop in loops]
bpy.ops.object.select_all(action='DESELECT')
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
legs = parts[0]
legs.name = 'legs'
for name in ('high', 'work', 'legs'):                    # the soles on the floor
    bpy.data.objects[name].data.transform(Matrix.Translation((0, 0, -floor)))
top = max(v.co.z for v in bpy.data.objects['work'].data.vertices)
print(f'LEGS floor at 0, top of the head {top:.3f} m, legs {len(legs.data.polygons)} faces')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'legs.blend'), compress=False)
