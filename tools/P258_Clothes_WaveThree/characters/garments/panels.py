"""Sewing patterns -> finely triangulated flat panels (S100). Runs inside Blender (mathutils only).

A pattern (`<name>.json`) is data: panels of edges, sewn edge pairs, a fabric. Sizes are expressions over the body's
measurements (see `body.py`), so one pattern fits any build. This module only turns the flat panels into triangles
(about `h` metres apart, a hex lattice constrained to the outline) and gives every vertex its flat (u, w) coordinate:
u = across the fabric (the body's +x side is +u), w = along it (for the trunk and legs: the body's height z; for
sleeves: distance down the arm from the shoulder joint).
"""
import json
import math
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

SAFE = {k: getattr(math, k) for k in ("sqrt", "sin", "cos", "tan", "pi", "atan2", "exp", "log")}
SAFE.update(min=min, max=max, abs=abs)


def ev(x, ns):
    if isinstance(x, (int, float)):
        return float(x)
    return float(eval(x, {"__builtins__": {}}, {**SAFE, **ns}))


def catmull(pts, step):
    """Points through `pts` (k,2) by Catmull-Rom, sampled about every `step` metres."""
    pts = np.asarray(pts, float)
    if len(pts) == 2:
        return pts
    P = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        n = max(2, int(np.linalg.norm(p2 - p1) / (step * 0.5)))
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return np.array(out)


def polyline_len(p):
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def resample(p, n):
    """n segments, equally spaced along the polyline: n+1 points."""
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    s = np.linspace(0, d[-1], n + 1)
    return np.stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])], 1)


class Edge:
    def __init__(self, name, pts, panel):
        self.name, self.pts, self.panel = name, np.asarray(pts, float), panel
        self.length = polyline_len(self.pts)


class Panel:
    """One flat piece: an ordered ring of edges, each a curve through given points."""

    def __init__(self, name, edges, wrap, meta):
        self.name, self.edges, self.wrap, self.meta = name, edges, wrap, meta

    def width_at(self, w):
        """Extent in u of the outline at flat height w (None if the panel does not reach it)."""
        pts = np.vstack([e.pts for e in self.edges])
        # crossings of the polygon with the line w=const
        xs = []
        for e in self.edges:
            p = e.pts
            for a, b in zip(p[:-1], p[1:]):
                if (a[1] - w) * (b[1] - w) <= 0 and a[1] != b[1]:
                    xs.append(a[0] + (b[0] - a[0]) * (w - a[1]) / (b[1] - a[1]))
        if not xs:
            return None
        return max(xs) - min(xs)


def load_pattern(path):
    """A pattern file, with `extends` resolved: the base's vars and panels, the child's on top (vars key by key,
    panels by name, whole); `seams` and `fabric` of the child replace the base's when given."""
    import os
    d = json.load(open(path, encoding="utf8"))
    base = d.get("extends")
    if base:
        b = load_pattern(os.path.join(os.path.dirname(path), base + ".json"))
        out = dict(b)
        out["vars"] = {**b.get("vars", {}), **d.get("vars", {})}
        out["panels"] = {**b.get("panels", {}), **d.get("panels", {})}
        for k, v in d.items():
            if k not in ("vars", "panels", "extends"):
                out[k] = v
        for k in d.get("drop_panels", []):
            out["panels"].pop(k, None)
        return out
    return d


def evaluate_vars(pattern, ns):
    """The pattern's `vars` worked out over the body's measurements: the namespace every size and place is an expression in."""
    ns = dict(ns)
    for k, v in pattern.get("vars", {}).items():
        ns[k] = ev(v, ns)
    return ns


def build_panels(pattern, ns):
    """Pattern dict + measurement namespace -> {panel name: Panel} (mirrored halves expanded, instances made)."""
    ns = evaluate_vars(pattern, ns)
    built = {}
    ns['L'] = lambda name: built[name]
    panels = {}
    for pname, pd in pattern["panels"].items():
        insts = pd.get("instances", [""])
        for inst in insts:
            ins_sign = -1 if inst == "L" else 1
            edges = []
            for ed in pd["edges"]:
                pts = np.array([[ev(c, ns) for c in p] for p in ed["pts"]], float)
                edges.append((ed["name"], pts, ed.get("straight", len(pts) == 2)))
            full = []
            if pd.get("mirror"):
                # the right half runs from the centre line (top) around to the centre line (bottom): mirror it
                for nme, pts, _ in edges:
                    full.append((nme + ".R", pts))
                for nme, pts, _ in reversed(edges):
                    m = pts[::-1].copy()
                    m[:, 0] *= -1
                    full.append((nme + ".L", m))
            else:
                for nme, pts, _ in edges:
                    full.append((nme, pts))
            if inst == "L" and pd.get("flip"):
                full = [(n, q * np.array([-1.0, 1.0])) for n, q in full]
            sm = {n: s for n, p, s in [(a, b, c) for a, b, c in edges]}
            eobjs = []
            nm = f"{pname}.{inst}" if inst else pname
            for n, p in full:
                base = n.split(".")[0]
                curve = p if len(p) == 2 else catmull(p, 0.01)
                if len(p) == 2 or sm.get(base, False):
                    curve = p[[0, -1]] if len(p) == 2 else p
                eobjs.append(Edge(f"{nm}.{n}", curve, None))
                built[f"{nm}.{n}"] = eobjs[-1].length
            wrap = dict(pd.get("wrap", {}))
            if inst:
                wrap["side"] = ins_sign
            panels[nm] = Panel(nm, eobjs, wrap, {k: pd[k] for k in pd if k not in ("edges", "wrap", "instances")})
            for e in eobjs:
                e.panel = panels[nm]
    return panels


def triangulate(panel, h, seam_counts):
    """The panel -> (uv (n,2), tris (m,3), edge_index: {edge name: [vertex ids in order]}).

    Boundary points are placed per edge: seam edges use `seam_counts[name]` segments (so sewn partners match),
    others about every h. The inside is a hex lattice, at least 0.6 h from the boundary.
    """
    ring = []
    tag = []
    for e in panel.edges:
        n = seam_counts.get(e.name) or max(1, int(round(e.length / h)))
        pts = resample(e.pts, n)
        for i, p in enumerate(pts[:-1]):
            ring.append(p)
            tag.append((e.name, i))
    ring = np.array(ring)
    # inside lattice
    lo, hi = ring.min(0), ring.max(0)
    inner = []
    dy = h * math.sqrt(3) / 2
    j = 0
    y = lo[1] + dy * 0.5
    while y < hi[1]:
        x = lo[0] + (h / 2 if j % 2 else 0) + h * 0.25
        while x < hi[0]:
            inner.append((x, y))
            x += h
        y += dy
        j += 1
    inner = np.array(inner)
    # keep lattice points inside and away from the boundary
    inner = inner[_inside(ring, inner)] if len(inner) else inner
    # distance to the ring (points)
    seg_a = ring
    seg_b = np.roll(ring, -1, axis=0)
    keep = []
    for p in inner:
        ab = seg_b - seg_a
        t = np.clip(((p - seg_a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
        d = np.linalg.norm(seg_a + ab * t[:, None] - p, axis=1).min()
        keep.append(d > 0.62 * h)
    inner = inner[np.array(keep, bool)] if len(inner) else inner
    allp = np.vstack([ring, inner]) if len(inner) else ring
    nb = len(ring)
    edges = [(i, (i + 1) % nb) for i in range(nb)]
    vco, _e, f, ov, oe, of_ = delaunay_2d_cdt([Vector(tuple(p)) for p in allp], edges, [list(range(nb))], 1, 1e-7)
    uv = np.array([[v.x, v.y] for v in vco])
    tris = np.array(f, int)
    # map: boundary vertex ids (the CDT keeps input order for the first points; use orig index map)
    idx = {}
    for new, olds in enumerate(ov):
        for o in olds:
            idx[o] = new
    edge_index = {}
    for k, (nme, i) in enumerate(tag):
        edge_index.setdefault(nme, []).append(idx[k])
    # close each edge with the first vertex of the next edge
    names = []
    for e in panel.edges:
        names.append(e.name)
    for a, b in zip(names, names[1:] + names[:1]):
        edge_index[a].append(edge_index[b][0])
    return uv, tris, edge_index


def _inside(ring, pts):
    """Even-odd point in polygon, vectorised over pts."""
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    x1, y1 = ring[:, 0][None, :], ring[:, 1][None, :]
    x2, y2 = np.roll(ring[:, 0], -1)[None, :], np.roll(ring[:, 1], -1)[None, :]
    cond = (y1 > y) != (y2 > y)
    with np.errstate(divide='ignore', invalid='ignore'):
        xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
    return (cond & (x < xi)).sum(1) % 2 == 1


def seam_segment_counts(panels, seams, h):
    """Segments per sewn edge so partners match: round(max length / h) of the two, at least 2."""
    cnt = {}
    for s in seams:
        a, b = s[0], s[1]
        ea, eb = _find_edge(panels, a), _find_edge(panels, b)
        n = max(2, int(round(max(ea.length, eb.length) / h)))
        cnt[a], cnt[b] = n, n
    return cnt


def _find_edge(panels, name):
    for p in panels.values():
        for e in p.edges:
            if e.name == name:
                return e
    raise KeyError(name)


# ---- construction (S118): stitching, seams, pockets, loops, hardware, drawn in each panel's own flat coordinates -------


def edge_points(panels, name):
    """An edge's curve as (k,2) flat coordinates, by its full name (`front.R.outer`)."""
    return _find_edge(panels, name).pts


def inset(pts, d, centre):
    """The polyline moved `d` metres toward `centre` (a point inside the panel): a stitch line parallel to an edge."""
    pts = np.asarray(pts, float)
    tang = np.gradient(pts, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1), 1e-9)[:, None]
    nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)
    flip = np.sign(((np.asarray(centre) - pts) * nrm).sum(1).mean()) or 1.0
    return pts + nrm * (d * flip)


def edge_u(pts, w):
    """The u where a curve is at flat height w (the first crossing)."""
    pts = np.asarray(pts, float)
    for a, b in zip(pts[:-1], pts[1:]):
        if (a[1] - w) * (b[1] - w) <= 0 and a[1] != b[1]:
            return float(a[0] + (b[0] - a[0]) * (w - a[1]) / (b[1] - a[1]))
    return float(pts[np.argmin(abs(pts[:, 1] - w))][0])


def construction_of(pattern, panels, ns):
    """The pattern's `construction` block worked out for every panel it names: a list of dicts with every number a float
    and every curve a (k,2) list, in the panel's flat coordinates, ready for `construction.py` and the hardware placer.

    A feature names a panel ("front"); `on` says which instances ("both", "R" or "L"). It is written for the R instance
    and mirrored for the L one when the panel is flipped. A `{"let": {name: expression}}` entry names a number for the
    features after it (per panel instance). Inside an expression: the pattern's vars, `pts('outer')` (the edge
    `front.R.outer`), `inset('hem', d)` (that edge moved d inside), `at('outer', w)` (its u at height w)."""
    out = []
    env = {}
    for f in pattern.get("construction", []):
        base = f["panel"]
        flip = pattern["panels"][base].get("flip")
        insts = [i for i in pattern["panels"][base].get("instances", [""]) if f.get("on", "both") in ("both", i)]
        for inst in insts:
            nm = f"{base}.{inst}" if inst else base
            r_nm = f"{base}.R" if inst else base
            pan = panels[r_nm]
            centre = np.vstack([e.pts for e in pan.edges]).mean(0)
            local = env.setdefault(nm, dict(ns))
            local["pts"] = lambda e, _n=r_nm: edge_points(panels, f"{_n}.{e}")
            local["inset"] = lambda e, d, _n=r_nm, _c=centre: inset(edge_points(panels, f"{_n}.{e}"), d, _c)
            local["at"] = lambda e, w, _n=r_nm: edge_u(edge_points(panels, f"{_n}.{e}"), w)
            if "let" in f:
                for k, v in f["let"].items():
                    local[k] = eval(v, {"__builtins__": {}}, {**SAFE, **local}) if isinstance(v, str) else v
                continue
            one = {"panel": nm}
            for k, v in f.items():
                if k in ("panel", "on"):
                    continue
                if isinstance(v, str) and k not in ("kind", "type", "part", "role", "stitch"):
                    v = eval(v, {"__builtins__": {}}, {**SAFE, **local})
                elif isinstance(v, list):
                    v = [[ev(c, local) for c in p] if isinstance(p, list) else ev(p, local) for p in v]
                elif isinstance(v, str):
                    pass
                one[k] = v
            mirror = inst == "L" and flip
            one["centre"] = (centre * np.array([-1.0, 1.0]) if mirror else centre).tolist()
            for k in ("pts", "at"):
                if k in one:
                    a = np.asarray(one[k], float)
                    one[k] = (a * np.array([-1.0, 1.0]) if mirror else a).tolist()
            if "u" in one and mirror:
                one["u"] = -float(one["u"])
            out.append(one)
    return out
