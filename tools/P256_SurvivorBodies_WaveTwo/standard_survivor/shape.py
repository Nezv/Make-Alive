"""The standard survivors' level-2 surface, whole and uncut: the approved body and the approved face on one mesh,
joined by a blend down the neck instead of a cut. Plain Python (numpy, scipy).

    python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/shape.py [male] [female]

Reads models/standard_survivor/<sex>_base.npz (dump.py) and writes <sex>_shaped.npz: the level-2 points in the
man's numbering (the woman's are renumbered, renumber.py), the head's move (for the eyes) and the measures.

Where each part comes from:
- the face: wave two's sculpt (tools/P256_SurvivorBodies_WaveOne/standard_face, S061), run on the uncut level 2 as its own build does;
- the man's body: S029's approved body (base_shape.py, then std.py), which was made on these same points;
- the woman's body: the realistic base woman, lengthened to the reference's proportions and slimmed to its
  measured widths (female_body). S029's woman was made on other points and is slimmer than the reference.
"""
import os
import sys

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "models", "standard_survivor")
sys.path[:0] = [os.path.join(ROOT, "tools", "P256_SurvivorBodies_WaveOne", "standard_face", "wave2"), os.path.join(ROOT, "tools", "P256_SurvivorBodies_WaveOne", "standard_face")]
import sculpt  # noqa: E402
import sculpt_female  # noqa: E402

S029 = os.path.join(ROOT, "models", "standard_body")
PAIR = os.path.join(ROOT, "models", "standard_pair")

# Nez's references, measured (top of the head, chin, the pit between the collarbones, soles; heads):
# man ref_body_male_proportions_2 (side): 7.59 heads tall. The 0.24 of a head first read there is chin to the top
# of the shoulder in front of the neck, which hides the pit, and it left the shoulders beside his neck 1 cm under the
# chin (no neck from the front). The pit is set at a man's: 0.36 of a head under the chin (survey means, chin to
# suprasternal notch; ref_body_male_proportions_1, three-quarter, shows about 0.4).
# woman ref_body_female_proportions_2 (front, the one sent 2026-12-06; 127 px a head): about 8.2 heads tall as
# drawn, on heeled boots; 8.0 barefoot (the heel is about a fifth of a head, taken off the legs). Her collar hides
# the pit: what shows is the top of the shoulders beside the neck, 0.28 of a head under the chin (y 198), so the
# pit is set by the base's own drop from there to its pit (FEMALE_PIT): a neck of 0.435, chin to pit.
HEADS = {"male": 7.59, "female": 8.0}
NECK = {"male": 0.36, "female": 0.435}

# Under the chin to below the skull, in the face's own space (front y, z; back y, z): above it is head.
HEAD_LINE = {"male": ((-0.062, 1.416), (0.045, 1.458)), "female": ((-0.058, 1.392), (0.040, 1.432))}
PIT = {"male": 1.478, "female": 1.395}     # collar pit, metres above the soles (the man's as S063 measured him)
BLEND = 0.05            # metres down the neck over which the head gives way to the body

# The woman, 1.70 m barefoot at 8.0 heads (a head of 0.2125 m): the reference's legs, crotch (y 570) to the sole
# without the heel, are about 3.78 heads; the top of her shoulders beside the neck is 1.28 heads under the crown
# (1.428 m), and the base has its pit 3.3 cm under that line.
FEMALE_CROTCH, FEMALE_PIT = 0.803, 1.395
# the realistic base woman as she comes: crotch (lowest point of the middle line) and collar pit
BASE_CROTCH, BASE_PIT, BASE_ANKLE = 0.760, 1.350, 0.08
# her arm (shoulder, elbow, wrist, fingertips; +x side), turned to the approved bodies' angle
ARM = ((0.165, 0.0, 1.31), (0.240, 0.025, 1.075), (0.343, -0.027, 0.865), (0.388, -0.065, 0.761))
ARM_ANGLE = 10.5        # degrees from vertical, shoulder to wrist (S029's std.py ANGLE)
LIMB_SETS = [9, 10, 11, 12] + list(range(64, 104))   # the base's face sets: hands, forearms, finger joints
# How much slimmer than the realistic base she is, part by part, at the base's own place for each part (u: 0 the
# soles, 1 the crotch, 2 the collar pit): the reference's width from the front over the base's, both at 1.70 m
# (the reference at 1.675 mm a pixel). Ankle 50/53 mm, calf 94/104, knee 84/97, thigh 111/131, waist 183/225,
# under the bust 199/256. The hips are under the skirt: kept a little fuller than thigh and waist, so they stay
# wider than the waist by S029's measure and do not look narrow beside the shoulders, which keep theirs, as does
# the neck. (S029's approved woman is slimmer still: calves about 5 cm, waist 15 cm.)
SLIM = ((0.0, 1.0), (0.13, 0.95), (0.42, 0.90), (0.55, 0.87), (0.80, 0.85), (0.95, 0.85), (1.15, 0.88),
        (1.30, 0.86), (1.50, 0.81), (1.68, 0.80), (1.80, 0.86), (1.95, 1.0))


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def above_line(v, sex):
    """Signed distance above the head line (a plane, level side to side), in the face's space."""
    (fy, fz), (by, bz) = HEAD_LINE[sex]
    along = np.array((0.0, by - fy, bz - fz))
    up = np.array((0.0, -along[2], along[1]))
    up /= np.linalg.norm(up)
    return (v - np.array((0.0, fy, fz))) @ up


def male_body(raw):
    """S029's man (std.py's version, as S063 used) on the level-2 points; the head as base_shape left it."""
    shaped = np.load(os.path.join(S029, "base_shaped.npz"))["verts"].astype(float)
    assert len(shaped) == len(raw)
    dense = np.load(os.path.join(PAIR, "male_dense.npz"))["verts"].astype(float)
    std = np.load(os.path.join(PAIR, "male_std.npz"))["verts"].astype(float)
    d, j = cKDTree(dense).query(shaped)
    hit = d < 1e-6
    body = shaped.copy()
    body[hit] = std[j[hit]]
    return body, hit


def neighbours(edges, n):
    """Each point's neighbours, as a sparse matrix of ones."""
    e = np.concatenate([edges, edges[:, ::-1]])
    return sparse.csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))


def remap_heights(z):
    """The woman's heights: her legs lengthened to the reference's (the feet kept), the torso to its pit, the rest
    lifted with it. The slope is smoothed so no kink shows at the crotch."""
    knots_from = [-1.0, BASE_ANKLE, BASE_CROTCH, BASE_PIT, BASE_PIT + 1.0]
    knots_to = [-1.0, BASE_ANKLE, FEMALE_CROTCH, FEMALE_PIT, FEMALE_PIT + 1.0]
    grid = np.linspace(-0.2, 2.2, 4801)
    slope = np.gradient(np.interp(grid, knots_from, knots_to), grid)
    k = np.exp(-0.5 * (np.arange(-120, 121) * (grid[1] - grid[0]) / 0.03) ** 2)
    slope = np.convolve(np.pad(slope, 120, mode="edge"), k / k.sum(), mode="valid")
    up = np.concatenate([[0], np.cumsum((slope[1:] + slope[:-1]) / 2 * np.diff(grid))])
    up += -np.interp(0.0, grid, up)
    return np.interp(z, grid, up)


def arm_weights(v, adj, joints, limb, reach=0.07):
    """std.py's arm: the points flooded from the wrist along the bones and through the base's own forearm, hand
    and finger parts (limb) (1), the shoulder band where the weight fades through the mesh (0..1), the trunk (0).
    One side; joints already on that side."""
    S, E, W, T = (np.asarray(j) for j in joints)
    near = np.full(len(v), 9.0)
    for a, b in zip((S, E, W), (E, W, T)):
        d = b - a
        t = np.clip((v - a) @ d / (d @ d), 0, 1)
        near = np.minimum(near, np.linalg.norm(v - (a + t[:, None] * d), axis=1))
    along = (v - S) @ ((E - S) / np.linalg.norm(E - S))
    sign = np.sign(S[0])
    allowed = ((along > 0.095) & (near < reach)) | (limb & (v[:, 0] * sign > 0))
    start = int(np.argmin(((v - W) ** 2).sum(1)))
    sub = adj[allowed][:, allowed]
    _, label = connected_components(sub, directed=False)
    idx = np.nonzero(allowed)[0]
    core = np.zeros(len(v), bool)
    core[idx[label == label[np.searchsorted(idx, start)]]] = True
    free = ~core & (along > -0.04) & (along < 0.13) & (near < reach * 0.9) & (v[:, 0] * sign > abs(S[0]) - 0.045)
    deg = np.maximum(np.asarray(adj.sum(1)).ravel(), 1)
    step = sparse.diags(1 / deg) @ adj
    w = core.astype(float)
    for _ in range(1500):
        w = np.where(free, step @ w, w)
    return w


def turn_arms(v, adj, joints, limb):
    """Both arms turned about the shoulder in the body's front plane, to hang ARM_ANGLE from vertical."""
    out, weight = v.copy(), np.zeros(len(v))
    for sign in (1, -1):
        J = [np.array((j[0] * sign, j[1], j[2])) for j in joints]
        w = arm_weights(v, adj, J, limb)
        S, W = J[0], J[2]
        now = np.degrees(np.arctan2(abs(W[0]) - abs(S[0]), S[2] - W[2]))
        th = np.radians(ARM_ANGLE - now) * w
        dx, dz = (v[:, 0] - S[0]) * sign, v[:, 2] - S[2]
        side = w > 0
        out[side, 0] = (S[0] + sign * (dx * np.cos(th) - dz * np.sin(th)))[side]
        out[side, 2] = (S[2] + dx * np.sin(th) + dz * np.cos(th))[side]
        weight = np.maximum(weight, w)
    return out, weight


def first_gap(xs, gap=0.010):
    xs = np.sort(xs)
    g = np.nonzero(np.diff(xs) > gap)[0]
    return xs[g[0]] if len(g) else xs[-1]


def profiles(p, crotch, pit, us):
    """Across the body at heights given as u (0 the soles, 1 the crotch, 2 the collar pit): below the crotch one
    leg's outer and inner x, depth and middle y; above it the trunk's half width, depth and middle y. Arms are cut
    off at the first gap out from the middle."""
    z = p[:, 2]
    out = []
    for u in us:
        h = u * crotch if u < 1 else crotch + (u - 1) * (pit - crotch)
        s = p[(np.abs(z - h) < 0.005) & (p[:, 0] >= 0)]
        if u < 1:
            inner = s[:, 0].min()
            outer = first_gap(s[:, 0][s[:, 0] >= inner])
        else:
            inner, outer = 0.0, first_gap(s[:, 0])
        core = s[s[:, 0] <= outer]
        out.append((outer, inner, np.ptp(core[:, 1]), (core[:, 1].max() + core[:, 1].min()) / 2))
    return np.array(out)


def smooth_curve(a, passes=6):
    a = np.array(a, float)
    for _ in range(passes):
        a[1:-1] = (a[:-2] + 2 * a[1:-1] + a[2:]) / 4
    return a


def female_body(raw, edges, limb):
    """The realistic woman, in the man's numbering, to the reference's proportions: legs lengthened, arms turned
    to the approved angle, then trunk and legs slimmed part by part (SLIM), each slice about its own middle, width
    and depth alike. The feet, hands, arms, shoulders and neck keep the base's own shape."""
    adj = neighbours(edges, len(raw))
    v = raw.copy()
    v[:, 2] = remap_heights(raw[:, 2])
    joints = [(j[0], j[1], float(remap_heights(np.array([j[2]]))[0])) for j in ARM]
    v, arm = turn_arms(v, adj, joints, limb)

    # each slice's middle (one leg's below the crotch, the trunk's above), measured without the arms
    legs_u = np.arange(0.04, 0.985, 0.02)
    trunk_u = np.arange(1.02, 1.98, 0.02)
    ours = v[arm < 0.5]
    lb = profiles(ours, FEMALE_CROTCH, FEMALE_PIT, legs_u)
    tb = profiles(ours, FEMALE_CROTCH, FEMALE_PIT, trunk_u)

    z = v[:, 2]
    u = np.where(z < FEMALE_CROTCH, z / FEMALE_CROTCH, 1 + (z - FEMALE_CROTCH) / (FEMALE_PIT - FEMALE_CROTCH))
    feet = smooth((u - 0.05) / 0.08)                       # the feet keep their own shape
    f = 1 + (np.interp(u, *zip(*SLIM)) - 1) * feet
    leg_mid = np.interp(u, legs_u, smooth_curve((lb[:, 0] + lb[:, 1]) / 2))
    leg_y = np.interp(u, legs_u, smooth_curve(lb[:, 3]))
    trunk_y = np.interp(u, trunk_u, smooth_curve(tb[:, 3]))
    ax, sg = np.abs(v[:, 0]), np.sign(v[:, 0])
    legs = np.stack([sg * np.maximum(leg_mid + (ax - leg_mid) * f, 0.0), leg_y + (v[:, 1] - leg_y) * f, z], 1)
    trunk = np.stack([v[:, 0] * f, trunk_y + (v[:, 1] - trunk_y) * f, z], 1)
    k = smooth((z - (FEMALE_CROTCH - 0.07)) / 0.14)[:, None]
    shaped = (1 - k) * legs + k * trunk
    a = arm[:, None]
    # the arms keep their own shape: they leave the trunk at the shoulders, which keep theirs
    return shaped * (1 - a) + v * a, arm


def landmarks(face, body, sex):
    """The points that mark the chin (lowest of the face's front on the middle line) and the collar pit (S063's
    height for it, on the body's front middle line), by number, so they can be read on any version."""
    mid = np.abs(face[:, 0]) < 0.003
    chin = np.nonzero(mid & (above_line(face, sex) > 0) & (face[:, 1] < -0.085))[0]
    chin = chin[np.argmin(face[chin, 2])]
    front = np.nonzero((np.abs(body[:, 0]) < 0.003) & (body[:, 1] < -0.02))[0]
    pit = front[np.argmin(np.abs(body[front, 2] - PIT[sex]))]
    return chin, pit


def measure(v, chin, pit):
    """Heads tall and the neck (chin to collar pit) in heads. The chin as S063's sheet takes it (shots.py): the
    lowest middle-line point within 5 cm of the face's frontmost."""
    crown, sole = v[:, 2].max(), v[:, 2].min()
    middle = v[(np.abs(v[:, 0]) < 0.008) & (v[:, 2] > crown - 0.30)]
    chin_z = middle[middle[:, 1] < middle[:, 1].min() + 0.05][:, 2].min()
    head = crown - chin_z
    return dict(height=crown - sole, head=head, heads=(crown - sole) / head, neck=(chin_z - v[pit, 2]) / head)


def join(face, body, sex, scale, lift=0.0):
    """The face's head on the body: turned to fit the body's neck at the head line, then blended down the neck."""
    s = above_line(face, sex)
    ring = np.abs(s) < 0.004
    w = smooth((s + BLEND) / BLEND)                      # 1 on the head, 0 a blend's length below the line
    centre_face = face[ring].mean(0)
    centre_body = body[ring].mean(0) + np.array((0.0, 0.0, lift))
    head = centre_body + (face - centre_face) * scale
    return body * (1 - w)[:, None] + head * w[:, None], (centre_face, centre_body, scale), s > 0


def build(sex):
    data = np.load(os.path.join(OUT, f"{sex}_base.npz"))
    v = data["verts"].astype(float)
    quads = data["quads"]
    sets = data["sets"]
    if sex == "male":
        face = sculpt.sculpt(v, quads.tolist(), sets, 2)
        body, _ = male_body(v)
    else:
        # her own numbering for the sculpt, then the man's for everything after
        perm = np.load(os.path.join(OUT, "female_to_male.npy"))
        face = sculpt_female.sculpt(v, quads.tolist(), sets, 2)[perm]
        edges = np.load(os.path.join(OUT, "male_base.npz"))["edges"]
        limb = np.zeros(len(v), bool)
        limb[quads[np.isin(sets, LIMB_SETS)].ravel()] = True
        body, _ = female_body(v[perm], edges, limb[perm])
    # the head's size from the references' heads tall, on the body's height (crown to sole)
    chin, pit = landmarks(face, body, sex)
    first, _, inhead = join(face, body, sex, 1.0)
    m = measure(first, chin, pit)
    print(sex, "as joined:", " ".join(f"{k} {v:.3f}" for k, v in m.items()))
    scale, lift = 1.0, 0.0
    for _ in range(6):                  # the head's size to the heads tall, its height to the neck's length
        scale *= (m["height"] / HEADS[sex]) / m["head"]
        lift -= (m["neck"] - NECK[sex]) * m["head"]
        out, move, inhead = join(face, body, sex, scale, lift)
        m = measure(out, chin, pit)
    np.savez_compressed(os.path.join(OUT, f"{sex}_shaped.npz"), verts=out.astype(np.float32),
                        head_from=move[0], head_to=move[1], head_scale=move[2], head=inhead)
    print(sex, " ".join(f"{k} {v:.3f}" for k, v in m.items()), "head scale %.3f lift %.4f" % (scale, lift), flush=True)


if __name__ == "__main__":
    for sex in [a for a in sys.argv[1:] if a in ("male", "female")] or ["male", "female"]:
        build(sex)
