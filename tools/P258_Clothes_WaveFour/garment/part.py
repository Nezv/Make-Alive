"""Cutting a sleeve free of the side Tripo fused it to, and closing both openings (P258). fit.py uses part_fused()."""
import bmesh
import numpy as np
from mathutils import Vector


def join(pieces):
    """An opening's rim comes in pieces where the cut met the border's other side: nearest ends first, until a piece
    is a loop but for a gap much shorter than itself."""
    pieces, loops = [list(c) for c in pieces], []
    while pieces:
        best = (np.inf, 0, 0, 0, 0)
        for i, c in enumerate(pieces):
            own_gap = (c[0].co - c[-1].co).length
            if own_gap < 0.25 * sum((p.co - q.co).length for p, q in zip(c, c[1:])):
                best = min(best, (own_gap, i, i, 0, 0))
            for j in range(i):
                for ei, ej in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
                    best = min(best, ((c[ei].co - pieces[j][ej].co).length, i, j, ei, ej))
        d, i, j, ei, ej = best
        if d > 0.12:                                      # what is left are openings of their own
            return loops + pieces
        if i == j:
            loops.append(pieces.pop(i))
            continue
        c, k = pieces.pop(i), pieces.pop(j)
        c, k = c if ei == -1 else c[::-1], k if ej == 0 else k[::-1]
        pieces.append(c + [v for v in k if v not in c])
    return loops


def patch(bm, points):
    """The least cloth that closes the loop (every way to cut it into triangles weighed, from the short spans up)."""
    X = np.array([v.co[:] for v in points])
    n = len(X)
    area, via = np.zeros((n, n)), np.zeros((n, n), int)
    for span in range(2, n):
        for i in range(n - span):
            j = i + span
            m = np.arange(i + 1, j)
            total = area[i, m] + area[m, j] + np.linalg.norm(np.cross(X[m] - X[i], X[j] - X[i]), axis=1)
            k = int(np.argmin(total))
            area[i, j], via[i, j] = total[k], m[k]
    stack, new = [(0, n - 1)], []
    while stack:
        i, j = stack.pop()
        if j - i < 2:
            continue
        m = int(via[i, j])
        stack += [(i, m), (m, j)]
        try:
            new.append(bm.faces.new((points[i], points[m], points[j])))
        except ValueError:                                # that face is there already
            pass
    agree = 0                                             # wound as most of the cloth round it
    for f in new:
        for lp in f.loops:
            agree += sum(1 if o.vert is not lp.vert else -1 for o in lp.edge.link_loops if o.face not in new)
    if agree < 0:
        for f in new:
            f.normal_flip()
    return new


def part_fused(me, sleeve, tear, fused):
    """Cuts a LOD's faces that join a sleeve to the side it was fused to, and closes both openings: a patch over the
    sleeve's, one over the side's, and a strip between them under the arm. The patches wear a speck of the cloth beside them.
    sleeve: per vertex, of a sleeve or not; tear: how far (m) the pose pulls it from the other side; fused: how far is cut."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    pull = {f: max(tear[v.index] for v in f.verts) for f in bm.faces if len({bool(sleeve[v.index]) for v in f.verts}) == 2}
    cut = [f for f in pull if pull[f] > fused]
    done, stack = set(cut), list(cut)
    while stack:                                              # one unbroken cut: on along the border until it hardly tears
        for f in (g for v in stack.pop().verts for g in v.link_faces if g not in done and pull.get(g, 0) > fused * 0.7):
            done.add(f)
            cut.append(f)
            stack.append(f)
    if not cut:
        bm.free()
        return 0, 0
    bite = float(np.median([e.calc_length() for e in bm.edges]))
    for _ in range(int(round(0.012 / bite))):                 # and a centimetre more each side, where a fold hangs in shreds
        cut = list({g for f in cut for v in f.verts if tear[v.index] > fused for g in v.link_faces} | set(cut))
    edges = {e for f in cut for e in f.edges}
    bmesh.ops.delete(bm, geom=cut, context='FACES_ONLY')
    seen = set()                                              # scraps the cut left hanging on nothing go with it
    for e in list(edges):
        for f in e.link_faces:
            if f in seen:
                continue
            piece, stack = [f], [f]
            seen.add(f)
            while stack:
                for g in (h for k in stack.pop().edges for h in k.link_faces if h not in seen):
                    seen.add(g)
                    piece.append(g)
                    stack.append(g)
            if len(piece) < len(bm.faces) * 0.02:
                edges |= {k for h in piece for k in h.edges}
                bmesh.ops.delete(bm, geom=piece, context='FACES_ONLY')
    rim = {e for e in edges if e.is_valid and len(e.link_faces) == 1}
    stack = list(rim)
    while stack:                                              # holes the cloth had there already open into the cut: closed with it
        for e in (k for v in stack.pop().verts for k in v.link_edges if len(k.link_faces) == 1 and k not in rim):
            if max(tear[v.index] for v in e.verts) > fused * 0.3:
                rim.add(e)
                stack.append(e)
    bmesh.ops.delete(bm, geom=[e for e in edges if e.is_valid and not e.link_faces], context='EDGES')
    chains = {True: [], False: []}

    for which in (True, False):
        # Along the rim whichever way its faces wind (Tripo's do not agree). Where two openings touch in one vertex the walk
        # comes back to a vertex it has been at: the loop since then is one opening of its own
        at = {}
        for e in rim:
            if all(bool(sleeve[v.index]) == which for v in e.verts):
                for v in e.verts:
                    at.setdefault(v, []).append(e)
        while any(at.values()):
            chain = [min((v for v in at if at[v]), key=lambda v: len(at[v]) != 1)]
            while at[chain[-1]]:
                e = at[chain[-1]].pop()
                nxt = e.other_vert(chain[-1])
                at[nxt].remove(e)
                if nxt in chain:
                    k = chain.index(nxt)
                    chains[which].append(chain[k:])
                    chain = chain[:k + 1]
                else:
                    chain.append(nxt)
            chains[which].append(chain)
        chains[which] = join([c for c in chains[which] if len(c) > 1])
    made = []

    chains = {k: [c for c in v if len(c) >= 3] for k, v in chains.items()}
    for chain in chains[True] + chains[False]:                # the ragged rim drawn even
        X = np.array([v.co[:] for v in chain])
        for _ in range(6):
            X[1:-1] = 0.5 * X[1:-1] + 0.25 * (X[:-2] + X[2:])
        for v, x in zip(chain, X):
            v.co = x
    for chain in chains[True] + chains[False]:
        made += patch(bm, chain)
    for a in chains[True]:                                    # the strip: the ends of a sleeve's cut to the ends of the side's
        for b in chains[False]:
            for c in (b, b[::-1]):
                if all(any(e.other_vert(p) is q for e in p.link_edges) for p, q in ((a[0], c[-1]), (a[-1], c[0]))):
                    made += patch(bm, [a[-1], a[0], c[-1], c[0]])
                    break
    made = [f for f in made if f.is_valid]
    todo = {v for c in chains[True] + chains[False] for v in c}
    while todo:                                               # what is still open there: each loop closed on its own
        walk = [todo.pop()]
        while True:
            on = [e.other_vert(walk[-1]) for e in walk[-1].link_edges if len(e.link_faces) == 1]
            on = [v for v in on if v not in walk]
            if not on:
                break
            walk.append(on[0])
        todo -= set(walk)
        ring = sum((p.co - q.co).length for p, q in zip(walk, walk[1:] + walk[:1]))
        if len(walk) > 2 and ring < 0.8 and any(e.other_vert(walk[0]) is walk[-1] and len(e.link_faces) == 1 for e in walk[0].link_edges):
            made += patch(bm, walk)
    for f in made:
        f.smooth = True
        f.material_index = 0
        beside = [lp for v in f.verts for lp in v.link_loops if lp.face not in made]
        spot = beside[0].face.calc_center_median() if beside else f.calc_center_median()
        base = sum((lp[uv].uv for lp in beside[0].face.loops), Vector((0, 0))) / len(beside[0].face.loops) if beside else Vector((0, 0))
        for lp in f.loops:
            d = lp.vert.co - spot
            lp[uv].uv = base + Vector((d.x + d.y, d.z)) * 0.004
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(me)
    bm.free()
    return len(cut), len(made)
