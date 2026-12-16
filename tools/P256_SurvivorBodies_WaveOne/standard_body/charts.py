"""The muscle borders of Nez's references, drawn flat like a muscle chart (front and back) and pressed
onto the base mesh by base_shape.py. Metres: x from the middle to the character's left, z up.

A form rises from its outline over each edge's own width (narrow: a crisp edge, wide: it thins away into
the body) up to its height; a line raises (+) or cuts (-) along a path.
"""
import numpy as np


def curve(points, per=5, closed=True):
    """A smooth curve through the points (Catmull-Rom; every column alike)."""
    p = np.asarray(points, float)
    n = len(p)
    out = []
    for i in range(n if closed else n - 1):
        p0 = p[(i - 1) % n] if closed or i > 0 else p[i]
        p1, p2 = p[i], p[(i + 1) % n]
        p3 = p[(i + 2) % n] if closed or i + 2 < n else p[i + 1]
        for k in range(per):
            t = k / per
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(p[-1])
    return np.array(out)


class Relief:
    """Forms drawn flat on the front (or the back) like a muscle chart, raised out of the surface as it
    is so far: a form rises from its outline over each edge's own width (narrow: a crisp edge, wide: it
    thins away into the body) up to its height; a line raises (+) or cuts (-) along a path. It is the
    same surface, so nothing can float, leave a gap or end in a wall."""

    CRISP = 0.012    # an outline edge rising over less than this is kept sharp

    def __init__(self, behind=False, step=0.001):
        self.behind, self.step = behind, step
        self.layers = []
        self.table = None

    def form(self, outline, height, mirrored=False, dome=None):
        """outline: (x, z, rise width) going round. mirrored: the form crosses the middle: give its left
        half from the middle back to the middle. dome: (x, z, reach x, reach z, how much it thins)."""
        pts = list(outline)
        if mirrored:
            pts += [(-x, z, w) for x, z, w in reversed(pts) if x > 0]
        smooth = curve(pts)
        smooth[:, 2] = np.maximum(smooth[:, 2], 0.002)
        self.layers.append(("form", smooth, height, dome))

    def line(self, path):
        """path: (x, z, height, half width): a ridge (height > 0) or a groove (< 0) along it."""
        self.layers.append(("line", curve(path, closed=False), None, None))

    def spot(self, x, z, height, radius):
        """A round dimple (< 0) or bump."""
        self.line([(x, z - 0.0005, height, radius), (x, z + 0.0005, height, radius)])

    def build(self):
        from scipy.ndimage import gaussian_filter

        every = np.concatenate([layer[1][:, :2] for layer in self.layers])
        self.x0, self.z0 = -0.04, every[:, 1].min() - 0.04
        x1, z1 = every[:, 0].max() + 0.04, every[:, 1].max() + 0.04
        xs = np.arange(self.x0, x1, self.step)
        zs = np.arange(self.z0, z1, self.step)
        gx, gz = np.meshgrid(xs, zs, indexing="ij")
        total = np.zeros_like(gx)
        raised = np.zeros_like(gx)          # raised forms overlap as muscles do: the higher one shows
        for kind, p, height, dome in self.layers:
            count = len(p) if kind == "form" else len(p) - 1
            best = np.full(gx.shape, np.inf)
            value = np.ones(gx.shape) if kind == "form" else np.zeros(gx.shape)
            inside = np.zeros(gx.shape, bool)
            for i in range(count):
                a, b = p[i], p[(i + 1) % len(p)]
                ex, ez = b[0] - a[0], b[1] - a[1]
                t = np.clip(((gx - a[0]) * ex + (gz - a[1]) * ez) / (ex * ex + ez * ez + 1e-12), 0, 1)
                d = np.hypot(gx - a[0] - ex * t, gz - a[1] - ez * t)
                if kind == "form":
                    width = a[2] + (b[2] - a[2]) * t
                    np.minimum(value, 1 - (1 - np.clip(d / width, 0, 1)) ** 2, out=value)
                    crosses = (a[1] > gz) != (b[1] > gz)
                    slope = ex / (ez if abs(ez) > 1e-9 else 1e-9)
                    inside ^= crosses & (gx < a[0] + (gz - a[1]) * slope)
                else:
                    closer = d < best
                    best[closer] = d[closer]
                    h = a[2] + (b[2] - a[2]) * t
                    w = a[3] + (b[3] - a[3]) * t
                    value[closer] = (h * np.exp(-(d / np.maximum(w, 1e-4)) ** 2))[closer]
            if kind == "form":
                value = height * value * inside
                if dome:
                    x, z, rx, rz, thin = dome
                    value *= 1 - thin * np.clip(((np.abs(gx) - x) / rx) ** 2 + ((gz - z) / rz) ** 2, 0, 1)
                if height > 0:
                    np.maximum(raised, value, out=raised)
                    continue
            total += value
        self.table = gaussian_filter(raised + total, 0.0018 / self.step).astype(np.float32)
        front = (-0.24, -0.012) if not self.behind else (0.0, 0.2)
        self.lo = np.array((0.0, front[0], self.z0))
        self.hi = np.array((x1, front[1], z1))

    def facing(self, y):
        """1 on the side the chart is drawn on, fading out round the flank."""
        t = np.clip(((y - 0.0) if self.behind else (-0.012 - y)) / 0.034, 0, 1)
        return t * t * (3 - 2 * t)

    def __call__(self, x, y, z):
        from scipy.ndimage import map_coordinates

        if self.table is None:
            self.build()
        shape = np.shape(x)
        at = np.stack([(np.ravel(x) - self.x0) / self.step, (np.ravel(z) - self.z0) / self.step])
        v = map_coordinates(self.table, at, order=1, mode="nearest").reshape(shape)
        return v * self.facing(y)


ARCH = [(0.000, 1.263), (0.030, 1.267), (0.062, 1.254), (0.084, 1.235), (0.095, 1.214), (0.119, 1.200),
        (0.150, 1.192)]


def front_chart():
    c = Relief()
    # pectoral: from the clavicle and the breastbone, thickest low and out, thinning up and in; its lower
    # edge a crisp fold that climbs into the armpit
    c.form([(0.006, 1.465, 0.030), (0.050, 1.473, 0.034), (0.092, 1.471, 0.034), (0.126, 1.457, 0.028),
            (0.153, 1.434, 0.020), (0.176, 1.402, 0.020), (0.188, 1.377, 0.022), (0.170, 1.359, 0.012),
            (0.141, 1.329, 0.011), (0.108, 1.309, 0.011), (0.074, 1.301, 0.011), (0.036, 1.307, 0.011),
            (0.011, 1.322, 0.013), (0.005, 1.348, 0.032), (0.005, 1.400, 0.036), (0.005, 1.440, 0.034)],
           0.036, dome=(0.092, 1.340, 0.140, 0.135, 0.45))
    # the rib cage under it, ending in the arch
    c.form([(0.000, 1.338, 0.030), (0.060, 1.343, 0.030), (0.122, 1.345, 0.030), (0.160, 1.316, 0.050),
            (0.178, 1.250, 0.055), (0.178, 1.196, 0.050)]
           + [(x, z, 0.009 if x < 0.1 else 0.024) for x, z in reversed(ARCH)], 0.019, mirrored=True)
    c.line([(x, z - 0.012, d, 0.008) for (x, z), d in zip(ARCH, (-0.003, -0.005, -0.006, -0.006, -0.005,
                                                                     -0.003, 0.000))])
    # rectus abdominis above the navel: two columns from under the arch, the middle line between
    c.form([(0.002, 1.264, 0.022), (0.040, 1.264, 0.024), (0.068, 1.238, 0.028), (0.077, 1.203, 0.030),
            (0.068, 1.158, 0.024), (0.048, 1.137, 0.012), (0.022, 1.138, 0.012), (0.002, 1.143, 0.010),
            (0.002, 1.200, 0.006)], 0.0135, dome=(0.030, 1.192, 0.065, 0.085, 0.30))
    c.line([(0.0, 1.340, -0.002, 0.0045), (0.0, 1.292, -0.0035, 0.0045), (0.0, 1.250, -0.003, 0.004),
            (0.0, 1.200, -0.0045, 0.004), (0.0, 1.142, -0.003, 0.0045)])
    c.spot(0.0, 1.126, -0.010, 0.0085)
    # below the navel the same muscle: one rounded belly, flowing up round the navel, bounded below by a
    # U and a second fold
    c.form([(0.000, 1.126, 0.034), (0.030, 1.128, 0.032), (0.053, 1.114, 0.024), (0.064, 1.089, 0.018),
            (0.063, 1.063, 0.014), (0.052, 1.043, 0.011), (0.031, 1.031, 0.011), (0.000, 1.028, 0.011)],
           0.0195, mirrored=True, dome=(0.0, 1.082, 0.090, 0.070, 0.30))
    c.line([(0.076, 1.080, 0.000, 0.008), (0.064, 1.036, -0.005, 0.0075), (0.037, 1.015, -0.006, 0.0075),
            (0.000, 1.008, -0.006, 0.0075)])
    c.line([(0.096, 1.062, 0.000, 0.009), (0.078, 1.021, 0.006, 0.009), (0.046, 0.995, 0.007, 0.009),
            (0.000, 0.986, 0.007, 0.009)])
    # the pubic mound, tapering between the thighs
    c.form([(0.000, 0.979, 0.018), (0.030, 0.977, 0.020), (0.054, 0.969, 0.030), (0.047, 0.942, 0.030),
            (0.029, 0.915, 0.026), (0.013, 0.898, 0.022), (0.000, 0.893, 0.022)], 0.015, mirrored=True,
           dome=(0.0, 0.945, 0.075, 0.075, 0.30))
    # the rectus's outer edge, from the arch to the pubis
    c.line([(0.087, 1.217, 0.000, 0.010), (0.079, 1.188, -0.0045, 0.010), (0.073, 1.150, -0.004, 0.010),
            (0.082, 1.110, -0.004, 0.012), (0.084, 1.070, -0.003, 0.012), (0.064, 0.995, -0.002, 0.010)])
    # the groin: the ligament from the hip bone down to the pubis, the thigh rising just below it
    c.line([(0.142, 1.078, 0.000, 0.008), (0.120, 1.060, -0.006, 0.008), (0.085, 1.012, -0.008, 0.009),
            (0.052, 0.966, -0.008, 0.009), (0.025, 0.918, -0.006, 0.008), (0.012, 0.896, 0.000, 0.006)])
    c.line([(0.136, 1.047, 0.000, 0.011), (0.104, 1.004, 0.005, 0.011), (0.070, 0.956, 0.005, 0.011),
            (0.040, 0.910, 0.003, 0.009)])
    # external oblique: from the lower ribs, swelling above the hip bone
    c.form([(0.080, 1.215, 0.060), (0.126, 1.215, 0.065), (0.190, 1.185, 0.065), (0.190, 1.090, 0.040),
            (0.145, 1.062, 0.022), (0.119, 1.062, 0.028), (0.094, 1.084, 0.045), (0.080, 1.135, 0.045)],
           0.0055, dome=(0.126, 1.100, 0.070, 0.095, 0.55))
    # serratus: the teeth on the side of the ribs, running down and forward
    for x, z in ((0.139, 1.296), (0.131, 1.264)):
        c.line([(x - 0.026, z - 0.016, 0.000, 0.006), (x, z, 0.0032, 0.006), (x + 0.026, z + 0.022, 0.000, 0.006)])
    # the clavicle under the skin, and the hollow at the top of the breastbone
    c.line([(0.014, 1.481, 0.000, 0.006), (0.042, 1.479, 0.0055, 0.007), (0.092, 1.475, 0.0055, 0.007),
            (0.142, 1.477, 0.0045, 0.008), (0.188, 1.481, 0.001, 0.008)])
    c.spot(0.0, 1.487, -0.005, 0.015)
    return c


def back_chart():
    c = Relief(behind=True)
    # gluteus maximus: from the sacrum and hip bone, down and out to the thigh bone; its fold below
    c.form([(0.0015, 0.985, 0.024), (0.024, 1.020, 0.040), (0.058, 1.040, 0.044), (0.100, 1.028, 0.048),
            (0.136, 0.998, 0.052), (0.157, 0.958, 0.052), (0.163, 0.910, 0.050), (0.160, 0.868, 0.040),
            (0.142, 0.856, 0.030), (0.113, 0.863, 0.016), (0.072, 0.861, 0.012), (0.032, 0.867, 0.012),
            (0.008, 0.884, 0.016), (0.0015, 0.930, 0.022), (0.0015, 0.962, 0.024)], 0.0265,
           dome=(0.064, 0.920, 0.105, 0.105, 0.42))
    c.line([(0.010, 0.862, 0.000, 0.006), (0.046, 0.852, -0.0065, 0.0075), (0.092, 0.853, -0.0045, 0.009),
            (0.132, 0.862, 0.000, 0.009)])
    # the long muscles beside the spine, from under the shoulder blades into the sacrum
    c.form([(0.007, 1.250, 0.030), (0.040, 1.238, 0.034), (0.060, 1.165, 0.030), (0.054, 1.085, 0.028),
            (0.032, 1.032, 0.028), (0.012, 1.004, 0.024), (0.007, 1.080, 0.014), (0.007, 1.180, 0.014)],
           0.0115, dome=(0.030, 1.115, 0.055, 0.150, 0.45))
    c.line([(0.0, 0.990, -0.001, 0.005), (0.0, 0.955, -0.007, 0.0055), (0.0, 0.905, -0.008, 0.006),
            (0.0, 0.872, -0.006, 0.006)])
    # the flat sacrum above the cleft, the two dimples at its corners
    c.form([(0.000, 1.052, 0.016), (0.036, 1.050, 0.020), (0.020, 1.012, 0.022), (0.000, 0.978, 0.016)],
           -0.004, mirrored=True)
    c.spot(0.043, 1.047, -0.0055, 0.009)
    # gluteus medius: the fan above and outside, from the hip bone's rim
    c.form([(0.068, 1.051, 0.020), (0.118, 1.068, 0.028), (0.158, 1.046, 0.040), (0.175, 1.000, 0.040),
            (0.160, 0.967, 0.030), (0.130, 1.004, 0.026), (0.090, 1.028, 0.020)], 0.010)
    c.line([(0.052, 1.058, 0.000, 0.008), (0.108, 1.077, -0.0035, 0.008), (0.152, 1.058, 0.000, 0.008)])
    # latissimus: the wing from the armpit, sweeping down and in to the small of the back
    c.form([(0.150, 1.377, 0.020), (0.160, 1.330, 0.022), (0.140, 1.264, 0.032), (0.098, 1.192, 0.042),
            (0.052, 1.122, 0.052), (0.012, 1.092, 0.042), (0.012, 1.188, 0.032), (0.040, 1.268, 0.032),
            (0.080, 1.322, 0.028), (0.116, 1.368, 0.022)], 0.0115, dome=(0.122, 1.290, 0.095, 0.130, 0.45))
    # the trapezius's lower diamond, down to the middle of the back
    c.form([(0.000, 1.486, 0.020), (0.072, 1.458, 0.024), (0.112, 1.442, 0.022), (0.070, 1.400, 0.030),
            (0.032, 1.332, 0.030), (0.000, 1.262, 0.024)], 0.0085, mirrored=True)
    # the furrow of the spine
    c.line([(0.0, 1.440, -0.001, 0.006), (0.0, 1.330, -0.005, 0.0065), (0.0, 1.215, -0.0065, 0.0065),
            (0.0, 1.110, -0.0055, 0.0065), (0.0, 1.058, -0.001, 0.005)])
    # the shoulder blade's muscles, and the teres below them into the armpit
    c.form([(0.044, 1.418, 0.030), (0.096, 1.446, 0.028), (0.160, 1.432, 0.036), (0.172, 1.397, 0.036),
            (0.126, 1.355, 0.030), (0.074, 1.336, 0.034), (0.042, 1.372, 0.034)], 0.0108,
           dome=(0.112, 1.405, 0.085, 0.075, 0.30))
    c.form([(0.108, 1.350, 0.020), (0.150, 1.374, 0.026), (0.180, 1.364, 0.026), (0.166, 1.326, 0.024),
            (0.128, 1.328, 0.022)], 0.0080)
    c.line([(0.040, 1.430, 0.000, 0.007), (0.095, 1.447, 0.0045, 0.008), (0.165, 1.462, 0.001, 0.008)])
    return c
