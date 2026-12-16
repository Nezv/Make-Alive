"""The standard female face (S029): every number. Moves the vertices of Blender Studio's realistic female
toward Nez's reference (library/references/ref_face_female.jpg), with the male's brushes (sculpt.py).
Axes as in Blender: x right, y back (the face looks to -y), z up, metres."""
import numpy as np

import sculpt as base
from sculpt import band, ramp, smooth

EYE = np.array([0.033, -0.121, 1.5344])
FLOOR = 1.26
# (this face's height, the male's) at neck, collar, chin, mouth, nose tip, eyes, brow, crown: for variants.py
AS_MALE = [(1.20, 1.24), (1.355, 1.385), (1.430, 1.450), (1.473, 1.505), (1.502, 1.535), (1.5344, 1.574),
           (1.552, 1.589), (1.65, 1.69)]
EYE_BIG = 1.09                                             # eyeballs and lids grown together (build.py scales the balls)


def proportions(h):
    v = h.v
    x, y, z = v[:, 0].copy(), v[:, 1].copy(), v[:, 2].copy()
    ear = h.ear
    # the jaw runs in to a small chin: a soft V
    jaw = band(z, 1.39, 1.422, 1.478, 1.525) * (1 - ramp(y, -0.035, 0.02))
    v[:, 0] *= 1 - 0.080 * jaw * (1 - ear)
    chin = band(z, 1.39, 1.41, 1.425, 1.45) * (1 - ramp(y, -0.085, -0.045))
    v[:, 0] *= 1 - 0.03 * chin
    # a high forehead
    v[:, 2] += 0.005 * ramp(z, 1.565, 1.625)
    # neck long and slender
    neck = band(z, 1.325, 1.36, 1.415, 1.465) * (1 - ramp(np.abs(x), 0.07, 0.11))
    neck *= ramp(y, -0.09, -0.05) + (1 - ramp(z, 1.39, 1.41)) * (1 - ramp(y, -0.09, -0.05))
    v[:, 0] *= 1 - 0.14 * neck * (1 - ear)
    v[:, 1] = v[:, 1] - 0.07 * neck * (v[:, 1] - 0.0)
    # ears a size up, standing out
    for sd in (1, -1):
        w = ear * (x * sd > 0)
        root = np.array([0.068 * sd, -0.052, 1.508])
        d = v - root
        big = d * np.array([1.05, 1.14, 1.16])
        a = np.radians(11) * sd
        c, sn = np.cos(a), np.sin(a)
        new = root + np.stack([big[:, 0] * c + big[:, 1] * sn, big[:, 1] * c - big[:, 0] * sn, big[:, 2]], 1)
        v += (new - v) * w[:, None]


def big_eyes(h):
    for s in (1, -1):
        c = EYE * np.array([s, 1, 1])
        d = h.v - c
        w = (1 - ramp(np.linalg.norm(d, axis=1), 0.019, 0.034)) * (h.v[:, 0] * s > 0)
        h.v += d * (w * (EYE_BIG - 1))[:, None]


def eyes(h):
    """Heavy lids, nearly shut: they turn about each eyeball, so they keep hugging it. The outer corner lifts."""
    for s in (1, -1):
        c = EYE * np.array([s, 1, 1])
        d = h.v - c
        r = np.linalg.norm(d, axis=1)
        near = (1 - ramp(r, 0.0165, 0.027)) * (d[:, 1] < -0.003)
        lat = np.arctan2(d[:, 2], -d[:, 1])
        wide = 1 - ramp(np.abs(d[:, 0]), 0.009, 0.019)
        upper = ramp(lat, -0.04, 0.20) * (1 - ramp(lat, 0.58, 1.1))
        lower = ramp(-lat, 0.08, 0.3) * (1 - ramp(-lat, 0.55, 1.0))
        turn = near * wide * (-0.31 * upper + 0.085 * lower)
        ca, sa = np.cos(turn), np.sin(turn)
        fy, fz = -d[:, 1], d[:, 2]
        h.v[:, 1] = c[1] - (fy * ca - fz * sa)
        h.v[:, 2] = c[2] + (fy * sa + fz * ca)
    h.normals()
    h.grab(np.array([0.048, -0.115, 1.534]), 0.014, (0.0026, 0, 0.0004))       # outer corner out, level
    h.normals()
    # the upper lid's edge, thick, running past the corner into a flick: the lash line
    h.stroke([(0.0195, -0.119, 1.5335), (0.027, -0.1275, 1.5352), (0.035, -0.1285, 1.5357),
              (0.043, -0.123, 1.536), (0.050, -0.115, 1.5378), (0.057, -0.106, 1.541)], 0.0034, 0.0017, sharp=1.2)
    h.normals()
    h.stroke([(0.019, 1.543), (0.030, 1.5465), (0.042, 1.546), (0.050, 1.542)], 0.0045, -0.0007)   # the lid's fold


def nose(h):
    v = h.v
    m = h.mirrored()
    w = band(m[:, 2], 1.48, 1.49, 1.522, 1.552) * (1 - ramp(m[:, 0], 0.017, 0.032)) * (1 - ramp(m[:, 1], -0.128, -0.11))
    v[:, 0] *= 1 - 0.15 * w                                            # narrow
    h.grab(np.array([0.0, -0.164, 1.496]), 0.024, (0, 0.0038, 0.0030))   # short and turned up
    h.normals()
    h.grab(h.front(0.0, 1.499), 0.011, (0, -0.0024, 0.0002))             # a round button at the tip
    h.normals()
    h.puff(h.front(0.0, 1.499), 0.0100, 0.0015)
    h.grab(h.front(0.0, 1.519), 0.016, (0, 0.0016, 0))                   # a slight dip in the bridge
    h.grab(h.front(0.0, 1.534), 0.018, (0, -0.0022, 0))
    h.normals()
    h.plane(h.front(0.008, 1.524), 0.010, 0.4)
    h.normals()
    h.stroke([(0.010, 1.505), (0.017, 1.499), (0.016, 1.491)], 0.0042, -0.0016)     # round each wing
    h.stroke([(0.0055, 1.504), (0.0085, 1.497), (0.007, 1.491)], 0.0035, -0.0007)   # the tip apart from the wings


def mouth(h):
    m = h.mirrored()
    near = (1 - ramp(m[:, 1], -0.11, -0.085)) * band(m[:, 2], 1.432, 1.450, 1.476, 1.490)
    h.v[:, 0] *= 1 - 0.11 * near * (1 - ramp(m[:, 0], 0.028, 0.048))     # small
    h.v[:, 2] += 0.0025 * near * (1 - ramp(m[:, 0], 0.022, 0.042))
    h.normals()
    h.grab(h.front(0.0215, 1.470), 0.012, (0, 0.0006, -0.0022))          # corners down: the pout
    h.grab(h.front(0.007, 1.4765), 0.0095, (0, -0.0008, 0.0013))         # full upper lip, two peaks
    h.grab(h.front(0.0, 1.472), 0.008, (0, -0.0002, -0.0004))
    h.grab(h.front(0.0, 1.462), 0.013, (0, -0.0006, -0.0009))            # full lower lip
    h.normals()
    h.stroke([(0.0, 1.4778), (0.007, 1.4812), (0.015, 1.4765), (0.021, 1.4708)], 0.0028, 0.0009)   # lip edge
    h.stroke([(0.0, 1.4505), (0.009, 1.4515), (0.017, 1.4555)], 0.0080, -0.0008)                    # under the lower lip
    h.stroke([(0.0025, 1.490), (0.0048, 1.481)], 0.0033, 0.0009, taper=False)                       # philtrum
    h.puff(h.front(0.025, 1.4695), 0.006, -0.0005)                                                   # corner dimple


def brow(h):
    h.grab(h.front(0.012, 1.551), 0.020, (0, -0.0016, -0.0030))          # inner brow low
    h.grab(h.front(0.034, 1.555), 0.022, (0, -0.0022, -0.0004))
    h.grab(h.front(0.052, 1.556), 0.020, (0.001, -0.0012, 0.0028))       # outer end up: level, unbothered
    h.normals()
    # a flat straight band where the brows sit
    h.stroke([(0.009, 1.549), (0.025, 1.5548), (0.042, 1.5605), (0.056, 1.5575)], 0.0075, 0.0014, sharp=1.1)
    h.normals()
    h.stroke([(0.013, 1.5445), (0.027, 1.5495), (0.043, 1.5535), (0.053, 1.5505)], 0.0040, -0.0004)


def cheeks(h):
    h.normals()
    h.puff(h.front(0.047, 1.513), 0.028, 0.0018)                         # high soft cheekbones
    h.puff(h.front(0.034, 1.495), 0.026, 0.0009)                         # young, full under them


def chin_jaw(h):
    h.normals()
    h.grab(h.front(0.0, 1.430), 0.022, (0, -0.0030, 0))                  # a small round chin, forward
    h.puff(h.front(0.0, 1.431), 0.015, 0.0012)
    h.normals()
    h.stroke([(0.052, -0.026, 1.472), (0.048, -0.045, 1.452), (0.036, -0.073, 1.434), (0.020, -0.100, 1.420)],
             0.011, 0.0011, taper=True)                                   # a clean jaw edge
    h.normals()
    h.stroke([(0.046, -0.028, 1.452), (0.034, -0.050, 1.432), (0.020, -0.074, 1.417)], 0.013, -0.0016)


def neck(h):
    h.normals()
    h.stroke([(0.050, 0.006, 1.478), (0.038, -0.024, 1.432), (0.022, -0.045, 1.392), (0.010, -0.060, 1.358)],
             0.014, 0.0020)                                               # the two long neck muscles, faint
    h.normals()
    h.stroke([(0.012, -0.070, 1.348), (0.048, -0.058, 1.355), (0.10, -0.028, 1.368)], 0.011, 0.0018)  # collarbones


def compact(h):
    """Last, over everything: a young face's short lower half (the neck gains what the face gives up)."""
    v = h.v
    z = v[:, 2].copy()
    w = (1 - ramp(v[:, 1], -0.048, 0.012)) * (1 - h.ear)
    lift = np.clip(1.522 - z, 0, 0.102) * 0.105 * ramp(z, 1.345, 1.418)
    v[:, 2] += lift * w


def smooth_skin(h):
    """The reference's porcelain finish: the realistic base's small bumps pressed out of cheeks and forehead."""
    v = h.v
    m = h.mirrored()
    w = band(m[:, 2], 1.44, 1.46, 1.64, 1.66) * ramp(m[:, 0], 0.018, 0.034) * (1 - ramp(m[:, 1], -0.06, -0.03))
    w *= (1 - h.ear) * smooth((np.linalg.norm(m - EYE, axis=1) - 0.022) / 0.01)
    h.v += (h.blur(v.copy(), 40) - v) * (w * 0.8)[:, None]


STEPS = [proportions, smooth_skin, eyes, nose, mouth, brow, cheeks, chin_jaw, neck, big_eyes, compact]


def sculpt(v, faces, sets, level):
    return base.sculpt(v, faces, sets, level, STEPS, FLOOR)
