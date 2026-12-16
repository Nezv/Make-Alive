"""The three lofts every garment is made of (S065): the trunk's rings (with armholes and neckline), a sleeve from
an armhole down the arm, and trousers (the trunk's rings splitting into two legs at the crotch)."""
import numpy as np
from mathutils import Vector

from body import hull, reach, slice_points
from cloth import Mesh

ARM_PHI = [180, 144, 108, 72, 36, 0, -36, -72, -108, -144]  # an armhole's points: armpit, back, top, front


def table(pairs, x):
    xs, ys = zip(*pairs)
    return float(np.interp(x, xs, ys))


def mirrored(p):
    return p * np.array((-1.0, 1, 1))


class Trunk:
    """Radii of the trunk at any height and angle (0 = front, 90 = its left): the convex outline of the body, and of
    whatever is worn under, pushed out by the ease."""

    def __init__(self, body, under=(), gap=0.004):
        self.body, self.under, self.gap = body, [m.arrays(("trunk", "legs", "detail")) for m in under], gap
        self.cache, self.hulls = {}, {}

    def centre(self, z):
        p = self.body.torso_points(z)
        p = p[np.abs(p[:, 0]) < 0.03 * self.body.wide] if z > self.body.crotch else p
        return float((p[:, 1].max() + p[:, 1].min()) / 2)

    def under_points(self, z):
        if z not in self.cache:
            out = []
            for v, t in self.under:
                out.append(slice_points(v, t, np.array((0, 0, z)), np.array((0.0, 0, 1))))
            out = np.vstack(out) if out else np.zeros((0, 3))
            self.cache[z] = out if len(out) > 4 else None
        return self.cache[z]

    def radius(self, theta, z, ease):
        z = round(float(z), 3)
        yc, body, under = self.outline(z)
        d = np.array(((np.sin(np.radians(theta)), -np.cos(np.radians(theta))),))
        r = reach(body, d, True)[0] + ease
        if under is not None:
            r = max(r, reach(under, d, True)[0] + self.gap)
        return r, yc

    def outline(self, z):
        if z not in self.hulls:
            yc = self.centre(z)
            out = [yc]
            for pts in (self.body.torso_points(z), self.under_points(z)):
                if pts is None:
                    out.append(None)
                    continue
                flat = np.stack((pts[:, 0], pts[:, 1] - yc), axis=1)
                out.append(hull(np.vstack((flat, flat * (-1, 1)))))  # the same on both sides
            self.hulls[z] = out
        return self.hulls[z]

    def point(self, theta, z, ease, drape=None, top=None):
        """drape: how fast cloth may come back in below something wider (metres per metre; negative flares)."""
        r, yc = self.radius(theta, z, ease)
        if drape is not None and top is not None:
            for above in np.arange(z + 0.012, top + 1e-6, 0.012):
                r2, _ = self.radius(theta, above, ease)
                r = max(r, r2 - drape * (above - z))
        a = np.radians(theta)
        return np.array((r * np.sin(a), yc - r * np.cos(a), z))


def column_angle(i, half_gap):
    if i <= 4:
        return half_gap + (72 - half_gap) * i / 4
    if i >= 16:
        return 288 + (72 - half_gap) * (i - 16) / 4
    return i * 18.0


def around(front, side, back):
    """A value that differs at the front, the sides and the back, by angle."""
    def at(theta):
        c = np.cos(np.radians(theta))
        end = front if c > 0 else back
        return side + (end - side) * c * c
    return at


def upper_trunk(body, mesh, under, spec, mat, part="trunk"):
    """The trunk of an upper, hem to neckline, with two armholes. Returns the grid: rows of vertex ids by column."""
    trunk = Trunk(body, under)
    hem, rows, ease = spec["hem"], spec["rows"], spec["ease"]
    opening = spec.get("open")
    cols = 21 if opening else 20
    arm, neck = spec["armhole"], spec["neck"]
    z_bot = body.z(arm["bottom"])
    gap_at = (lambda z: table(opening, body.level(z))) if opening else (lambda z: 0.0)

    # ---- the armhole's loop (left) -------------------------------------------------------------------------------
    xa = body.j["upperarm"][0] * arm.get("x", 0.90)
    ya = body.j["upperarm"][1] + 0.006
    down = body.whole.bvh.ray_cast(Vector((xa, ya, body.top + 0.1)), Vector((0, 0, -1)))
    z_top = down[0].z + arm.get("lift", 0.008)
    probe = z_top - 0.04
    f = body.whole.bvh.ray_cast(Vector((xa, -1, probe)), Vector((0, 1, 0)))[0]
    b = body.whole.bvh.ray_cast(Vector((xa, 1, probe)), Vector((0, -1, 0)))[0]
    ya, deep = (f.y + b.y) / 2, (b.y - f.y) / 2 + arm.get("deep", 0.006)
    hole = []
    for phi in ARM_PHI:
        c, s = np.cos(np.radians(phi)), np.sin(np.radians(phi))
        hole.append(np.array((xa + arm.get("lean", 0.006) * c,
                              ya + deep * np.sign(s) * abs(s) ** 0.8,
                              (z_top + z_bot) / 2 + (z_top - z_bot) / 2 * np.sign(c) * abs(c) ** 0.8)))
    on_hole = {(4, 0): 9, (5, 0): 0, (6, 0): 1, (6, 1): 2, (6, 2): 3, (6, 3): 4, (5, 3): 5, (4, 3): 6, (4, 2): 7,
               (4, 1): 8}

    # ---- the neckline --------------------------------------------------------------------------------------------
    rx = body.neck_rx * neck["rx"]
    ny = body.neck_y
    side = body.torso.bvh.ray_cast(Vector((rx, ny, body.top + 0.1)), Vector((0, 0, -1)))[0]
    z_side = side.z + neck.get("lift", 0.006)

    def face_y(level, way):
        z = body.z(level)
        hit = body.whole.bvh.ray_cast(Vector((0.001, -way, z)), Vector((0, way, 0)))[0]
        return hit.y - way * neck.get("lift", 0.006), z

    front, back = face_y(neck["front"], 1), face_y(neck["back"], -1)

    def neck_point(theta):
        s, c = np.sin(np.radians(theta)), np.cos(np.radians(theta))
        y, z = front if c > 0 else back
        k = abs(c)
        return np.array((rx * s, ny + (y - ny) * k, z_side + (z - z_side) * k ** neck.get("round", 1.6)))

    # ---- below the armholes --------------------------------------------------------------------------------------
    grid = []
    left = range(11)
    for f_row in rows[:-1]:
        row = {}
        for i in left:
            theta = column_angle(i, gap_at(z_bot))
            z_hem = body.z(hem(theta))
            z = z_hem + f_row * (z_bot - z_hem)
            theta = column_angle(i, gap_at(z))
            if i in (4, 5, 6) and f_row > 0.999:
                row[i] = hole[on_hole[(i, 0)]]
            else:
                e = table(ease, body.level(z)) + spec.get("row_ease", {}).get(f_row, 0.0)
                row[i] = trunk.point(theta, z, e, spec.get("drape"), z_bot)
                if spec.get("boxy"):  # hangs straight from the chest to the hem: never drawn in at the waist
                    low = trunk.point(theta, z_hem, table(ease, body.level(z_hem)))
                    high = trunk.point(theta, z_bot, table(ease, body.level(z_bot)))
                    chord = low * (1 - f_row) + high * f_row
                    yc = trunk.centre(round(float(z), 4))
                    have = np.hypot(row[i][0], row[i][1] - yc)
                    want = np.hypot(chord[0], chord[1] - yc) * spec["boxy"]
                    if want > have:
                        row[i] = np.array((row[i][0] * want / have, yc + (row[i][1] - yc) * want / have, row[i][2]))
        grid.append(row)
    row = {}
    for i in left:
        theta = column_angle(i, gap_at(z_bot))
        row[i] = hole[on_hole[(i, 0)]] if i in (4, 5, 6) else \
            trunk.point(theta, z_bot, table(ease, body.level(z_bot)), spec.get("drape"), z_bot)
    grid.append(row)
    base = len(grid) - 1

    # ---- shoulders: from the armpit's ring up to the neckline ----------------------------------------------------
    z_gap = body.z(neck["front"])
    neck_ring = {i: neck_point(column_angle(i, gap_at(z_gap))) for i in left}
    anchor_z = z_bot - 0.04
    top_ease = spec.get("top_ease", 0.007)
    for r, k in ((1, 0.28), (2, 0.54), (3, 0.78)):
        row = {}
        for i in left:
            if (i, r) in on_hole:
                row[i] = hole[on_hole[(i, r)]]
                continue
            if i == 5:
                continue
            p = grid[base][i] * (1 - k) + neck_ring[i] * k
            if i in (3, 7):  # lean toward the armhole's edge
                edge = hole[on_hole[(4 if i == 3 else 6, r)]]
                p[2] = p[2] * 0.4 + edge[2] * 0.6
            anchor = np.array((0, trunk.centre(round(float(anchor_z), 4)), anchor_z))
            d = p - anchor
            length = np.linalg.norm(d)
            d /= length
            far, at = None, anchor.copy()
            for _ in range(5):
                hit = body.torso.bvh.ray_cast(Vector(at), Vector(d), 0.4)
                if hit[0] is None or np.linalg.norm(np.array(hit[0]) - anchor) > length + 0.07:
                    break
                far = np.array(hit[0])
                at = far + d * 1e-4
            if far is not None:
                out = far + d * (top_ease + 0.002)
                p = out if np.linalg.norm(out - anchor) > length else p * 0.35 + out * 0.65
            theta = column_angle(i, gap_at(z_gap))
            if i == 0 and not opening:
                p[0] = 0.0
            if i == 10:
                p[0] = 0.0
            row[i] = p
        grid.append(row)
    grid.append(neck_ring)

    # ---- mirrored, joined ----------------------------------------------------------------------------------------
    ids = []
    for r, row in enumerate(grid):
        line = [None] * cols
        for i, p in row.items():
            if i == 10 or (i == 0 and not opening):
                p = p * np.array((0.0, 1, 1))
            line[i] = mesh.add([p])[0]
            j = (20 - i) % cols if not opening else 20 - i
            if j != i:
                line[j] = mesh.add([mirrored(p)])[0]
        ids.append(line)
    mats = spec.get("mat_at", lambda r, i: mat)
    holes = {(r, i) for r in range(base, base + 3) for i in (4, 5, 14, 15)}
    for r in range(len(ids) - 1):
        for i in range(cols - (1 if opening else 0)):
            if (r, i) in holes:
                continue
            j = (i + 1) % cols
            mesh.face((ids[r][i], ids[r][j], ids[r + 1][j], ids[r + 1][i]), mats(r, i), part)
    hole_ids = {}
    for sgn in (1, -1):
        loop = [None] * 10
        for (c, r), k in on_hole.items():
            loop[k] = ids[base + r][c if sgn > 0 else 20 - c]
        hole_ids[sgn] = loop
        mesh.loop(loop)
    for r in spec.get("sharp_rows", ()):
        mesh.loop(ids[r], closed=not opening)
    for i in spec.get("sharp_cols", ()):
        for r in range(len(ids) - 1):
            if ids[r][i] is not None and ids[r + 1][i] is not None:
                mesh.edge(ids[r][i], ids[r + 1][i])
    mesh.loop(ids[-1], closed=not opening)
    mesh.loop(ids[0], closed=not opening)
    return dict(ids=ids, cols=cols, base=base, holes=hole_ids, trunk=trunk, z_bot=z_bot, z_top=z_top, xa=xa,
                z_side=z_side, front=front, back=back, rx=rx, open=bool(opening), neck_point=neck_point)


def sleeve(body, mesh, grid, stations, mat, cap_out=0.008, part="arm"):
    """From each armhole down the arm. stations: (s, ease[, options]) with s 0 shoulder .. 1 wrist; options: sharp,
    mat, rmin (a loose sleeve's least radius), drop (cloth hanging under the arm)."""
    first = stations[0]
    for sgn in (1, -1):
        hole = grid["holes"][sgn]
        start = [mesh.v[i] * np.array((sgn, 1, 1)) for i in hole]
        rings = []
        for st in stations:
            s, ease = st[0], st[1]
            opt = st[2] if len(st) > 2 else {}
            centre, dirs, r = body.arm_ring(s, ARM_PHI)
            r = np.maximum(r / np.cos(np.pi / 10) ** 0.7 + ease, opt.get("rmin", 0.0))
            pts = [centre + dirs[k] * r[k] for k in range(10)]
            if opt.get("drop"):
                for k, phi in enumerate(ARM_PHI):
                    pts[k] = pts[k] + np.array((0, 0, -opt["drop"] * max(0.0, -np.cos(np.radians(phi)))))
            rings.append((pts, opt))
        # the cap over the shoulder, between the armhole and the first ring
        axis = body.arm_axis(first[0] * 0.5)[0]
        cap = []
        for k, phi in enumerate(ARM_PHI):
            p = start[k] * 0.5 + rings[0][0][k] * 0.5
            c = np.cos(np.radians(phi))
            if c > -0.3:
                d = p - axis
                d /= np.linalg.norm(d)
                p = p + d * cap_out * (c + 0.3)
            cap.append(p)
        prev = hole
        for pts, opt in [(cap, {})] + rings:
            now = mesh.add([p * np.array((sgn, 1, 1)) for p in pts])
            mesh.bridge(prev, now, opt.get("mat", mat), part)
            if opt.get("sharp"):
                mesh.loop(now)
            prev = now
        mesh.loop(prev)
        grid.setdefault("cuffs", {})[sgn] = prev


def waist_rows(body, trunk, mesh, rows, mat, part="trunk"):
    """Closed trunk rings, top first. rows: (z, ease, options). Returns rings of 20 ids."""
    rings = []
    for z, ease, opt in rows:
        half = [trunk.point(i * 18, z, ease, opt.get("drape"), rows[0][0]) for i in range(11)]
        for i, k in opt.get("pull", {}).items():
            c = np.array((0, trunk.centre(round(float(z), 4)), z))
            half[i] = c + (half[i] - c) * k
        half[0][0] = half[10][0] = 0.0
        ids = mesh.add(half + [mirrored(half[20 - i]) for i in range(11, 20)])
        if rings:
            mesh.bridge(rings[-1], ids, opt.get("mat", mat), part)
        if opt.get("sharp") or not rings:
            mesh.loop(ids)
        rings.append(ids)
    return rings


def leg_z(body, u):
    """0 crotch, 1 knee, 2 ankle."""
    return float(np.interp(u, (0, 1, 2), (body.crotch, body.knee, body.ankle)))


def trousers(body, mesh, waist, thigh_top, legs, mat):
    """waist: rows for waist_rows, ending above the crotch. legs: (u, ease, options) going down; options: sharp, mat,
    rmin (a radius as a multiple of the knee's, for straight legs), z (absolute)."""
    trunk = Trunk(body)
    rings = waist_rows(body, trunk, mesh, waist, mat)
    last = rings[-1]
    front, back = mesh.v[last[0]], mesh.v[last[10]]
    under = []
    for k in (0.10, 0.46, 0.80):
        y = front[1] * (1 - k) + back[1] * k
        hit = body.torso.bvh.ray_cast(Vector((0.0006, y, body.crotch - 0.12)), Vector((0, 0, 1)), 0.2)[0]
        z = min((hit.z if hit is not None else body.crotch) - thigh_top, front[2] - 0.006)
        under.append(np.array((0.0, y, z)))
    under_ids = mesh.add(under)
    knee_pts = body.leg_points(round(float(body.knee), 4))
    knee_c = (knee_pts.max(axis=0) + knee_pts.min(axis=0)) / 2
    knee_r = float(np.linalg.norm((knee_pts - knee_c)[:, :2], axis=1).mean())
    start = {1: last[:11] + under_ids[::-1], -1: [last[(20 - i) % 20] for i in range(11)] + under_ids[::-1]}

    def centre_at(z):
        p = body.leg_points(round(float(z), 4))
        return (p.max(axis=0) + p.min(axis=0)) / 2, p

    first_c, _ = centre_at(leg_z(body, legs[0][0]))
    angles = []
    for i in start[1]:
        d = mesh.v[i] - first_c
        angles.append(np.degrees(np.arctan2(d[0], -d[1])))
    angles = np.degrees(np.unwrap(np.radians(angles)))
    step = 360.0 / len(angles)
    even = np.arange(len(angles)) * step
    even += np.mean(angles - even)
    half = []
    for n, (u, ease, opt) in enumerate(legs):
        z = opt.get("z", leg_z(body, u))
        c, pts = centre_at(z)
        blend = (0.35, 0.7, 0.9)[n] if n < 3 else 1.0
        th = np.radians(angles * (1 - blend) + even * blend)
        dirs = np.stack((np.sin(th), -np.cos(th)), axis=1)
        r = reach((pts - c)[:, :2], dirs) / np.cos(np.pi / len(dirs)) ** 0.7 + ease
        if "rmin" in opt:
            r = np.maximum(r, knee_r * opt["rmin"])
        ring = [np.array((max(0.0016, c[0] + dirs[k, 0] * r[k]), c[1] + dirs[k, 1] * r[k], z)) for k in range(len(r))]
        for k, push in opt.get("pull", {}).items():
            ring[k] = ring[k] + np.array((dirs[k, 0], dirs[k, 1], 0)) * push
        half.append((ring, opt))
    ends = {}
    for sgn in (1, -1):
        prev = start[sgn]
        for ring, opt in half:
            now = mesh.add([p * np.array((sgn, 1, 1)) for p in ring])
            mesh.bridge(prev, now, opt.get("mat", mat), "legs")
            if opt.get("sharp"):
                mesh.loop(now)
            prev = now
        mesh.loop(prev)
        ends[sgn] = prev
    mesh.loop(start[1][10:] + [start[1][0]], closed=False)
    return dict(rings=rings, ends=ends, trunk=trunk, knee_r=knee_r, centre_at=centre_at)
