"""What the room props (S107) share: the grey material slots, a few shapes the gun kit lacks, and the way from a list
of pieces to the objects of one .glb.

Coordinates are the gun kit's (tools/P253_Weapons_WaveTwo/guns/kit.py): metres, x right, y up, z towards whoever stands in front; Blender
gets (x, -z, y), so the exported .glb (Y up) has the same numbers. A prop's origin is on the floor at the middle of
its footprint, its front is +z, its back is flat at z = -depth/2.

A prop is parts (each one mesh object, many pieces), anchors (empties) and collision boxes (the unseen `col`).
A part with a hinge has its origin on the hinge axis and is swung by turning the object, so the closed and the open
model hold the very same mesh. A drawer has a slide instead: its origin on the front of the closed drawer, pulled out
by moving the object along +z."""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "P253_Weapons_WaveTwo" / "guns"))
import kit  # noqa: E402

import colours  # noqa: E402

# slot -> (grey, linear; roughness; metallic). Light, mid and dark so the forms read; textures come later.
SLOTS = {
    "wood": (0.17, 0.6, 0.0),
    "fabric": (0.26, 0.9, 0.0),
    "metal": (0.22, 0.35, 1.0),
    "paper": (0.52, 0.8, 0.0),
    "plastic": (0.055, 0.5, 0.0),
    "enamel": (0.55, 0.22, 0.0),    # white goods and china
}
PAINTS = colours.PAINTS          # P373: colours and surfaces beyond the six greys
kit.SLOTS.extend(s for s in [*SLOTS, *PAINTS] if s not in kit.SLOTS)


# ------------------------------------------------------------------ pieces

def piece(bm, slot, bev=0.0, seg=1):
    return kit.Piece(bm, slot=slot, bev=bev, seg=seg)


def box(x0, x1, y0, y1, z0, z1, slot="wood", bev=0.002, seg=2):
    return kit.section([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, slot=slot, bev=bev, seg=seg)


def loft(rings, slot="wood", bev=0.0, seg=1, cap0=True, cap1=True):
    """Rings of points (all the same count) skinned in order."""
    bm = bmesh.new()
    R = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(R[0])
    for a, b in zip(R, R[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap0:
        bm.faces.new(list(reversed(R[0])))
    if cap1:
        bm.faces.new(R[-1])
    return piece(kit._finish(bm), slot, bev, seg)


def frame_loft(x0, x1, y0, y1, profile, slot="wood", cap=False, closed=True, bev=0.0):
    """A mitred rectangular moulding on a face looking +z: profile [(inset from the outline, z)].
    cap fills the middle (a raised panel); otherwise `closed` joins the last ring to the first (a moulding bar)."""
    rings = [[(x0 + u, y0 + u, z), (x1 - u, y0 + u, z), (x1 - u, y1 - u, z), (x0 + u, y1 - u, z)] for u, z in profile]
    if not cap and closed:
        rings.append(rings[0])
        return loft(rings, slot, bev, cap0=False, cap1=False)
    return loft(rings, slot, bev, cap0=True, cap1=True)


def plan_loft(half_w, back, front, profile, slot="wood", bev=0.0006):
    """A cornice or plinth: profile [(inset, y)] run round the front and both sides, the back left flat."""
    return loft([[(-half_w + u, y, back), (half_w - u, y, back), (half_w - u, y, front - u), (-half_w + u, y, front - u)]
                 for u, y in profile], slot, bev)


def tube(points, r, n=6, closed=True, slot="fabric"):
    """A round cord along 3D points (piping)."""
    P = [Vector(p) for p in points]
    m = len(P)
    bm = bmesh.new()
    rings = []
    side = None
    for i in range(m):
        a = P[(i - 1) % m] if closed or i > 0 else P[i]
        b = P[(i + 1) % m] if closed or i < m - 1 else P[i]
        t = (b - a).normalized()
        if side is None:
            side = t.orthogonal().normalized()
        else:
            side = (side - t * side.dot(t)).normalized()
        up = t.cross(side)
        rings.append([bm.verts.new(P[i] + (side * math.cos(2 * math.pi * k / n) + up * math.sin(2 * math.pi * k / n)) * r)
                      for k in range(n)])
    for i in range(m if closed else m - 1):
        a, b = rings[i], rings[(i + 1) % m]
        # a closed loop comes back turned: join each point to the nearest of the first ring
        off = 0
        if closed and i == m - 1:
            off = min(range(n), key=lambda o: sum((a[k].co - b[(k + o) % n].co).length for k in range(n)))
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((a[k], a[j], b[(j + off) % n], b[(k + off) % n]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return piece(bm, slot)


def disc(centre, axis, r, n=6, slot="metal"):
    """A flat round spot facing `axis` ('+x', '-x', '+z' ...): a pin hole."""
    s = 1 if axis[0] == "+" else -1
    a = "xyz".index(axis[1])
    u, v = [(1, 2), (2, 0), (0, 1)][a]
    bm = bmesh.new()
    verts = []
    for k in range(n):
        t = 2 * math.pi * k / n * s
        co = list(centre)
        co[u] += r * math.cos(t)
        co[v] += r * math.sin(t)
        verts.append(bm.verts.new(co))
    bm.faces.new(verts)
    bm.normal_update()
    return piece(bm, slot)


# ------------------------------------------------------------------ soft shapes

def _axis(half, r, flat, round_):
    """Samples across one side of a rounded box: dense in the rounded margins."""
    inner = half - r
    low = [-half + r * i / round_ for i in range(round_)]
    mid = [-inner + 2 * inner * i / flat for i in range(flat + 1)]
    return low + mid + [-v for v in reversed(low)]


def round_point(q, half, r):
    """A point of the sharp box pulled onto the rounded one."""
    c = Vector([max(-(h - r), min(h - r, v)) for v, h in zip(q, half)])
    d = Vector(q) - c
    return c + d.normalized() * r if d.length > 1e-9 else c


def soft_box(size, r, deform=None, flat=(12, 3, 12), round_=3, slot="fabric"):
    """A rounded box (size w, h, d, centred) as an even grid, then pushed about by deform(Vector) -> Vector."""
    half = [s / 2 for s in size]
    ax = [_axis(half[i], r, flat[i], round_) for i in range(3)]
    bm = bmesh.new()
    made = {}

    def vert(i, j, k):
        if (i, j, k) not in made:
            p = round_point((ax[0][i], ax[1][j], ax[2][k]), half, r)
            made[(i, j, k)] = bm.verts.new(deform(p) if deform else p)
        return made[(i, j, k)]

    n = [len(a) - 1 for a in ax]
    for fixed in range(3):
        u, v = [i for i in range(3) if i != fixed]
        for end in (0, n[fixed]):
            for i in range(n[u]):
                for j in range(n[v]):
                    quad = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        idx = [0, 0, 0]
                        idx[fixed], idx[u], idx[v] = end, i + di, j + dj
                        quad.append(vert(*idx))
                    bm.faces.new(quad)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return piece(bm, slot)


def top_edge_loop(size, r, out, sign=1, deform=None, along=16, corner=5):
    """Points round the top (sign 1) or bottom (-1) edge of a soft_box, where its piping runs."""
    hx, hy, hz = [s / 2 for s in size]
    cx, cy, cz = hx - r, (hy - r) * sign, hz - r
    pts = []
    corners = [(cx, cz, 0), (-cx, cz, 90), (-cx, -cz, 180), (cx, -cz, 270)]
    for k, (x, z, a0) in enumerate(corners):
        for i in range(corner + 1):
            a = math.radians(a0 + 90 * i / corner)
            d = Vector((math.cos(a), sign, math.sin(a))).normalized()
            pts.append(Vector((x, cy, z)) + d * (r + out))
        # the straight run to the next corner
        nx, nz, _ = corners[(k + 1) % 4]
        a = math.radians(a0 + 90)
        d = Vector((math.cos(a), sign, math.sin(a))).normalized()
        for i in range(1, along):
            t = i / along
            pts.append(Vector((x + (nx - x) * t, cy, z + (nz - z) * t)) + d * (r + out))
    return [deform(p) if deform else p for p in pts]


# ------------------------------------------------------------------ the prop

class Prop:
    def __init__(self, pid, group, state="single", pair=None, lootable=False):
        self.id = pid
        self.group = group
        self.state = state
        self.pair = pair
        self.lootable = lootable
        self.parts = {}      # name -> [pieces], in prop coordinates, doors shut
        self.hinges = {}     # part -> (pivot, turn in radians, axis)
        self.slides = {}     # part -> (origin, how far it is pulled out along +z)
        self.anchors = {}
        self.col = []        # (x0, x1, y0, y1, z0, z1)

    def add(self, part, *pieces):
        self.parts.setdefault(part, []).extend(pieces)

    def hinge(self, part, pivot, turn=0.0, axis="y"):
        """axis "x" with a positive turn folds an upright part forward and down; "z" tips it sideways."""
        self.hinges[part] = (tuple(pivot), turn, axis)
        self.anchors["hinge_" + part] = tuple(pivot)

    def slide(self, part, origin, pull=0.0):
        self.slides[part] = (tuple(origin), pull)
        self.anchors["slide_" + part] = tuple(origin)


def materials():
    out = {}
    for name, (grey, rough, metal) in [(n, ((g, g, g), r, m)) for n, (g, r, m) in SLOTS.items()] + list(PAINTS.items()):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*grey, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        out[name] = m
    return out


def _object(name, bm, coll):
    bm2 = bm.copy()
    bmesh.ops.transform(bm2, matrix=kit.TO_BLENDER, verts=bm2.verts)
    me = bpy.data.meshes.new(name)
    bm2.to_mesh(me)
    bm2.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _apply(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    return me


def _bake(p, name, coll, mats):
    ob = _object(name, p.bm, coll)
    cutters = []
    for i, c in enumerate(p.cutters):
        co = _object(f"{name}_cut{i}", c.bm, coll)
        cutters.append(co)
        mod = ob.modifiers.new(f"cut{i}", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = co
    if p.bev > 0:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width = p.bev
        b.segments = p.seg
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(32)
        b.use_clamp_overlap = True
    me = _apply(ob)
    for co in cutters:
        m = co.data
        bpy.data.objects.remove(co)
        bpy.data.meshes.remove(m)
    me.materials.clear()
    me.materials.append(mats[p.slot])
    me.set_sharp_from_angle(angle=math.radians(48))
    return ob


def _box_uv(me):
    """UVs in metres, projected along each face's own main axis, so a tiling texture can go straight on."""
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][a]
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[u], co[v])


def build(prop, coll):
    """The prop's objects: its parts, its anchors, and `col`."""
    mats = materials()
    objs = []
    for part, pieces in prop.parts.items():
        paint = colours.PAINT.get(prop.group, {})
        baked = []
        for i, p in enumerate(pieces):
            q = p.copy()
            q.slot = paint.get(q.slot, q.slot)
            baked.append(_bake(q, f"{part}_{i}", coll, mats))
        target = baked[0]
        if len(baked) > 1:
            with bpy.context.temp_override(active_object=target, selected_editable_objects=baked,
                                           selected_objects=baked, object=target):
                bpy.ops.object.join()
        wn = target.modifiers.new("wn", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
        wn.weight = 50
        me = _apply(target)
        _box_uv(me)
        target.name = part
        me.name = f"{prop.group}_{part}"
        if part in prop.hinges:
            pivot, turn, axis = prop.hinges[part]
            at = kit.TO_BLENDER @ Vector(pivot)
            me.transform(Matrix.Translation(-at))
            target.location = at
            # the game's x is Blender's x, its y is Blender's z, its z is Blender's -y
            target.rotation_euler = {"x": (turn, 0.0, 0.0), "y": (0.0, 0.0, turn), "z": (0.0, -turn, 0.0)}[axis]
        if part in prop.slides:
            origin, pull = prop.slides[part]
            at = kit.TO_BLENDER @ Vector(origin)
            me.transform(Matrix.Translation(-at))
            target.location = at + kit.TO_BLENDER @ Vector((0.0, 0.0, pull))
        objs.append(target)
    for name, at in prop.anchors.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.05
        e.location = kit.TO_BLENDER @ Vector(at)
        coll.objects.link(e)
        objs.append(e)
    bm = bmesh.new()
    for x0, x1, y0, y1, z0, z1 in prop.col:
        c = box(x0, x1, y0, y1, z0, z1, bev=0).bm
        tmp = bpy.data.meshes.new("tmp")
        c.to_mesh(tmp)
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    col = _object("col", bm, coll)
    col.data.name = f"{prop.group}_col"
    col.display_type = "WIRE"
    col.hide_render = True
    objs.append(col)
    return objs


def triangles(objs):
    """The seen triangles (not `col`)."""
    return kit.triangles([o for o in objs if o.type == "MESH" and o.name != "col"])
