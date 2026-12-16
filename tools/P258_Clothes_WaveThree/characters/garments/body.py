"""Bodies for the garment simulation, and their measurements (S100).

Runs inside Blender (`blender -b`). A body is a mesh standing on z=0, facing -Y, arms hanging in an A-pose (the
standard survivors, `models/standard_survivor/<sex>.blend`). Nothing here shapes a body or a garment by hand: it only
*measures* the body (slices, girths, landmark heights) so a pattern's sizes can be body measurements plus ease.

    body = Body.load(path, level=1)      # triangles in numpy: body.v (n,3), body.t (m,3)
    body.m                               # dict of measures (metres)
    loops = body.slice(point, normal)    # closed polylines (k,3) where the plane cuts the body
"""
import bpy
import bmesh
import numpy as np


def _chain(segs):
    """Join 3D segments (a,b) into closed/open polylines."""
    key = lambda p: (round(p[0] * 1e5), round(p[1] * 1e5), round(p[2] * 1e5))
    adj = {}
    pts = {}
    for a, b in segs:
        ka, kb = key(a), key(b)
        if ka == kb:
            continue
        pts[ka] = a
        pts[kb] = b
        adj.setdefault(ka, []).append(kb)
        adj.setdefault(kb, []).append(ka)
    seen, loops = set(), []
    for k0 in list(adj):
        if k0 in seen:
            continue
        # walk
        loop = [k0]
        seen.add(k0)
        prev, cur = None, k0
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        loops.append(np.array([pts[k] for k in loop]))
    return loops


def loop_len(p):
    return float(np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1).sum())


def loop_area_xy(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


class Body:
    def __init__(self, v, t, name="body", sex="female"):
        self.v = np.asarray(v, float)
        self.t = np.asarray(t, int)
        self.name = name
        self.sex = sex
        self.m = {}
        self._measure()

    @staticmethod
    def load(path, level=1, sex=None):
        bpy.ops.wm.open_mainfile(filepath=path)
        obj = [o for o in bpy.data.objects if o.type == 'MESH' and 'eye' not in o.name][0]
        for m in obj.modifiers:
            if m.type == 'MULTIRES':
                m.levels = level
                m.render_levels = level
                m.sculpt_levels = level
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        v = np.array([x.co[:] for x in bm.verts])
        bm.verts.ensure_lookup_table()
        t = np.array([[x.index for x in f.verts] for f in bm.faces])
        bm.free()
        ev.to_mesh_clear()
        sex = sex or ('male' if 'male' in obj.name and 'female' not in obj.name else 'female')
        import os
        k = {'slim': 0.90, 'regular': 1.0, 'broad': 1.15}[os.environ.get('GARMENT_BUILD', 'regular')]
        if k != 1.0:
            # a test mannequin of another build: the whole body widened or narrowed about its vertical axis
            v = v.copy()
            v[:, 0] *= k
            v[:, 1] = (v[:, 1] - v[:, 1].mean()) * k + v[:, 1].mean()
        return Body(v, t, obj.name, sex)

    # ---- slicing --------------------------------------------------------------------------------------------
    def slice(self, point, normal):
        n = np.asarray(normal, float)
        n = n / np.linalg.norm(n)
        d = (self.v - np.asarray(point, float)) @ n
        dt = d[self.t]
        mask = (dt.min(1) < 0) & (dt.max(1) >= 0)
        segs = []
        for tri in self.t[mask]:
            pts = []
            for i in range(3):
                a, b = tri[i], tri[(i + 1) % 3]
                da, db = d[a], d[b]
                if (da < 0) != (db < 0):
                    f = da / (da - db)
                    pts.append(self.v[a] + (self.v[b] - self.v[a]) * f)
            if len(pts) == 2:
                segs.append((pts[0], pts[1]))
        return _chain(segs)

    def slice_z(self, z):
        return self.slice((0, 0, z), (0, 0, 1))

    # ---- measures -------------------------------------------------------------------------------------------
    def torso_loop(self, z):
        """The loop around the torso at height z (the one that straddles x=0, biggest); None if none."""
        best = None
        for p in self.slice_z(z):
            if len(p) < 8:
                continue
            if p[:, 0].min() < -0.02 and p[:, 0].max() > 0.02:
                if best is None or loop_len(p) > loop_len(best):
                    best = p
        return best

    def leg_loops(self, z):
        """(left, right) loops of the legs at height z (x<0 is the character's right? kept as -x, +x)."""
        out = {-1: None, 1: None}
        for p in self.slice_z(z):
            if len(p) < 8:
                continue
            cx = p[:, 0].mean()
            if abs(cx) < 0.02 or (p[:, 0].min() < -0.02 and p[:, 0].max() > 0.02):
                continue
            s = 1 if cx > 0 else -1
            if out[s] is None or loop_len(p) > loop_len(out[s]):
                out[s] = p
        return out[-1], out[1]

    def _measure(self):
        v = self.v
        H = float(v[:, 2].max())
        m = self.m
        m['height'] = H
        # crotch: highest z (scanning up from 0.35 H) where the legs have not yet merged into one loop
        crotch = None
        for z in np.arange(0.35 * H, 0.65 * H, 0.004):
            if self.torso_loop(z) is not None:
                crotch = float(z)
                break
        m['crotch'] = crotch
        # torso girths from the crotch up to the shoulders, while the arms hang separate
        zs = np.arange(crotch + 0.01, 0.86 * H, 0.01)
        info = []
        for z in zs:
            ps = self.slice_z(z)
            big = [p for p in ps if len(p) >= 8]
            tor = self.torso_loop(z)
            info.append((z, len(big), None if tor is None else (loop_len(tor), tor[:, 0].max() - tor[:, 0].min(),
                                                                tor[:, 1].max() - tor[:, 1].min())))
        # underarm: the highest z with a separate arm loop beside the torso (loops that are not the torso, |x|>0.1)
        under = None
        for z in zs:
            ps = [p for p in self.slice_z(z) if len(p) >= 8]
            arms = [p for p in ps if abs(p[:, 0].mean()) > 0.10 and not (p[:, 0].min() < -0.02 < 0.02 < p[:, 0].max())]
            if arms:
                under = float(z)
        m['underarm'] = under
        # waist: narrowest girth between crotch+0.12 and underarm-0.08; hip: widest girth below waist
        cand = [(g[0], z) for (z, n, g) in info if g and crotch + 0.12 < z < under - 0.08]
        waist_z = min(cand)[1]
        m['waist'] = float(waist_z)
        hip_c = [(g[0], z) for (z, n, g) in info if g and crotch - 0.0 < z < waist_z - 0.03]
        m['hip'] = float(max(hip_c)[1])
        # bust / chest: z of the greatest depth (y extent) between waist and underarm
        bc = [(g[2], z) for (z, n, g) in info if g and waist_z + 0.05 < z < under]
        m['chest'] = float(max(bc)[1])
        # shoulder & neck: above the underarm the outline is torso+arms; shoulder point = widest x above underarm
        top = []
        for z in np.arange(under, 0.95 * H, 0.005):
            ps = [p for p in self.slice_z(z) if len(p) >= 8]
            if not ps:
                continue
            xs = np.concatenate([p[:, 0] for p in ps])
            top.append((z, xs.max() - xs.min(), xs.max()))
        # shoulder z: where the width above the underarm starts to drop quickly toward the neck
        # (the neck is the narrowest part above)
        wmax = max(top, key=lambda r: r[1])
        m['shoulder_z'] = float(wmax[0])
        m['shoulder_x'] = float(wmax[2])
        neck = None
        for z, w, _x in top:
            if z > wmax[0] and w < 0.16:
                neck = float(z)
                break
        m['neck'] = neck
        for k in ('chest', 'waist', 'hip'):
            lp = self.torso_loop(m[k])
            m[k + '_girth'] = loop_len(lp)
            m[k + '_w'] = float(lp[:, 0].max() - lp[:, 0].min())
            m[k + '_d'] = float(lp[:, 1].max() - lp[:, 1].min())
            m[k + '_cy'] = float(0.5 * (lp[:, 1].max() + lp[:, 1].min()))
        # thighs, knees, calves, ankles from the right leg
        lz = lambda f: crotch * f
        for name, z in (('thigh', crotch - 0.07), ('knee', 0.30 * H), ('calf', 0.19 * H)):
            l, r = self.leg_loops(z)
            m[name + '_z'] = float(z)
            m[name + '_girth'] = loop_len(l) if l is not None else None
        # ankle: smallest leg girth below the calf
        best = None
        for z in np.arange(0.03, 0.17 * H, 0.01):
            l, r = self.leg_loops(z)
            if l is not None and (best is None or loop_len(l) < best[0]):
                best = (loop_len(l), z)
        if best:
            m['ankle_girth'], m['ankle_z'] = best[0], float(best[1])
        # arm axis: centroids of the arm loops between underarm-0.05 and underarm-0.40 (the arm at +x side)
        cs = []
        for z in np.arange(under - 0.04, under - 0.40, -0.02):
            ps = [p for p in self.slice_z(z) if len(p) >= 8 and p[:, 0].mean() > 0.10
                  and not (p[:, 0].min() < -0.02)]
            if ps:
                p = max(ps, key=loop_len)
                cs.append((z, p.mean(0), loop_len(p)))
        if len(cs) >= 4:
            P = np.array([c[1] for c in cs])
            Z = np.array([c[0] for c in cs])
            # linear fit of x and y as function of z
            ax = np.polyfit(Z, P[:, 0], 1)
            ay = np.polyfit(Z, P[:, 1], 1)
            m['arm_fit'] = (ax.tolist(), ay.tolist())
            m['upper_arm_girth'] = float(np.mean([c[2] for c in cs[:3]]))
        self._wrist()

    def _wrist(self):
        """The wrist: smallest arm girth between 0.62 and 0.50 of the height... on the +x arm, perpendicular slices."""
        m = self.m
        if 'arm_fit' not in m:
            return
        ax, ay = m['arm_fit']
        # arm axis direction (down the arm) from z fit: dx/dz, dy/dz
        d = np.array([ax[0], ay[0], 1.0])
        d /= np.linalg.norm(d)
        m['arm_dir_up'] = d.tolist()
        z0 = m['underarm']
        origin = np.array([np.polyval(ax, z0), np.polyval(ay, z0), z0])
        best = None
        for s in np.arange(0.18, 0.62, 0.01):  # distance down the arm from the underarm point
            c = origin - d * s
            ls = [p for p in self.slice(c, d) if len(p) >= 8 and np.linalg.norm(p.mean(0) - c) < 0.08]
            if not ls:
                continue
            p = min(ls, key=lambda q: np.linalg.norm(q.mean(0) - c))
            g = loop_len(p)
            if s > 0.30 and (best is None or g < best[0]):
                best = (g, s)
        if best:
            m['wrist_girth'], m['wrist_s'] = best[0], float(best[1])
        m['arm_origin'] = origin.tolist()

    def report(self):
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in self.m.items()}
