"""Which triangles of the Tripo jacket are the mannequin (P258, Wave Four). Plain Python with NumPy and SciPy.

    python tools/P258_Clothes_WaveFour/jacket/segment.py

The source is one closed surface: the jacket's outside, fused to a dress form that shows in the open front, inside the
collar (the neck), under the hem (a flat cut) and as a disc at the back of each cuff. The form is smooth and the jacket
is not, and where one meets the other the surface creases. So the triangles are grouped into smooth regions (no edge
between neighbours bends more than ANGLE), and the form is the smooth region under the open front (one seed point on
the sternum); it runs on, uncreased, up the neck and round under the hem. The cuff discs are the two small flat regions
facing down out of the cuffs. Whatever else ends up cut off from the jacket by those (the navel, specks) goes too.

Reads cache/mesh.npz (prep.py). Writes cache/keep.npy: one flag per source triangle, True where it is jacket.
"""
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.csgraph as cg

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / 'work/gated/P258_jacket/cache'
ANGLE = 4.0                 # degrees: the most a smooth region bends from one triangle to the next
SEED = (0.0, 0.45)          # x, z of the sternum in source units (z up, front is -y); the frontmost surface there is the form

d = np.load(CACHE / 'mesh.npz')
co, tri = d['co'].astype(np.float64), d['tri']
_, first, inv = np.unique(np.round(co / 1e-6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
V, T = co[first], inv.ravel()[tri]
F, n = len(T), len(V)
a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
cross = np.cross(b - a, c - a)
area = np.linalg.norm(cross, axis=1) / 2
N = cross / np.maximum(2 * area, 1e-20)[:, None]
centre = (a + b + c) / 3

edges = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
face = np.tile(np.arange(F), 3)
order = np.argsort(edges[:, 0] * n + edges[:, 1], kind='stable')
key = (edges[:, 0] * n + edges[:, 1])[order]
if not (key[0::2] == key[1::2]).all() or len(np.unique(key)) * 2 != len(key):
    raise SystemExit('SEGMENT the source is not a closed two-manifold surface')
f1, f2 = face[order][0::2], face[order][1::2]
bend = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', N[f1], N[f2]), -1, 1)))


def regions(join):
    g = sp.coo_matrix((np.ones(join.sum()), (f1[join], f2[join])), shape=(F, F))
    return cg.connected_components(g, directed=False)[1]


label = regions(bend < ANGLE)
size = np.bincount(label, weights=area)
up = np.bincount(label, weights=N[:, 2] * area) / np.maximum(size, 1e-20)
flat = np.linalg.norm(np.stack([np.bincount(label, weights=N[:, k] * area) for k in range(3)], 1), axis=1) / np.maximum(size, 1e-20)
mid = np.stack([np.bincount(label, weights=centre[:, k] * area) for k in range(3)], 1) / np.maximum(size, 1e-20)[:, None]

front = []                  # the frontmost triangle every 5 mm down the sternum; most of them are on the form
for z in np.arange(SEED[1] - 0.1, SEED[1] + 0.1, 0.005):
    near = np.where((np.abs(centre[:, 0] - SEED[0]) < 0.01) & (np.abs(centre[:, 2] - z) < 0.0025))[0]
    if len(near):
        front.append(label[near[np.argmin(centre[near, 1])]])
votes, count = np.unique(front, return_counts=True)
form = votes[np.argmax(count)]
print(f'SEGMENT {count.max()} of {len(front)} sternum samples on one region')
print(f'SEGMENT form region: {size[form]:.4f} of {area.sum():.4f} source units², '
      f'z {centre[label == form, 2].min():.3f}-{centre[label == form, 2].max():.3f}')
if not 0.25 < size[form] < 0.6:
    raise SystemExit('SEGMENT the seed did not land on the form')

caps = np.where((flat > 0.95) & (size > 0.0008) & (size < 0.006) & (mid[:, 2] < 0.15) & (up < -0.8))[0]
print('SEGMENT cuff discs:', [(int(k), round(float(size[k]), 5), mid[k].round(3).tolist()) for k in caps])
if len(caps) != 2 or np.sign(mid[caps[0], 0]) == np.sign(mid[caps[1], 0]):
    raise SystemExit('SEGMENT expected one disc in each cuff')

drop = np.isin(label, [form, *caps])
rest = ~drop
pieces = regions(rest[f1] & rest[f2])
main = np.argmax(np.bincount(pieces, weights=area * rest))
cut_off = rest & (pieces != main)
print(f'SEGMENT cut off with the form: {cut_off.sum()} triangles in {len(np.unique(pieces[cut_off]))} pieces')
keep = rest & ~cut_off
print(f'SEGMENT keep {keep.sum()} of {F} triangles ({area[keep].sum():.4f} source units²)')
np.save(CACHE / 'keep.npy', keep)
