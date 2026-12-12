"""S118: the overcoat's own parts, used by coat.py: the straight fall (`plumb`), and the lapels, collar, buttons and
pockets laid on the finished coat (`opening` before it is finished, `details` after). Nez, 12-10: "It should fall very heavily
like straight downwards.", and it must read as a coat, not a laboratory coat."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def plumb(bm, F, spec, mk, pts):
    """From the chest down, every line of the coat is vertical, as far out as the widest thing under it (chest, shoulder
    blades, hips, jeans): points move out to that column, never in. `pts`: the legs' and bottoms' points."""
    cy = mk.pelvis.y
    top = mk.chest.z + spec["plumb"]["from_chest"]
    bins = 72
    centres = -math.pi + (np.arange(bins) + 0.5) * 2 * math.pi / bins
    binned = lambda a: ((a + math.pi) / (2 * math.pi) * bins).astype(int) % bins
    vs = [v for v in bm.verts if v.co.z < top and v[F["share"]] < 0.6]
    a = np.array([math.atan2(v.co.x, v.co.y - cy) for v in vs])
    r = np.array([math.hypot(v.co.x, v.co.y - cy) for v in vs])
    share = np.array([v[F["share"]] for v in vs])
    z = np.array([v.co.z for v in vs])
    column = np.zeros(bins)
    torso = share < 0.2
    np.maximum.at(column, binned(a[torso]), r[torso])
    low = pts[pts[:, 2] < top]
    np.maximum.at(column, binned(np.arctan2(low[:, 0], low[:, 1] - cy)), np.hypot(low[:, 0], low[:, 1] - cy) + spec["skirt"]["ease"])
    for _ in range(2):  # a heavy cloth bridges the hollows
        column = np.maximum(column, 0.5 * (np.roll(column, 3) + np.roll(column, -3)))
    for _ in range(10):
        column = 0.5 * column + 0.25 * (np.roll(column, 1) + np.roll(column, -1))
    want = np.interp(a, centres, column, period=2 * math.pi)
    hole = np.array([v[F["armhole"]] for v in vs])  # under the arm it comes in gradually: no steps beside the sleeve
    w = smooth(top, top - spec["plumb"]["over"], z) * smooth(0.05, -0.22, hole)
    out = r + w * np.maximum(want - r, 0.0)
    for v, ai, ri in zip(vs, a, out):
        v.co.x = math.sin(ai) * ri
        v.co.y = cy + math.cos(ai) * ri
    bm.normal_update()
    print("COAT plumb: from %.3f down, moved out up to %.3f m" % (top, (out - r).max()))


def opening(bm, F):
    """The points of the front edges and the neckline, as cut."""
    seen = {v for e in bm.edges if e.is_boundary for v in e.verts if v[F["share"]] < 0.4}
    return [v.co.copy() for v in seen]


class Parts:
    def __init__(self):
        self.verts, self.faces, self.mats = [], [], []

    def add(self, verts, faces, mat=0):
        n = len(self.verts)
        self.verts += [Vector(v) for v in verts]
        self.faces += [[n + i for i in f] for f in faces]
        self.mats += [mat] * len(faces)

    def slab(self, top, under, mat=0):
        """A thick piece of cloth: two grids of points and the edge between them."""
        rows, cols = len(top), len(top[0])
        verts = [p for row in top for p in row] + [p for row in under for p in row]
        at = lambda i, j, k=0: k * rows * cols + i * cols + j
        faces = []
        for i in range(rows - 1):
            for j in range(cols - 1):
                faces.append([at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)])
                faces.append([at(i, j, 1), at(i + 1, j, 1), at(i + 1, j + 1, 1), at(i, j + 1, 1)])
        rim = [(0, j) for j in range(cols)] + [(i, cols - 1) for i in range(1, rows)] + \
              [(rows - 1, j) for j in range(cols - 2, -1, -1)] + [(i, 0) for i in range(rows - 2, 0, -1)]
        for (a, b), (c, d) in zip(rim, rim[1:] + rim[:1]):
            faces.append([at(a, b), at(c, d), at(c, d, 1), at(a, b, 1)])
        self.add(verts, faces, mat)


def details(obj, edge, spec, mk, lathe, button):
    me = obj.data
    surf = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])
    cy = mk.pelvis.y
    zb = mk.clav.z - spec["open"]["v"]  # where the lapels break
    zg = mk.clav.z - 0.040              # the notch between lapel and collar
    parts = Parts()
    front = [p for p in edge if p.y < mk.neck.y]

    def edge_x(z, s):
        side = sorted((p.z, abs(p.x)) for p in front if s * p.x > 0 and abs(p.x) < 0.16)
        return float(np.interp(z, [q[0] for q in side], [q[1] for q in side]))

    def from_front(x, z):
        hit, n = surf.ray_cast(Vector((x, -0.7, z)), Vector((0, 1, 0)), 1.2)[:2]
        if hit is None:
            hit, n = surf.find_nearest(Vector((x, mk.chest.y - 0.15, z)))[:2]
        return hit, (-n if n.y > 0 else n)

    def from_side(angle, z):
        d = Vector((math.sin(angle), math.cos(angle), 0.0))
        o = Vector((0.0, cy, z))
        hit = surf.ray_cast(o + d * 0.8, -d, 0.8)[0]
        return (hit if hit is not None else surf.find_nearest(o + d * 0.25)[0]), d

    # the lapels: from the break up to the notch, widening, standing proud of the coat
    wide = spec["lapel"]
    for s in (1, -1):
        top, under = [], []
        for i in range(24):
            u = i / 23
            z = zb + (zg - zb) * u
            x0 = edge_x(z, s)
            w = 0.006 + (wide - 0.006) * min(1.0, u / 0.88) ** 0.85
            a, b = [], []
            for k, lift in enumerate((0.006, 0.013, 0.014, 0.014, 0.011)):
                f = k / 4
                hit, n = from_front(s * (x0 + 0.003 + w * f), z + 0.022 * f * float(smooth(0.7, 1.0, u)))
                a.append(hit + n * lift)
                b.append(hit + n * (lift - 0.006))
            top.append(a)
            under.append(b)
        parts.slab(top, under)

    # the collar: a low stand round the back of the neck, folded over and lying on the shoulders, ending above the lapels
    neck = [p for p in edge if p.z > zg + 0.018]
    phi = np.array([math.atan2(p.x, p.y - mk.neck.y) for p in neck])  # 0 at the back
    order = np.argsort(phi)
    phi, ring = phi[order], np.array([neck[i][:] for i in order])
    end = float(np.abs(phi).max())
    top, under = [], []
    for ang in np.linspace(float(phi.min()), float(phi.max()), 56):
        base = Vector([float(np.interp(ang, phi, ring[:, k])) for k in range(3)])
        out = Vector((math.sin(ang), math.cos(ang), 0.0))
        inner = float(smooth(end, end - 1.0, abs(ang)))
        stand = 0.004 + 0.026 * inner
        fall = 0.050 + 0.018 * inner
        row = [base + Vector((0, 0, -0.004)), base + Vector((0, 0, stand)) + out * 0.001, base + Vector((0, 0, stand + 0.002)) + out * 0.014]
        for share, lift in ((0.55, 0.016), (1.0, 0.013)):
            hit, n = surf.find_nearest(base + out * (0.014 + fall * share) + Vector((0, 0, -0.01 * share)))[:2]
            if n.dot(out + Vector((0, 0, 0.8))) < 0:
                n = -n
            row.append(hit + n * lift)
        top.append(row)
        under.append([p - out * 0.003 - Vector((0, 0, 0.005)) for p in row])
    parts.slab(top, under)

    # two buttons on her right front, two buttonholes on the left
    for z in (zb - 0.025, zb - 0.145):
        hit, n = from_front(-(edge_x(z, -1) + 0.026), z)
        bm = bmesh.new()
        lathe(bm, [(r * 2.5, h * 2.5) for r, h in button], 18,
              Matrix.Translation(hit + n * 0.002) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4())
        bm.verts.index_update()
        parts.add([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], 1)
        bm.free()
        top, under = [], []
        for dz in (-0.003, 0.003):
            pair = [from_front(edge_x(z, 1) + dx, z + dz) for dx in (0.012, 0.026, 0.040)]
            top.append([h + m * 0.004 for h, m in pair])
            under.append([h - m * 0.001 for h, m in pair])
        parts.slab(top, under, 1)

    # the welt pockets, slanted, one each side
    zc = mk.pelvis.z - 0.02
    for s in (1, -1):
        top, under = [], []
        for t in np.linspace(-0.5, 0.5, 12):
            a, b = [], []
            for across, lift in ((-0.062, 0.006), (0.0, 0.010), (0.062, 0.006)):
                hit, d = from_side(s * (math.pi - 0.78 + 0.22 * t + across), zc + 0.15 * t)
                a.append(hit + d * lift)
                b.append(hit - d * 0.001)
            top.append(a)
            under.append(b)
        parts.slab(top, under)

    new = bpy.data.meshes.new("coat_parts")
    new.from_pydata(parts.verts, [], parts.faces)
    new.update()
    for m in me.materials:
        new.materials.append(m)
    for f, mat in zip(new.polygons, parts.mats):
        f.material_index = min(mat, max(len(new.materials) - 1, 0))
        f.use_smooth = True
    for layer in me.uv_layers:
        uv = new.uv_layers.new(name=layer.name)
        for li, loop in enumerate(new.loops):
            co = new.vertices[loop.vertex_index].co
            uv.data[li].uv = (co.x, co.z) if layer.name == "UV_flat" else (0.995, 0.995)
    # the panel marks the rest of the coat has: the collar's number, away from any free edge
    for attr in me.attributes:
        if not attr.name.startswith("panel"):
            continue
        made = new.attributes.new(attr.name, attr.data_type, attr.domain)
        for item in made.data:
            if attr.data_type == "INT":
                item.value = 4
            else:
                item.color = (0.5, 0.0, 1.0, 1.0)
    bm = bmesh.new()
    bm.from_mesh(new)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(new)
    bm.free()
    piece = bpy.data.objects.new("coat_parts", new)
    bpy.context.scene.collection.objects.link(piece)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    piece.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    print("COAT parts: %d faces of lapels, collar, buttons and pockets" % len(parts.faces))
