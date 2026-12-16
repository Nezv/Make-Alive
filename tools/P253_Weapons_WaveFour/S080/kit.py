"""The melee kit (S080): hard-edged pieces built with bmesh, written in the game's axes, turned into Blender objects.

Every coordinate is the game's, as in tools/P253_Weapons_WaveTwo/guns/: metres, x right, y up, z back. A weapon points -z from its
origin (the middle of the main hand's grip) and its striking edge faces -y. Blender gets (x, -z, y), so the
exported .glb (Y up) lands back on the same numbers.

A weapon is one mesh, `body`. Every face has a material slot, and a slot is one flat colour in one weapon: no
textures. Shapes:
    loft(rings)          rings of points joined; everything below is a loft
    blade(rows, h)       a cutting head from side-view curves: spine -> grind line -> edge
    bar(stations)        a chamfered (eight-sided) bar along z: handles
    turned(profile)      turned about the z axis: the bat
    sweep(path)          a section carried along a side-view path: the crowbar
    disc(at, r)          a flat rivet through the x faces
    plate(outline, hx)   a side-view outline pushed across x
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

SLOTS = ["metal", "metal_worn", "polymer", "wood", "rubber", "paint"]
SURFACE = {  # slot: (metallic, roughness)
    "metal": (1.0, 0.38), "metal_worn": (1.0, 0.24), "polymer": (0.0, 0.55),
    "wood": (0.0, 0.5), "rubber": (0.0, 0.85), "paint": (0.15, 0.42),
}
TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


class Piece:
    def __init__(self, bm, bev):
        self.bm = bm
        self.bev = bev
        self.smooth = False  # flat planes, unless it is turned


def loft(rings, slot, bev=0.0, caps=True, cap_slot=None):
    """rings: lists of (x, y, z), all the same length, each a closed loop. slot: a name, or f(segment, side)."""
    bm = bmesh.new()
    verts = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    pick = slot if callable(slot) else (lambda a, i: slot)
    for a in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((verts[a][i], verts[a][j], verts[a + 1][j], verts[a + 1][i]))
            f.material_index = SLOTS.index(pick(a, i))
    if caps:
        for ring, a, flip in ((verts[0], 0, True), (verts[-1], len(rings) - 2, False)):
            f = bm.faces.new(list(reversed(ring)) if flip else ring)
            f.material_index = SLOTS.index(cap_slot or pick(a, 0))
    # points that meet (a blade's edge and tip) become one; faces that collapse go away
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return Piece(bm, bev)


def blade(rows, half, slots, bev=0.0):
    """rows: side-view curves [(z, y)], index for index from heel to tip: spine first, edge last.
    half: per row a half thickness (a number or one per column); the edge row's is 0. slots: one per band between
    rows (spine->next ... ->edge), then one for the spine's own face."""
    n = len(rows[0])
    k = len(rows)
    H = [h if isinstance(h, (list, tuple)) else [h] * n for h in half]
    rings = []
    for c in range(n):
        right = [(H[r][c], rows[r][c][1], rows[r][c][0]) for r in range(k - 1)]
        edge = [(0.0, rows[k - 1][c][1], rows[k - 1][c][0])]
        left = [(-H[r][c], rows[r][c][1], rows[r][c][0]) for r in range(k - 2, -1, -1)]
        rings.append(right + edge + left)
    m = 2 * k - 1

    def pick(a, i):
        if i == m - 1:
            return slots[k - 1]
        return slots[i if i < k - 1 else 2 * k - 3 - i]

    return loft(rings, pick, bev, cap_slot=slots[0])


def octagon(y0, y1, hx, z, chamfer=0.42):
    """An eight-sided section between y0 and y1, hx half wide, at depth z."""
    cy, hy = (y0 + y1) / 2, (y1 - y0) / 2
    ax, ay = hx * (1 - chamfer), hy * (1 - chamfer)
    return [(hx, cy - ay, z), (hx, cy + ay, z), (ax, cy + hy, z), (-ax, cy + hy, z),
            (-hx, cy + ay, z), (-hx, cy - ay, z), (-ax, cy - hy, z), (ax, cy - hy, z)]


def bar(stations, slot, bev=0.0, chamfer=0.42):
    """stations: [(z, y_bottom, y_top, half_x)]."""
    return loft([octagon(y0, y1, hx, z, chamfer) for z, y0, y1, hx in stations], slot, bev)


def turned(profile, slot, n=24, shear=0.0, bev=0.0, caps=True):
    """profile: [(z, r)]. shear: how far z leans from one side to the other (a wrapped tape's slant).
    slot: a name or f(segment, side)."""
    rings = []
    for z, r in profile:
        ring = []
        for i in range(n):
            u = 2 * math.pi * i / n
            ring.append((r * math.cos(u), r * math.sin(u), z + shear * math.cos(u)))
        rings.append(ring)
    piece = loft(rings, slot, bev, caps=caps)
    piece.smooth = True
    return piece


def sweep(path, sections, slot, x=0.0, bev=0.0):
    """path: side-view points [(z, y)]; sections: per point [(across_x, in_plane)] loops, x offsets per point
    allowed through a list `x`. slot: a name or f(segment, side)."""
    P = [Vector(p) for p in path]
    xs = x if isinstance(x, (list, tuple)) else [x] * len(P)
    rings = []
    for i, p in enumerate(P):
        t0 = (P[i] - P[i - 1]).normalized() if i > 0 else None
        t1 = (P[i + 1] - P[i]).normalized() if i < len(P) - 1 else None
        t = (t0 + t1).normalized() if t0 and t1 else (t0 or t1)
        nz, ny = -t.y, t.x  # the normal in the (z, y) plane
        rings.append([(xs[i] + a, p.y + ny * b, p.x + nz * b) for a, b in sections[i]])
    return loft(rings, slot, bev)


def disc(z, y, r, half_x, slot="metal_worn", n=12):
    """A flat rivet: a short cylinder across x, standing a hair proud of faces at +-half_x."""
    rings = []
    for x, rr in ((-half_x - 0.0007, r * 0.8), (-half_x, r), (half_x, r), (half_x + 0.0007, r * 0.8)):
        rings.append([(x, y + rr * math.sin(2 * math.pi * i / n), z + rr * math.cos(2 * math.pi * i / n))
                      for i in range(n)])
    return loft(rings, slot)


def plate(outline, half_x, slot, bev=0.0):
    """A side-view outline [(z, y)] pushed across x."""
    return loft([[(x, y, z) for z, y in outline] for x in (-half_x, half_x)], slot, bev)


def smooth_curve(points, n):
    """n points along a Catmull-Rom curve through `points` [(z, y)], spread evenly by length."""
    P = [Vector(p) for p in points]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    fine = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(20):
            t = s / 20
            fine.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                               + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t))
    fine.append(P[-2])
    run = [0.0]
    for a, b in zip(fine, fine[1:]):
        run.append(run[-1] + (b - a).length)
    out, j = [], 0
    for i in range(n):
        d = run[-1] * i / (n - 1)
        while j < len(run) - 2 and run[j + 1] < d:
            j += 1
        span = run[j + 1] - run[j]
        v = fine[j].lerp(fine[j + 1], (d - run[j]) / span if span else 0.0)
        out.append((v.x, v.y))
    return out


class Weapon:
    def __init__(self, name, title, colours):
        self.name = name
        self.title = title
        self.colours = colours  # slot -> linear rgb
        self.pieces = []
        self.anchors = {}

    def add(self, *pieces):
        self.pieces.extend(pieces)

    def anchor(self, **kw):
        for k, v in kw.items():
            self.anchors[k] = tuple(v)


# ------------------------------------------------------------------ to Blender

def _material(slot, colour):
    m = bpy.data.materials.new(slot)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = tuple(colour) + (1.0,)
    b.inputs["Metallic"].default_value = SURFACE[slot][0]
    b.inputs["Roughness"].default_value = SURFACE[slot][1]
    m.diffuse_color = tuple(colour) + (1.0,)
    return m


def build(w, coll):
    """The weapon as one mesh object `body` plus its anchors as empties."""
    used = sorted({f.material_index for p in w.pieces for f in p.bm.faces})
    mats = [_material(SLOTS[i], w.colours[SLOTS[i]]) for i in used]
    baked = []
    for n, p in enumerate(w.pieces):
        bm = p.bm.copy()
        bmesh.ops.transform(bm, matrix=TO_BLENDER, verts=bm.verts)
        for f in bm.faces:
            f.material_index = used.index(f.material_index)
        me = bpy.data.meshes.new(f"{w.name}_{n}")
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(f"{w.name}_{n}", me)
        coll.objects.link(ob)
        if p.bev > 0:
            mod = ob.modifiers.new("bevel", "BEVEL")
            mod.width = p.bev
            mod.segments = 1
            mod.limit_method = "ANGLE"
            mod.angle_limit = math.radians(38)
            mod.use_clamp_overlap = True
            dg = bpy.context.evaluated_depsgraph_get()
            new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
            ob.modifiers.clear()
            ob.data = new
            bpy.data.meshes.remove(me)
        for f in ob.data.polygons:
            f.use_smooth = p.smooth
        baked.append(ob)
    target = baked[0]
    if len(baked) > 1:
        with bpy.context.temp_override(active_object=target, selected_editable_objects=baked,
                                       selected_objects=baked, object=target):
            bpy.ops.object.join()
    target.name = "body"
    me = target.data
    me.name = f"{w.name}_body"
    me.set_sharp_from_angle(angle=math.radians(33))
    objs = [target]
    for name, at in w.anchors.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.01
        e.location = TO_BLENDER @ Vector(at)
        coll.objects.link(e)
        objs.append(e)
    return objs


def triangles(ob):
    ob.data.calc_loop_triangles()
    return len(ob.data.loop_triangles)
