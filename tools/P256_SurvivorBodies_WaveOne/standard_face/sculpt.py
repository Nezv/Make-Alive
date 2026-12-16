"""The standard male face (S029): every number. Moves the vertices of Blender Studio's realistic male
toward Nez's reference (library/references/ref_face_male.jpg). Plain numpy; topology is never changed.
Axes as in Blender: x right, y back (the face looks to -y), z up, metres."""
import numpy as np

EYE = np.array([0.033, -0.122, 1.574])


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ramp(v, a, b):
    return smooth((v - a) / (b - a))


def band(v, a, b, c, d):
    """0 below a, 1 from b to c, 0 above d."""
    return ramp(v, a, b) * (1 - ramp(v, c, d))


EARS, LIPS = (4, 5), (8,)                                  # the base's sculpt face sets


class Head:
    def __init__(self, v, faces, sets, level):
        self.v = v.copy()
        q = np.array([f for f in faces if len(f) == 4], int).reshape(-1, 4)
        t = [f for f in faces if len(f) == 3]
        tri = [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
        if t:
            tri.append(np.array(t, int))
        self.tri = np.concatenate(tri)
        e = np.concatenate([self.tri[:, [0, 1]], self.tri[:, [1, 2]], self.tri[:, [2, 0]]])
        self.e = np.concatenate([e, e[:, ::-1]])
        self.deg = np.maximum(np.bincount(self.e[:, 0], minlength=len(v)), 1)
        # smoothing passes grow with density, so a blur covers the same few millimetres at any level
        self.passes = 2 ** (level * 2) if level else 1
        ear = np.zeros(len(v))
        for f, s in zip(faces, sets):
            if s in EARS:
                ear[list(f)] = 1.0
        self.ear = smooth(self.blur(ear, self.passes * 5) * 1.35)
        self.normals()

    def blur(self, a, n):
        for _ in range(n):
            i, j = self.e[:, 0], self.e[:, 1]
            if a.ndim == 1:
                s = np.bincount(i, a[j], len(a))
            else:
                s = np.stack([np.bincount(i, a[j, k], len(a)) for k in range(3)], 1)
            a = 0.5 * a + 0.5 * s / (self.deg if a.ndim == 1 else self.deg[:, None])
        return a

    def normals(self):
        p = self.v[self.tri]
        fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        n = np.zeros_like(self.v)
        for k in range(3):
            n += np.stack([np.bincount(self.tri[:, k], fn[:, c], len(n)) for c in range(3)], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        n = self.blur(n, self.passes * 3)                  # strokes follow the form, not every fold
        self.n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)

    def mirrored(self):
        m = self.v.copy()
        m[:, 0] = np.abs(m[:, 0])
        return m

    def side(self):
        # eases to 0 on the middle line so mirrored sideways moves never tear it
        return np.clip(self.v[:, 0] / 0.004, -1, 1)

    def front(self, x, z):
        """The face's surface point seen from the front at (x, z)."""
        m = self.mirrored()
        for r in (0.002, 0.004, 0.008, 0.016):
            near = np.where(((m[:, 0] - x) ** 2 + (m[:, 2] - z) ** 2 < r * r) & (m[:, 1] < -0.02))[0]
            if len(near):
                # eyeball sockets and mouth bag sit behind: take the front-most
                return m[near[np.argmin(m[near, 1])]].copy()
        raise ValueError((x, z))

    def grab(self, c, r, d):
        """Soft move of everything within r of c (and its mirror)."""
        w = smooth(1 - np.linalg.norm(self.mirrored() - c, axis=1) / r)
        off = np.outer(w, d)
        off[:, 0] *= self.side()
        self.v += off

    def puff(self, c, r, a):
        w = smooth(1 - np.linalg.norm(self.mirrored() - c, axis=1) / r)
        self.v += self.n * (w * a)[:, None]

    def stroke(self, pts, r, a, sharp=1.0, taper=True, reach=0.014):
        """A crease (a<0) or ridge (a>0) along a line drawn on the face from the front [(x, z), ...] or in 3D."""
        p = [self.front(*q) if len(q) == 2 else np.array(q, float) for q in pts]
        # a smooth curve through the points
        p = [p[0]] + p + [p[-1]]
        line = []
        for i in range(1, len(p) - 2):
            for t in np.linspace(0, 1, 24, endpoint=False):
                line.append(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t
                                   + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t
                                   + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t * t * t))
        line.append(p[-1])
        line = np.array(line)
        m = self.mirrored()
        near = np.where(np.all((m > line.min(0) - r - reach) & (m < line.max(0) + r + reach), axis=1))[0]
        d = np.full(len(near), 9.0)
        u = np.zeros(len(near))
        for i, s in enumerate(line):
            di = np.linalg.norm(m[near] - s, axis=1)
            u = np.where(di < d, i / (len(line) - 1), u)
            d = np.minimum(d, di)
        w = np.clip(1 - d / r, 0, 1) ** sharp
        if sharp <= 1.0:
            w = smooth(w)
        if taper:
            start = u if abs(line[0, 0]) > 0.001 else 1.0     # no notch where a line leaves the middle
            end = 1 - u if abs(line[-1, 0]) > 0.001 else 1.0
            w *= smooth(np.minimum(start, end) * 4 + 0.15)
        self.v[near] += self.n[near] * (w * a)[:, None]

    def plane(self, c, r, k):
        """Flatten the skin within r of c toward its own average plane: the sculptor's crisp planes."""
        m = self.mirrored()
        d = np.linalg.norm(m - c, axis=1)
        near = d < r
        nm = self.n[near].copy()
        pm = m[near]
        nm[:, 0] *= np.where(self.v[near, 0] < 0, -1, 1)
        w = smooth(1 - d[near] / r)
        nn = (nm * w[:, None]).sum(0)
        nn /= np.linalg.norm(nn)
        o = (pm * w[:, None]).sum(0) / w.sum()
        h = (pm - o) @ nn
        front = ramp(nm @ nn, 0.35, 0.8) * (1 - ramp(np.abs(h), 0.003, 0.008))
        move = -np.outer(h * smooth(w * 1.8) * k * front, nn)
        move[:, 0] *= self.side()[near]
        self.v[near] += move


def proportions(h):
    v = h.v
    x, y, z = v[:, 0].copy(), v[:, 1].copy(), v[:, 2].copy()
    face = 1 - ramp(y, -0.045, 0.005)            # the front of the head, not ears or nape
    side = np.abs(x)
    ear = h.ear

    # lower face narrower: the jaw runs in to a tall chin
    jaw = band(z, 1.425, 1.452, 1.515, 1.565) * (1 - ramp(y, -0.035, 0.02))
    v[:, 0] *= 1 - 0.13 * jaw * (1 - ear)
    chin = band(z, 1.425, 1.447, 1.462, 1.49) * (1 - ramp(y, -0.085, -0.04))
    v[:, 0] *= 1 + 0.07 * chin                    # but the chin itself stays broad and square
    # temples and skull a touch narrower
    v[:, 0] *= 1 - 0.035 * band(z, 1.56, 1.59, 1.65, 1.69) * (1 - ear)
    # chin and jaw longer
    drop = band(y, -0.2, -0.19, -0.075, -0.015) * (1 - ramp(z, 1.462, 1.497)) * ramp(z, 1.41, 1.448)
    v[:, 2] -= 0.012 * drop
    v[:, 1] -= 0.006 * drop
    # neck long and lean
    neck = band(z, 1.365, 1.40, 1.455, 1.50) * (1 - ramp(side, 0.075, 0.12))
    neck *= ramp(y, -0.09, -0.05) + (1 - ramp(z, 1.43, 1.45)) * (1 - ramp(y, -0.09, -0.05))
    v[:, 0] *= 1 - 0.19 * neck * (1 - ear)
    v[:, 1] = v[:, 1] - 0.07 * neck * (v[:, 1] - 0.0)
    # ears big, standing out: grown and swung about their front edge
    for sd in (1, -1):
        w = ear * (x * sd > 0)
        root = np.array([0.069 * sd, -0.048, 1.551])
        d = v - root
        big = d * np.array([1.08, 1.2, 1.22])
        a = np.radians(15) * sd
        c, sn = np.cos(a), np.sin(a)
        new = root + np.stack([big[:, 0] * c + big[:, 1] * sn, big[:, 1] * c - big[:, 0] * sn, big[:, 2]], 1)
        v += (new - v) * w[:, None]


def eyes(h):
    """Hooded, half shut: the lids turn about each eyeball, so they keep hugging it."""
    for s in (1, -1):
        c = EYE * np.array([s, 1, 1])
        d = h.v - c
        r = np.linalg.norm(d, axis=1)
        near = (1 - ramp(r, 0.0165, 0.027)) * (d[:, 1] < -0.003)
        lat = np.arctan2(d[:, 2], -d[:, 1])
        wide = 1 - ramp(np.abs(d[:, 0]), 0.010, 0.019)
        upper = ramp(lat, -0.02, 0.2) * (1 - ramp(lat, 0.55, 1.1))
        lower = ramp(-lat, 0.1, 0.3) * (1 - ramp(-lat, 0.55, 1.0))
        turn = near * wide * (-0.23 * upper + 0.06 * lower)
        ca, sa = np.cos(turn), np.sin(turn)
        fy, fz = -d[:, 1], d[:, 2]
        h.v[:, 1] = c[1] - (fy * ca - fz * sa)
        h.v[:, 2] = c[2] + (fy * sa + fz * ca)


def nose(h):
    v = h.v
    m = h.mirrored()
    w = band(m[:, 2], 1.515, 1.527, 1.56, 1.59) * (1 - ramp(m[:, 0], 0.017, 0.032)) * (1 - ramp(m[:, 1], -0.128, -0.11))
    v[:, 0] *= 1 - 0.09 * w                                          # narrower wings
    h.grab(h.front(0.0, 1.568), 0.022, (0, -0.0045, 0))               # a high straight bridge
    h.grab(h.front(0.0, 1.553), 0.022, (0, -0.0035, 0))
    h.grab(h.front(0.0, 1.537), 0.019, (0, -0.0050, -0.0035))
    h.grab(h.front(0.010, 1.534), 0.011, (0.0012, -0.0012, 0))          # the tip a little long
    h.normals()
    for z in (1.575, 1.56, 1.548):
        h.plane(h.front(0.009, z), 0.011, 0.5)                        # flat side planes
    h.plane(h.front(0.0, 1.556), 0.009, 0.6)
    h.normals()
    h.plane(h.front(0.0075, 1.536), 0.007, 0.6)
    h.plane(h.front(0.0, 1.536), 0.007, 0.45)
    h.normals()
    h.stroke([(0.012, 1.543), (0.019, 1.536), (0.018, 1.527)], 0.0045, -0.0018)  # round each wing


def mouth(h):
    m = h.mirrored()
    near = (1 - ramp(m[:, 1], -0.11, -0.085)) * band(m[:, 2], 1.468, 1.488, 1.51, 1.525)
    h.v[:, 0] *= 1 - 0.09 * near * (1 - ramp(m[:, 0], 0.03, 0.05))    # narrower
    h.v[:, 2] += 0.0045 * near * (1 - ramp(m[:, 0], 0.025, 0.045))    # and higher: long chin under it
    h.normals()
    c = h.front(0.026, 1.503)
    h.grab(c, 0.016, (0, 0.001, -0.0050))                             # corners down
    h.grab(h.front(0.0, 1.497), 0.014, (0, 0.0012, 0.0006))           # lower lip back a little
    h.normals()
    h.stroke([(0.0, 1.5125), (0.007, 1.516), (0.018, 1.5095), (0.027, 1.500)], 0.0034, 0.0013)   # lip edge
    h.stroke([(0.0, 1.486), (0.010, 1.487), (0.019, 1.491)], 0.0075, -0.0028)                    # under the lower lip
    h.stroke([(0.0025, 1.528), (0.005, 1.517)], 0.0035, 0.0011, taper=False)                     # philtrum


def brow(h):
    h.grab(h.front(0.010, 1.589), 0.022, (0, -0.0065, -0.0075))       # inner brow down: the stern look
    h.grab(h.front(0.030, 1.591), 0.024, (0, -0.0075, -0.0034))
    h.grab(h.front(0.050, 1.592), 0.022, (0.0015, -0.0042, 0.0022))   # outer end up
    h.normals()
    h.stroke([(0.006, 1.584), (0.022, 1.589), (0.040, 1.5935), (0.056, 1.588)], 0.0095, 0.0027, sharp=1.2)
    h.normals()
    h.stroke([(0.011, 1.5805), (0.024, 1.5855), (0.040, 1.588), (0.052, 1.582)], 0.0048, -0.0022)   # under the ridge
    h.stroke([(0.008, 1.585), (0.0065, 1.595), (0.0095, 1.609)], 0.0036, -0.0024, sharp=1.4)        # the frown
    h.stroke([(0.016, 1.592), (0.021, 1.603)], 0.003, -0.0009, sharp=1.4)
    h.stroke([(0.0, 1.579), (0.011, 1.5835)], 0.003, -0.0016, sharp=1.3, taper=False)               # root of the nose
    h.stroke([(0.0, 1.622), (0.022, 1.624), (0.042, 1.619)], 0.0045, -0.0009)
    h.puff(h.front(0.022, 1.607), 0.02, 0.0013)
    h.puff(h.front(0.0, 1.593), 0.01, 0.0008)


def cheeks(h):
    h.normals()
    h.puff(h.front(0.050, 1.553), 0.027, 0.0036)                      # high cheekbones
    h.puff(h.front(0.060, 1.556), 0.022, 0.002)
    h.normals()
    h.stroke([(0.061, 1.534), (0.050, 1.518), (0.042, 1.500)], 0.024, -0.0042, taper=True)          # the hollow
    h.normals()
    h.stroke([(0.060, 1.549), (0.047, 1.541), (0.035, 1.538)], 0.010, 0.0008)                       # bone's lower edge
    h.plane(h.front(0.046, 1.518), 0.019, 0.55)
    h.plane(h.front(0.045, 1.552), 0.017, 0.35)
    h.normals()
    h.stroke([(0.019, 1.536), (0.027, 1.524), (0.032, 1.512)], 0.008, -0.0012)                    # nose to mouth
    h.stroke([(0.016, 1.569), (0.027, 1.5615), (0.040, 1.5615), (0.050, 1.569)], 0.0038, -0.0016)   # under the eyes
    h.stroke([(0.018, 1.563), (0.028, 1.5565), (0.040, 1.556)], 0.0045, -0.0007)


def chin_jaw(h):
    h.normals()
    h.puff(h.front(0.008, 1.464), 0.022, 0.0016)                      # two bosses, a faint split between
    h.grab(h.front(0.0, 1.462), 0.028, (0, -0.0035, 0))
    h.normals()
    h.plane(h.front(0.0, 1.462), 0.017, 0.35)
    h.plane(h.front(0.027, 1.470), 0.017, 0.45)
    h.normals()
    # the jaw's edge, from under the ear to the chin
    h.stroke([(0.060, -0.012, 1.512), (0.054, -0.038, 1.487), (0.040, -0.068, 1.468), (0.022, -0.098, 1.453)],
             0.012, 0.0028, taper=True)
    h.grab(np.array([0.058, -0.022, 1.498]), 0.028, (0.0022, 0, -0.001))   # the jaw's corner
    h.normals()
    h.stroke([(0.052, -0.018, 1.486), (0.038, -0.045, 1.465), (0.022, -0.072, 1.450)], 0.014, -0.0030)


def neck(h):
    h.normals()
    h.stroke([(0.056, 0.012, 1.512), (0.044, -0.022, 1.468), (0.026, -0.045, 1.425), (0.012, -0.062, 1.388)],
             0.014, 0.0036)                                            # the two long neck muscles
    h.normals()
    h.stroke([(0.046, -0.002, 1.468), (0.030, -0.034, 1.428), (0.020, -0.048, 1.405)], 0.011, -0.0014)
    h.puff(np.array([0.0, -0.058, 1.437]), 0.014, 0.0025)             # Adam's apple
    h.stroke([(0.014, -0.072, 1.378), (0.055, -0.058, 1.385), (0.11, -0.026, 1.398)], 0.011, 0.0025)  # collarbones


STEPS = [proportions, eyes, nose, mouth, brow, cheeks, chin_jaw, neck]


def sculpt(v, faces, sets, level, steps=STEPS, floor=1.30):
    """The whole mesh's vertices at a multires level, sculpted. Only what is above `floor` moves."""
    part = (v[:, 2] > floor) & (np.abs(v[:, 0]) < 0.24)
    new = -np.ones(len(v), int)
    new[part] = np.arange(part.sum())
    keep = [i for i, f in enumerate(faces) if all(part[j] for j in f)]
    h = Head(v[part], [new[list(faces[i])] for i in keep], [sets[i] for i in keep], level)
    for step in steps:
        h.normals()
        step(h)
    out = v.copy()
    out[part] = h.v
    return out
