"""Which triangles of a Tripo garment to keep (P258, Wave Four). Plain Python with NumPy and SciPy.

    python tools/P258_Clothes_WaveFour/garment/segment.py          (P258_ITEM picks the garment: items.py)

Both kinds of source are one closed surface, and both are cut by its creases: the triangles are grouped into smooth
regions (no edge between neighbours bends more than ANGLE).

`form` (the jacket): the jacket's outside, fused to a dress form that shows in the open front, inside the collar (the
neck), under the hem (a flat cut) and as a disc at the back of each cuff. The form is smooth and the jacket is not, and
where one meets the other the surface creases. The form is the smooth region under the open front (one seed point on
the sternum); it runs on, uncreased, up the neck and round under the hem. The cuff discs are the two small flat regions
facing down out of the cuffs. Whatever else ends up cut off from the jacket by those (the navel, specks) goes too.

`shell` (the sweatshirt): no form. The body and the hood are cloth with two walls, outside and inside, joined round the
hem and the hood's opening; the sleeves are solid, closed at the cuffs with a shallow cup. The inside goes (the wearer
covers it), so the garment ends up one layer open at the hem, the hood and the cuffs. sides.py has measured, face by face,
how open each wall is; each smooth region sums the votes (when the sum reaches DECIDE), regions without one
take the side of the nearest decided region across the fewest creases, and then any piece of either side smaller than
SPECK is turned over. Insides nothing outside sees into (the kangaroo pocket's two tunnels, mean openness under SHUT)
stay: cutting them would leave slits to close. The outside is the largest piece left; everything else goes (the inside
and the cuff cups).

A shell's vote alone misread parts of the hem (a torn-looking edge in the game), so it is corrected by how much of each
face really shows from outside (162 directions, a depth buffer each), and the border between outside and inside is evened
out. The visible mesh then also keeps BAND of the inside behind every opening: the cut is up inside the hem, the cuffs and
the hood, and the edge that shows is Tripo's own turned cloth, with its thickness.

Reads cache/mesh.npz (prep.py) and, for a shell, cache/sides.npz. Writes cache/keep.npy and cache/band.npy: one flag per
source triangle each, True for the outside (fit.py's grid is made of it) and for what the visible mesh keeps.
"""
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.csgraph as cg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, ITEM  # noqa: E402

ANGLE = 4.0                 # degrees: the most a smooth region bends from one triangle to the next
SEED = (0.0, 0.45)          # form: x, z of the sternum in source units (z up, front is -y); the frontmost surface there
DECIDE = 0.5                # shell: summed vote a region needs to decide its side (a vote is the difference in openness
SHUT = 0.07                 # shell: an inside piece less open than this on average (a pocket) is kept: nothing sees in
ALONE_OUT, ALONE_IN, ALONE_WEIGHT = 0.6, 0.1, 0.3   # of two walls; a face with none behind it votes ALONE_WEIGHT when
                                                    # at least ALONE_OUT or under ALONE_IN of it is open)
SHOWS = 0.45                # shell: the share of a face's outward directions it is seen from that makes it outside
EVEN = 0.006                # m: the border between outside and inside is evened out over about this
BAND = 0.06                 # m of the inside kept behind the openings
SPECK = 0.002               # shell: source units², pieces smaller than this are turned over

d = np.load(CACHE / 'mesh.npz')
co, tri = d['co'].astype(np.float64), d['tri']
_, first, inv = np.unique(np.round(co / 1e-6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
V, T_all = co[first], inv.ravel()[tri]
flat_tri = (T_all[:, 0] == T_all[:, 1]) | (T_all[:, 1] == T_all[:, 2]) | (T_all[:, 2] == T_all[:, 0])
live = np.where(~flat_tri)[0]           # welded, a few triangles have two corners in one place: left out of the graph
T = T_all[live]
F, n = len(T), len(V)
a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
cross = np.cross(b - a, c - a)
area = np.linalg.norm(cross, axis=1) / 2
N = cross / np.maximum(2 * area, 1e-20)[:, None]
centre = (a + b + c) / 3

edges = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
face = np.tile(np.arange(F), 3)
key = edges[:, 0] * n + edges[:, 1]
order = np.argsort(key, kind='stable')
key, face = key[order], face[order]
uniq, start, count = np.unique(key, return_index=True, return_counts=True)
if (count == 1).any():
    raise SystemExit('SEGMENT the source has open edges: it is not one closed surface')
pair = start[count == 2]                # an edge joins its two triangles; the rare edge four triangles share joins none
f1, f2 = face[pair], face[pair + 1]
if (count != 2).any():
    print(f'SEGMENT {(count != 2).sum()} edges shared by more than two triangles join nothing')
bend = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', N[f1], N[f2]), -1, 1)))


def regions(join):
    g = sp.coo_matrix((np.ones(join.sum()), (f1[join], f2[join])), shape=(F, F))
    return cg.connected_components(g, directed=False)[1]


label = regions(bend < ANGLE)
size = np.bincount(label, weights=area)
up = np.bincount(label, weights=N[:, 2] * area) / np.maximum(size, 1e-20)
flat = np.linalg.norm(np.stack([np.bincount(label, weights=N[:, k] * area) for k in range(3)], 1), axis=1) / np.maximum(size, 1e-20)
mid = np.stack([np.bincount(label, weights=centre[:, k] * area) for k in range(3)], 1) / np.maximum(size, 1e-20)[:, None]


def shows(px=0.0015):
    """Per live face, the share of its outward directions (weighted by how squarely they meet it) it is seen from."""
    k = np.arange(162) + 0.5
    ph, th = np.arccos(1 - 2 * k / len(k)), np.pi * (1 + 5 ** 0.5) * k
    M, Nf = (centre * ITEM['scale']).astype(np.float32), N.astype(np.float32)
    seen, whole = np.zeros(F, np.float32), np.zeros(F, np.float32)
    for v in np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1).astype(np.float32):
        u = np.cross(v, [0, 0, 1] if abs(v[2]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        x, y = ((M @ u) / px).astype(np.int32), ((M @ np.cross(v, u)) / px).astype(np.int32)
        x, y, z, facing = x - x.min(), y - y.min(), M @ v, np.maximum(Nf @ v, 0)
        at = y * (int(x.max()) + 1) + x
        front = np.full(int(at.max()) + 1, -9.0, np.float32)
        np.maximum.at(front, at, z)
        seen += facing * (z > front[at] - 0.004)
        whole += facing
    return seen / np.maximum(whole, 1e-6)


def even(flag):
    """The flag's border evened out: averaged over the surface about EVEN far, and cut at a half again."""
    step = np.linalg.norm(centre[f1] - centre[f2], axis=1).mean() * ITEM['scale']
    x = flag.astype(np.float64)
    near = np.maximum(np.bincount(f1, minlength=F) + np.bincount(f2, minlength=F), 1)
    for _ in range(int((EVEN / step) ** 2)):
        x = 0.5 * x + 0.5 * (np.bincount(f1, x[f2], F) + np.bincount(f2, x[f1], F)) / near
    return x > 0.5


def main_piece(flag, hole):
    """The largest piece of the flag, with the pieces of the rest smaller than `hole` (source units²) filled in."""
    piece = regions(flag[f1] == flag[f2])
    size = np.bincount(piece, weights=area)
    flag = flag | (size[piece] < hole)
    piece = regions(flag[f1] == flag[f2])
    return flag & (piece == np.argmax(np.bincount(piece, weights=area * flag)))


def with_band(out):
    """`out` and the inside within BAND of it, walking over the surface."""
    far = np.linalg.norm(centre[f1] - centre[f2], axis=1) * ITEM['scale'] + 1e-9
    g = sp.coo_matrix((np.r_[far, far], (np.r_[f1, f2], np.r_[f2, f1])), shape=(F, F)).tocsr()
    border = np.unique(np.r_[f1[out[f1] != out[f2]], f2[out[f1] != out[f2]]])
    d = cg.dijkstra(g, indices=border, min_only=True, limit=BAND)
    return main_piece(out | (d < BAND), 0.002)


def form_keep():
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
    return rest & ~cut_off


def shell_keep():
    sides = np.load(CACHE / 'sides.npz')
    at = np.searchsorted(live, sides['face'])
    ok = (at < len(live)) & (live[np.minimum(at, len(live) - 1)] == sides['face'])
    paired = np.isfinite(sides['gap'])
    weight = np.where(paired, sides['mine'] - np.nan_to_num(sides['theirs']),          # back to back: the more open is out
                      np.where(sides['mine'] >= ALONE_OUT, ALONE_WEIGHT,                # no wall behind (the solid sleeves):
                               np.where(sides['mine'] < ALONE_IN, -ALONE_WEIGHT, 0)))  # wide open is out, shut in is in
    region = label[at[ok]]
    tally = np.bincount(region, weights=weight[ok], minlength=label.max() + 1)
    side = np.where(np.abs(tally) >= DECIDE, np.sign(tally), 0)[label]
    print(f'SEGMENT {int((np.abs(tally) >= DECIDE).sum())} of {label.max() + 1} smooth regions decided by vote, '
          f'{(side == 0).sum()} triangles left to their neighbours')
    known = np.where(side != 0)[0]
    cost = 1.0 + (bend / 10.0) ** 3            # a crease is dear to cross
    g = sp.coo_matrix((np.concatenate([cost, cost]), (np.concatenate([f1, f2]), np.concatenate([f2, f1]))), shape=(F, F))
    nearest = cg.dijkstra(g.tocsr(), indices=known, min_only=True, return_predecessors=True)[2]
    side = np.where(side == 0, side[nearest], side)
    for _ in range(8):
        same = side[f1] == side[f2]
        piece = regions(same)
        small = np.bincount(piece, weights=area)[piece] < SPECK
        if not small.any():
            break
        side = np.where(small, -side, side)
    out = side > 0
    inside = regions(~out[f1] & ~out[f2])
    sampled = np.zeros(F, bool)
    sampled[at[ok]] = True
    seen = np.zeros(F)
    seen[at[ok]] = sides['mine'][ok]
    size = np.bincount(inside, weights=area * ~out)
    shut = (np.bincount(inside, weights=seen * ~out) / np.maximum(np.bincount(inside, weights=sampled * ~out), 1) < SHUT)
    shut[np.argmax(size)] = False                   # the garment's own inside goes, however little of it shows
    pocket = shut[inside] & ~out & (size[inside] > 0)
    out |= pocket
    print(f'SEGMENT {len(np.unique(inside[pocket]))} shut insides stay (pockets: {area[pocket].sum():.4f} source units²)')
    piece = regions(out[f1] & out[f2])
    main = np.argmax(np.bincount(piece, weights=area * out))
    print(f'SEGMENT outside {area[out].sum():.4f}, inside {area[~out].sum():.4f} source units²; '
          f'{len(np.unique(piece[out & (piece != main)]))} stray outside pieces dropped')
    return out & (piece == main)


if ITEM['segment'] == 'form':
    keep = band = main_piece(even(form_keep()), 0.0005)
else:
    keep = shell_keep()
    keep = main_piece(even(keep | (shows() > SHOWS)), 0.0012 / ITEM['scale'] ** 2)     # smaller than a cuff's cup
    band = with_band(keep)
kept_corner = np.zeros(n, bool)
for name, flag in (('keep', keep), ('band', band)):
    whole = np.zeros(len(T_all), bool)
    whole[live] = flag
    kept_corner[:] = False
    kept_corner[T_all[whole].ravel()] = True
    whole[flat_tri] = kept_corner[T_all[flat_tri]].all(1)
    print(f'SEGMENT {name}: {whole.sum()} of {len(T_all)} triangles, {area[flag].sum() * ITEM["scale"] ** 2:.3f} m²')
    np.save(CACHE / f'{name}.npy', whole)
