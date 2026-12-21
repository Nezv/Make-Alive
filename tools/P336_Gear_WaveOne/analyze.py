"""Background Blender: welded topology of the gear GLBs (P336, Wave One).

The GLBs are triangle soups split by UV seams and reduced into many small open patches. This reports, per file:
  - the position-welded mesh: vertices, triangles;
  - the connected pieces by shared vertices (patch graph: pieces nearer each other than MERGE are joined);
  - for every piece: triangles, box, and its smallest distance to the main piece;
  - the open rims of the whole mesh (centres, perimeters);
  - for the jacket: the two sleeve centrelines from the cuffs (fitkit.sleeve_line).

  blender -b --factory-startup --python-exit-code 1 --python tools/P336_Gear_WaveOne/analyze.py -- <out.json> <glb> [...]

Read only; writes the JSON and logs ANALYZE lines.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'P258_Clothes_WaveFour' / 'garment'))
import fitkit as fk  # noqa: E402

MERGE = 0.0025       # m, in source units (vests ~0.4 m, jacket/backpack ~1 m): pieces nearer than this are one piece


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
    me = obj.data
    V = np.array([obj.matrix_world @ v.co for v in me.vertices], float)
    F = []
    for p in me.polygons:
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            F.append((vs[0], vs[k], vs[k + 1]))
    return V, np.array(F, int)


class UF:
    def __init__(self, n):
        self.p = np.arange(n)

    def find(self, i):
        p = self.p
        while p[i] != i:
            p[i] = p[p[i]]
            i = p[i]
        return i

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    out_path, files = Path(argv[0]), argv[1:]
    report = {}
    for f in files:
        V, F = load(f)
        diag = float(np.linalg.norm(V.max(0) - V.min(0)))
        Vw, inv = np.unique(np.round(V / 1e-5).astype(np.int64) * 1e-5, axis=0, return_inverse=True)
        inv = inv.ravel()
        Vw = Vw.astype(float)
        Fw = inv[F]
        Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
        # pieces by shared welded vertices
        uf = UF(len(Vw))
        for a, b, c in Fw:
            uf.union(int(a), int(b))
            uf.union(int(a), int(c))
        roots = np.array([uf.find(i) for i in range(len(Vw))])
        # join pieces nearer each other than MERGE
        kd = KDTree(len(Vw))
        for i, p in enumerate(Vw):
            kd.insert(p, i)
        kd.balance()
        for i, p in enumerate(Vw):
            for _, j, _ in kd.find_range(p, MERGE):
                if roots[int(j)] != roots[i]:
                    uf.union(int(roots[i]), int(roots[j]))
                    roots = np.array([uf.find(k) for k in range(len(Vw))])
        roots = np.array([uf.find(i) for i in range(len(Vw))])
        froots = roots[Fw[:, 0]]
        uniq, counts = np.unique(froots, return_counts=True)
        order = np.argsort(-counts)
        comps = []
        for k in order:
            r, n = uniq[k], counts[k]
            vm = roots == r
            P = Vw[vm]
            comps.append(dict(root=int(r), tris=int(n), verts=int(vm.sum()), lo=P.min(0).round(4).tolist(),
                              hi=P.max(0).round(4).tolist(), centre=P.mean(0).round(4).tolist()))
        main = comps[0]
        mm = roots == main['root']
        idx = -np.ones(len(Vw), int)
        idx[np.nonzero(mm)[0]] = np.arange(int(mm.sum()))
        fmain = Fw[froots == main['root']]
        tree = BVHTree.FromPolygons([tuple(p) for p in Vw[mm]], [tuple(int(x) for x in idx[t]) for t in fmain])
        for d in comps[1:]:
            P = Vw[roots == d['root']]
            dist = []
            for p in P[:3000]:
                loc, _, _, dd = tree.find_nearest(tuple(p))
                dist.append(dd if loc is not None else 9.9)
            d['gap_to_main'] = round(float(min(dist)), 4)
        comps[0]['gap_to_main'] = 0.0
        # rims (open edges of the welded mesh)
        rv, rf, _ = fk.weld(Vw, Fw, 1e-5)
        rf = rf[(rf[:, 0] != rf[:, 1]) & (rf[:, 1] != rf[:, 2]) & (rf[:, 0] != rf[:, 2])]
        rims = [dict(n=int(len(loop)), centre=c.round(3).tolist(), perimeter=round(float(per), 3))
                for loop, c, per in fk.rims(rv, rf)]
        rims.sort(key=lambda r: -r['perimeter'])
        rec = dict(file=Path(f).name, verts_raw=len(V), tris_raw=len(F), welded_verts=len(Vw), welded_tris=len(Fw),
                   diagonal=round(diag, 4), n_pieces=len(comps), main_tris=main['tris'],
                   main_share=round(main['tris'] / len(Fw), 4), pieces=comps[:60], rims=rims[:12], n_rims=len(rims))
        if 'Jacket' in f:
            sl = {}
            for s in (1, -1):
                cand = [r for r in fk.rims(rv, rf) if r[1][0] * s > 0.2 and r[2] < 0.5]
                if not cand:
                    continue
                loop, c, per = max(cand, key=lambda r: abs(r[1][0]))
                C, R = fk.sleeve_line(rv, rf, c, fk.cuff_inward(rv, c))
                sl['L' if s > 0 else 'R'] = dict(cuff=c.round(4).tolist(), rim_len=int(len(loop)), cuts=len(C),
                                                 line=C.round(4).tolist(), radius=R.round(4).tolist())
                print('ANALYZE sleeve', 'L' if s > 0 else 'R', 'cuff', np.round(c, 3), 'cuts', len(C),
                      'end', np.round(C[-1], 3) if len(C) else None, 'radius', np.round(R, 3), flush=True)
            rec['sleeves'] = sl
        report[Path(f).name] = rec
        print('ANALYZE', Path(f).name, 'welded', len(Vw), 'verts', len(Fw), 'tris; pieces(<=%.1f mm)' % (MERGE * 1000),
              len(comps), 'main', main['tris'], f'({rec["main_share"]*100:.1f}%)', 'rims', len(rims), flush=True)
        for d in comps[:1 + 14]:
            print('   piece tris', d['tris'], 'verts', d['verts'], 'centre', d['centre'], 'gap', d['gap_to_main'], flush=True)
    out_path.write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('ANALYZE done', out_path, flush=True)


main()
