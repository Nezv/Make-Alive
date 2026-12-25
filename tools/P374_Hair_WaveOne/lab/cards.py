"""Cards baked from the same groom, for the levels beyond the strands. Plain numpy, no Unreal, no PyTorch (Epic's own generator needs both).

    python cards.py <style.npz> <out folder> [--cards 160 --segments 5 --size 1024 --seed 1]

1. The strands are grouped into locks: by the file's own clumps when it has them, then k-means on the curve's shape until there are
   as many locks as cards. 2. Each lock gets one ribbon along its mean curve, as wide as the lock spreads (its widest direction, turned
   to lie along the head). 3. A share of the locks keeps its own picture in the atlas, the others borrow the nearest one's: each picture
   is the lock's own strands, drawn into the ribbon's space. Coverage, depth, the strand's direction, root-to-tip and a random number go
   into the two textures of Unreal's compact card layout (EHairTextureLayout::Layout2).
Out: cards.obj (cm, Blender's axes: Unreal's importer turns Y round), T0.png (tangent RGB, CoordU A), T1.png (coverage, depth, seed), cards.json."""
import argparse
import json
import pathlib
import time

import numpy as np
from PIL import Image

P = 16   # points every strand is resampled to


def resample(points, counts):
    first = np.concatenate([[0], np.cumsum(counts)[:-1]])
    out = np.empty((len(counts), P, 3), "f4")
    for n in np.unique(counts):
        rows = np.flatnonzero(counts == n)
        c = points[first[rows][:, None] + np.arange(n)]
        step = np.concatenate([np.zeros((len(rows), 1)), np.linalg.norm(np.diff(c, axis=1), axis=2).cumsum(1)], 1)
        t = np.linspace(0, 1, P)[None] * step[:, -1:]
        k = np.clip((step[:, None, :] <= t[:, :, None] + 1e-9).sum(2) - 1, 0, n - 2)
        r = np.arange(len(rows))[:, None]
        a, b = step[r, k], step[r, k + 1]
        w = ((t - a) / np.maximum(b - a, 1e-9))[..., None]
        out[rows] = c[r, k] * (1 - w) + c[r, k + 1] * w
    return out


def kmeans(x, k, rng, rounds=12):
    mid = x[rng.choice(len(x), k, replace=False)].copy()
    for _ in range(rounds):
        near = np.empty(len(x), "i4")
        for i in range(0, len(x), 4096):
            part = x[i:i + 4096]
            near[i:i + 4096] = ((part ** 2).sum(1)[:, None] - 2 * part @ mid.T + (mid ** 2).sum(1)[None]).argmin(1)
        for d in range(x.shape[1]):
            total = np.bincount(near, x[:, d], k)
            count = np.bincount(near, minlength=k)
            mid[:, d] = np.where(count > 0, total / np.maximum(count, 1), mid[:, d])
    return near


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def ribbon(lock, centre):
    """The lock's middle line, its side direction and half width at each of the P points."""
    mid = lock.mean(0)
    along = unit(np.gradient(mid, axis=0))
    out = unit(mid - centre)
    side = unit(np.cross(along, out))
    for i in range(1, P):
        if (side[i] * side[i - 1]).sum() < 0:
            side[i] = -side[i]
    side = unit(side + np.roll(side, 1, 0) * (np.arange(P)[:, None] > 0) + np.roll(side, -1, 0) * (np.arange(P)[:, None] < P - 1))
    across = ((lock - mid) * side).sum(2)
    half = np.maximum(np.percentile(np.abs(across), 92, axis=0) * 1.1, 0.0012)
    return mid, side, unit(np.cross(side, along)), half


def picture(lock, width, frame, w, h, rng):
    """The lock's strands seen flat on: h rows from root to tip, w across. Supersampled across, then averaged."""
    mid, side, up, half = frame
    ss = 4
    cover = np.zeros((h, w * ss), "f4")
    depth = np.zeros((h, w * ss), "f4")
    seed = np.zeros((h, w * ss), "f4")
    tan = np.zeros((h, w * ss, 3), "f4")
    rows = np.linspace(0, P - 1, h)
    lo = np.floor(rows).astype(int).clip(0, P - 2)
    f = (rows - lo)[None, :]
    x = ((lock - mid) * side).sum(2) / half
    z = ((lock - mid) * up).sum(2) / half.max()
    x, z = (v[:, lo] * (1 - f) + v[:, lo + 1] * f for v in (x, z))
    lean = np.gradient(x, axis=1) * half.mean() * h / 2 / max(np.linalg.norm(np.diff(mid, axis=0), axis=1).sum() * 1, 1e-4)
    px = (x * 0.48 + 0.5) * w * ss
    fat = np.maximum(width[:, None] * 0.5 * (1 - 0.6 * rows[None] / (P - 1)) / half[lo][None] * 0.48 * w * ss, 0.7)
    order = np.argsort(z.mean(1))          # far strands first, so near ones cover them
    r = np.arange(h)
    for s in order:
        v = rng.random()
        for o in range(-int(np.ceil(fat[s].max())), int(np.ceil(fat[s].max())) + 1):
            c = np.round(px[s] + o).astype(int)
            ok = (np.abs(c + 0.5 - px[s]) <= fat[s] + 0.5) & (c >= 0) & (c < w * ss)
            cover[r[ok], c[ok]] = 1
            depth[r[ok], c[ok]] = z[s][ok] * 0.5 + 0.5
            seed[r[ok], c[ok]] = v
            tan[r[ok], c[ok]] = np.stack([lean[s][ok], np.ones(ok.sum()), np.zeros(ok.sum())], 1)
    def down(a, weight):
        a = a.reshape(h, w, ss, -1)
        q = weight.reshape(h, w, ss, 1)
        return (a * q).sum(2) / np.maximum(q.sum(2), 1e-6)
    alpha = cover.reshape(h, w, ss).mean(2)
    return alpha, down(depth, cover)[..., 0], down(seed, cover)[..., 0], unit(down(tan, cover) + [0, 1e-6, 0])


def bleed(img, alpha, rounds=6):
    """The colours run on under the clear parts, so that smaller mips do not pick up black."""
    img, have = img.copy(), alpha > 0.02
    for _ in range(rounds):
        total, count = np.zeros_like(img), np.zeros(have.shape, "f4")
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            m = np.roll(have, d, ax)
            total += np.roll(img, d, ax) * m[..., None]
            count += m
        new = ~have & (count > 0)
        img[new] = total[new] / count[new][:, None]
        have |= new
    return img


def bake(npz, out, cards=160, segments=5, size=1024, pictures=64, seed=1):
    began = time.time()
    rng = np.random.default_rng(seed)
    g = dict(np.load(npz))
    drawn = np.flatnonzero(g["guide"] == 0)
    first = np.concatenate([[0], np.cumsum(g["counts"])[:-1]])
    counts = g["counts"][drawn]
    at = np.concatenate([np.arange(a, a + n) for a, n in zip(first[drawn], counts)])
    s = resample(g["points"][at], counts)
    width = g["width"][first[drawn]] / 100                     # metres, at the root
    centre = s[:, 0].mean(0) - [0, 0, 0.02]
    shape = np.concatenate([s[:, 0] * 1.6, s[:, P // 2], s[:, -1]], 1)
    if "clump" in g and len(np.unique(g["clump"][drawn])) > cards:
        ids, inv = np.unique(g["clump"][drawn], return_inverse=True)
        count = np.bincount(inv)
        mean = np.stack([np.bincount(inv, shape[:, d]) / count for d in range(shape.shape[1])], 1)
        lock = kmeans(mean, cards, rng)[inv]
    else:
        lock = kmeans(shape, cards, rng)
    use = [i for i in range(cards) if (lock == i).sum() >= 4]
    size_of = np.array([(lock == i).sum() for i in use])
    keep = [use[i] for i in np.argsort(-size_of)[:pictures]]
    cols = int(np.ceil(np.sqrt(len(keep) * 2)))
    rows = int(np.ceil(len(keep) / cols))
    w, h = size // cols, size // rows
    t0 = np.zeros((size, size, 4), "f4")
    t0[..., 1] = 1.0
    t1 = np.zeros((size, size, 3), "f4")
    where, frames = {}, {i: ribbon(s[lock == i], centre) for i in use}
    for n, i in enumerate(keep):
        x0, y0 = (n % cols) * w, (n // cols) * h
        who = np.flatnonzero(lock == i)
        if len(who) > 260:
            who = rng.choice(who, 260, replace=False)
        a, d, r, t = picture(s[who], width[who] * np.sqrt((lock == i).sum() / len(who)), frames[i], w - 4, h - 4, rng)
        t = bleed(t * 0.5 + 0.5, a)
        dr = bleed(np.stack([d, r], 2), a)
        t0[y0 + 2:y0 + h - 2, x0 + 2:x0 + w - 2, :3] = t
        t1[y0 + 2:y0 + h - 2, x0 + 2:x0 + w - 2] = np.dstack([a, dr])
        t0[y0:y0 + h, x0:x0 + w, 3] = np.linspace(0, 1, h)[:, None]
        where[i] = (x0 + 2, y0 + 2, w - 4, h - 4)
    feature = {i: np.concatenate([[len(np.flatnonzero(lock == i)) / 200], frames[i][3][[2, 8, 14]] * 40,
                                  [np.linalg.norm(np.diff(frames[i][0], axis=0), axis=1).sum() * 5]]) for i in use}
    v, vt, vn, faces = [], [], [], []
    for i in use:
        src = i if i in where else min(keep, key=lambda k: np.linalg.norm(feature[k] - feature[i]))
        x0, y0, pw, ph = where[src]
        mid, side, up, half = frames[i]
        flip = src != i and rng.random() < 0.5
        for q in range(segments + 1):
            t = q / segments * (P - 1)
            a = min(int(t), P - 2)
            f = t - a
            m, sd, hw, n = (z[a] * (1 - f) + z[a + 1] * f for z in (mid, side, half, up))
            bow = n * hw * 0.35
            for e, (off, lift) in enumerate(((-1, 0), (0, 1), (1, 0))):          # three across: a card is slightly bowed, never a flat slab
                v.append(m + sd * hw * off + bow * lift)
                vn.append(unit(n + sd * off * 0.5 + unit(m - centre)))
                u = (e / 2 if not flip else 1 - e / 2) * 0.96 + 0.02
                vt.append(((x0 + u * pw) / size, 1 - (y0 + q / segments * ph) / size))
        base = len(v) - 3 * (segments + 1)
        for q in range(segments):
            for e in range(2):
                a = base + q * 3 + e
                faces += [(a, a + 1, a + 4), (a, a + 4, a + 3)]
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    file = np.array(v) * 100                   # the importer turns Y round itself
    v = file * [1, -1, 1]
    with open(out / "cards.obj", "w") as f:
        f.writelines(f"v {a:.4f} {b:.4f} {c:.4f}\n" for a, b, c in file)
        f.writelines(f"vt {a:.5f} {b:.5f}\n" for a, b in vt)
        f.writelines(f"vn {a:.4f} {b:.4f} {c:.4f}\n" for a, b, c in vn)
        f.writelines("f " + " ".join(f"{i + 1}/{i + 1}/{i + 1}" for i in t) + "\n" for t in faces)
    Image.fromarray((t0.clip(0, 1) * 255).astype("u1"), "RGBA").save(out / "T0.png")
    Image.fromarray((t1.clip(0, 1) * 255).astype("u1")).save(out / "T1.png")
    info = {"cards": len(use), "triangles": len(faces), "pictures": len(keep), "size": size, "seconds": round(time.time() - began, 1),
            "lo": v.min(0).round(3).tolist(), "hi": v.max(0).round(3).tolist(), "first": v[0].round(3).tolist(), "coverage": round(float(t1[..., 0].mean()), 3)}
    (out / "cards.json").write_text(json.dumps(info))
    print(info)
    return info


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("npz")
    a.add_argument("out")
    for k, d in (("cards", 160), ("segments", 5), ("size", 1024), ("pictures", 64), ("seed", 1)):
        a.add_argument(f"--{k}", type=int, default=d)
    bake(**vars(a.parse_args()))
