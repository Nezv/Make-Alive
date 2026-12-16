"""The shell's variance axes: each is a shape key on the cage (-1 .. 1). Plain numpy over the cage's vertices."""
import numpy as np
from sculpt import band, ramp, smooth

NAMES = ["face_wide", "jaw_wide", "chin_long", "nose_big", "nose_hook", "brow_heavy", "cheeks_full",
         "lips_full", "mouth_wide", "ears_big", "neck_thick"]
# wave two (S061): every axis reaches further, the broad ones less so, or the jaw and cheeks go lumpy
GAIN = {"face_wide": 1.3, "jaw_wide": 1.1, "chin_long": 1.3, "nose_big": 1.6, "nose_hook": 1.5, "brow_heavy": 1.3,
        "cheeks_full": 1.15, "lips_full": 1.6, "mouth_wide": 1.5, "ears_big": 1.1, "neck_thick": 1.3}

# each sex's own heights, for the axes below (metres, on the sculpted face)
MARKS = {
    "male": {"eye": (0.033, -0.122, 1.574), "brow": 1.589, "corner": (0.025, -0.131, 1.503),
             "tip": (0.0, -0.158, 1.535), "bone": (0.055, -0.100, 1.553), "chin": (0.0, -0.138, 1.455)},
    "female": {"eye": (0.033, -0.121, 1.5344), "brow": 1.554, "corner": (0.021, -0.135, 1.473),
               "tip": (0.0, -0.161, 1.502), "bone": (0.052, -0.105, 1.514), "chin": (0.0, -0.138, 1.434)},
}
EYE_GROW, EYE_APART = 0.17, 0.0042                          # build.py moves the eyeballs by the same


def offsets(v, ear):
    """{name: (n, 3) offsets at value 1}. v: sculpted cage positions, ear: 0..1 per vertex."""
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    m = v.copy()
    m[:, 0] = np.abs(x)
    side = np.clip(x / 0.004, -1, 1)
    front = 1 - ramp(y, -0.045, 0.005)
    skin = 1 - ear

    def blob(c, r):
        return smooth(1 - np.linalg.norm(m - c, axis=1) / r)

    def move(w, d):
        o = np.outer(w, d)
        o[:, 0] *= side
        return o

    def scale_x(w, k):
        o = np.zeros_like(v)
        o[:, 0] = x * w * k
        return o

    out = {}
    still = 1 - blob(np.array([0.033, -0.122, 1.574]), 0.036)          # the eyeballs don't move: nor do their lids
    out["face_wide"] = scale_x(band(z, 1.43, 1.47, 1.62, 1.68) * (1 - ramp(y, 0.0, 0.05)) * skin * still, 0.09)
    out["face_wide"][:, 0] += ear * side * 0.004                        # the ears ride out with the skull
    out["jaw_wide"] = scale_x(band(z, 1.43, 1.455, 1.50, 1.545) * (1 - ramp(y, -0.02, 0.02)) * skin, 0.15)
    out["chin_long"] = move(front * (1 - ramp(z, 1.46, 1.492)) * ramp(z, 1.40, 1.44) * (1 - ramp(y, -0.075, -0.02)),
                            (0, -0.002, -0.009))
    tip = np.array([0.0, -0.157, 1.535])
    nose = blob(tip, 0.034)
    out["nose_big"] = (v - np.array([0.0, -0.128, 1.548])) * (nose * 0.30)[:, None]
    out["nose_hook"] = move(blob(np.array([0.0, -0.148, 1.553]), 0.020), (0, -0.0085, 0)) \
        + move(blob(tip, 0.018), (0, 0.0015, -0.0068))
    out["brow_heavy"] = move(blob(np.array([0.022, -0.142, 1.587]), 0.030), (0, -0.005, -0.0028))
    cheek = blob(np.array([0.045, -0.095, 1.515]), 0.038)
    out["cheeks_full"] = move(cheek, (0.0045, -0.0045, 0))
    lip = blob(np.array([0.0, -0.140, 1.505]), 0.030) * band(z, 1.485, 1.497, 1.513, 1.524)
    out["lips_full"] = move(lip, (0, -0.0045, 0))
    out["lips_full"][:, 2] += lip * (z - 1.506) * 0.55
    out["mouth_wide"] = scale_x(blob(np.array([0.0, -0.135, 1.504]), 0.050), 0.20)
    out["ears_big"] = (v - np.stack([0.069 * np.sign(x), np.full_like(x, -0.048), np.full_like(x, 1.551)], 1)) \
        * (ear * 0.18)[:, None]
    neck = band(z, 1.38, 1.42, 1.455, 1.50) * ramp(y, -0.09, -0.05) * (1 - ramp(np.abs(x), 0.075, 0.12)) * skin
    out["neck_thick"] = np.stack([x * neck * 0.17, (y - 0.0) * neck * 0.12, np.zeros_like(x)], 1)
    return {name: off * GAIN[name] for name, off in out.items()}


def features(v, ear, sex):
    """The eyes', brows', nose's and mouth's own axes, on the face's real (not male-frame) coordinates."""
    k = MARKS[sex]
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    m = v.copy()
    m[:, 0] = np.abs(x)
    side = np.clip(x / 0.004, -1, 1)
    sign = np.where(x < 0, -1.0, 1.0)
    eye = np.array(k["eye"])
    d = v - np.stack([eye[0] * sign, np.full_like(x, eye[1]), np.full_like(x, eye[2])], 1)
    r = np.linalg.norm(d, axis=1)

    def blob(c, rad):
        return smooth(1 - np.linalg.norm(m - np.array(c), axis=1) / rad)

    def move(w, off):
        o = np.outer(w, off)
        o[:, 0] *= side
        return o

    def turned(angle, a, b):
        """d turned by angle in the plane of axes (a, b), as an offset."""
        o = np.zeros_like(v)
        ca, sa = np.cos(angle), np.sin(angle)
        o[:, a] = d[:, a] * ca - d[:, b] * sa - d[:, a]
        o[:, b] = d[:, a] * sa + d[:, b] * ca - d[:, b]
        return o

    out = {}
    # lids turn about the eyeball: +1 wide open, -1 heavy
    near = (1 - ramp(r, 0.0165, 0.028)) * (d[:, 1] < -0.003)
    lat = np.arctan2(d[:, 2], -d[:, 1])
    wide = 1 - ramp(np.abs(d[:, 0]), 0.009, 0.019)
    upper = ramp(lat, -0.04, 0.20) * (1 - ramp(lat, 0.58, 1.1))
    lower = ramp(-lat, 0.08, 0.3) * (1 - ramp(-lat, 0.55, 1.0))
    a = near * wide * (0.17 * upper - 0.07 * lower)        # positive lifts the front toward +z
    o = np.zeros_like(v)
    fy, fz = -d[:, 1], d[:, 2]
    o[:, 1] = -(fy * np.cos(a) - fz * np.sin(a)) - d[:, 1]
    o[:, 2] = fy * np.sin(a) + fz * np.cos(a) - d[:, 2]
    out["eyes_open"] = o
    socket = 1 - ramp(r, 0.019, 0.034)
    out["eyes_size"] = d * (socket * EYE_GROW)[:, None]
    around = 1 - ramp(r, 0.018, 0.040)
    out["eyes_apart"] = move(around, (EYE_APART, 0, 0))
    out["eyes_tilt"] = turned((1 - ramp(r, 0.018, 0.034)) * np.radians(12) * sign, 0, 2)
    brow = k["brow"]
    forehead = eye[1] - 0.018
    out["brow_height"] = move(blob((0.030, forehead, brow), 0.034), (0, 0, 0.0060))
    out["brow_arch"] = move(blob((0.036, forehead, brow + 0.002), 0.022), (0, -0.001, 0.0058)) \
        + move(blob((0.010, forehead, brow - 0.002), 0.016), (0, 0, -0.002))
    out["mouth_corners"] = move(blob(k["corner"], 0.017), (0, 0, 0.0052))
    tip = np.array(k["tip"])
    nose = blob(tip + np.array([0.0, 0.014, 0.008]), 0.034)
    out["nose_wide"] = np.stack([x * nose * 0.42, np.zeros_like(x), np.zeros_like(x)], 1)
    out["nose_up"] = move(blob(tip, 0.022), (0, 0.0034, 0.0075))
    out["cheekbones"] = move(blob(k["bone"], 0.030), (0.0065, -0.0042, 0.0007))
    chin = blob(k["chin"], 0.032)
    out["chin_wide"] = np.stack([x * chin * 0.48, np.zeros_like(x), np.zeros_like(x)], 1)
    out["forehead_high"] = np.zeros_like(v)
    out["forehead_high"][:, 2] = 0.015 * ramp(z, brow + 0.012, brow + 0.075) * (1 - ear)
    return out
