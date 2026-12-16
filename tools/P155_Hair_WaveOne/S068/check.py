"""The test of the male hair and beards (S068), headless:
    blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/S068/check.py [-- name,name]
(name: swept, crop, side_part, boxed, full, goatee; $S068_HEADS="all +1,mix 0" tries only the heads so labelled)
Each piece is built once on the standard head and put, with no edits, on: both face waves, every slider at both ends,
all at once, random mixes, a head 15% smaller, and the head's mesh itself stretched (12% wider and 8% shorter, and the
reverse). On every head: it does not cut into the face, still covers the scalp or the jaw it covered, leaves the eyes
and the lower lip free; and the piece meets its budget with no stray or open geometry beyond the rim on the skin."""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402
from build import hs  # noqa: E402

CUT = 0.0006          # corners and face middles outside the standard head may end this deep inside another
CUT_ANY = 0.0025      # any other point of a face (edges, between middles and corners)
COVERED = 0.97        # of the spots a piece hides on the standard head, the share still hidden on any other
failures = []


def need(ok, what):
    if not ok:
        failures.append(what)
        print("FAIL", what, flush=True)


def samples(faces, count):
    """(corners and middles, other points of the faces) as weight matrices over the vertices."""
    main, other = [np.eye(count)], []
    mid, rest = np.zeros((len(faces), count)), []
    for n, f in enumerate(faces):
        f = list(f)
        mid[n, f] = 1 / len(f)
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            for u, w in ((0.5, 0.0), (0.25, 0.5), (0.75, 0.5)):
                row = np.zeros(count)
                row[a] += u
                row[b] += 1 - u
                row = row * (1 - w)
                row[f] += w / len(f)
                rest.append(row)
    return np.concatenate([main[0], mid]), np.array(rest)


def topology(name, part, kind):
    use = {}
    for f in part.faces:
        for k in range(len(f)):
            e = tuple(sorted((f[k], f[(k + 1) % len(f)])))
            use[e] = use.get(e, 0) + 1
    p = part.points
    need(max(use.values()) <= 2, f"{name}: {sum(n > 2 for n in use.values())} edges with more than two faces")
    rim = sorted({v for e, n in use.items() if n == 1 for v in e})
    if rim:
        d = part.style.std.clearance(p[rim])
        need(np.abs(d).max() < 0.0025, f"{name}: open edge {np.abs(d).max() * 1000:.1f} mm off the skin")
    loose = set(range(len(p))) - {v for f in part.faces for v in f}
    need(not loose, f"{name}: {len(loose)} loose vertices")
    thin = 0
    for f in part.faces:
        q = p[list(f)]
        area = np.linalg.norm(sum(np.cross(q[k] - q[0], q[k + 1] - q[0]) for k in range(1, len(f) - 1))) / 2
        thin += area < 1e-9
    need(not thin, f"{name}: {thin} faces with no area")
    tris = part.triangles()
    need(tris <= build.BUDGET[kind], f"{name}: {tris} triangles, over {build.BUDGET[kind]}")
    return tris, len(rim)


def spots(std, kind):
    """Surface points the piece may hide, as (triangle, barycentric) so that they follow any head."""
    if kind == "hair":
        v = std.surface("scalp")[0]
        rim = std.edge("scalp", 200)[0]
        far = np.array([np.linalg.norm(rim - x, axis=1).min() > 0.006 for x in v])
        pick = np.where(far)[0]
        pts = v[pick[:: max(1, len(pick) // 500)]]
        name = "scalp"
    else:
        pts = np.array([std.at("beard", a, u)[0] for a in np.linspace(-80, 80, 41) for u in np.linspace(-58, -4, 24)])
        name = "beard"
    return name, std.surfaces[name].nearest(pts)


def hidden(head, name, where, tree):
    q, n = head.surfaces[name].point(*where)
    q = head.to_world(q)
    n = n @ np.linalg.inv(head.matrix[:3, :3])
    n /= np.linalg.norm(n, axis=1)[:, None]
    return np.array([tree.ray_cast(Vector(a + b * 0.0001), Vector(b), 0.08)[0] is not None for a, b in zip(q, n)])


def face_spots(std):
    """Head vertices before the eyes and on the lower lip: what no piece may stand in front of."""
    def near(x, z):
        c = Vector((x, -0.4, z))
        hit = std.bvh.ray_cast(c, Vector((0, 1, 0)))[0]
        return int(np.argmin(np.linalg.norm(std.v - np.array(hit), axis=1)))

    eyes = [near(s * x, z) for s in (1, -1) for x in (0.022, 0.033, 0.044) for z in (1.572, 1.577, 1.592)]
    lip = [near(x, z) for x in (-0.012, 0.0, 0.012) for z in (1.4945, 1.499)]
    return eyes, lip


def blocked(head, verts, tree):
    """How many of the vertices have the piece in front of them (straight ahead and 30 degrees to either side)."""
    hits = 0
    rot = head.matrix[:3, :3] / np.linalg.norm(head.matrix[:3, :3], axis=0)
    for v in head.to_world(head.v[verts]):
        for side in (-0.55, 0.0, 0.55):
            d = rot @ np.array([side, -1.0, 0.0])
            d /= np.linalg.norm(d)
            if side * (v[0] - head.matrix[0, 3]) < 0:
                continue                                   # only toward the eye's own side
            hits += tree.ray_cast(Vector(v + d * 0.001), Vector(d), 0.3)[0] is not None
    return hits


def empty():
    for o in list(bpy.context.scene.collection.objects):
        data = o.data
        bpy.data.objects.remove(o)
        if data.users == 0:
            bpy.data.meshes.remove(data)
    bpy.data.orphans_purge(do_recursive=True)


def stretched(wave, wide, tall):
    empty()
    head = hs.load("male", wave)
    obj = head.obj
    obj.scale = (wide, wide, tall)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    out = hs.read(obj, "male")
    need(abs(out.width / hs.standard("male").width - wide) < 0.03, f"stretch {wide}: width {out.width:.4f}")
    return out


def heads():
    for wave in ("baseline", 1, 2):
        empty()
        head = hs.load("male", wave)
        obj, home = head.obj, head.obj.matrix_world.copy()
        names = [k.name for k in obj.data.shape_keys.key_blocks[1:]]
        runs = [(f"wave {wave}", {}, 1.0)]
        if wave != 1:
            runs += [(f"wave {wave} {k} {v:+.0f}", {k: v}, 1.0) for k in names for v in (1.0, -1.0)]
            runs += [(f"wave {wave} all {v:+.0f}", {k: v for k in names}, 1.0) for v in (1.0, -1.0)]
            rng = np.random.default_rng(68)
            runs += [(f"wave {wave} mix {i}", {k: float(rng.choice([-1, 1])) for k in names}, 1.0) for i in range(3)]
            runs += [(f"wave {wave} 85%", {}, 0.85)]
        for label, keys, scale in runs:
            for k in obj.data.shape_keys.key_blocks[1:]:
                k.value = keys.get(k.name, 0.0)
            obj.matrix_world = Matrix.Scale(scale, 4) @ home
            yield label, hs.read(obj, "male")
    for wave in ("baseline", 2):
        for wide, tall in ((1.12, 0.92), (0.88, 1.08)):
            yield f"wave {wave} mesh {wide:.2f} wide {tall:.2f} tall", stretched(wave, wide, tall)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    std = hs.standard("male")
    made = build.make(args[0].split(",") if args else None)
    eyes, lip = face_spots(std)
    state = {}
    for name, (kind, part) in made.items():
        tris, rim = topology(name, part, kind)
        main_w, rest_w = samples(part.faces, len(part.v))
        p = part.points
        surface, where = spots(std, kind)
        tree = BVHTree.FromPolygons(p.tolist(), part.faces)
        had = (std.clearance(main_w @ p), std.clearance(rest_w @ p))
        need(had[0].min() > -0.012, f"{name}: sinks {-had[0].min() * 1000:.1f} mm into the standard head")
        covers = hidden(std, surface, where, tree)
        where = (where[0][covers], where[1][covers])
        if kind == "hair":
            need(covers.mean() > 0.995, f"{name}: bare scalp, {100 * (1 - covers.mean()):.1f}% of it")
        free = (blocked(std, eyes, tree), blocked(std, lip, tree))
        need(free == (0, 0), f"{name}: in front of the eyes {free[0]}, of the lower lip {free[1]}")
        state[name] = dict(kind=kind, part=part, bound=build.Placing(part), w=(main_w, rest_w), had=had,
                           where=where, surface=surface, tris=tris, rim=rim, covers=int(covers.sum()),
                           worst=[0.0, 0.0, 1.0, "-", "-", "-"])
    count = 0
    wanted = os.environ.get("S068_HEADS")                  # for looking at one failure: "all +1,mix 0"
    for label, head in heads():
        if wanted and not any(w in label for w in wanted.split(",")):
            continue
        grown = head.width / head.axes[0]
        count += 1
        for name, s in state.items():
            q = s["bound"].on(head)
            depth = []
            for w, had in zip(s["w"], s["had"]):
                d = head.clearance(w @ q) * grown
                depth.append(float(max(0, -d[had > 0].min(initial=0))))
            tree = BVHTree.FromPolygons(q.tolist(), s["part"].faces)
            share = float(hidden(head, s["surface"], s["where"], tree).mean())
            worst = s["worst"]
            if depth[0] > worst[0]:
                worst[0], worst[3] = depth[0], label
            if depth[1] > worst[1]:
                worst[1], worst[4] = depth[1], label
            if share < worst[2]:
                worst[2], worst[5] = share, label
            need(depth[0] <= CUT, f"{name} on {label}: cuts {depth[0] * 1000:.2f} mm")
            need(depth[1] <= CUT_ANY, f"{name} on {label}: a face cuts {depth[1] * 1000:.2f} mm")
            need(share >= COVERED, f"{name} on {label}: covers {share * 100:.1f}% of what it covered")
            free = (blocked(head, eyes, tree), blocked(head, lip, tree))
            need(free == (0, 0), f"{name} on {label}: in front of the eyes {free[0]}, of the lower lip {free[1]}")
        if count % 10 == 0:
            print(f"{count} heads, {len(failures)} failures", flush=True)
    for name, s in state.items():
        w = s["worst"]
        print(f"{name:22} {s['tris']:5} triangles, {s['part'].locks:2} locks, rim {s['rim']:3} verts on the skin; "
              f"deepest corner {w[0] * 1000:.2f} mm ({w[3]}), face {w[1] * 1000:.2f} mm ({w[4]}), "
              f"least cover {w[2] * 100:.1f}% of {s['covers']} ({w[5]})", flush=True)
    print(f"CHECK S068: {len(state)} pieces on {count} heads:", f"FAILED {len(failures)}" if failures else "PASSED")
    sys.exit(1 if failures else 0)


main()
