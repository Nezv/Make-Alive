"""The shell's variance axes: each is a shape key on the cage (-1 .. 1). Plain numpy over the cage's vertices."""
import numpy as np
from sculpt import band, ramp, smooth

NAMES = ["face_wide", "jaw_wide", "chin_long", "nose_big", "nose_hook", "brow_heavy", "cheeks_full",
         "lips_full", "mouth_wide", "ears_big", "neck_thick"]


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
    return out
