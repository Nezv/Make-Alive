"""One builder for every upper (S067): torso rings up to the armpit, a shoulder and neckline above it, and sleeve
tubes bridged into 14-point armholes."""
import math

import numpy as np
from mathutils import Vector

import kit
from body import JOINTS, hull, ray_radius

HALF = 12
ARMPIT = (1.275, 1.322, 1.37)            # the three level rows beside the arm
SLEEVE = 14
SHOULDER = {"z": (1.425, 1.468, 1.462), "r": (0.188, 0.128, 0.110)}      # front, side, back; half width, depths


def lerp_table(table, z, col=1):
    t = np.array([(r[0], r[col]) for r in sorted(table)])
    return float(np.interp(z, t[:, 0], t[:, 1]))


def by_theta(values, theta):
    return float(np.interp(theta, (0, math.pi / 2, math.pi), values))


def spread(theta, theta0):
    """The front quarter squeezed toward the side, so column 0 is the opening's edge."""
    return theta if theta >= math.pi / 2 else theta + theta0 * (1 - theta / (math.pi / 2))


class Env:
    """The bottoms' own surface, so every upper goes over every bottom."""

    def __init__(self, points):
        pts = np.array(points)
        self.pts = pts[np.argsort(pts[:, 2])]
        self.cache = {}

    def radius(self, z, cy, d, h=0.028):
        key = round(z, 4)
        if key not in self.cache:
            a, b = np.searchsorted(self.pts[:, 2], (z - h, z + h))
            p = self.pts[a:b, :2]
            self.cache[key] = hull(np.concatenate((p, p * (-1, 1)))) if b - a >= 8 else None
        poly = self.cache[key]
        if poly is None:
            return 0.0
        return ray_radius(poly, np.array((0.0, cy)), d)


class Torso:
    """One layer's rows on the +x half: level rows, armpit rows, shoulder, between, neckline."""

    def __init__(self, B, S, V, env=None):
        self.B, self.S = B, S
        opening = V.get("open")
        hem = V.get("hem_shape", (0.0, 0.0, 0.0))
        rows = []                                      # lists of Vectors, columns 0..12
        levels = list(V["torso"]) + [(z, lerp_table(V["chest"], z)) for z in ARMPIT]
        for n, row in enumerate(levels):
            z, ease = row[:2]
            gap = B.x(lerp_table(opening, z)) if opening else 0.0
            pts = []
            theta0 = 0.0
            if gap:
                poly, cy = B.torso_slice(B.z(z))
                r0 = ray_radius(poly, np.array((0.0, cy)), (math.sin(0.4), -math.cos(0.4))) + ease
                theta0 = math.asin(min(0.9, gap / r0))
            fade = max(0.0, 1 - n / V.get("hem_rows", 2))
            for j in range(HALF + 1):
                th = spread(math.radians(15 * j), theta0)
                zz = B.z(z + by_theta(hem, th) * fade)
                poly, cy = B.torso_slice(zz)
                d = (math.sin(th), -math.cos(th))
                r = ray_radius(poly, np.array((0.0, cy)), d) + ease
                if env is not None and zz < B.z(1.06):
                    under = env.radius(zz, cy, d)
                    if under:
                        r = max(r, under + V.get("over", 0.0115 if zz > B.z(0.95) else 0.008))
                p = Vector((r * d[0], cy + r * d[1], zz))
                if gap and j == 0:
                    p.x = gap
                pts.append(p)
            rows.append(pts)
        self.level_count = len(V["torso"])
        # the shoulder row and the neckline
        neck = V["neck"]                               # rx, front depth, back depth, centre y, ease, front drop
        e = neck.get("ease", V["chest"][-1][1])
        gap_s = B.x(lerp_table(opening, 1.43)) if opening else 0.0
        gap_n = B.x(lerp_table(opening, 1.48)) if opening else 0.0
        origin = B.p(0, 0.0, 1.34)
        shoulder, nline, between = [], [], []
        for j in range(HALF + 1):
            base = math.radians(15 * j)
            th = spread(base, math.asin(min(0.9, gap_s / B.x(0.12))))
            rx, ryf, ryb = SHOULDER["r"]
            target = Vector((B.x(rx) * math.sin(th), -B.y(ryf if math.cos(th) > 0 else ryb) * math.cos(th),
                             B.z(by_theta(SHOULDER["z"], th))))
            if gap_s and j == 0:
                target.x = gap_s
            hit, d = B.out_from(origin, target)
            p = hit + d * V["chest"][-1][1]
            if j in (0, HALF):
                p.x = gap_s if j == 0 else 0.0
            shoulder.append(p)
        heights = []                                   # the cloth's height at the neck: front, side, back
        for th in (math.asin(min(0.9, gap_n / B.x(neck["rx"]))), math.pi / 2, math.pi):
            deep = neck["front"] if math.cos(th) > 0 else neck["back"]
            x, y = B.x(neck["rx"]) * math.sin(th), B.y(neck.get("y", 0.008) - deep * math.cos(th))
            heights.append(min(B.top_at(x, y, B.z(1.49)), B.z(1.538)) + e)
        zf, zs, zb = heights
        zf -= B.z(neck.get("drop", 0.0))
        wave = (zs + (zf + zb) / 2) / 2
        for j in range(HALF + 1):
            base = math.radians(15 * j)
            th = spread(base, math.asin(min(0.9, gap_n / B.x(neck["rx"]))))
            deep = neck["front"] if math.cos(th) > 0 else neck["back"]
            x = B.x(neck["rx"]) * math.sin(th)
            y = B.y(neck.get("y", 0.008) - deep * math.cos(th))
            if gap_n and j == 0:
                x = gap_n
            if j == HALF:
                x = 0.0
            z = wave + (zf - zb) / 2 * math.cos(th) + (wave - zs) * math.cos(2 * th)
            nline.append(Vector((x, y, z)))
        for j in range(HALF + 1):
            m = shoulder[j].lerp(nline[j], 0.5)
            m.z = max(m.z, min(B.top_at(m.x, m.y, m.z - e), B.z(1.54)) + e)
            if j in (0, HALF):
                m.x = (shoulder[j].x + nline[j].x) / 2
            between.append(m)
        rows += [shoulder, between, nline]
        self.A0 = self.level_count
        self.SH = self.A0 + 3
        # into the shell
        columns = V.get("columns", HALF)               # an inner layer may be a front panel only
        mat = V["mat"]
        closed = not opening
        self.ids = []
        for r, pts in enumerate(rows):
            right, left = [], []
            for j in range(HALF + 1):
                hole = V.get("armholes", True) and self.A0 < r < self.SH and 4 < j < 8
                if j > columns or hole:
                    right.append(None)
                    left.append(None)
                    continue
                p = pts[j]
                right.append(S.add(p))
                mirrored = j == HALF or (j == 0 and closed)
                left.append(right[-1] if mirrored else S.add(Vector((-p.x, p.y, p.z))))
            self.ids.append((right, left))
        for r in range(len(rows) - 1):
            for j in range(columns):
                if V.get("armholes", True) and self.A0 <= r < self.SH and 4 <= j < 8:
                    continue
                for side, flip in ((0, False), (1, True)):
                    a, b = self.ids[r], self.ids[r + 1]
                    S.bridge([a[side][j], a[side][j + 1]], [b[side][j], b[side][j + 1]], mat, "torso", False, flip)
        self.rows = rows
        self.neck_ids = self.ids[-1]
        S.locked.update(i for side in self.neck_ids for i in side if i is not None)

    def hole(self, side):
        """The armhole's loop, from the shoulder's top forward, under the arm and back."""
        a0, sh = self.A0, self.SH
        order = [(sh, 6), (sh, 5), (sh, 4), (a0 + 2, 4), (a0 + 1, 4), (a0, 4), (a0, 5), (a0, 6), (a0, 7), (a0, 8),
                 (a0 + 1, 8), (a0 + 2, 8), (sh, 8), (sh, 7)]
        return [self.ids[r][side][j] for r, j in order]

    def ring(self, r):
        """Row r (a whole one) as vertex ids from the +x front edge round the back to the -x front edge."""
        right, left = self.ids[r]
        a = [i for i in right if i is not None]
        b = [i for i in left if i is not None][::-1]
        return a + [i for i in b if i not in a]

    def column(self, j, side=0, lo=0, hi=None):
        return [r[side][j] for r in self.ids[lo:hi] if r[side][j] is not None]


def sleeves(B, S, T, V, mat):
    """Both arms from the armholes down. Returns the ring ids per side, and each ring's s."""
    spec = V["sleeve"]                                  # (s, ease, rmin[, options]) from s 0.11 down
    phis = [2 * math.pi * i / SLEEVE for i in range(SLEEVE)]

    def ring(row):
        s, ease, rmin = row[:3]
        o = row[3] if len(row) > 3 else {}
        pts = []
        for phi in phis:
            facing = math.cos(phi - math.radians(o.get("at", 90)))
            ss = s + o.get("slant", 0.0) * facing
            r, c = B.arm_ring(ss, [phi], ease, rmin)
            p = r[0]
            p += (p - c).normalized() * (o.get("push", 0.0) * max(facing, 0) + o.get("band", 0.0))
            pts.append(p)
        return pts

    full = [ring(r) for r in spec]
    hole = [S.v[i] for i in T.hole(0)]
    s0 = 0.062
    centre, _, _, _ = B.arm_frame(s0)
    delt = []
    for i in range(SLEEVE):
        p = hole[i].lerp(full[0][i], 0.46)
        d = (p - centre)
        have = d.length
        d.normalize()
        hit = B.bvh.ray_cast(centre, d, 0.2)[3]
        if hit is not None and hit + V.get("shoulder_ease", spec[0][1]) < have + 0.04:
            have = max(have, hit + V.get("shoulder_ease", spec[0][1]))
        delt.append(centre + d * have)
    inside = B.arm_frame(0.03)[0] + Vector((-0.018, 0, -0.012))
    cap = []
    for i in range(SLEEVE):
        p = hole[i].lerp(delt[i], 0.5)
        d = p - inside
        have = d.length
        d.normalize()
        hit = B.bvh.ray_cast(inside, d, 0.2)[3]
        if hit is not None and hit + V.get("shoulder_ease", spec[0][1]) < have + 0.045:
            have = max(have, hit + V.get("shoulder_ease", spec[0][1]))
        cap.append(inside + d * have)
    rings = [cap, delt] + full
    ss = [0.03, s0] + [r[0] for r in spec]
    out = []
    for side, flip, part in ((0, True, "arm1"), (1, False, "arm2")):
        ids = [T.hole(side)]
        for pts in rings:
            ids.append([S.add(Vector((p.x if side == 0 else -p.x, p.y, p.z))) for p in pts])
        for n, (upper, lower) in enumerate(zip(ids, ids[1:])):
            S.bridge(lower, upper, mat, "any" if n < 2 else part, True, flip)
        S.crease(ids[0], True) if V.get("armhole_seam", True) else None
        for i in V.get("sleeve_seams", (10,)):
            S.crease([r[i] for r in ids])
        for n, row in enumerate(spec, 3):
            o = row[3] if len(row) > 3 else {}
            if o.get("sharp") == "all":
                S.crease(ids[n], True)
            elif o.get("sharp"):
                at = math.radians(o.get("at", 90))
                keep = [i for i in range(SLEEVE) if math.cos(phis[i] - at) > 0.2]
                keep.sort(key=lambda i: math.atan2(math.sin(phis[i] - at), math.cos(phis[i] - at)))
                S.crease([ids[n][i] for i in keep])
        out.append(ids)
    return out, ss


def arm_s(B):
    """Each body point's distance down the arm, in standard metres (arm points only)."""
    q = np.abs(B.q[:, 0]), B.q[:, 1], B.q[:, 2]
    p = np.stack(q, 1) * B.s
    best = np.full(len(p), 1e9)
    s = np.zeros(len(p))
    start = 0.0
    for k, (a, b) in enumerate(zip(B.path, B.path[1:])):
        a, d = np.array(a), np.array(b - a)
        length = np.linalg.norm(d)
        d /= length
        t = (p - a) @ d
        tc = np.clip(t, -0.2 if k == 0 else 0.0, length)
        dist = np.linalg.norm(p - a - np.outer(tc, d), axis=1)
        closer = dist < best
        best[closer] = dist[closer]
        s[closer] = start + tc[closer]
        start += length
    return s / B.s[2]


def region_of(B, T, hem, cuff):
    """The body points this upper covers: the trunk under the neckline and above the hem, the arms to the cuff."""
    q = B.q
    pts = B.pts
    line = T.rows[-1]
    cy = B.y(0.008)
    th = np.array([math.atan2(abs(p.x), -(p.y - cy)) for p in line])
    nz = np.array([p.z for p in line])
    order = np.argsort(th)
    theta = np.arctan2(np.abs(pts[:, 0]), -(pts[:, 1] - cy))
    ceiling = np.interp(theta, th[order], nz[order])
    trunk = (~B.arm) & (pts[:, 2] < ceiling - B.z(0.015)) & (q[:, 2] > hem + 0.014)
    arms = B.arm & (arm_s(B) < cuff - 0.012) & (pts[:, 2] < B.z(1.50))
    return trunk | arms


def tuck_under(B, inner, outer, opening):
    """Beside the open front the inner layer lies under the outer one: no teeth of it come through at the shoulders."""
    tree = outer.bvh()[0]
    for _ in range(5):
        normals = inner.normals()
        sink = {}
        for ids in inner.f:                                # corners, edge middles and the middle of every face
            pts = [inner.v[i] for i in ids]
            samples = [(inner.v[i], normals[i], (i,)) for i in ids]
            samples += [((inner.v[a] + inner.v[b]) / 2, (normals[a] + normals[b]).normalized(), (a, b))
                        for a, b in zip(ids, ids[1:] + ids[:1])]
            samples.append((sum(pts, Vector()) / len(pts), sum((normals[i] for i in ids), Vector()).normalized(), ids))
            for p, n, who in samples:
                z = p.z / B.s[2]
                if z > 1.30 and abs(p.x) > B.x(lerp_table(opening, z)) + 0.006:
                    under = tree.ray_cast(p + n * 0.004, -n, 0.034)[0]
                    if under is not None:
                        deep = (p - under).dot(n) + 0.004
                        for i in who:
                            sink[i] = max(sink.get(i, 0.0), deep)
        for i, deep in sink.items():
            inner.v[i] = inner.v[i] - normals[i] * deep


def build(B, V, env=None):
    P = kit.Piece(f"male_upper_{V['name']}")
    S = P.shell("cloth")
    T = Torso(B, S, V, env)
    arms, ss = sleeves(B, S, T, V, V["mat"])
    for j in V.get("seams", ()):
        for side in (0, 1):
            S.crease(T.column(j, side, 0, T.SH + 1 if j in (4, 8) else None))
    for r in V.get("row_seams", ()):
        S.crease(T.ring(r), not V.get("open"))
    S.crease(T.column(HALF))
    shells = [S]
    inner = None
    if V.get("inner"):
        I = V["inner"]
        IS = P.shell("inner")
        inner = Torso(B, IS, I, None if I.get("tucked") else env)
        shells.append(IS)
        if I.get("tucked"):
            IS.name = "tucked"
    hem = min(r[0] for r in V["torso"]) + min(V.get("hem_shape", (0, 0, 0)))
    if V.get("inner") and not V.get("open"):
        hem = min(hem, min(r[0] for r in V["inner"]["torso"]))
    cuff = max(r[0] for r in V["sleeve"])
    region = region_of(B, T, hem, cuff)
    if inner is not None and V["inner"].get("tucked"):
        # in the open front nothing covers what stands above the shirt's own neckline
        window = (~B.arm) & (np.abs(B.q[:, 0]) < 0.075) & (B.q[:, 1] < 0.0)
        region &= ~window | region_of(B, inner, hem, cuff)
    obstacles = (B.pts, B.normals, B.label, region)
    if env is not None and V.get("env_points") is not None:
        pts, nrm = V["env_points"]
        z = pts[:, 2] / B.s[2]
        over = (z > hem + 0.012) & (z < 1.06)
        obstacles = (np.concatenate((B.pts, pts[over])), np.concatenate((B.normals, nrm[over])),
                     np.concatenate((B.label, np.zeros(int(over.sum()), int))),
                     np.concatenate((region, np.ones(int(over.sum()), bool))))
    left = 0
    if inner is not None:
        IS = shells[1]
        if V["inner"].get("tucked"):
            kit.fit([IS], B.pts, B.normals, B.label, region & (B.q[:, 2] > 1.0))
        else:
            kit.fit([IS], *obstacles)
        # the outer layer goes over the inner one
        npts = np.array([v[:] for v in IS.v])
        nnrm = np.array([n[:] for n in IS.normals()])
        zz = npts[:, 2] / B.s[2]
        keep = zz > max(hem + 0.012, 1.015)
        kit.fit([S], npts[keep], nnrm[keep], np.zeros(int(keep.sum()), int), np.ones(int(keep.sum()), bool), 0.003, 8)
    left = kit.fit([S], *obstacles)
    if inner is not None:
        left = kit.fit(shells, B.pts, B.normals, B.label, region)
    if inner is not None and V.get("open"):
        tuck_under(B, shells[1], S, V["open"])
    for s in shells:
        s.lips(V.get("lip", 0.0055) if s is S else 0.0035)
    ctx = {"B": B, "P": P, "S": S, "T": T, "arms": arms, "ss": ss, "inner": inner,
           "IS": shells[1] if inner else None, "surface": kit.Surface(S), "V": V}
    if inner is not None:
        ctx["under"] = kit.Surface(shells[1])
    if V.get("details"):
        V["details"](ctx)
    return P, {"piece": P, "reach": V.get("reach", 0.09), "shells": shells, "region": region, "unfit": left, "hem": hem, "cuff": cuff}


# ---- details ---------------------------------------------------------------------------------------------------
def loft(piece, sections, mat, closed_sections=True, ends=True, sharp=()):
    """Sections (same count of points, each a closed outline) joined into one closed solid."""
    d = piece.detail("loft")
    rings = [[d.add(p) for p in s] for s in sections]
    for a, b in zip(rings, rings[1:]):
        d.bridge(a, b, mat, "lip", True)
    if ends:
        d.face(rings[0][::-1], mat, "lip")
        d.face(rings[-1], mat, "lip")
        d.crease(rings[0], True)
        d.crease(rings[-1], True)
    for i in sharp:
        d.crease([r[i] for r in rings])
    return d


def neck_points(ctx, T=None, S=None):
    """The neckline from the +x front edge round to the -x one (both edges listed), and the outward direction at
    each. An inner layer that is only a front panel still gets a whole neckline."""
    T, S = T or ctx["T"], S or ctx["S"]
    right, left = T.neck_ids
    row = T.rows[-1]
    pts = [S.v[right[j]].copy() if right[j] is not None else row[j].copy() for j in range(HALF + 1)]
    for j in range(HALF - 1, -1, -1):
        p = S.v[left[j]].copy() if left[j] is not None else Vector((-row[j].x, row[j].y, row[j].z))
        pts.append(p)
    centre = Vector((0, ctx["B"].y(0.008), 0))
    out = [Vector((p.x - centre.x, p.y - centre.y, 0)).normalized() for p in pts]
    return pts, out


def collar_stand(ctx, height, mat, lean=0.0, thick=0.0045, T=None, S=None, closed=None):
    """A band standing on the neckline (crew rib, stand collar)."""
    pts, out = neck_points(ctx, T, S)
    if closed is None:
        closed = not ctx["V"].get("open") if T is None else True
    if closed:
        pts, out = pts[:-1], out[:-1]
    P = ctx["P"]
    d = P.detail("collar")
    hs = height if isinstance(height, (list, tuple)) else (height,) * 3
    c = ctx["B"].y(0.008)
    rows = [[], [], [], []]
    for p, o in zip(pts, out):
        th = math.atan2(abs(p.x), -(p.y - c))
        h = by_theta(hs, th)
        up = Vector((0, 0, h)) + o * lean * h
        rows[0].append(d.add(p + o * thick - Vector((0, 0, 0.004))))
        rows[1].append(d.add(p + up + o * thick * 0.7))
        rows[2].append(d.add(p + up - o * thick * 0.4))
        rows[3].append(d.add(p - o * thick * 0.6 - Vector((0, 0, 0.004))))
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        d.bridge(rows[a], rows[b], mat, "lip", closed)
    for r in rows[:3]:
        d.crease(r, closed)
    if not closed:
        for end, rev in ((0, False), (-1, True)):
            q = [rows[k][end] for k in range(4)]
            d.face(q[::-1] if rev else q, mat, "lip")


def collar_fold(ctx, stand, width, mat, point=(0.0, 0.0), T=None, S=None):
    """A turned-down collar: up from the neckline, folded over and lying out on the shoulders. width: front, side,
    back; point: how far the front tips reach out and down."""
    pts, out = neck_points(ctx, T, S)
    P = ctx["P"]
    B = ctx["B"]
    d = P.detail("collar")
    c = B.y(0.008)
    surface = ctx["surface"] if S is None else kit.Surface(S)
    rows = [[] for _ in range(6)]
    n = len(pts)
    for k, (p, o) in enumerate(zip(pts, out)):
        th = math.atan2(abs(p.x), -(p.y - c))
        w = by_theta(width, th)
        tip = p + o * w
        end = 1.0 if k in (0, n - 1) else (0.35 if k in (1, n - 2) else 0.0)
        side = 1 if k < n / 2 else -1
        tip += Vector((side * point[0] * end, 0, -point[1] * end))
        down = surface.tree.ray_cast(Vector((tip.x, tip.y, tip.z + 0.12)), Vector((0, 0, -1)), 0.3)[0]
        lie = max(down.z + 0.007, tip.z - 0.012) if down is not None else tip.z - 0.006
        near = surface.tree.find_nearest(Vector((tip.x, tip.y, lie)))
        tip.z = lie
        if (tip - near[0]).length < 0.015 and (tip - near[0]).dot(near[1]) < 0.006:
            tip = near[0] + near[1] * 0.008
        fold = p + Vector((0, 0, stand)) + o * 0.006
        under = Vector((0, 0, -0.0035))
        for r, q in enumerate((p, fold, tip, tip + under, fold + under + o * 0.002, p + o * 0.0042)):
            rows[r].append(d.add(q))
    closed = False
    for a in range(6):
        d.bridge(rows[a], rows[(a + 1) % 6], mat, "lip", closed, True)
    for r in (1, 2, 3):
        d.crease(rows[r])
    for end, rev in ((0, True), (-1, False)):
        q = [rows[k][end] for k in range(6)]
        d.face(q[::-1] if rev else q, mat, "lip")


def arm_band(ctx, s0, s1, ease, mat, thick=0.004, rmin=0.0, n=14):
    """A closed cuff round both arms between s0 and s1."""
    B, P = ctx["B"], ctx["P"]
    phis = [2 * math.pi * i / n for i in range(n)]
    for side, flip in ((1, True), (-1, False)):
        d = P.detail("cuff")
        rings = []
        for s, e in ((s0, ease), (s1, ease), (s1, ease - thick), (s0, ease - thick)):
            pts, _ = B.arm_ring(s, phis, e, rmin + e - ease if rmin else 0.0)
            rings.append([d.add(Vector((p.x * side, p.y, p.z))) for p in pts])
        for k in range(4):
            d.bridge(rings[(k + 1) % 4], rings[k], mat, "lip", True, flip)
            d.crease(rings[k], True)


def row_band(ctx, r0, r1, mat, out=0.004):
    """A raised closed band over two torso rows (hem rib, drawcord casing)."""
    import bottoms
    T, S = ctx["T"], ctx["S"]
    bottoms.band(ctx["P"], S, T.ring(r0), T.ring(r1), mat, out, not ctx["V"].get("open"))


def front_line(ctx, zs, x, mat, width=0.012, lift=0.0045, surface=None, mirror=False):
    """A placket: a narrow raised strip down the front at x."""
    B = ctx["B"]
    surface = surface or ctx["surface"]
    grid = [[surface.at("front", B.x(x - width / 2), B.z(z)), surface.at("front", B.x(x), B.z(z)),
             surface.at("front", B.x(x + width / 2), B.z(z))] for z in zs]
    kit.slab(ctx["P"].detail("placket"), grid, mat, lift, 0.002, mirror)


def buttons(ctx, zs, x, mat, size=0.0045, surface=None, lift=0.006):
    B = ctx["B"]
    surface = surface or ctx["surface"]
    d = ctx["P"].detail("buttons")
    for z in zs:
        loc, out = surface.at("front", B.x(x), B.z(z))
        ax = Vector((1, 0, 0)) * size
        az = Vector((0, 0, 1)) * size
        kit.box(d, loc + out * lift, ax, -out * 0.0025, az, mat)


def patch(ctx, view, corners, mat, lift=0.006, mirror=True, nu=3, nv=3, surface=None):
    import bottoms
    return bottoms.patch(ctx["B"], ctx["P"], surface or ctx["surface"], view, corners, mat, lift, mirror, nu, nv)


def seam(ctx, view, path, mat, radius=0.0022, mirror=True):
    import bottoms
    bottoms.seam_line(ctx["B"], ctx["P"], ctx["surface"], view, path, mat, radius, mirror)
