"""Sewing and simulating a pattern on a body (S100). Inside Blender.

    garment = Garment.build(fit, pattern_dict, fabric_dict, h=0.01)   # panels, arranged, one mesh, sewing edges
    garment.run(frames_sew=70, frames_settle=70)                       # Blender cloth: sew, weld, settle under gravity
    garment.verts / .faces / .uv_flat / .panel_of                      # the result as numpy

Blender's cloth does the sewing (loose edges between sewn partners pulled by sewing springs), the gravity and the
collision with the body. The folds are what the cloth does.
"""
import json
import math
import os
import time

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import arrange
import panels as P


def log(*a):
    print("[sim]", *a, flush=True)


def mk_object(name, verts, faces, edges=(), uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [tuple(map(int, e)) for e in edges],
                   [tuple(map(int, f)) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if uv is not None:
        layer = me.uv_layers.new(name="UV_flat")
        for poly in me.polygons:
            for li in poly.loop_indices:
                layer.data[li].uv = tuple(map(float, uv[me.loops[li].vertex_index]))
    return ob


class Garment:
    def __init__(self):
        self.name = ""
        self.verts = None
        self.faces = None
        self.uv = None
        self.panel_of = None
        self.seam_pairs = []
        self.fabric = None
        self.h = 0.01
        self.snap_frames = ()
        self.snaps = {}

    @staticmethod
    def build(fit, pattern, fabric, h=0.01):
        g = Garment()
        g.name = pattern['name']
        g.fabric = fabric
        g.h = h
        g.pattern = pattern
        ns = dict(fit.m)
        ns['girth'] = lambda z: fit.trunk_loop(float(z)).L  # the body's girth at a height (S118: a waistband sits where it is)
        ns['male'] = 1.0 if getattr(fit.rest, 'sex', 'female') == 'male' else 0.0  # S118: a pattern may differ by a few cm for men
        pans = P.build_panels(pattern, ns)
        seams = pattern.get('seams', [])
        g.construction = P.construction_of(pattern, pans, P.evaluate_vars(pattern, ns)) if pattern.get('construction') else []
        counts = P.seam_segment_counts(pans, seams, h)
        V, F, UV, panel_of, eidx = [], [], [], [], {}
        pin = []
        stiff = []  # a panel's own stiffness, times the fabric's (a waistband is stiffer than the denim)
        uv_by = {}
        tri_by = {}
        edge_by = {}
        for nm, pan in pans.items():
            uv, tris, edge_index = P.triangulate(pan, h, counts)
            uv_by[nm], tri_by[nm], edge_by[nm] = uv, tris, edge_index
        pos = arrange.arrange(fit, pans, uv_by)
        owner = {e.name: nm for nm, p in pans.items() for e in p.edges}
        # sleeves: the cap edge starts on the armhole it is sewn to; the rest of the sleeve follows it
        for sm in seams:
            ea, eb = sm[0], sm[1]
            pa, pb = owner[ea], owner[eb]
            if pans[pa].wrap.get('type') == 'arm' or pans[pb].wrap.get('type') != 'arm':
                if pans[pb].wrap.get('type') == 'arm' or pans[pa].wrap.get('type') != 'arm':
                    continue
                pa, pb, ea, eb = pb, pa, eb, ea
                ia, ib = edge_by[pa][ea], edge_by[pb][eb]
                rev = len(sm) > 2 and sm[2] == 'rev'
                ib = ib[::-1] if rev else ib
            else:
                ia, ib = edge_by[pa][ea], edge_by[pb][eb]
                if len(sm) > 2 and sm[2] == 'rev':
                    ib = ib[::-1]
            # now pa = body panel, pb = sleeve
            delta = {}
            for x, y in zip(ia, ib):
                delta[y] = pos[pa][x] - pos[pb][y]
            if 'cap' not in pans[pb].meta.setdefault('_t', {}):
                pans[pb].meta['_t']['cap'] = {}
            pans[pb].meta['_t']['cap'].update(delta)
        for nm, pan in pans.items():
            cap = pan.meta.get('_t', {}).get('cap')
            if not cap:
                continue
            keys = np.array(sorted(cap))
            kuv = uv_by[nm][keys]
            kd = np.array([cap[k] for k in keys])
            uvs = uv_by[nm]
            for i in range(len(uvs)):
                dist = np.linalg.norm(kuv - uvs[i], axis=1)
                j = int(np.argmin(dist))
                f = max(0.0, 1.0 - dist[j] / 0.11)
                f = f * f * (3 - 2 * f)
                pos[nm][i] = pos[nm][i] + kd[j] * f
        off = 0
        for nm, pan in pans.items():
            n = len(uv_by[nm])
            V.append(pos[nm])
            UV.append(uv_by[nm])
            panel_of += [nm] * n
            stiff += [float(pan.meta.get('stiff', 1.0))] * n
            if pan.meta.get('hang') or pan.meta.get('hang_hem'):  # S118: its top edge (a waistband), its bottom edge (a hem), stays at the height it was laid at
                top = uv_by[nm][:, 1] >= uv_by[nm][:, 1].max() - 1e-6
                held = (top if pan.meta.get('hang') else np.zeros(n, bool)) |                        ((uv_by[nm][:, 1] <= uv_by[nm][:, 1].min() + 1e-6) if pan.meta.get('hang_hem') else np.zeros(n, bool))
                pin += list(np.where(held, pos[nm][:, 2], np.nan))
            else:
                pin += [np.nan] * n
            for t in tri_by[nm]:
                F.append([off + t[0], off + t[1], off + t[2]])
            for en, ids in edge_by[nm].items():
                eidx[en] = [off + i for i in ids]
            off += n
        V = np.vstack(V)
        UV = np.vstack(UV)
        F = np.array(F)
        # outward orientation: every panel is wound consistently, so flip a whole panel when most of its triangles
        # face the nearest body surface instead of away from it
        pan_of_face = np.array([panel_of[f[0]] for f in F])
        for nm in pans:
            idx = np.where(pan_of_face == nm)[0]
            vote = 0
            for i in idx:
                f = F[i]
                a_, b_, c_ = V[f[0]], V[f[1]], V[f[2]]
                n = np.cross(b_ - a_, c_ - a_)
                cen = (a_ + b_ + c_) / 3
                loc, nrm, _i, dist = fit.bvh.find_nearest(Vector(cen.tolist()))
                if loc is not None and dist > 0.003:
                    vote += 1 if np.dot(n, np.array(nrm)) > 0 else -1
            if vote < 0:
                F[idx] = F[idx][:, [0, 2, 1]]
        pairs = []
        for s in seams:
            a, b = eidx[s[0]], eidx[s[1]]
            if len(s) > 2 and s[2] == 'rev':
                b = b[::-1]
            assert len(a) == len(b), (s, len(a), len(b))
            for i, j in zip(a, b):
                if i != j:
                    pairs.append((i, j))
        g.verts, g.faces, g.uv, g.panel_of, g.seam_pairs = V, F, UV, np.array(panel_of), pairs
        g.stiff = np.array(stiff)
        g.pin = np.array(pin)
        g.edge_index = eidx
        g.fit = fit
        log(g.name, "panels", len(pans), "verts", len(V), "tris", len(F), "seam pairs", len(pairs))
        return g

    # ------------------------------------------------------------------------------------------------------
    def export(self, path, close=300, drape=500, refine=0):
        """Everything the solver needs, as one .npz (see xpbd.py)."""
        fit = self.fit
        v, t = fit.v, fit.rest.t
        fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
        vn = np.zeros_like(v)
        for k in range(3):
            np.add.at(vn, t[:, k], fn)
        vn /= np.maximum(np.linalg.norm(vn, axis=1), 1e-12)[:, None]
        cen = v[t].mean(1)
        BP = np.vstack([v, cen])
        BN = np.vstack([vn, fn])
        np.savez(path, V=self.verts, F=self.faces, UV=self.uv, seam=np.array(self.seam_pairs, int),
                 panel_of=self.panel_of, stiff=self.stiff, pin=self.pin, construction=np.array(json.dumps(self.construction)), BP=BP, BN=BN, fabric=np.array(self.fabric, dtype=object), h=self.h,
                 close=close, drape=drape, refine=refine)

    def weld(self, V):
        """Merge each seam's partners into one vertex (their mean). Corner UVs stay per panel."""
        parent = list(range(len(V)))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i, j in self.seam_pairs:
            a, b = find(i), find(j)
            if a != b:
                parent[b] = a
        groups = {}
        for i in range(len(V)):
            groups.setdefault(find(i), []).append(i)
        newidx = np.zeros(len(V), int)
        W = []
        for r, mem in groups.items():
            for i in mem:
                newidx[i] = len(W)
            W.append(V[mem].mean(0))
        F2 = np.array([[newidx[a] for a in f] for f in self.faces])
        keep = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
        face_uv = self.uv[self.faces[keep]]
        face_panel = self.panel_of[self.faces[keep][:, 0]]
        return np.array(W), F2[keep], face_uv, face_panel
