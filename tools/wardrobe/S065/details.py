"""Small separate lofts laid on a finished shell (S065): patches, collars, hoods, cords."""
import numpy as np

UP = np.array((0.0, 0, 1))


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def torso_at(skin, trunk, theta, z):
    """The cloth's surface at an angle and height of the trunk."""
    a = np.radians(theta)
    yc = trunk.centre(round(float(z), 4))
    return skin.out((0.0, yc, z), (np.sin(a), -np.cos(a), 0.0))


def torso_patch(mesh, skin, trunk, rows, lift, mat, sunk=0.0008, sides=(1, -1), crease=()):
    """rows: (z, [angles]) top to bottom, same count each. lift: number or f(row, col)."""
    for sgn in sides:
        top, under = [], []
        for r, (z, angles) in enumerate(rows):
            line, low = [], []
            for c, theta in enumerate(angles):
                p, n = torso_at(skin, trunk, theta, z)
                h = lift(r, c) if callable(lift) else lift
                m = np.array((sgn, 1, 1))
                line.append((p + n * h) * m)
                low.append((p + n * sunk) * m)
            top.append(line)
            under.append(low)
        ids = mesh.slab(top, under, mat)
        for c in crease:
            for r in range(len(ids) - 1):
                mesh.edge(ids[r][c], ids[r + 1][c])


def leg_patch(mesh, skin, centre_at, rows, lift, mat, sides=(1, -1), sunk=0.0008):
    for sgn in sides:
        top, under = [], []
        for r, (z, angles) in enumerate(rows):
            c0 = centre_at(z)[0]
            line, low = [], []
            for c, theta in enumerate(angles):
                a = np.radians(theta)
                p, n = skin.out((max(c0[0], 0.02), c0[1], z), (np.sin(a), -np.cos(a), 0.0))
                h = lift(r, c) if callable(lift) else lift
                m = np.array((sgn, 1, 1))
                line.append((p + n * h) * m)
                low.append((p + n * sunk) * m)
            top.append(line)
            under.append(low)
        mesh.slab(top, under, mat)


def flap(mesh, skin, path, ways, widths, mat, lift=(0.005, 0.011, 0.006), sides=(1, -1)):
    """A lapel or turned-down collar: from points along an edge, `widths` far in `ways`, lying on the cloth."""
    for sgn in sides:
        m = np.array((sgn, 1, 1))
        top, under = [], []
        for p, way, w in zip(path, ways, widths):
            line, low = [], []
            for k, f in enumerate((0.0, 0.55, 1.0)):
                if k == 0:
                    q, n = p, skin.near(p)[1]
                    if n @ (p - np.array((0, 0.0, p[2]))) < 0:
                        n = -n
                else:
                    q, n = skin.near(p + unit(way) * w * f)
                    if n @ (q - np.array((0, 0.01, q[2] - 0.03))) < 0:
                        n = -n
                    q = q * 0.8 + (p + unit(way) * w * f) * 0.2
                line.append((q + n * lift[k]) * m)
                low.append((q - n * 0.0005) * m)
            top.append(line)
            under.append(low)
        ids = mesh.slab(top, under, mat)
        for r in range(len(ids) - 1):
            mesh.edge(ids[r][1], ids[r + 1][1])


def hood_down(mesh, skin, trunk, rows, mat):
    """The hood lying on the back. rows: (z, half width, bulge) from the neck down."""
    top, under = [], []
    for z, w, bulge in rows:
        line, low = [], []
        for u, k in ((-1, 0.25), (-0.6, 0.82), (0, 0.74), (0.6, 0.82), (1, 0.25)):
            x = u * w
            yc = trunk.centre(round(float(min(z, trunk.body.z(4.4))), 4))
            p, n = skin.out((x, yc, z), (x * 1.5, 1.0, 0.0))
            line.append(p + np.array((x * 0.08, bulge * k + 0.002, 0)))
            low.append(p + np.array((0, 0.001, 0)))
        top.append(line)
        under.append(low)
    ids = mesh.slab(top, under, mat)
    for r in range(len(ids) - 1):
        mesh.edge(ids[r][2], ids[r + 1][2])


def cord(mesh, skin, trunk, theta, z_from, z_to, mat, sgn=1, off=0.006, knot=True, steps=5):
    """A drawstring down the front, lying on the cloth and then hanging free."""
    path, last = [], None
    for z in np.linspace(z_from, z_to, steps):
        p, n = torso_at(skin, trunk, theta, z)
        q = p + n * off
        if last is not None and abs(p[2] - z) > 0.006:  # past the hem it hangs straight down
            q = np.array((last[0], last[1], z))
        if last is not None:
            q[1] = min(q[1], last[1] + 0.008)
        last = q
        path.append(q * np.array((sgn, 1, 1)))
    mesh.tube(path, 0.0026, mat, sides=3)
    if knot:
        end = path[-1]
        mesh.tube([end + UP * 0.002, end - UP * 0.012], [0.0068, 0.0055], mat, sides=5)


def band(mesh, ring, height, flare, mat, closed=True, centre=None, part="trunk"):
    """A standing band (collar, waistband lip) from an edge ring: `height` up, `flare` outward (negative: inward)."""
    pts = [mesh.v[i] for i in ring]
    c = np.mean(pts, axis=0) if centre is None else centre
    up = []
    for p in pts:
        d = (p - c) * np.array((1, 1, 0))
        up.append(p + unit(d) * flare + UP * height)
    ids = mesh.add(up)
    mesh.bridge(ring, ids, mat, part, closed=closed)
    mesh.loop(ring, closed)
    return ids
