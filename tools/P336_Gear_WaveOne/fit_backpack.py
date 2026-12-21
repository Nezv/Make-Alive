"""P336: backpack rigid on spine_03: turned to face -y, scaled, set against the back with the harness arch on the
shoulders; the harness is let out of the body; every weight is 1.0 on spine_03."""
import numpy as np

import gearlib as gl
from fit_vest import body_info


def fit(name, it, sex, bd, Vw, Fw, E, deg, tex):
    bi = body_info(bd)
    B, BT, Wb, J = bd['B'], bd['BT'], bd['Wb'], bd['J']
    scale = it['scale'][sex]
    clear = it['clear_body']
    P = Vw * np.array([-1.0, -1.0, 1.0]) * scale
    z0, z1 = J['spine_03'][2] + 0.02, J['spine_04'][2] + 0.10
    m = (np.abs(B[:, 0]) < 0.06) & (B[:, 2] > z0) & (B[:, 2] < z1) & (bi['armw'] < 0.2)
    y_back = float(np.percentile(B[m, 1], 95))
    T = np.array([0.0, y_back + 0.012, bi['b_top'] + 0.006 - 0.938 * scale])
    P = P + T
    P0 = P.copy()
    bvh = gl.bvh_of(B, BT)
    P, moved, worst = gl.clear_of(P, lambda X: gl.sd_body(X, B, bvh, reach=0.12), clear, E, deg, rounds=4)
    mv = np.linalg.norm(P - P0, axis=1)
    W = np.zeros((len(Vw), len(bd['groups'])), np.float32)
    W[:, bd['groups'].index(it['bone'])] = 1.0
    rep = dict(kind='backpack', bone=it['bone'], scale=scale, offset=[round(float(x), 4) for x in T],
               y_back=round(y_back, 4), clear=clear, moved=int(moved), deepest_in_mm=round(-worst * 1000, 1),
               moved_mean_mm=round(float(mv.mean()) * 1000, 2), moved_max_mm=round(float(mv.max()) * 1000, 1))
    gl.log(name, sex, 'FIT', rep)
    return P, W, rep
