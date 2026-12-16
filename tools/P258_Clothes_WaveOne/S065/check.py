"""S065's test, inside Blender, no window:
    & (& tools\\blender.ps1) -b --factory-startup --python-exit-code 1 --python tools\\P258_Clothes_WaveOne\\S065\\check.py
    [-- --only jacket,leggings] [--no-resize]
Builds the wardrobe on the standard body, on a body 12% wider and 8% shorter, and on the reverse, with no edits:
  fit     no body point pokes through where a piece covers it; no edge of a piece runs into the body
  layers  every upper stays outside every bottom
  budget  3,000 triangles a garment
  clean   no edge shared by three faces, no flat faces, open edges only in hems' linings and patches' undersides"""
import os
import sys
import time

import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import build  # noqa: E402
from body import Body, clear_scene, tree  # noqa: E402

BUDGET = 3000
SHELLS = ("trunk", "legs", "arm")  # patches and linings cover nothing
STRETCH = {"standard": (1.0, 1.0), "wide-short": (1.12, 0.92), "narrow-tall": (1 / 1.12, 1.08)}
failures = []


def fail(text):
    failures.append(text)
    print("FAIL", text)


def where(points):
    p = np.array(points)
    return "%d, around x %.3f y %.3f z %.3f" % (len(p), *np.median(np.abs(p) * (1, 0, 1) + p * (0, 1, 0), axis=0))


def arm_param(body, p):
    q = np.abs(p[:, 0:1])
    q = np.hstack((q, p[:, 1:]))
    out, best = np.zeros(len(p)), np.full(len(p), 9.0)
    for k, (a, b) in enumerate(zip(body.arm_line, body.arm_line[1:])):
        t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), -0.3 if k == 0 else 0, 1.3 if k == 1 else 1)
        d = np.linalg.norm(q - (a + np.outer(t, b - a)), axis=1)
        out = np.where(d < best, 0.5 * (k + t), out)
        best = np.minimum(d, best)
    return out


def covered_points(body, cover):
    """Body points (with normals) a piece says it covers."""
    ps, ns = [], []
    s = body.torso
    z, x = s.p[:, 2], np.abs(s.p[:, 0])
    if "hem" in cover:  # an upper
        keep = (z > max(cover["hem"][1], body.crotch + 0.015)) & (z < cover["torso_top"]) & (x < body.shoulder_x - 0.006)
        ps.append(s.p[keep])
        ns.append(s.n[keep])
        if cover.get("arm"):
            a = body.arms
            t = arm_param(body, a.p)
            keep = (t > cover["arm"][0]) & (t < cover["arm"][1])
            ps.append(a.p[keep])
            ns.append(a.n[keep])
    if "trunk" in cover:
        lo, hi = cover["trunk"]
        keep = (z > lo) & (z < hi) & (x < 0.2 * body.wide)
        if "legs" in cover:
            keep |= (z > cover["legs"][0]) & (z <= lo) & (x < 0.2 * body.wide)
        ps.append(s.p[keep])
        ns.append(s.n[keep])
    return np.vstack(ps), np.vstack(ns)


def poking(bvh, points, normals, far=0.14, crotch=None):
    out = []
    for p, n in zip(points, normals):
        p, n = Vector(p), Vector(n)
        at, left = p - n * 0.0004, far
        hit = bvh.ray_cast(at, n, left)
        # cloth met from outside is the other leg's: it covers nothing
        if hit[0] is None or hit[1].dot(n) < -0.2:
            # in the pinch between the thighs a normal runs into the other leg above the seam: what counts there
            # is that the seam on the midline lies under the point
            if crotch is not None and abs(p.x) < 0.012 and abs(p.z - crotch) < 0.018                     and bvh.ray_cast(Vector((0.0002, p.y, p.z + 0.002)), Vector((0, 0, -1)), 0.026)[0] is not None:
                continue
            out.append(tuple(p))
    return out


def crossing(mesh, target_bvh, parts, skip=None):
    """Edges of a piece's shells that pass through the target."""
    seen, out = set(), []
    for f, part in zip(mesh.f, mesh.part):
        if part not in parts:
            continue
        for i in range(len(f)):
            e = tuple(sorted((f[i], f[(i + 1) % len(f)])))
            if e in seen:
                continue
            seen.add(e)
            a, b = Vector(mesh.v[e[0]]), Vector(mesh.v[e[1]])
            d = b - a
            if d.length < 1e-6:
                continue
            hit = target_bvh.ray_cast(a, d.normalized(), d.length)
            if hit[0] is not None:
                mid = np.array(hit[0])
                if skip is None or not skip(mid):
                    out.append(tuple(mid))
    return out


def clean(name, mesh):
    count, parts = {}, {}
    flat = 0
    for f, part in zip(mesh.f, mesh.part):
        pts = [mesh.v[i] for i in f]
        area = np.linalg.norm(sum(np.cross(pts[i] - pts[0], pts[i + 1] - pts[0]) for i in range(1, len(pts) - 1)))
        flat += area < 2e-9
        for i in range(len(f)):
            e = tuple(sorted((f[i], f[(i + 1) % len(f)])))
            count[e] = count.get(e, 0) + 1
            parts[e] = part
    many = sum(c > 2 for c in count.values())
    stray = sum(c == 1 and parts[e] not in ("rim", "detail") for e, c in count.items())
    if many or flat or stray:
        fail("%s clean: %d edges on 3+ faces, %d flat faces, %d open edges that are no hem" % (name, many, flat, stray))


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    names = ["standard"] if "--no-resize" in args else list(STRETCH)
    for label in names:
        t0 = time.time()
        clear_scene()
        body = Body(STRETCH[label])
        made, _ = build.build(body, only)

        def armpit(p):
            return abs(abs(p[0]) - body.shoulder_x) < 0.035 and body.z(3.2) < p[2] < body.j["upperarm"][2] + 0.01

        for name, (mesh, cover) in made.items():
            tag = "%s %s" % (label, name)
            bvh = tree(*mesh.arrays(SHELLS))  # patches and linings cover nothing
            points, normals = covered_points(body, cover)
            if "skirt" in cover:  # a skirt covers sideways; downwards its hem is open
                normals = normals * (1, 1, 0)
                level = np.linalg.norm(normals, axis=1) > 0.35
                points, normals = points[level], normals[level] / np.linalg.norm(normals[level], axis=1)[:, None]
            bad = poking(bvh, points, normals, 0.45 if "skirt" in cover else 0.14, body.crotch)
            if bad:
                fail("%s fit: body pokes through at %s (of %d)" % (tag, where(bad), len(points)))
            cut = crossing(mesh, body.whole.bvh, ("trunk", "legs", "arm"), armpit if name.startswith("upper") else None)
            if cut:
                fail("%s fit: edges run into the body at %s" % (tag, where(cut)))
            if mesh.triangles() > BUDGET:
                fail("%s budget: %d triangles" % (tag, mesh.triangles()))
            clean(tag, mesh)
            print("CHECK %-30s %5d triangles, %5d body points covered, %d poke, %d cut"
                  % (tag, mesh.triangles(), len(points), len(bad), len(cut)))
        uppers = {n: m for n, m in made.items() if n.startswith("upper")}
        bottoms = {n: m for n, m in made.items() if n.startswith("bottom")}
        for un, (um, ucover) in uppers.items():
            ubvh = tree(*um.arrays(SHELLS))
            for bn, (bm, bcover) in bottoms.items():
                v, t = bm.arrays(("trunk", "legs", "detail"))
                from body import Surface
                s = Surface(v, t)
                keep = (s.p[:, 2] > max(ucover["hem"][1], body.crotch + 0.015)) & (s.p[:, 2] < bcover["trunk"][1] + 0.02)                     & (np.abs(s.p[:, 0]) < 0.2 * body.wide)
                # seen from outside: straight out from the trunk's middle, level with the point
                out = (s.p[keep] - (0, body.neck_y, 0)) * (1, 1, 0)
                bad = poking(ubvh, s.p[keep], out / np.linalg.norm(out, axis=1)[:, None])
                cut = crossing(um, s.bvh, ("trunk",))
                if bad or cut:
                    fail("%s %s over %s: %d points of the bottom show, %d edges cross%s"
                         % (label, un, bn, len(bad), len(cut), (" at " + where(bad + cut))))
        print("CHECK %s took %.0f s" % (label, time.time() - t0))
    print("S065 CHECK", "PASSED" if not failures else "FAILED: %d" % len(failures))
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
