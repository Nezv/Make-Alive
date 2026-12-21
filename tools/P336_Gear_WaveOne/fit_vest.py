"""P336: torso gear (vests): scaled to the chest girth with ease, resting on the shoulders, let out off the trunk by a
smooth membrane, weights from the nearest skin faces."""
import numpy as np

import gearlib as gl


def body_info(bd):
    arm = gl.body_arms(bd)
    armw = arm[1] + arm[-1]
    J = bd['J']
    size = (J['neck_01'][2] - J['pelvis'][2]) / (1.431 - 0.928)
    B = bd['B']
    band = (0.10 * size, 0.14 * size)
    b_top = B[(np.abs(B[:, 0]) > band[0]) & (np.abs(B[:, 0]) < band[1]) &
              (np.abs(B[:, 1] - J['neck_01'][1]) < 0.06), 2].max()
    trunk_faces = (armw[bd['BT']].max(1) <= 0.35)
    return dict(armw=armw, arm=arm, size=size, b_top=float(b_top), trunk_faces=trunk_faces)


def girth(P):
    return float(np.percentile(np.abs(P[:, 0]), 97)), float((np.percentile(P[:, 1], 98) - np.percentile(P[:, 1], 2)) / 2)


def fit(name, it, sex, bd, Vw, Fw, E, deg, tex):
    bi = body_info(bd)
    B, BT, Wb, J, size = bd['B'], bd['BT'], bd['Wb'], bd['J'], bi['size']
    tf = bi['trunk_faces']
    Tt = BT[tf]
    bvh_t = gl.bvh_of(B, Tt)
    clear = it.get('clear_body', 0.008)

    def field(P):
        return gl.sd_body(P, B, bvh_t, reach=0.18)

    armpit_b = J['upperarm_l'][2] - 0.08 * size
    bm = (B[:, 2] > armpit_b - 0.06) & (B[:, 2] < armpit_b) & (bi['armw'] < 0.3)
    b_hw, b_hd = girth(B[bm])
    zmax = float(Vw[:, 2].max())
    gm = (Vw[:, 2] > zmax - 0.16) & (Vw[:, 2] < zmax - 0.10)
    g_hw, g_hd = girth(Vw[gm])
    s0 = it['ease'] * (b_hw + b_hd) / (g_hw + g_hd)
    probe = np.random.default_rng(1).choice(len(Vw), min(2200, len(Vw)), replace=False)
    best = None
    for sc in s0 * np.linspace(0.96, 1.06, 5):
        dz = bi['b_top'] + 0.006 - zmax * sc
        for dy in np.arange(-0.05, 0.051, 0.01):
            P = Vw[probe] * sc + np.array([0.0, dy, dz])
            sd, _ = gl.sd_body(P, B, bvh_t, reach=0.25)
            ok = np.isfinite(sd)
            pen = np.maximum(0.0, clear - sd[ok])
            gap = np.maximum(0.0, sd[ok] - clear)
            c = float((pen ** 2).mean() + 0.1 * (gap ** 2).mean())
            if best is None or c < best[0]:
                best = (c, sc, dy, dz, float(np.percentile(pen, 99)), float(np.median(gap)))
    cost, scale, dy, dz, pen99, gap50 = best
    P = Vw * scale + np.array([0.0, dy, dz])
    P0 = P.copy()
    P, moved, worst = gl.clear_of(P, field, clear, E, deg, rounds=5)
    mv = np.linalg.norm(P - P0, axis=1)
    W, _ = gl.transfer(P, B, Tt, Wb)
    W = gl.top(gl.smooth_W(W, E, 2, 0.5), 4)
    sd, _ = gl.sd_body(P, B, bvh_t, reach=0.10)
    rep = dict(kind='vest', ease=it['ease'], girth_body=[round(b_hw, 4), round(b_hd, 4)], girth_src=[round(g_hw, 4), round(g_hd, 4)],
               scale=round(float(scale), 4), dy=float(dy), dz=round(float(dz), 4), b_top=round(bi['b_top'], 4),
               clear=clear, moved=int(moved), deepest_in_mm=round(-worst * 1000, 1),
               moved_mean_mm=round(float(mv.mean()) * 1000, 2), moved_max_mm=round(float(mv.max()) * 1000, 1),
               inside_rest=int((sd < -0.002).sum()))
    gl.log(name, sex, 'FIT', {k: rep[k] for k in ('scale', 'dy', 'dz', 'moved', 'deepest_in_mm', 'moved_max_mm', 'inside_rest')})
    return P, W, rep
