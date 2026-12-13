"""P157 / S109 · hair roster: 8 styles x (F, M) = 16 parametric hairstyles + 5 male beards, on the P155 guide-curve builder.

Every style is a function of `length` (0.15 .. 1.0 of the style's full fall): the guides are grown full length and every lock is cut
level at `length * full_fall` below the crown (same meaning as the G channel the shader/Mutable cuts on), so one base mesh gives many
silhouettes (`--length`). Guides are authored in the FEMALE head frame and mapped onto the male head (`F2M`), or in the raw head frame.

  Blender:  python tools/night/turn.py -- <blender.exe> -b --python tools/hair/generate_hair_roster.py -- hair [--only F:center_part ...] [--length 0.7]
            ... -- beards [--only stubble ...]
            ... -- lengths F:center_part,M:wavy_layered      (5-length silhouettes)
  Sheets:   python tools/hair/generate_hair_roster.py --sheet     (system Python + PIL)

Outputs: assets/hair/wave2/<F|M>/<style>/SKM_Hair_<style>_<S>_LOD0..3.fbx (+ hair_meta.json), assets/hair/wave2/beards/<beard>/SKM_Beard_<beard>_LOD0..3.fbx,
library/gated/S109/roster/*.png (renders), library/gated/S109/roster_check.json (scalp/body intersection check).
"""
import copy
import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402

import build_hair as bh  # noqa: E402

try:
    import bpy  # noqa: F401
except ImportError:
    bpy = None

ROOT = bh.ROOT
OUT = ROOT / "assets" / "hair" / "wave2"
GATED = ROOT / "library" / "gated" / "S109"
RENDERS = GATED / "roster"
GUIDE_DIR = HERE / "guides"

# female head: centre y -0.0526; male -0.0683. Guides authored in the female frame are widened 12 % and deepened 20 % for the man.
CYF, CYM = -0.0526, -0.0683
KX, KY = 1.12, 1.20


def f2m(p):
    return [p[0] * KX, CYM + (p[1] - CYF) * KY, p[2]]


def m2f(p):
    return [p[0] / KX, CYF + (p[1] - CYM) / KY, p[2]]


def mirror(guides):
    out = []
    for g in guides:
        out.append(g)
        m = copy.deepcopy(g)
        m["id"] = g["id"] + "_r"
        m["root"][0] *= -1
        for q in m["ctrl"]:
            q[0] *= -1
        if m.get("group") == "side_l":
            m["group"] = "side_r"
        if m.get("fan"):
            m["fan"] = [-m["fan"][1], -m["fan"][0]]
        out.append(m)
        g["id"] = g["id"] + "_l"
    return out


def G(id, group, n, width, root, ctrl, lw=0.034, **kw):
    d = dict(id=id, group=group, n=n, width=width, root=list(root), ctrl=[list(q) for q in ctrl], lw=lw)
    d.update(kw)
    return d


def sx(guides, x):  # scale x of every point (used for the back guides of different widths)
    for g in guides:
        g["root"][0] *= x
        for q in g["ctrl"]:
            q[0] *= x
    return guides


# ======================================================================================================================================
# style guide factories: f(hc) -> (guides, frame, full_fall)   frame "F" = female authoring frame, "raw" = actual head frame
# ======================================================================================================================================
def st_center_part(hc):
    L = 0.45
    gs = mirror([
        G("part_front", "fringe", 8, 0.06, (0.012, -0.078, 0.03),
          [(0.045, -0.098, 0.05), (0.08, -0.094, 0.085), (0.1, -0.06, 0.135), (0.102, -0.04, 0.21), (0.097, -0.04, 0.3), (0.093, -0.045, 0.38), (0.09, -0.048, L)],
          lw=0.034, stagger=0.06, converge=0.1),
        G("part_top", "side_l", 6, 0.07, (0.012, -0.005, -0.002),
          [(0.05, 0.0, 0.012), (0.088, 0.015, 0.06), (0.107, 0.035, 0.14), (0.105, 0.05, 0.24), (0.098, 0.058, 0.34), (0.092, 0.06, L)],
          lw=0.034, stagger=0.06, top=True, sway=0.5),
        G("side_back", "side_l", 7, 0.07, (0.03, 0.04, 0.0),
          [(0.06, 0.078, 0.04), (0.085, 0.095, 0.1), (0.092, 0.1, 0.2), (0.083, 0.098, 0.3), (0.074, 0.094, 0.38), (0.07, 0.09, L)],
          lw=0.034, stagger=0.07),
    ])
    for i, x in enumerate((-0.035, 0.0, 0.035)):
        gs.append(G(f"back_{i}", "back", 7, 0.065, (x, 0.03, 0.0),
                    [(x, 0.095, 0.05), (x, 0.113, 0.12), (x, 0.108, 0.2), (x, 0.1, 0.3), (x, 0.094, 0.38), (x, 0.09, L)], lw=0.034, stagger=0.07))
    return gs, "F", L


def st_side_swept(hc):
    guides = bh.json.loads((GUIDE_DIR / "bob_sweep.json").read_text(encoding="utf-8"))["guides"]
    return guides, "F", 0.285


def st_wavy_layered(hc):
    L = 0.40
    gs = mirror([
        G("side_front", "side_l", 7, 0.075, (0.05, -0.03, 0.01),
          [(0.082, -0.04, 0.05), (0.108, -0.012, 0.115), (0.114, -0.004, 0.19), (0.104, -0.02, 0.27), (0.098, -0.03, 0.34), (0.1, -0.028, L)],
          lw=0.042, stagger=0.18, converge=0.0, splay=0.9),
        G("side_back", "side_l", 7, 0.075, (0.035, 0.025, 0.01),
          [(0.08, 0.045, 0.06), (0.105, 0.055, 0.13), (0.105, 0.058, 0.21), (0.095, 0.052, 0.3), (0.092, 0.05, L - 0.03)],
          lw=0.042, stagger=0.2, splay=0.9),
        G("face", "fringe", 6, 0.05, (0.05, -0.04, 0.008),
          [(0.07, -0.088, 0.045), (0.092, -0.088, 0.1), (0.1, -0.06, 0.17), (0.092, -0.055, 0.26), (0.088, -0.06, L - 0.06)],
          lw=0.036, stagger=0.2),
    ])
    gs.append(G("sweep", "fringe", 8, 0.085, (0.035, -0.04, 0.004),
                [(0.02, -0.1, 0.03), (-0.01, -0.114, 0.06), (-0.06, -0.11, 0.095), (-0.095, -0.07, 0.16), (-0.092, -0.06, 0.24), (-0.09, -0.06, L - 0.06)],
                lw=0.036, stagger=0.14, fan=[-0.2, 1.0]))
    for i, x in enumerate((-0.04, 0.0, 0.04)):
        gs.append(G(f"back_{i}", "back", 7, 0.07, (x, 0.02, 0.0),
                    [(x, 0.092, 0.05), (x * 1.2, 0.112, 0.12), (x * 1.3, 0.106, 0.2), (x * 1.3, 0.098, 0.28), (x * 1.2, 0.094, L - 0.05 - 0.03 * i % 2)],
                    lw=0.042, stagger=0.2, splay=0.9))
    gs.append(G("top_back", "back", 8, 0.08, (0.0, -0.02, 0.0), [(0.0, 0.03, 0.008), (0.0, 0.075, 0.04), (0.0, 0.098, 0.085)],
                lw=0.032, stagger=0.1, top=True, sway=0.35))
    return gs, "F", L


def st_curls(hc):
    """Puffy cloud (thick shell) + corkscrew ringlets (helices round a mostly-downward axis) breaking its silhouette. Frame: raw."""
    rng = np.random.default_rng(5)
    c = hc["c"]
    zt = hc["z_top"]
    gs = []
    n = 46
    gold = 0.6180339887
    k = 0
    tries = 0
    while len(gs) < n and tries < 400:
        tries += 1
        u = (tries + 0.5) / 160.0
        phi = math.radians(10 + 95 * math.sqrt(u % 1.0))
        thd = (tries * gold * 360.0) % 360.0
        th = math.radians(thd)
        tdev = abs((thd + 180.0) % 360.0 - 180.0)
        if tdev < 70 and phi > math.radians(52):
            continue  # nothing over the face
        d = np.array([math.sin(th) * math.sin(phi), -math.cos(th) * math.sin(phi), math.cos(phi)])
        base = np.array([c[0], c[1], c[2]]) + d * 0.1
        w = float(np.clip((phi - math.radians(40)) / math.radians(55), 0, 1))
        ax = d * (0.9 - 0.55 * w) + np.array([0, 0, -1.0]) * (0.25 + 0.9 * w)
        ax /= np.linalg.norm(ax)
        e1 = np.cross(ax, d)
        if np.linalg.norm(e1) < 1e-3:
            e1 = np.cross(ax, [1.0, 0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        length = 0.07 + 0.12 * w + rng.uniform(0, 0.025)
        length = 0.06 + 0.08 * w + rng.uniform(0, 0.02)
        turns = length / 0.036
        npt = max(int(turns * 8), 9)
        pts = []
        for i in range(npt):
            t = i / (npt - 1)
            r = 0.0135 * (0.35 + 0.65 * min(t * 5, 1.0))
            ph = 2 * math.pi * turns * t + th
            q = base + ax * (length * t) + e1 * r * math.cos(ph) + e2 * r * math.sin(ph)
            pts.append([q[0], q[1], zt - q[2]])
        gs.append(G(f"coil_{len(gs):02d}", "back" if tdev > 110 else ("side_l" if math.sin(th) > 0 else "side_r"), 2, 0.012, pts[0], pts[1:],
                    lw=0.036, stagger=0.05, converge=0.0, splay=0.0, clear=0.01, cmin0=0.006, blunt=3.0, arch=0.7, top=bool(phi < math.radians(55)), sway=0.5 if phi < math.radians(55) else 1.0))
    return gs, "raw", 0.30


def st_ponytail(hc):
    L = 0.46
    T = (0.0, 0.098, 0.075)
    gs = []
    cap = lambda i, x, y, dz, mids, **kw: G(f"cap_{i}", "back", 4, 0.05, (x, y, dz), mids + [T], lw=0.026, cling=True, arch=0.15, top=True, sway=0.25, stagger=0.05, **kw)
    for i, x in enumerate((-0.07, -0.04, -0.012, 0.012, 0.04, 0.07)):
        gs.append(cap(i, x, -0.092, 0.04, [(x * 0.95, -0.07, 0.01), (x * 0.8, -0.02, -0.003), (x * 0.5, 0.045, 0.02), (x * 0.2, 0.085, 0.05)]))
    for s, nm in ((1, "l"), (-1, "r")):
        gs.append(cap(10 + (s > 0), 0.085 * s, -0.055, 0.058, [(0.09 * s, -0.01, 0.052), (0.082 * s, 0.035, 0.046), (0.05 * s, 0.075, 0.052)]))
    pony = lambda i, ox, extra, **kw: G(f"pony_{i}", "back", 6, 0.03, T,
                                        [(ox * 0.5, 0.118, 0.09), (ox, 0.136, 0.14), (ox + extra, 0.142, 0.23), (ox + extra * 1.6, 0.134, 0.33), (ox + extra * 2.0, 0.122, L)],
                                        lw=0.03, stagger=0.1, converge=0.2, splay=0.5, sway=1.0, **kw)
    for i, (ox, ex) in enumerate(((0, 0), (0.012, 0.012), (-0.012, -0.012), (0.02, 0.02), (-0.02, -0.02))):
        gs.append(pony(i, ox, ex))
    gs.append(G("tie", "back", 3, 0.016, T, [(0.0, 0.106, 0.082), (0.012, 0.108, 0.09), (0.0, 0.112, 0.1)], lw=0.04, cling=False, stagger=0.0, sway=0.2, blunt=4))
    for s, nm in ((1, "l"), (-1, "r")):  # loose wisps at the face
        gs.append(G(f"tendril_{nm}", "side_l" if s > 0 else "side_r", 3, 0.02, (0.058 * s, -0.075, 0.042),
                    [(0.074 * s, -0.09, 0.085), (0.082 * s, -0.072, 0.14), (0.084 * s, -0.052, 0.2), (0.077 * s, -0.04, 0.255)],
                    lw=0.011, stagger=0.2, converge=0.2, splay=0.8, clear=0.012, cmin0=0.008, arch=0.3))
    return gs, "F", L


def st_bun(hc):
    L = 0.34
    N = (0.0, 0.1, 0.175)
    gs = []
    cap = lambda i, x, y, dz, mids: G(f"cap_{i}", "back", 4, 0.05, (x, y, dz), mids + [N], lw=0.026, cling=True, arch=0.15, top=True, sway=0.25, stagger=0.05)
    for i, x in enumerate((-0.07, -0.04, -0.012, 0.012, 0.04, 0.07)):
        gs.append(cap(i, x, -0.092, 0.04, [(x * 0.95, -0.07, 0.01), (x * 0.9, -0.02, -0.003), (x * 0.8, 0.04, 0.02), (x * 0.55, 0.085, 0.07), (x * 0.3, 0.098, 0.12)]))
    for s in (1, -1):
        gs.append(cap(10 + (s > 0), 0.085 * s, -0.055, 0.058, [(0.09 * s, -0.01, 0.052), (0.092 * s, 0.035, 0.07), (0.07 * s, 0.075, 0.11), (0.04 * s, 0.095, 0.15)]))
    # the bun: spirals round B in the x-z plane, domed backwards
    B = np.array([0.0, 0.13, 0.205])
    for i in range(5):
        pts = []
        npt = 14
        ph0 = i * 2 * math.pi / 5
        for k in range(npt):
            t = k / (npt - 1)
            r = 0.04 * (1 - 0.78 * t)
            a = ph0 + 2 * math.pi * 1.5 * t
            pts.append([B[0] + r * math.cos(a), B[1] + 0.016 * (1 - r / 0.04) + 0.006 * math.sin(3 * a), B[2] + r * math.sin(a) * 0.9])
        gs.append(G(f"bun_{i}", "back", 3, 0.03, N, pts, lw=0.032, stagger=0.0, converge=0.0, splay=0.0, clear=0.014, cmin0=0.012, blunt=4, arch=0.6, sway=0.4))
    for s, nm in ((1, "l"), (-1, "r")):  # wisps: strands left loose at the temples and the nape
        gs.append(G(f"tendril_{nm}", "side_l" if s > 0 else "side_r", 3, 0.02, (0.058 * s, -0.075, 0.042),
                    [(0.074 * s, -0.09, 0.085), (0.082 * s, -0.072, 0.14), (0.084 * s, -0.052, 0.2), (0.077 * s, -0.04, 0.255)],
                    lw=0.011, stagger=0.2, converge=0.2, splay=0.8, clear=0.012, cmin0=0.008, arch=0.3))
    return gs, "F", L


def _quiff():
    return bh.json.loads((GUIDE_DIR / "quiff_short.json").read_text(encoding="utf-8"))["guides"]


def st_swept_crop(hc):
    """Short crop, top swept across the forehead to the character's left (the P155 male quiff), mapped to either head."""
    gs = copy.deepcopy(_quiff())
    for g in gs:
        g["root"] = m2f(g["root"])
        g["ctrl"] = [m2f(q) for q in g["ctrl"]]
    return gs, "F", 0.20


def st_tousled_crew(hc):
    """Short crew: the cap (thick shell) carries sides and back; a hairline row and a few short, wide, flat tufts on top. No rows of blades."""
    keep = [g for g in _quiff() if g["id"].startswith("row_")]
    gs = copy.deepcopy(keep)
    for g in gs:
        g["root"] = m2f(g["root"])
        g["ctrl"] = [m2f(q) for q in g["ctrl"]]
        g["n"] = 4
        g["fade"] = 0.6
    rng = np.random.default_rng(77)
    tufts = [(-0.03, -0.07, 0.012), (0.035, -0.065, 0.012), (0.0, -0.03, -0.004), (-0.05, 0.0, 0.0)]
    for i, (x, y, dz) in enumerate(tufts):
        ang = rng.uniform(0, 2 * math.pi)
        dx, dy = math.cos(ang), math.sin(ang)
        reach = rng.uniform(0.035, 0.055)
        gs.append(G(f"tuft_{i}", "fringe", 3, 0.05, (x, y, dz),
                    [(x + dx * reach * 0.4, y + dy * reach * 0.4, dz - 0.004), (x + dx * reach * 0.9, y + dy * reach * 0.9, dz + 0.004), (x + dx * reach * 1.3, y + dy * reach * 1.3, dz + 0.014)],
                    lw=0.04, stagger=0.15, converge=0.0, splay=0.0, clear=0.006, cmin0=0.004, blunt=5, arch=0.15, top=True, sway=0.1, cling=True, fade=0.5))
    return gs, "F", 0.12


STYLE_FUNCS = {
    "center_part": st_center_part, "side_swept": st_side_swept, "wavy_layered": st_wavy_layered, "curls": st_curls,
    "ponytail": st_ponytail, "bun": st_bun, "swept_crop": st_swept_crop, "tousled_crew": st_tousled_crew,
}
ORDER = list(STYLE_FUNCS)
TITLES = {"center_part": "Center Part Straight", "side_swept": "Side-Swept Fringe", "wavy_layered": "Wavy Layered Bob/Shoulder", "curls": "Textured Curls/Coils",
          "ponytail": "Messy Pulled-Back Ponytail", "bun": "Low Bun + Wisps", "swept_crop": "Swept Crop", "tousled_crew": "Short Tousled Crew"}
# default `length` (fraction of the full fall) per sex
DEFAULT_LEN = {
    "center_part": {"F": 1.0, "M": 0.62}, "side_swept": {"F": 1.0, "M": 0.75}, "wavy_layered": {"F": 0.9, "M": 0.6}, "curls": {"F": 1.0, "M": 0.5},
    "ponytail": {"F": 1.0, "M": 0.7}, "bun": {"F": 1.0, "M": 1.0}, "swept_crop": {"F": 1.0, "M": 1.0}, "tousled_crew": {"F": 1.0, "M": 1.0},
}
# per style x sex: shell params. dark brown / black / chestnut / dark blonde / grey ... (neutral natural)
PAL = {
    "dark": ((0.030, 0.017, 0.010), (0.105, 0.060, 0.034)), "black": ((0.012, 0.010, 0.010), (0.045, 0.036, 0.032)),
    "chestnut": ((0.050, 0.026, 0.013), (0.150, 0.080, 0.038)), "blonde": ((0.110, 0.078, 0.036), (0.250, 0.180, 0.095)),
    "grey": ((0.090, 0.088, 0.085), (0.250, 0.245, 0.235)), "brown": ((0.036, 0.023, 0.015), (0.100, 0.064, 0.040)),
}
STYLE_PARAMS = {
    # name: (palette F, palette M, shell overrides)
    "center_part": ("dark", "brown", {}),
    "side_swept": ("dark", "chestnut", {}),
    "wavy_layered": ("chestnut", "dark", dict(wave=0.008, arch=0.7)),
    "curls": ("black", "black", dict(shell_boost=dict(k=5.0, theta0=0.0, theta1=20.0), shell_thick=0.0075, arch=0.7)),
    "ponytail": ("blonde", "brown", {}),
    "bun": ("black", "grey", {}),
    "swept_crop": ("chestnut", "dark", {}),
    "tousled_crew": ("grey", "blonde", {}),
}

NAT_HAIRLINE_F = {"center_part", "ponytail", "bun", "swept_crop", "tousled_crew", "curls"}
STATE = dict(hc=None, frame="F", cut=None, key=None)


def style_key(name, sex):
    return f"{name}_{sex}"


def make_style(name, sex, hc=None):
    base = copy.deepcopy(bh.STYLES["bob_sweep" if sex == "F" else "quiff_short"])
    pf, pm, over = STYLE_PARAMS[name]
    root, tip = PAL[pf if sex == "F" else pm]
    base.update(color_root=root, color_tip=tip, seed=base["seed"] + 7 * ORDER.index(name) + (0 if sex == "F" else 3))
    base.update(copy.deepcopy(over))
    if sex == "M":
        base["shell_boost"] = over.get("shell_boost", dict(k=2.6, theta0=15.0, theta1=60.0))
    else:
        base.pop("shell_boost", None) if "shell_boost" not in over else None
    if sex == "F" and name in NAT_HAIRLINE_F:  # the bob's table starts at the brow (its fringe hides it); styles that show the forehead need a real hairline
        base["hairline"] = {0: 36, 30: 41, 55: 58, 80: 70, 100: 82, 125: 114, 150: 131, 180: 134}
        base["shell_boost"] = dict(k=1.6, theta0=15.0, theta1=60.0) if name in ("swept_crop", "tousled_crew") else base.get("shell_boost", None)
        if base["shell_boost"] is None:
            base.pop("shell_boost")
    return base


# ======================================================================================================================================
# hooks into build_hair
# ======================================================================================================================================
_orig_load_scene = bh.load_scene
_orig_guide_world = bh.guide_world
_orig_make_locks_guided = bh.make_locks_guided


def _load_scene(sex):
    c = _orig_load_scene(sex)
    STATE["hc"] = dict(c=(c.c.x, c.c.y, c.c.z), z_top=c.z_top, sex=sex, ctx=c)
    return c


def _load_guides(style_name):
    name, sex = STATE["key"]
    hc = STATE["hc"]
    guides, frame, full = STYLE_FUNCS[name](hc)
    guides = copy.deepcopy(guides)
    STATE["frame"] = frame
    STATE["full"] = full
    ln = STATE["length"] if STATE.get("length") is not None else DEFAULT_LEN[name][sex]
    STATE["cut"] = ln * full
    STATE["len_used"] = ln
    return guides


def _guide_world(c, pt):
    if STATE["frame"] == "F" and c.sex == "M":
        pt = f2m(pt)
    return _orig_guide_world(c, pt)


def _apply_cut(locks, c, dz_cut):
    """Level cut every lock `dz_cut` below the crown: keep what is above it, drop locks that rooted below it or came out shorter than 25 mm."""
    zc = c.z_top - dz_cut
    out = []
    for lk in locks:
        pts = lk["pts"]
        if pts[0][2] <= zc:
            continue
        below = np.nonzero(pts[:, 2] <= zc)[0]
        if len(below):
            i = int(below[0])
            a = (pts[i - 1][2] - zc) / max(pts[i - 1][2] - pts[i][2], 1e-9)
            p = np.vstack([pts[:i], pts[i - 1] + (pts[i] - pts[i - 1]) * a])
            if len(p) < 3:
                continue
            L = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
            if L < 0.025:
                continue
            lk = dict(lk)
            lk["pts"] = bh.resample(p, 16)
            lk["L"] = L
            lk["blunt"] = max(lk.get("blunt", 2.0), 3.5)
        out.append(lk)
    return out


def _make_locks_guided(c, style, shell, guides, n_locks):
    locks = _orig_make_locks_guided(c, style, shell, guides, 10 ** 6)
    if STATE["cut"] is not None:
        locks = _apply_cut(locks, c, STATE["cut"])
    return locks[:n_locks]


_orig_make_object = bh.make_object


def _make_object(c, style, parts, name, bone_defs, mat):
    ob, W = _orig_make_object(c, style, parts, name, bone_defs, mat)
    key = f"hair_{STATE['key'][0]}_{STATE['key'][1]}" + (f"_len{int(round(STATE['length'] * 100)):03d}" if STATE.get("lenmode") else "")
    lod = int(name.rsplit("LOD", 1)[1])
    pos = np.array([v.co[:] for v in ob.data.vertices])
    fixed = check_clear(key, lod, c, pos)
    ob.data.vertices.foreach_set("co", fixed.ravel())
    ob.data.update()
    return ob, W


bh.load_scene = _load_scene
bh.load_guides = _load_guides
bh.guide_world = _guide_world
bh.make_locks_guided = _make_locks_guided
bh.make_object = _make_object


def build_hair_style(name, sex, length=None, out_root=None, tag=None, renders=True):
    STATE["key"] = (name, sex)
    STATE["length"] = length
    sty = make_style(name, sex)
    sname = f"{name}_{sex}" if tag is None else tag
    bh.STYLES[sname] = sty
    out_dir = (out_root or OUT / sex / name)
    tmp = GATED / "_work" / "roster_tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    argv = ["--sex", sex, "--style", sname, "--out", str(tmp), "--no-steps"] + ([] if renders else ["--no-render"])
    bh.main_blender(argv)
    # collect
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in (tmp / sex).glob("*"):
        nf = out_dir / f.name.replace(sname, name if tag is None else tag)
        shutil.copy(f, nf)
    meta = json.loads((out_dir / "hair_meta.json").read_text())
    meta.update(roster_style=name, title=TITLES[name], length=STATE["len_used"], full_fall_m=STATE["full"], cut_fall_m=round(STATE["cut"], 4))
    (out_dir / "hair_meta.json").write_text(json.dumps(meta, indent=1))
    RENDERS.mkdir(parents=True, exist_ok=True)
    ln = STATE["len_used"]
    for nm in "abcd":
        src = bh.WORK / f"{sex}_{nm}.png"
        if src.exists():
            shutil.copy(src, RENDERS / f"{name}_{sex}{'' if tag is None else '_' + tag}_{nm}.png")
    return meta


# ======================================================================================================================================
# BEARDS (male head): a sculpted shell = the head's own skin faces inside a front-view region (|x|, dz below crown), decimated per LOD and
# pushed out along the skin normal by a feathered thickness, plus lock ribbons that follow the jaw. Weighted to head + FACIAL_C_Jaw.
# ======================================================================================================================================
BEARD_LOD = [dict(shell=3400, locks=64, cols=3, total=7200), dict(shell=1700, locks=34, cols=2, total=3600), dict(shell=700, locks=16, cols=2, total=1400),
             dict(shell=200, locks=5, cols=1, total=360)]
BEARD_TITLES = {"stubble": "Stubble / Short Boxed", "full_trimmed": "Full Trimmed", "heavy_survivor": "Heavy Survivor Beard", "goatee": "Goatee", "mustache": "Mustache"}
BEARD_ORDER = list(BEARD_TITLES)
MOUTH_HOLE = [(0.0, 0.173), (0.034, 0.175), (0.039, 0.198), (0.032, 0.214), (0.0, 0.217)]
# half polygons (|x|, dz below the crown); the x = 0 edge is the mirror line and never feathers
REGIONS = {
    "stubble": [(0.0, 0.160), (0.036, 0.162), (0.05, 0.172), (0.058, 0.15), (0.066, 0.128), (0.073, 0.112), (0.073, 0.19), (0.068, 0.215), (0.056, 0.238), (0.035, 0.253), (0.0, 0.258)],
    "full_trimmed": [(0.0, 0.160), (0.036, 0.162), (0.05, 0.172), (0.058, 0.15), (0.066, 0.128), (0.073, 0.112), (0.073, 0.19), (0.068, 0.215), (0.056, 0.238), (0.035, 0.253), (0.0, 0.258)],
    "heavy_survivor": [(0.0, 0.158), (0.04, 0.160), (0.052, 0.17), (0.06, 0.145), (0.067, 0.12), (0.073, 0.1), (0.073, 0.19), (0.07, 0.218), (0.058, 0.242), (0.036, 0.258), (0.0, 0.264)],
    "goatee": [(0.0, 0.216), (0.03, 0.214), (0.04, 0.226), (0.036, 0.24), (0.024, 0.252), (0.0, 0.258)],
    "mustache": [(0.0, 0.158), (0.036, 0.16), (0.048, 0.168), (0.044, 0.178), (0.0, 0.18)],
}
BEARD_STYLE = {  # thickness (m), feather (m), preview colours, lock rows
    "stubble": dict(th=0.0016, fe=0.012, col=("dark", "dark")),
    "full_trimmed": dict(th=0.0042, fe=0.012, col=("brown", "brown")),
    "heavy_survivor": dict(th=0.0085, fe=0.014, col=("dark", "brown")),
    "goatee": dict(th=0.0045, fe=0.008, col=("brown", "brown")),
    "mustache": dict(th=0.0045, fe=0.006, col=("brown", "brown")),
}


def _seg_dist(P, a, b):
    ab = np.array(b) - np.array(a)
    t = np.clip(((P - np.array(a)) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(P - (np.array(a) + t[:, None] * ab), axis=1)


def _poly_sd(P, poly):
    """Signed depth of points P (n x 2) inside a closed polygon (positive inside); the x = 0 mirror edge is ignored for the distance."""
    n = len(poly)
    inside = np.zeros(len(P), bool)
    d = np.full(len(P), 9.0)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        cond = ((a[1] > P[:, 1]) != (b[1] > P[:, 1])) & (P[:, 0] < (b[0] - a[0]) * (P[:, 1] - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
        inside ^= cond
        if not (abs(a[0]) < 1e-9 and abs(b[0]) < 1e-9):
            d = np.minimum(d, _seg_dist(P, a, b))
    return np.where(inside, d, -d)


def beard_sd(name, P):
    """P = (n x 2) [|x|, dz]. Positive inside the beard, mouth hole subtracted."""
    sd = _poly_sd(P, REGIONS[name])
    hole = _poly_sd(P, MOUTH_HOLE)
    if name == "mustache":  # the band stops above the lips but may hang over them: keep a 3 mm lip margin only
        hole = hole + 0.0
    return np.minimum(sd, -hole)


def surf(c, th, dz, off=0.006):
    """[x, y, dz] of the face surface at azimuth th (deg, 0 = front, + = character's left) and dz below the crown, lifted `off`."""
    from mathutils import Vector
    t = math.radians(th)
    o = Vector((0.0, c.c.y, c.z_top - dz))
    d = Vector((math.sin(t), -math.cos(t), 0.0))
    h = c.head_bvh.ray_cast(o, d, 0.5)
    if h[0] is None:
        return None
    p = h[0] + h[1] * off
    return [p.x, p.y, c.z_top - p.z]


def beard_guides(c, name):
    S = lambda th, dz, off=0.006: surf(c, th, dz, off)
    gs = []

    def side(sgn, i, pts, **kw):
        q = [S(sgn * th, dz, off) for th, dz, off in pts]
        q = [p for p in q if p]
        if len(q) >= 3:
            gs.append(G(f"{kw.pop('id', 'b')}_{i}{'l' if sgn > 0 else 'r'}", kw.pop("group", "back"), kw.pop("n", 3), kw.pop("width", 0.03), q[0], q[1:], **kw))

    chin = S(0, 0.236, 0.004)
    cy, cz = (chin[1], chin[2]) if chin else (-0.118, 0.236)
    if name == "full_trimmed":
        for sgn in (1, -1):
            side(sgn, 2, [(70, 0.195, 0.004), (58, 0.21, 0.004), (44, 0.226, 0.004), (28, 0.24, 0.004), (12, 0.25, 0.004)], id="chinline", lw=0.017, width=0.03, n=5, cling=True, arch=0.15, fade=0.6, blunt=4, stagger=0.1, cmin0=0.004)
        gs.append(G("chin_c", "back", 6, 0.04, [0.0, cy + 0.004, cz - 0.016], [[0.0, cy + 0.006, cz - 0.004], [0.0, cy + 0.008, cz + 0.012], [0.0, cy + 0.02, cz + 0.026]], lw=0.017, cling=True, arch=0.15, fade=0.6, blunt=4, stagger=0.1, cmin0=0.004))
    elif name == "heavy_survivor":
        for sgn in (1, -1):
            side(sgn, 1, [(92, 0.19, 0.006), (86, 0.208, 0.007), (78, 0.222, 0.008), (66, 0.236, 0.01), (45, 0.255, 0.012), (24, 0.268, 0.014)], id="jaw_mid", lw=0.02, width=0.04, n=5, arch=0.3, blunt=3, stagger=0.25, clear=0.008, cmin0=0.006)
            side(sgn, 2, [(72, 0.2, 0.006), (60, 0.22, 0.008), (46, 0.24, 0.01), (30, 0.258, 0.013), (14, 0.275, 0.016)], id="chinline", lw=0.02, width=0.035, n=5, arch=0.3, blunt=3, stagger=0.25, clear=0.008, cmin0=0.006)
            gs.append(G(f"must_{'l' if sgn > 0 else 'r'}", "back", 6, 0.026, [sgn * 0.004, -0.105, 0.162], [[sgn * 0.02, -0.12, 0.168], [sgn * 0.036, -0.113, 0.18], [sgn * 0.044, -0.102, 0.196]],
                        lw=0.017, arch=0.3, blunt=3, stagger=0.15, clear=0.006, cmin0=0.0035, converge=0.1, splay=0.2))
        for i, x in enumerate((-0.024, -0.008, 0.008, 0.024)):
            gs.append(G(f"chin_{i}", "back", 5, 0.03, [x, cy + 0.004, cz - 0.012], [[x, cy + 0.01, cz + 0.014], [x * 1.1, cy + 0.016, cz + 0.042], [x * 1.1, cy + 0.02, cz + 0.072], [x, cy + 0.026, cz + 0.095]],
                        lw=0.02, arch=0.3, blunt=3, stagger=0.25, converge=0.35, clear=0.009, cmin0=0.007))
    elif name == "goatee":
        for i, x in enumerate((-0.014, 0.0, 0.014)):
            gs.append(G(f"chin_{i}", "back", 4, 0.026, [x, cy + 0.003, cz - 0.02], [[x, cy + 0.008, cz - 0.004], [x, cy + 0.014, cz + 0.014], [x * 0.9, cy + 0.02, cz + 0.03]],
                        lw=0.016, arch=0.3, blunt=3.5, stagger=0.2, converge=0.3, clear=0.008, cmin0=0.005))
        for sgn in (1, -1):
            gs.append(G(f"must_{'l' if sgn > 0 else 'r'}", "back", 2, 0.02, [sgn * 0.004, -0.105, 0.162], [[sgn * 0.02, -0.12, 0.17], [sgn * 0.034, -0.113, 0.184]], lw=0.022, arch=0.3, blunt=3, stagger=0.1, clear=0.007, cmin0=0.004, cling=True))
    elif name == "mustache":
        for sgn in (1, -1):
            gs.append(G(f"must_{'l' if sgn > 0 else 'r'}", "back", 6, 0.026, [sgn * 0.004, -0.105, 0.162], [[sgn * 0.02, -0.12, 0.168], [sgn * 0.036, -0.113, 0.178], [sgn * 0.043, -0.102, 0.192]],
                        lw=0.016, arch=0.3, blunt=3, stagger=0.15, clear=0.006, cmin0=0.0035, converge=0.1, splay=0.2))
    return gs


def build_beard(name, renders=True):
    import bpy
    import bmesh
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    sex = "M"
    c = bh.load_scene(sex)
    sp = BEARD_STYLE[name]
    me = c.face.data
    # the jaw bone of the face rig (the shell and the chin locks follow it)
    bpy.ops.import_scene.fbx(filepath=str(ROOT / "unreal" / "Source_models" / "dice_male" / "face.fbx"))
    jaw = None
    for o in list(bpy.data.objects):
        if o.type == "ARMATURE":
            b = o.data.bones.get("FACIAL_C_Jaw")
            if b:
                jaw = (Vector(b.head_local) * 0.01, Vector(b.tail_local) * 0.01)
        if o not in (c.face, c.body):
            bpy.data.objects.remove(o, do_unlink=True)
    me.calc_loop_triangles()
    co = np.array([v.co[:] for v in me.vertices])
    dzv = c.z_top - co[:, 2]
    PV = np.stack([np.abs(co[:, 0]), dzv], axis=1)
    sd = beard_sd(name, PV)
    tris = [t.vertices[:] for t in me.loop_triangles if me.polygons[t.polygon_index].material_index == 0 and all(sd[i] > 0.0006 and co[i, 1] < c.c.y + 0.08 for i in t.vertices)]
    used = sorted({i for t in tris for i in t})
    remap = {v: k for k, v in enumerate(used)}
    base_pos = co[used]
    base_tris = np.array([[remap[i] for i in t] for t in tris])

    def make_shell(target):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in base_pos]
        for t in base_tris:
            try:
                bm.faces.new([vs[i] for i in t])
            except ValueError:
                pass
        m2 = bpy.data.meshes.new("bs")
        bm.to_mesh(m2)
        bm.free()
        ob = bpy.data.objects.new("bs", m2)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ratio = min(1.0, target / max(len(m2.polygons), 1))
        if ratio < 1.0:
            md = ob.modifiers.new("d", "DECIMATE")
            md.ratio = ratio
            bpy.ops.object.modifier_apply(modifier="d")
        m2 = ob.data
        pos = np.array([v.co[:] for v in m2.vertices])
        tr = np.array([p.vertices[:] for p in m2.polygons if len(p.vertices) == 3])
        bpy.data.objects.remove(ob, do_unlink=True)
        return pos, tr

    def shell_geom(target):
        pos, tr = make_shell(target)
        P = np.zeros_like(pos)
        sdv = np.zeros(len(pos))
        for i, p in enumerate(pos):
            loc, nrm, _, _ = c.head_bvh.find_nearest(Vector(p))
            sdv[i] = beard_sd(name, np.array([[abs(loc.x), c.z_top - loc.z]]))[0]
            t = sp["th"] * float(bh.smoothstep(0.0, sp["fe"], sdv[i]))
            P[i] = np.array(loc + nrm * (0.0014 + t))
        # keep every triangle centre outside the skin (coarse LODs cut across the curved surface)
        for _ in range(4):
            for t in tr:
                cen = P[t].mean(axis=0)
                loc, nrm, _, dist = c.head_bvh.find_nearest(Vector(cen))
                sgn = (Vector(cen) - loc).dot(nrm)
                if sgn < 0.0009:
                    for i in t:
                        l2, n2, _, _ = c.head_bvh.find_nearest(Vector(P[i]))
                        P[i] = P[i] + np.array(n2) * (0.0009 - sgn + 0.0003)
        return P, tr, sdv

    # LOD0 shell -> collider for the locks
    P0, T0, sd0 = shell_geom(BEARD_LOD[0]["shell"])
    verts = [Vector(v) for v in P0]
    c.shell_bvh = BVHTree.FromPolygons(verts, [tuple(int(i) for i in t) for t in T0], epsilon=0.0)
    style = copy.deepcopy(bh.STYLES["quiff_short"])
    pcol = PAL[BEARD_STYLE[name]["col"][0]], PAL[BEARD_STYLE[name]["col"][1]]
    style.update(color_root=pcol[0][0], color_tip=pcol[1][1], arch=0.4, wave=0.0008, seed=100 + BEARD_ORDER.index(name))
    mat = bh.hair_material(style, "M_Beard_" + name)
    STATE.update(key=(name, sex), frame="raw", cut=None)
    guides = beard_guides(c, name)
    bh.build_shell_bvh = lambda c_, s_: None
    locks = bh.make_locks_guided(c, style, None, guides, BEARD_LOD[0]["locks"]) if guides else []
    print("BEARD", name, "shell tris", len(T0), "locks", len(locks))
    obs, report = [], {}
    for lod, spec in enumerate(BEARD_LOD):
        P, T, sdv = P0, T0, sd0
        if lod:
            P, T, sdv = shell_geom(spec["shell"])
        n = len(P)
        dzs = c.z_top - P[:, 2]
        theta = np.degrees(np.arctan2(P[:, 0], -(P[:, 1] - c.c.y)))
        feather = bh.smoothstep(0.0, max(sp["fe"] * 0.8, 0.004), sdv)
        col = np.stack([np.zeros(n), np.clip(dzs / c.H, 0, 1), feather, np.zeros(n)], axis=1)
        uv0 = np.stack([0.25 + P[:, 0] * 2.6, 1.0 - dzs / 0.3], axis=1)
        uv1 = np.stack([np.full(n, 0.1), np.full(n, 0.5)], axis=1)
        parts = [dict(pos=P, tris=T, uv0=uv0, uv1=uv1, col=col, U=np.zeros(n), kind="shell", lock=None)]
        lk = locks[: spec["locks"]]
        if lk:
            seg = bh.tune_rows(c, style, lk, spec["cols"], 1.0, max(spec["total"] - len(T), 60), c.cuts)
            for l in lk:
                r = bh.ribbon(c, style, l, max(3, int(round(l["L"] / seg))), spec["cols"], 1.0, c.cuts)
                r["kind"] = "lock"
                r["lock"] = l
                parts.append(r)
        # object with head / jaw weights
        pos = np.concatenate([p["pos"] for p in parts])
        pos = check_clear(f"beard_{name}", lod, c, pos)
        offs = np.cumsum([0] + [len(p["pos"]) for p in parts])
        tr = np.concatenate([p["tris"] + o for p, o in zip(parts, offs)])
        uv0 = np.concatenate([p["uv0"] for p in parts])
        uv1 = np.concatenate([p["uv1"] for p in parts])
        colv = np.concatenate([p["col"] for p in parts])
        m = bpy.data.meshes.new(f"Beard_{name}_LOD{lod}")
        m.from_pydata([tuple(v) for v in pos], [], [tuple(int(i) for i in t) for t in tr])
        m.update()
        for poly in m.polygons:
            poly.use_smooth = True
        for nm, uv in (("UV0", uv0), ("UV1", uv1)):
            layer = m.uv_layers.new(name=nm)
            layer.data.foreach_set("uv", np.array([uv[l.vertex_index] for l in m.loops], dtype=np.float32).ravel())
        ca = m.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
        ca.data.foreach_set("color", np.array([colv[l.vertex_index] for l in m.loops], dtype=np.float32).ravel())
        m.materials.append(mat)
        ob = bpy.data.objects.new(f"Beard_{name}_LOD{lod}", m)
        bpy.context.scene.collection.objects.link(ob)
        vg_head = ob.vertex_groups.new(name="head")
        vg_jaw = ob.vertex_groups.new(name="FACIAL_C_Jaw")
        dzall = c.z_top - pos[:, 2]
        jw = bh.smoothstep(0.175, 0.23, dzall) * 0.92
        for vi in range(len(pos)):
            if jw[vi] > 1e-3:
                vg_jaw.add([vi], float(jw[vi]), "REPLACE")
            vg_head.add([vi], float(1.0 - jw[vi]), "REPLACE")
        ob.hide_render = lod != 0
        ob.hide_viewport = lod != 0
        obs.append(ob)
        report[f"LOD{lod}"] = dict(tris=len(m.polygons), verts=len(m.vertices), locks=len(lk), shell_tris=len(T), max_influences=2)
        print("LOD", lod, report[f"LOD{lod}"])
    out_dir = OUT / "beards" / name
    out_dir.mkdir(parents=True, exist_ok=True)
    if renders:
        co_ = bh.setup_preview(c, obs[0])
        RENDERS.mkdir(parents=True, exist_ok=True)
        for nm, az in (("a", 34), ("b", 90), ("c", 0)):
            bh.aim(co_, c, az, dist=0.62, dz=-0.07)
            bh.render(RENDERS / f"beard_{name}_{nm}.png")
    # rig + export
    rig = bh.make_armature(c, {})
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    if jaw is not None:
        jb = rig.data.edit_bones.new("FACIAL_C_Jaw")
        jb.head, jb.tail = jaw[0], jaw[1] if (jaw[1] - jaw[0]).length > 1e-5 else jaw[0] + Vector((0, -0.02, 0))
        jb.parent = rig.data.edit_bones["head"]
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in obs:
        o.hide_render = False
        o.hide_viewport = False
    for o in (c.face, c.body):
        bpy.data.objects.remove(o, do_unlink=True)
    # export_fbx names files SKM_Hair_<tag>; write beards under SKM_Beard_
    grow = Matrix.Scale(100, 4)
    bpy.context.scene.unit_settings.scale_length = 0.01
    rig.data.transform(grow)
    for o in obs:
        o.data.transform(grow)
        o.parent = rig
        o.matrix_parent_inverse = Matrix.Identity(4)
        md = o.modifiers.new("Armature", "ARMATURE")
        md.object = rig
    for i, o in enumerate(obs):
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        o.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(filepath=str(out_dir / f"SKM_Beard_{name}_LOD{i}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                                 use_mesh_modifiers=False, mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE", colors_type="LINEAR",
                                 path_mode="COPY", embed_textures=False)
    meta = dict(beard=name, title=BEARD_TITLES[name], sex="M", bones=["head", "FACIAL_C_Jaw"], lods=report, units_fbx="cm", crown_z_m=c.z_top, H_LONG_m=c.H,
                vertex_color="Col: R=rootToTip U, G=fall (dz/H), B=feather alpha, A=lock id (0 on shell)", weights="head + FACIAL_C_Jaw by height (jaw weight 0 above dz .175 -> .92 below .23)")
    (out_dir / "hair_meta.json").write_text(json.dumps(meta, indent=1))
    return meta


# ======================================================================================================================================
# clearance check: no vertex of the hair / beard inside the head skin (her_skin / his_skin body for locks)
# ======================================================================================================================================
CHECK = {}


def _push(bvh, pos, margin=0.0012, trig=-0.0003, rounds=3):
    """Pushes every vertex whose signed distance to the surface is below `trig` out to `margin` along that surface's normal (a few rounds: concave folds)."""
    from mathutils import Vector
    n_total = 0
    for rd in range(rounds):
        moved = 0
        for i, p in enumerate(pos):
            v = Vector(p)
            loc, nrm, _, dist = bvh.find_nearest(v)
            if loc is not None and dist < 0.03 and (v - loc).dot(nrm) < trig:
                q = loc + nrm * margin
                pos[i] = (q.x, q.y, q.z)
                moved += 1
        n_total += moved if rd == 0 else 0
        if not moved:
            break
    return n_total


def _worst(bvh, pos):
    from mathutils import Vector
    w, nbad = 9.0, 0
    for p in pos:
        v = Vector(p)
        loc, nrm, _, dist = bvh.find_nearest(v)
        if loc is not None and dist < 0.03:
            sd = (v - loc).dot(nrm)
            w = min(w, sd)
            nbad += sd < -0.0005
    return w, nbad


def check_clear(key, lod, c, pos, fix=True):
    """Pushes vertices inside the head skin / body 1.2 mm out (3 rounds), then re-measures; returns the fixed positions."""
    pos = np.array(pos, dtype=float)
    wh0, nh0 = _worst(c.head_bvh, pos)
    wb0, nb0 = _worst(c.body_bvh, pos)
    if fix:
        _push(c.head_bvh, pos)
        _push(c.body_bvh, pos, margin=0.0008, trig=-0.0005)
        _push(c.head_bvh, pos)
    wh, nh = _worst(c.head_bvh, pos)
    wb, nb = _worst(c.body_bvh, pos)
    CHECK.setdefault(key, {})[f"LOD{lod}"] = dict(
        inside_head_before_fix=int(nh0), inside_head_after_fix=int(nh), min_signed_dist_head_mm_before=round(wh0 * 1000, 2) if wh0 < 9 else None,
        min_signed_dist_head_mm=round(wh * 1000, 2) if wh < 9 else None, body_penetrations_before=int(nb0), body_penetrations=int(nb),
        min_signed_dist_body_mm=round(wb * 1000, 2) if wb < 9 else None)
    f = GATED / "roster_check.json"
    old = json.loads(f.read_text()) if f.exists() else {}
    old[key] = CHECK[key]
    f.write_text(json.dumps(old, indent=1))
    return pos



def verify_all():
    """Re-import every roster FBX (Blender): tris, influences (<= 4, sum 1), bones, colour ranges, cm scale -> library/gated/S109/roster_verify.json"""
    import bpy
    res = {}
    files = sorted((OUT).glob("[FM]/*/SKM_Hair_*_LOD*.fbx")) + sorted((OUT / "beards").glob("*/SKM_Beard_*_LOD*.fbx"))
    for f in files:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(f))
        ob = [o for o in bpy.data.objects if o.type == "MESH"][0]
        arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
        me = ob.data
        me.calc_loop_triangles()
        vg = {g.index: g.name for g in ob.vertex_groups}
        infl, bad = [], 0
        for v in me.vertices:
            ws = [g.weight for g in v.groups if g.weight > 1e-5]
            infl.append(len(ws))
            bad += abs(sum(ws) - 1.0) > 1e-3
        co = np.array([v.co[:] for v in me.vertices])
        ca = me.color_attributes[0]
        arr = np.zeros(len(ca.data) * 4, dtype=np.float32)
        ca.data.foreach_get("color", arr)
        arr = arr.reshape(-1, 4)
        key = f.parent.parent.name + "/" + f.parent.name + "/" + f.name
        res[key] = dict(tris=len(me.loop_triangles), verts=len(me.vertices), max_influences=max(infl), bad_weight_sum=int(bad), bones=len(arm.data.bones),
                        uv=[u.name for u in me.uv_layers], colour=[c.name for c in me.color_attributes], col_min=[round(float(x), 2) for x in arr.min(0)],
                        col_max=[round(float(x), 2) for x in arr.max(0)], z_cm=[round(float(co[:, 2].min()), 1), round(float(co[:, 2].max()), 1)])
        print("VERIFY", key, res[key]["tris"], res[key]["max_influences"], res[key]["bad_weight_sum"])
    (GATED / "roster_verify.json").write_text(json.dumps(res, indent=1))


# ======================================================================================================================================
# sheets (system Python + PIL): columns = 4 styles, row 0 = front 3/4, row 1 = back 3/4
# ======================================================================================================================================
def _sheet(items, path, W=560, Hh=745):
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("arial.ttf", 26)
    except Exception:
        font = ImageFont.load_default()
    sh = Image.new("RGB", (W * len(items), Hh * 2), (30, 30, 30))
    d = ImageDraw.Draw(sh)
    for ci, (label, fa, fb) in enumerate(items):
        for r, f in enumerate((fa, fb)):
            if f and Path(f).exists():
                sh.paste(Image.open(f).convert("RGB").resize((W, Hh)), (ci * W, r * Hh))
        d.text((ci * W + 10, 8), label, fill=(240, 240, 240), font=font)
        d.text((ci * W + 10, Hh + 8), label + " · back", fill=(200, 200, 200), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    sh.save(path)
    print("sheet", path)


def make_sheets(verdicts=None):
    verdicts = verdicts or {}
    for sx in "FM":
        for part, names in enumerate((ORDER[:4], ORDER[4:])):
            items = []
            for n in names:
                v = verdicts.get(f"{sx}:{n}", "")
                items.append((f"{'F' if sx == 'F' else 'M'} · {TITLES[n]}" + (f" [{v}]" if v else ""), RENDERS / f"{n}_{sx}_a.png", RENDERS / f"{n}_{sx}_b.png"))
            _sheet(items, GATED / f"hair_roster_{sx}_{part + 1}_4x2.png")
    # the brief's overview: F row over M row would be 4x2 per half; columns = style, rows = F / M (front 3/4)
    for part, names in enumerate((ORDER[:4], ORDER[4:])):
        from PIL import Image, ImageDraw, ImageFont
        W, Hh = 560, 745
        font = ImageFont.truetype("arial.ttf", 26)
        sh = Image.new("RGB", (W * 4, Hh * 2), (30, 30, 30))
        d = ImageDraw.Draw(sh)
        for ci, n in enumerate(names):
            for r, sx in enumerate("FM"):
                f = RENDERS / f"{n}_{sx}_a.png"
                if f.exists():
                    sh.paste(Image.open(f).convert("RGB").resize((W, Hh)), (ci * W, r * Hh))
                d.text((ci * W + 10, r * Hh + 8), f"{sx} · {TITLES[n]}", fill=(240, 240, 240), font=font)
        out = GATED / ("hair_roster_F_M_4x2.png" if part == 0 else "hair_roster_F_M_4x2_b.png")
        sh.save(out)
        print("sheet", out)
    beards = [("stubble", "Stubble / Short Boxed"), ("full_trimmed", "Full Trimmed"), ("heavy_survivor", "Heavy Survivor"), ("goatee", "Goatee"), ("mustache", "Mustache")]
    if (RENDERS / "beard_stubble_a.png").exists():
        items = [(t, RENDERS / f"beard_{k}_a.png", RENDERS / f"beard_{k}_b.png") for k, t in beards[:4]]
        _sheet(items, GATED / "beards_4x2.png")
        _sheet([(beards[4][1], RENDERS / "beard_mustache_a.png", RENDERS / "beard_mustache_b.png")], GATED / "beards_5_1x2.png")


LENGTHS = (0.15, 0.3, 0.5, 0.75, 1.0)


def make_length_sheet(n="center_part", sx="F"):
    """5 lengths x (front 3/4, back 3/4) of one style."""
    from PIL import Image, ImageDraw, ImageFont
    W, Hh = 480, 640
    font = ImageFont.truetype("arial.ttf", 26)
    sh = Image.new("RGB", (W * len(LENGTHS), Hh * 2), (30, 30, 30))
    d = ImageDraw.Draw(sh)
    for r, view in enumerate("ab"):
        for ci, ln in enumerate(LENGTHS):
            f = RENDERS / f"{n}_{sx}_{n}_{sx}_len{int(ln * 100):03d}_{view}.png"
            if f.exists():
                sh.paste(Image.open(f).convert("RGB").resize((W, Hh)), (ci * W, r * Hh))
            d.text((ci * W + 10, r * Hh + 8), f"{sx} · {TITLES[n]} · Length {ln:.2f}" + ("" if view == "a" else " · back"), fill=(240, 240, 240), font=font)
    out = GATED / f"lengths_{sx}_{n}_5x2.png"
    sh.save(out)
    print("sheet", out)


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["hair", "beards", "lengths", "verify"])
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--length", type=float, default=None)
    a = ap.parse_args(argv)
    if a.mode == "hair":
        todo = [(n, s) for n in ORDER for s in "FM"]
        if a.only:
            def keep(n, s):
                return any((x == n) or (x == f"{s}:{n}") for x in a.only)
            todo = [(n, s) for (n, s) in todo if keep(n, s)]
        for n, s in todo:
            print("ROSTER", n, s)
            build_hair_style(n, s, length=a.length)
    elif a.mode == "beards":
        for n in BEARD_ORDER:
            if a.only and n not in a.only:
                continue
            print("ROSTER beard", n)
            build_beard(n)
    elif a.mode == "verify":
        verify_all()
    elif a.mode == "lengths":
        for spec in a.rest:
            for item in spec.split(","):
                s, n = item.split(":")
                STATE["lenmode"] = True
                for ln in LENGTHS:
                    build_hair_style(n, s, length=ln, out_root=GATED / "_work" / "lengths" / f"{n}_{s}_{int(ln * 100):03d}", tag=f"{n}_{s}_len{int(ln * 100):03d}",
                                     renders=True)


if __name__ == "__main__":
    if "--sheet" in sys.argv and bpy is None:
        make_sheets()
        if (RENDERS / "center_part_F_center_part_F_len015_a.png").exists():
            make_length_sheet()
    elif bpy is not None and "--" in sys.argv:
        main(sys.argv[sys.argv.index("--") + 1:])
