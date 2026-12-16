"""S127 M1: the knit polo, drawn as flat panels, placed round the body (toile), draped by cloth simulation, then finished.

Stage 1 here: measure the body, draw the panels (front with its V slit, back, two sleeves), place them, weld the seams.
"""
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402
from kit import smoothstep  # noqa: E402

GAP = 0.018      # the toile stands this far off the skin (chest); the sim settles it
NSEG = 32        # quads round a sleeve (and the armhole): 16 triangle edges' worth


def measure(body):
    j = body.j
    m = {}
    m["sx"] = sx = j["neck_01"][2] / 1.431
    head = body.fco[body.n:]

    def width(z):
        sl = head[abs(head[:, 2] - z) < 0.004]
        return float(abs(sl[:, 0]).max()) if len(sl) else 9.0
    zs = np.arange(j["neck_01"][2] - 0.03, j["neck_02"][2] + 0.04, 0.002)
    ws = np.array([width(z) for z in zs])
    m["r_col"] = r_col = float(ws[zs > j["neck_01"][2] + 0.01].min())
    ok = np.where((ws <= r_col + 0.022) & (zs > j["neck_01"][2] - 0.02))[0]
    m["zN"] = float(zs[ok[0]])                        # where the neck leaves the shoulders
    m["xN"] = r_col + 0.022
    ring = head[(head[:, 2] > m["zN"] + 0.02) & (head[:, 2] < m["zN"] + 0.05)]
    m["cy_neck"] = float(ring[:, 1].mean())
    m["r_neck"] = r_col
    sh = body.co[body.torso & (body.co[:, 2] > m["zN"] - 0.06) & (body.co[:, 2] < m["zN"] + 0.005)]
    m["xS"] = float(abs(sh[:, 0]).max()) - 0.002
    near = body.co[body.torso & (abs(abs(body.co[:, 0]) - m["xS"]) < 0.012) & (body.co[:, 2] > m["zN"] - 0.08)]
    m["zS"] = float(near[:, 2].max()) - 0.006
    ua = j["upperarm_l"]
    m["zU"] = ua[2] - 0.112 * sx                         # underarm
    m["xU"] = body.torso_sil(m["zU"])[0] - 0.001
    m["zHem"] = j["pelvis"][2] - 0.090 * sx
    m["band"] = 0.056
    m["J"] = ua
    m["E"] = j["lowerarm_l"]
    m["Lua"] = float(np.linalg.norm(m["E"] - ua))
    return m


def side_curve(body, m, z0, z1, n=9):
    zs = np.linspace(z0, z1, n)
    xs = np.array([body.torso_sil(z)[0] for z in zs])
    k = np.ones(3) / 3
    xs = np.convolve(np.pad(xs, 1, mode="edge"), k, "valid")
    return np.stack([xs - 0.001, zs], 1)


def panel_edges(body, m, front):
    """The ring of one body panel, hem -> side R -> armhole R -> shoulder R -> neckline R (-> slit) -> ... -> side L."""
    sx, zN, xN = m["sx"], m["zN"], m["xN"]
    zH = m["zHem"] + m["band"]
    zU, zS, xS = m["zU"], m["zS"], m["xS"]
    xU = m["xU"]
    side = side_curve(body, m, zH, zU)
    sideR = side[:]
    sideL = side[::-1] * np.array([-1, 1])
    armR = np.array([[xU, zU], [(xU + xS) / 2 + 0.002, (zU + zS) / 2], [xS, zS]])
    armL = armR[::-1] * np.array([-1, 1])
    shR = np.array([[xS, zS], [(xS + xN) / 2, (zS + zN) / 2 + 0.003], [xN, zN]])
    shL = shR[::-1] * np.array([-1, 1])
    E = []
    E.append(("hem", np.array([[-sideR[0, 0], zH], [0, zH], [sideR[0, 0], zH]])))
    E.append(("sideR", sideR))
    E.append(("armR", armR))
    E.append(("shR", shR))
    if front:
        zCF = zN - 0.052 * sx
        zB = zN - 0.130 * sx
        nu = 0.0075
        nkR = np.array([[xN, zN], [xN * 0.80, zN - 0.012 * sx], [xN * 0.46, zN - 0.029 * sx], [nu, zCF]])
        slR = np.array([[nu, zCF], [0.0, zB]])
        slL = np.array([[0.0, zB], [-nu, zCF]])
        nkL = nkR[::-1] * np.array([-1, 1])
        E += [("nkR", nkR), ("slR", slR), ("slL", slL), ("nkL", nkL)]
    else:
        zCB = zN + 0.006
        nkR = np.array([[xN, zN], [xN * 0.62, zN + 0.004], [0, zCB]])
        nkL = nkR[::-1] * np.array([-1, 1])
        E += [("nkR", nkR), ("nkL", nkL)]
    E += [("shL", shL), ("armL", armL), ("sideL", sideL)]
    return E


def dedupe_ring(E):
    """Make each edge begin where the last ended (drop duplicate joints)."""
    return E


def build_toile(body, m, h=0.031):
    ps = kit.PanelSet(h)
    half = NSEG // 4  # triangle-level segments on each armhole half-edge: 16 / 2 = 8
    names = {}
    for pname, front in (("front", True), ("back", False)):
        E = panel_edges(body, m, front)
        counts = {}
        for en in ("armR", "armL"):
            counts[f"{pname}.{en}"] = half
        for en, pts in E:
            if en in ("sideR", "sideL"):
                counts[f"{pname}.{en}"] = 13
            if en in ("shR", "shL"):
                counts[f"{pname}.{en}"] = 5
        ps.add(pname, E, counts)
    return ps


def arm_frame(body, m):
    """The upper arm's axis (shoulder joint -> elbow) and the two directions across it: up and toward the back."""
    a = m["E"] - m["J"]
    a = a / np.linalg.norm(a)
    u = np.array([0, 0, 1.0]) - a * a[2]
    u /= np.linalg.norm(u)
    e = np.cross(a, u)
    if e[1] < 0:
        e = -e
    return a, u, e


def arm_bvh(body):
    if not hasattr(body, "_bvh_arm"):
        body._bvh_arm = body._bvh(np.concatenate([body.arm_l, np.zeros(body.nf - body.n, bool)]))
    return body._bvh_arm


def ring_radius(bvh, c, d, default):
    loc, nrm, idx, dist = bvh.ray_cast(Vector(c), Vector(d))
    return dist if loc is not None else default


def loop_points(body, m, n=NSEG):
    """The armhole as a closed loop in 3D, at psi = 0 (top, the shoulder point), pi (underarm), +: front, -: back. Left arm."""
    S = np.array([m["xS"], 0, m["zS"]])
    U = np.array([m["xU"], 0, m["zU"]])
    box = body.co[(abs(body.co[:, 0] - (m["xS"] + m["xU"]) / 2) < 0.03) & (body.co[:, 2] > m["zU"]) & (body.co[:, 2] < m["zS"])]
    yc = (box[:, 1].min() + box[:, 1].max()) / 2
    rfb = (box[:, 1].max() - box[:, 1].min()) / 2 + GAP * 0.8
    C0 = (S + U) / 2
    C0[1] = yc
    up = (S - U) / np.linalg.norm(S - U)
    Ru = np.linalg.norm(S - U) / 2
    psi = np.linspace(0, 2 * np.pi, n, endpoint=False)
    pts = np.stack([C0 + Ru * np.cos(p) * up - rfb * np.sin(p) * np.array([0, 1.0, 0]) for p in psi])
    return psi, pts


def sleeve_rings(body, m, ws, gaps):
    """Left sleeve rings (len(ws), NSEG, 3): ring 0 the armhole loop, then a loft to rings round the arm at distances ws down it."""
    psi, loop = loop_points(body, m)
    a, u, e = arm_frame(body, m)
    bv = arm_bvh(body)
    J = m["J"]
    out = np.zeros((len(ws), NSEG, 3))
    out[0] = loop
    for k in range(1, len(ws)):
        w = max(ws[k], 0.035)
        c = J + a * w
        rr = []
        for p in psi:
            d = np.cos(p) * u - np.sin(p) * e
            rr.append(ring_radius(bv, c, d, 0.05))
        rr = np.clip(np.array(rr), 0.03, 0.09)
        for _ in range(2):
            rr = (np.roll(rr, 1) + rr * 2 + np.roll(rr, -1)) / 4
        ring = np.stack([c + (rr[j] + gaps[k]) * (np.cos(p) * u - np.sin(p) * e) for j, p in enumerate(psi)])
        b = float(smoothstep(0.0, 0.085, ws[k]))
        out[k] = loop * (1 - b) + ring * b
    return out, psi


def place_panel(body, m, flat, front):
    """Flat (x, z) points of a body panel -> the body's surface seen from the front (or the back), stood off by GAP."""
    P = np.zeros((len(flat), 3))
    for i, (x, z) in enumerate(flat):
        hit = body.hit_front(float(x), float(z), back=not front, bvh=body.bvh_all)
        if hit is None:
            # off the body: carry on from the nearest surface
            q, nq, _, _ = body.bvh_all.find_nearest(Vector((x, 0.0, z)))
            P[i] = np.array(q) + np.array(nq) * GAP
            continue
        loc, nrm = hit
        gap = GAP
        P[i] = np.array(loc) + np.array(nrm) * gap
    return P


def slice_snap(body, p, z, clearance):
    """The point of the body's surface at height z in the direction of p (seen from the body's axis there), plus clearance."""
    sil = body.torso_sil(z)
    c = Vector((0.0, (sil[1] + sil[2]) / 2, z))
    d = Vector((p[0] - c.x, p[1] - c.y, 0.0))
    d.normalize()
    far = Vector((c.x + d.x * 0.6, c.y + d.y * 0.6, z))
    # the last surface crossing from outside in
    loc, nrm, idx, dist = body.bvh_torso.ray_cast(far, -d)
    if loc is None:
        return np.array([p[0], p[1], z])
    return np.array(loc) + np.array(d) * clearance


def assemble(body, m, h=0.031):
    ps = build_toile(body, m, h)
    fin, nfin = kit.tri_to_quads(ps)
    U = kit.Union(nfin)
    pos = np.zeros((nfin, 3))
    for name, d in fin.items():
        P = place_panel(body, m, d["flat"], name == "front")
        pos[d["base"]:d["base"] + len(P)] = P
    tag = {}      # pre-weld id -> part
    snug = {}     # pre-weld id -> clearance to hold
    faces = []    # (ids, uvs, part)
    for name, d in fin.items():
        for q in d["quads"]:
            ids = tuple(d["base"] + i for i in q)
            faces.append((ids, tuple(tuple(d["flat"][i]) for i in q), 0))
    pairs = []
    for en in ("sideR", "sideL", "shR", "shL"):
        a, b = fin["front"]["edges"][f"front.{en}"], fin["back"]["edges"][f"back.{en}"]
        assert len(a) == len(b), (en, len(a), len(b))
        pairs += [(fin["front"]["base"] + i, fin["back"]["base"] + j) for i, j in zip(a, b)]
    for i, j in pairs:
        pos[i] = pos[j] = (pos[i] + pos[j]) / 2
        U.join(i, j)

    def new_verts(arr):
        nonlocal pos
        n0 = len(pos)
        pos = np.vstack([pos, np.asarray(arr).reshape(-1, 3)])
        U.p += list(range(len(U.p), len(U.p) + len(arr)))
        return n0

    # sleeves: left built, right mirrored
    rows = 12
    s_len = 0.60 * m["Lua"]
    cuff_h = 0.034
    cuff_rows = 3
    ws = np.concatenate([np.linspace(0.0, s_len, rows + 1), s_len + np.linspace(0.0, cuff_h, cuff_rows + 1)[1:]])
    K = len(ws)
    gaps = np.array([GAP * 0.8 if k < rows - 4 else (GAP * 0.8) + (0.0075 - GAP * 0.8) * float(smoothstep(rows - 4, rows, k)) if k <= rows else 0.0055 for k in range(K)])
    rings, psi = sleeve_rings(body, m, ws, gaps)
    sleeve_ids = {}
    for side, sgn in (("L", 1), ("R", -1)):
        n0 = new_verts(rings.reshape(-1, 3) * np.array([sgn, 1, 1]))
        ids = (n0 + np.arange(K * NSEG)).reshape(K, NSEG)
        fa = fin["front"]["edges"][f"front.arm{side}"]
        ba = fin["back"]["edges"][f"back.arm{side}"]
        assert len(fa) == NSEG // 2 + 1, (len(fa), NSEG)
        front_list = [fin["front"]["base"] + i for i in fa]
        back_list = [fin["back"]["base"] + i for i in ba]
        if side == "R":
            front_list, back_list = front_list[::-1], back_list[::-1]
        for j in range(NSEG // 2 + 1):
            U.join(ids[0, j], front_list[j])
            pos[front_list[j]] = pos[ids[0, j]]
        for j in range(NSEG // 2, NSEG + 1):
            U.join(ids[0, j % NSEG], back_list[j - NSEG // 2])
            pos[back_list[j - NSEG // 2]] = pos[ids[0, j % NSEG]]
        sleeve_ids[side] = ids
        circ = np.array([np.linalg.norm(rings[k] - np.roll(rings[k], 1, axis=0), axis=1).sum() for k in range(K)])
        for k in range(K - 1):
            for j in range(NSEG):
                j2 = (j + 1) % NSEG
                du0, du1 = circ[k] / NSEG, circ[k + 1] / NSEG
                # u runs round from the underarm (j = NSEG/2): continuous, the cut at the top
                uu = lambda jj, du: ((jj - NSEG // 2) % NSEG) * du  # noqa: E731
                u0, u1 = uu(j, du0), uu(j, du1)
                if (j + 1 - NSEG // 2) % NSEG == 0:
                    v0, v1 = NSEG * du0, NSEG * du1
                else:
                    v0, v1 = uu(j2, du0), uu(j2, du1)
                part = 3 if k >= rows else 1
                faces.append(((ids[k, j], ids[k, j2], ids[k + 1, j2], ids[k + 1, j]),
                              ((u0, ws[k]), (v0, ws[k]), (v1, ws[k + 1]), (u1, ws[k + 1])), part))
        for k in range(rows + 1, K):
            for j in range(NSEG):
                tag[ids[k, j]] = 3
                snug[ids[k, j]] = 0.0055
    # the waist band: rows of the hem ring, snug to the body
    fh = fin["front"]["edges"]["front.hem"]
    bh = fin["back"]["edges"]["back.hem"]
    ring_ids = [fin["front"]["base"] + i for i in fh] + [fin["back"]["base"] + i for i in bh[::-1][1:-1]]
    band_rows = 4
    dz = m["band"] / band_rows
    nR = len(ring_ids)
    ring_pos = np.array([pos[i] for i in ring_ids])
    band = np.zeros((band_rows, nR, 3))
    for r in range(1, band_rows + 1):
        for k, p in enumerate(ring_pos):
            z = p[2] - dz * r
            band[r - 1, k] = slice_snap(body, p, z, 0.0055)
    n0 = new_verts(band.reshape(-1, 3))
    bid = (n0 + np.arange(band_rows * nR)).reshape(band_rows, nR)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ring_pos, axis=0, append=ring_pos[:1]), axis=1))])
    zH = m["zHem"] + m["band"]
    for r in range(band_rows):
        for k in range(nR):
            k2 = (k + 1) % nR
            top = (ring_ids[k], ring_ids[k2]) if r == 0 else (bid[r - 1, k], bid[r - 1, k2])
            bot = (bid[r, k2], bid[r, k])
            faces.append(((top[0], top[1], bot[0], bot[1]),
                          ((arc[k], zH - dz * r), (arc[k] + (arc[k2] - arc[k] if k2 else arc[-1] - arc[k]) , zH - dz * r),
                           (arc[k] + (arc[k2] - arc[k] if k2 else arc[-1] - arc[k]), zH - dz * (r + 1)), (arc[k], zH - dz * (r + 1))), 2))
    for r in range(band_rows):
        for k in range(nR):
            tag[bid[r, k]] = 2
            snug[bid[r, k]] = 0.0055
    def E(pn, en):
        return [fin[pn]["base"] + i for i in fin[pn]["edges"][f"{pn}.{en}"]]
    loops = dict(
        collar=E("front", "nkL") + E("back", "nkL")[::-1][1:] + E("back", "nkR")[::-1][1:] + E("front", "nkR")[1:],
        slitR=E("front", "slR"), slitL=E("front", "slL"),
        band=[int(i) for i in bid[-1]], ring=ring_ids,
        cuffL=[int(i) for i in sleeve_ids["L"][-1]], cuffR=[int(i) for i in sleeve_ids["R"][-1]])
    return dict(ps=ps, fin=fin, pos=pos, U=U, faces=faces, tag=tag, snug=snug, sleeve=sleeve_ids, rows=rows, K=K, ring_ids=ring_ids, bid=bid, loops=loops)


def to_mesh(asm, name="polo_toile"):
    """The welded quads as a Blender mesh object, with the part of each face, a UV map (flat panel coordinates) and each point's hold."""
    U = asm["U"]
    pos = asm["pos"]
    roots = sorted({U.find(i) for i in range(len(pos))})
    new = {r: k for k, r in enumerate(roots)}
    rep = lambda i: new[U.find(i)]  # noqa: E731
    V = np.array([pos[r] for r in roots])
    F, UVs, parts = [], [], []
    for ids, uvs, part in asm["faces"]:
        f = tuple(rep(i) for i in ids)
        if len(set(f)) != 4:
            continue
        F.append(f)
        UVs.append(uvs)
        parts.append(part)
    print("TOILE quads", len(F), "of", len(asm["faces"]))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], F)
    me.update()
    layer = me.uv_layers.new(name="UV0")
    for p, uvs in zip(me.polygons, UVs):
        for li, uv in zip(p.loop_indices, uvs):
            layer.data[li].uv = uv
    pa = me.attributes.new("part", "INT", "FACE")
    pa.data.foreach_set("value", parts)
    hold = np.zeros(len(V))
    for i, c in asm["snug"].items():
        hold[rep(i)] = c
    ha = me.attributes.new("hold", "FLOAT", "POINT")
    ha.data.foreach_set("value", hold)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob, rep


def neighbours(nv, faces):
    E = set()
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            E.add((min(a, b), max(a, b)))
    E = np.array(sorted(E))
    return E


def relax_toile(body, ob, rounds=18, keep=0.45, clearance=0.012):
    """Smooth the placed toile (the ray hits make steps at the breasts), then keep it `clearance` off the skin."""
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices])
    held = np.zeros(len(V))
    me.attributes["hold"].data.foreach_get("value", held)
    free = held == 0
    faces = [tuple(p.vertices) for p in me.polygons]
    E = neighbours(len(V), faces)
    cnt = np.bincount(E[:, 0], minlength=len(V)) + np.bincount(E[:, 1], minlength=len(V))
    for r in range(rounds):
        acc = np.zeros_like(V)
        for k in range(3):
            acc[:, k] = np.bincount(E[:, 0], V[E[:, 1], k], len(V)) + np.bincount(E[:, 1], V[E[:, 0], k], len(V))
        V = np.where(free[:, None], keep * V + (1 - keep) * acc / np.maximum(cnt, 1)[:, None], V)
        if r % 3 == 2 or r == rounds - 1:
            for i in np.where(free)[0]:
                q, nq, _, _ = body.bvh_all.find_nearest(Vector(V[i]))
                d = Vector(V[i]) - q
                if d.dot(nq) < clearance:
                    V[i] = np.array(q) + np.array(nq) * clearance
    for i, v in enumerate(me.vertices):
        v.co = V[i]
    me.update()
