"""The female hair's test (S066), inside Blender, no window:
    blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/S066/check.py [-- long ponytail bob]
Every variant, built once on the standard head, then put on every head and body below with no edits: budget, clean
mesh, nothing cutting into the head or the body, no scalp or body point poking through, the face left open."""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hair  # noqa: E402
import head_standard as hs  # noqa: E402
import scene as setup  # noqa: E402

BUDGET = 2500
CUT = 0.0012          # deepest a hair surface may dip into the head
NAMES = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(hair.VARIANTS)
failures = []


def need(ok, what):
    if not ok:
        failures.append(what)
        print("  FAIL", what, flush=True)


def triangles(faces):
    return np.array([(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)])


def bvh(v, t):
    return BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True)


def mesh_is_clean(name, piece):
    p, faces = piece.pts, piece.faces
    count = {}
    for f in faces:
        for k in range(len(f)):
            e = (f[k - 1], f[k])
            count[e] = count.get(e, 0) + 1
    need(all(n == 1 for n in count.values()), f"{name}: faces wound against each other, or an edge shared by three")
    open_edges = {e for e in count if (e[1], e[0]) not in count}
    cap = next(q for q in piece.parts if q["name"] == "cap")
    inner = {i for f in faces[cap["faces"][0]:cap["faces"][1]] for i in f}
    rim = min(inner)
    around = hair.VARIANTS[name]["cap"]["around"]
    need(len(open_edges) == around and all(rim <= a < rim + around and rim <= b < rim + around
                                          for a, b in open_edges),
         f"{name}: open edges beyond the cap's inner rim ({len(open_edges)})")
    used = np.zeros(len(p), bool)
    for f in faces:
        used[list(f)] = True
    need(used.all(), f"{name}: loose points")
    me = hair.make_object("probe", piece, p).data
    me.calc_loop_triangles()
    area = np.array([q.area for q in me.loop_triangles])
    need(area.min() > 1e-9, f"{name}: a flat triangle ({area.min():.1e} m2)")
    for q in piece.parts:                                   # every lock a closed solid, wound outward
        if q["rings"] is None:
            continue
        s = triangles(faces[q["faces"][0]:q["faces"][1]])
        volume = np.einsum("ij,ij->i", p[s[:, 0]], np.cross(p[s[:, 1]], p[s[:, 2]])).sum() / 6
        need(volume > 0, f"{name} {q['name']}: inside out")


SPOTS = np.array([(a, b, 6 - a - b) for a in range(7) for b in range(7 - a)]) / 6.0


def inside(tree, point):
    """Parity of the hits along a skew ray: is the point in this closed solid?"""
    way = Vector((0.5377, 0.6131, 0.5782)).normalized()
    at, hits = Vector(point), 0
    while True:
        co = tree.ray_cast(at, way)[0]
        if co is None:
            return hits % 2 == 1
        hits += 1
        at = co + way * 1e-6


def open_rim(head):
    """A search tree of the head's vertices on its open edges (the neck cut), in its own space."""
    t = head.tris
    e = np.sort(np.concatenate([t[:, [k, (k + 1) % 3]] for k in range(3)]), axis=1)
    key, n = np.unique(e[:, 0] * len(head.v) + e[:, 1], return_counts=True)
    edge = key[n == 1]
    ids = np.unique(np.concatenate([edge // len(head.v), edge % len(head.v)]))
    tree = KDTree(len(ids))
    for i in ids:
        tree.insert(Vector(head.v[i]), int(i))
    tree.balance()
    return tree


def measure(name, label, head, piece, points, body):
    where = f"{name} on {label}"
    t = triangles(piece.faces)
    grown = float(np.linalg.norm(head.matrix[:3, 0]))
    # the head: nothing of the hair under its skin
    spots = (SPOTS @ points[t]).reshape(-1, 3)
    d = head.clearance(spots) * grown
    rim = open_rim(head)
    local = head.to_local(spots)
    for i in np.where(d < -CUT)[0]:               # below the open neck there is no inside: nearest its rim, not a cut
        if rim.find(head.bvh.find_nearest(Vector(local[i]))[0])[2] < 0.006:
            d[i] = 0.0
    deep = d.min()
    if deep <= -CUT:
        print("   deepest at", head.to_local(spots[d.argmin()])[0].round(3), "(face file space)")
    need(deep > -CUT, f"{where}: cuts {-deep * 1000:.2f} mm into the head")
    # the scalp: none of it outside the cap
    cap = next(q for q in piece.parts if q["name"] == "cap")
    cap_tree = bvh(points, triangles(piece.faces[cap["faces"][0]:cap["faces"][1]]))
    all_tree = bvh(points, t)
    v, n, _ = head.surface("scalp")
    v, n = v[::7], n[::7]
    # inside the hairline: not on its very edge, nor in the parting's opening at the front
    edge = head.edge("scalp", 240)[0]
    from_edge = np.min(np.linalg.norm(v[:, None] - edge[None], axis=2), axis=1)
    front = edge[0]
    keep = (from_edge > 0.007 * grown) & ~((np.abs(v[:, 0] - front[0]) < 0.030 * grown)
                                           & (np.linalg.norm(v - front, axis=1) < 0.036 * grown))
    v, n = v[keep], n[keep]
    poke = sum(cap_tree.ray_cast(Vector(p - m * 0.0002), Vector(-m), 0.006)[0] is not None for p, m in zip(v, n))
    covered = np.mean([all_tree.ray_cast(Vector(p), Vector(m), 0.08)[0] is not None for p, m in zip(v, n)])
    need(poke == 0, f"{where}: {poke} scalp points through the cap")
    need(covered > 0.99, f"{where}: only {covered:.1%} of the scalp covered")
    # the face: eyes, nose and mouth seen from the front
    hidden = 0
    eyes = [np.array(e.matrix_world @ (sum((q.co for q in e.data.vertices), Vector()) / len(e.data.vertices)))
            for e in head.eyes]
    mid = np.mean(eyes, 0)
    spots = eyes + [mid + np.array((x, 0, z)) * grown for x in (-0.012, 0, 0.012) for z in (-0.02, -0.04, -0.062)]
    for q in spots:
        hidden += all_tree.ray_cast(Vector((q[0], q[1] - 0.4, q[2])), Vector((0, 1, 0)), 0.4)[0] is not None
    need(hidden == 0, f"{where}: hides {hidden} of {len(spots)} points of the face")
    # the body: no triangle of a lock crosses it, no body point inside a lock
    bv, bt = body
    pairs = all_tree.overlap(bvh(bv, bt))
    crossing = len(pairs)
    if crossing:
        owner = {}
        for q in piece.parts:
            a, b = q["faces"]
            for i in range(len(triangles(piece.faces[:a])) if a else 0, len(triangles(piece.faces[:b]))):
                owner[i] = q["name"]
        where_at = np.array([points[t[a]].mean(0) for a, _ in pairs])
        print("   crossing:", sorted({owner[a] for a, _ in pairs}), where_at.min(0).round(3), where_at.max(0).round(3))
    need(crossing == 0, f"{where}: {crossing} triangle pairs cross the body")
    through = 0
    for q in piece.parts:
        if q["rings"] is None:
            continue
        s = triangles(piece.faces[q["faces"][0]:q["faces"][1]])
        lo, hi = points[s].reshape(-1, 3).min(0), points[s].reshape(-1, 3).max(0)
        near = bv[((bv > lo) & (bv < hi)).all(1)]
        if len(near):
            tree = bvh(points, s)
            through += sum(inside(tree, p) for p in near)
    need(through == 0, f"{where}: {through} body points through a lock")
    return deep, covered


def cases():
    probe = {}
    for wave in ("baseline", 2):
        with bpy.data.libraries.load(hs.face_path("female", wave)) as (src, dst):
            dst.objects = ["face_female_standard"]
        probe[wave] = [k.name for k in dst.objects[0].data.shape_keys.key_blocks[1:]]
        bpy.data.objects.remove(dst.objects[0])
    out = [("the standard", {}, {}), ("wave one", {"wave": 1}, {}), ("wave two", {"wave": 2}, {})]
    for wave in ("baseline", 2):
        for value in (1.0, -1.0):
            out.append((f"{wave} sliders {value:+.0f}", {"wave": wave, "keys": {k: value for k in probe[wave]}}, {}))
    out += [("a head 15% smaller", {"wave": 2, "scale": 0.85}, {}),
            ("12% wider, 8% shorter", {}, {"stretch": (1.12, 0.92)}),
            ("12% narrower, 8% taller", {}, {"stretch": (0.88, 1.08)}),
            ("S063's lower head", {"wave": 2}, {"at": setup.S063_AT})]
    if os.path.exists(setup.JACKET):
        out.append(("S065's hooded jacket", {}, {"wear": setup.JACKET}))
    return [c for c in out if c[1].get("wave") != 1 or os.path.exists(hs.face_path("female", 1))]


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    hs._standards.clear()


for name in NAMES:
    fresh()
    builder = hair.Builder()
    piece = builder.build(name)
    n = len(triangles(piece.faces))
    print(f"{name}: {n} triangles, {sum(q['rings'] is not None for q in piece.parts)} solids", flush=True)
    need(n <= BUDGET, f"{name}: {n} triangles over {BUDGET}")
    mesh_is_clean(name, piece)
    fresh()
    todo = cases()
    for label, how, form in todo:
        fresh()
        builder = hair.Builder()
        piece = builder.build(name)
        body, at, arrays = setup.body(form.get("stretch", (1.0, 1.0)), form.get("at"))
        if "scale" in how:                    # shrunk about the foot of the neck, so it stays on the body
            std = builder.std
            foot = np.array((0.0, std.v[std.v[:, 2] < std.v[:, 2].min() + 0.01, 1].mean(), std.v[:, 2].min()))
            at = tuple(np.array(at) + foot * (1 - how["scale"]))
        head = hs.load("female", at=at, **how)
        placed = head.put(piece.bound)
        obstacles = [(*arrays, False)]
        if "wear" in form:
            obstacles += [(*setup.mesh_data(o), True) for o in setup.import_glb(form["wear"])]
        under = hair.Obstacle(obstacles)
        points = under.drape(piece, placed)
        if "wear" in form:                    # over clothes: nothing of the hair crosses their outer faces
            arrays = (under.v, under.t)
        deep, covered = measure(name, label, head, piece, points, arrays)
        moved = np.linalg.norm(points - placed, axis=1).max()
        print(f"  {label:26} head {deep * 1000:+.2f} mm, scalp covered {covered:.1%}, drape moved "
              f"up to {moved * 1000:.0f} mm", flush=True)

print("CHECK S066", " ".join(NAMES), "FAILED " + str(len(failures)) if failures else "PASSED")
sys.exit(1 if failures else 0)
