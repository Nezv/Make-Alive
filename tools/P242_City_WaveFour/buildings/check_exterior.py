"""Checks the outer shell made by exterior.py (S009). Needs Blender: run it with plain Python and it starts
Blender in the background by itself.

    python tools/P242_City_WaveFour/buildings/check_exterior.py              the three fixtures and 24 seeds
    python tools/P242_City_WaveFour/buildings/check_exterior.py --seeds 6    fewer seeds (--first N to start elsewhere)

For every building, in lot space:
  clean     no zero-area faces; neighbouring faces wind the same way; closed pieces face outwards
  holes     a ray through the middle of every opening crosses no wall (a real hole, not a painted one)
  lot       the shell stays inside the lot; the props only go beyond it on the street side (curb and road)
  weight    the triangle count; a size-3 building stays under 150k without its interior
"""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

TRI_LIMIT_SIZE3 = 150_000
LOT_TOL = 0.05
STREET_REACH = 4.0  # how far past the lot's street edge the curb and road may run
CATS = [("old_town", "mixed"), ("centre", "commercial"), ("modern", "residential"), ("suburb", "residential"),
        ("industrial", "commercial"), ("old_town", "residential"), ("modern", "mixed"), ("centre", "mixed")]


# ---------------------------------------------------------------- outside Blender: start it

def launch(argv):
    sys.path.insert(0, str(HERE.parents[1]))  # tools/
    import exe_paths
    blender = exe_paths.blender()
    cmd =[blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", __file__, "--", *argv]
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [l for l in out.stdout.splitlines() if l.startswith(("CHECK", "FAIL", "OK", "WEIGHT", "SUMMARY", "!!"))]
    print("\n".join(lines))
    if out.returncode != 0 and "SUMMARY" not in out.stdout:
        print(out.stdout[-3000:], out.stderr[-3000:])
    return out.returncode


# ---------------------------------------------------------------- inside Blender

def specs(n_seeds, first):
    import stub
    out = list(stub.fixtures())
    try:
        from spec import make_spec
    except ImportError:
        return out
    for k in range(n_seeds):
        seed = first + k
        sector, use = CATS[k % len(CATS)]
        size = 1 + k % 5
        try:
            out.append(make_spec(seed, use=use, size=size, sector=sector))
        except Exception:
            out.append(make_spec(seed))
    return out


def plan(spec):
    try:
        from openings import plan_openings
        return plan_openings(spec)
    except ImportError:
        import stub
        return stub.stub_openings(spec)


def _bad_normals(bm):
    """Faces whose winding disagrees with a neighbour across a shared edge, plus every face of a closed piece
    that encloses negative volume (normals inward). Open pieces (a rib with no back against the wall) are only
    held to the first rule: they are built facing out on purpose and have no inside to test against."""
    bad = set()
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f0, f1 = e.link_faces
        if _runs(f0, e) == _runs(f1, e):
            bad.add(f1)
    seen = set()
    for f in bm.faces:
        if f in seen:
            continue
        island, todo = [], [f]
        seen.add(f)
        while todo:
            g = todo.pop()
            island.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        todo.append(h)
        closed = all(len(e.link_faces) == 2 for g in island for e in g.edges)
        if closed:
            vol = sum(g.calc_center_median().dot(g.normal) * g.calc_area() for g in island)
            if vol < -1e-9:
                bad.update(island)
    return list(bad)


def _runs(face, edge):
    vs = [v for v in face.verts]
    i = vs.index(edge.verts[0])
    return vs[(i + 1) % len(vs)] == edge.verts[1]


def floor_base(spec, k):
    return 0.0 if k == 0 else spec["ground_h"] + (k - 1) * spec["floor_h"]


def run(argv):
    import argparse
    import bmesh
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    import exterior

    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=24)
    ap.add_argument("--first", type=int, default=1)
    args = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    fails, rows = [], []
    for spec in specs(args.seeds, args.first):
        bid = spec["id"]
        col = bpy.data.collections.new(bid)
        bpy.context.scene.collection.children.link(col)
        openings = plan(spec)
        res = exterior.build_exterior(spec, openings, col, place=False)
        objs = res["objects"]
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()

        def fail(rule, what):
            fails.append((bid, rule, what))
            print(f"FAIL {bid} {rule}: {what}")

        # clean
        zero = flips = faces = 0
        for key, ob in objs.items():
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bm.faces.ensure_lookup_table()
            zero += sum(1 for f in bm.faces if f.calc_area() < 1e-7)
            bad = _bad_normals(bm)
            flips += len(bad)
            if bad and os.environ.get("EXT_DEBUG"):
                c = bad[0].calc_center_median()
                print(f"!! {bid} {key}: {len(bad)} bad, e.g. at {tuple(round(x, 2) for x in c)}")
            faces += len(bm.faces)
            bm.free()
        if zero:
            fail("clean", f"{zero} zero-area faces")
        if flips:
            fail("clean", f"{flips} of {faces} faces point the wrong way")

        # holes
        walls = objs.get("walls")
        missing = []
        if walls is not None:
            bm = bmesh.new()
            bm.from_mesh(walls.data)
            tree = BVHTree.FromBMesh(bm)
            pts = spec["footprint"]
            n = len(pts)
            for o in openings:
                a, b = pts[o["edge"]], pts[(o["edge"] + 1) % n]
                dx, dy = b[0] - a[0], b[1] - a[1]
                L = math.hypot(dx, dy)
                t = Vector((dx / L, dy / L, 0.0))
                out_n = Vector((dy / L, -dx / L, 0.0))
                z = floor_base(spec, o["floor"]) + o["sill"] + o["h"] / 2
                mid = Vector((a[0], a[1], z)) + t * (o["u"] + o["w"] / 2)
                start = mid + out_n * 0.6
                hit = tree.ray_cast(start, -out_n, 0.6 + spec["wall_t"] + 0.3)
                if hit[0] is not None:
                    missing.append(o["id"])
            bm.free()
        if missing:
            fail("holes", f"{len(missing)} of {len(openings)} openings have wall across them: {missing[:6]}")

        # lot
        W, D = spec["lot"]["w"], spec["lot"]["d"]
        street = set(spec.get("street_edges", [0]))
        for key, ob in objs.items():
            vs = [v.co for v in ob.data.vertices]
            if not vs:
                continue
            x0, x1 = min(v.x for v in vs), max(v.x for v in vs)
            y0, y1 = min(v.y for v in vs), max(v.y for v in vs)
            props = key in ("lot", "street")
            reach = STREET_REACH if props else 0.0
            # on a lot, the street lies in front (y < 0); a corner lot's side street is left or right
            lo_x = -(reach if props and spec.get("corner") == "left" else 0.0) - LOT_TOL
            hi_x = W + (reach if props and spec.get("corner") == "right" else 0.0) + LOT_TOL
            lo_y = -reach - LOT_TOL
            hi_y = D + LOT_TOL
            if x0 < lo_x or x1 > hi_x or y0 < lo_y or y1 > hi_y:
                fail("lot", f"{key} spans x {x0:.2f}..{x1:.2f}, y {y0:.2f}..{y1:.2f}; lot {W}x{D}")

        # weight
        tris = 0
        for ob in objs.values():
            ev = ob.evaluated_get(dg)
            tris += sum(len(p.vertices) - 2 for p in ev.data.polygons)
        print(f"WEIGHT {bid} size {spec['size']} {spec['sector']} {spec['use']} {spec['floors']} floors: "
              f"{tris} triangles, {len(openings)} openings")
        if spec["size"] == 3 and tris > TRI_LIMIT_SIZE3:
            fail("weight", f"{tris} triangles on a size-3 building (limit {TRI_LIMIT_SIZE3})")
        rows.append({"id": bid, "size": spec["size"], "tris": tris})

        for ob in list(col.objects) + [o for c in col.children for o in c.objects]:
            bpy.data.objects.remove(ob, do_unlink=True)
        for c in list(col.children):
            bpy.data.collections.remove(c)
        bpy.data.collections.remove(col)

    s3 = [r["tris"] for r in rows if r["size"] == 3]
    print(f"SUMMARY {len(rows)} buildings, {len(fails)} failures; size-3 triangles "
          f"{(min(s3), max(s3)) if s3 else '-'}")
    print("OK" if not fails else f"CHECK FAILED: {len(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        inside = True
    except ImportError:
        inside = False
    if inside:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        run(argv)
    else:
        sys.exit(launch(sys.argv[1:]))
