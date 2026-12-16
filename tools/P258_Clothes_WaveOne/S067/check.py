"""The test of the male clothes (S067), no window:
    blender -b --factory-startup --python-exit-code 1 --python tools/P258_Clothes_WaveOne/S067/check.py [-- --only name,name]
On the standard body, then on one 12% wider and 8% shorter, then 12% narrower and 8% taller, everything rebuilt with
no edits:
  fit      no body point comes through where a piece covers it
  over     no bottom comes through any upper
  budget   3000 triangles a piece
  mesh     no loose points, no edge with three faces, no flat faces, open edges only on the turned-in rims
  shape    no cloth further than 9 cm from the body (hoods 14 cm)"""
import os
import sys

import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build                   # noqa: E402
import kit                     # noqa: E402

BUDGET = 3000
STRETCHES = (("standard", (1.0, 1.0)), ("wider and shorter", (1.12, 0.92)), ("narrower and taller", (0.88, 1.08)))


def through(shells, pts, nrm, labels, region):
    trees = [s.bvh() for s in shells]
    idx = np.nonzero(region)[0]
    idx = idx[kit._near(shells, pts[idx])]
    bad = []
    for i in idx:
        p, n = Vector(pts[i]), Vector(nrm[i])
        if not kit.covered(shells, trees, p, n, labels[i], 0.0003):
            hit = kit.inward(shells, trees, p, n, labels[i], 0.03)
            if hit is not None and hit[2] > 0.0006:
                bad.append((hit[2], tuple(round(float(v), 3) for v in pts[i])))
    return bad


def mesh_faults(piece):
    faults = []
    for s in piece.shells + piece.details:
        edges = {}
        used = set()
        for ids in s.f:
            used.update(ids)
            for a, b in zip(ids, ids[1:] + ids[:1]):
                edges[frozenset((a, b))] = edges.get(frozenset((a, b)), 0) + 1
            pts = [s.v[i] for i in ids]
            area = sum(((pts[k] - pts[0]).cross(pts[k + 1] - pts[0])).length for k in range(1, len(pts) - 1)) / 2
            if area < 1e-10:
                faults.append(f"{s.name}: a flat face")
        if len(used) != len(s.v):
            faults.append(f"{s.name}: {len(s.v) - len(used)} loose points")
        many = sum(n > 2 for n in edges.values())
        if many:
            faults.append(f"{s.name}: {many} edges with three faces or more")
        rim = getattr(s, "rim", set())
        open_ = [k for k, n in edges.items() if n == 1 and not k <= rim]
        if open_:
            faults.append(f"{s.name}: {len(open_)} open edges away from the rims")
    return faults


def run():
    only = build.option("--only")
    failures = 0
    for label, stretch in STRETCHES:
        B, built = build.make(stretch, only.split(",") if only else None)
        bottoms = {n: v for n, v in built.items() if "_bottom_" in n}
        for name, (obj, info) in built.items():
            piece = info["piece"]
            problems = []
            tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
            if tris > BUDGET:
                problems.append(f"{tris} triangles")
            bad = through(info["shells"], B.pts, B.normals, B.label, info["region"])
            if bad:
                worst = max(bad)
                problems.append(f"{len(bad)} body points through, worst {worst[0] * 1000:.1f} mm at {worst[1]}")
            problems += mesh_faults(piece)[:4]
            reach = info.get("reach", 0.09) * max(B.s)
            far = max((B.bvh.find_nearest(v)[3] for s in info["shells"] for v in s.v), default=0)
            if far > reach:
                problems.append(f"cloth {far * 100:.1f} cm off the body")
            failures += bool(problems)
            print(f"CHECK {label:20} {name:32} {tris:5} tris  {'; '.join(problems) or 'ok'}")
        for name, (obj, info) in built.items():
            if "_upper_" not in name:
                continue
            outer = [s for s in info["shells"] if s.name != "tucked"]
            for under, (_, low) in bottoms.items():
                pts = np.array([v[:] for s in low["shells"] for v in s.v])
                nrm = np.array([n[:] for s in low["shells"] for n in s.normals()])
                keep = np.ones(len(pts), bool)
                for s in low["shells"]:
                    keep[list(s.rim)] = False
                keep &= pts[:, 2] / B.s[2] > info["hem"] + 0.016
                bad = through(outer, pts, nrm, np.zeros(len(pts), int), keep)
                if bad:
                    failures += 1
                    print(f"CHECK {label:20} {name} over {under}: {len(bad)} points through, worst "
                          f"{max(bad)[0] * 1000:.1f} mm at {max(bad)[1]}")
    print(f"CHECK {'all passed' if not failures else f'{failures} FAILED'}")
    if failures:
        raise SystemExit(1)


run()
