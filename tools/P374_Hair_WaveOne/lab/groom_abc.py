"""One style's .npz (work/gated/P374/CONTRACT.md, section 3) into the Alembic groom Unreal imports.

    python tools/P374_Hair_WaveOne/lab/groom_abc.py <in.npz> <out.abc> [strands points]     (or import: convert(npz, abc, ...))

With two numbers it writes the play version: so many strands, each with at most so many points, wider so that the hair covers as much.

It checks the file against the contract and says what is wrong. The writer is a small C++ program linked with the engine's own
Alembic library (no Python package for it exists); it is compiled on first use into work/gated/P374/bin."""
import pathlib
import subprocess
import sys
import tempfile

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
HERE = pathlib.Path(__file__).resolve().parent / "abc_writer"
BIN = ROOT / "work/gated/P374/bin"
UE = unreal_dir() / "Engine/Source/ThirdParty"
VS = pathlib.Path(r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat")


def writer():
    exe = BIN / "abc_writer.exe"
    src = HERE / "main.cpp"
    if exe.exists() and exe.stat().st_mtime > src.stat().st_mtime:
        return exe
    BIN.mkdir(parents=True, exist_ok=True)
    abc, im = UE / "Alembic/Deploy/alembic-1.8.9", UE / "Imath/Deploy/Imath-3.2.2"
    bat = BIN / "build.bat"
    bat.write_text(f'@call "{VS}" >nul\r\n'
                   f'cl /nologo /std:c++17 /EHsc /O2 /MD /D_CRT_SECURE_NO_WARNINGS /I"{abc / "include"}" /I"{im / "include"}" '
                   f'/I"{im / "include/Imath"}" "{src}" /Fo"{BIN}\\\\" /Fe"{exe}" /link "{abc / "VS2015/x64/lib/Alembic.lib"}" '
                   f'"{im / "VS2015/x64/lib/Imath-3_2.lib"}"\r\n', encoding="ascii")
    r = subprocess.run(["cmd", "/c", str(bat)], capture_output=True, text=True, errors="replace")
    if r.returncode or not exe.exists():
        raise SystemExit("abc_writer did not compile:\n" + r.stdout[-3000:] + r.stderr[-1000:])
    return exe


def check(g):
    """The contract's rules that can be checked without the head. Returns a list of faults."""
    out = []
    counts, pts = g["counts"], g["points"]
    c, p = len(counts), len(pts)
    if counts.sum() != p:
        return [f"counts add up to {counts.sum()}, points are {p}"]
    if counts.min() < 2 or counts.max() > 64:
        out.append(f"points per curve {counts.min()} to {counts.max()}, allowed 2 to 64")
    for name, n in (("width", p), ("guide", c), ("group", c), ("root_uv", c)):
        if name not in g:
            out.append(f"no array '{name}'")
        elif len(g[name]) != n:
            out.append(f"'{name}' has {len(g[name])}, needs {n}")
    if out:
        return out
    if not np.isfinite(pts).all():
        out.append("points that are not numbers")
    if np.abs(pts).max() > 3:
        out.append("points further than 3 m from the origin: not in metres?")
    w = g["width"]
    if w.min() < 0 or w.max() > 0.08:
        out.append(f"width {w.min():.4f} to {w.max():.4f} cm: not centimetres?")
    uv = g["root_uv"]
    if uv.min() < 0 or uv.max() > 1:
        out.append("root_uv outside 0 to 1")
    drawn = g["guide"] == 0
    # shuffled? the first tenth of the drawn strands must cover the same middle as all of them
    first = np.concatenate([[0], np.cumsum(counts)[:-1]])[drawn]
    roots = pts[first]
    tenth = roots[: max(1, len(roots) // 10)]
    if len(roots) > 1000 and np.linalg.norm(tenth.mean(0) - roots.mean(0)) > 0.25 * roots.std(0).max():
        out.append("the drawn strands look ordered, not shuffled")
    return out


def simpler(pts, keep):
    """Curves of one length [C, N, 3] down to `keep` points: the point whose loss changes the shape least goes first (as Unreal's own does)."""
    alive = np.tile(np.arange(pts.shape[1]), (len(pts), 1))
    r = np.arange(len(pts))[:, None]
    while alive.shape[1] > keep:
        p = pts[r, alive]
        area = np.linalg.norm(np.cross(p[:, :-2] - p[:, 1:-1], p[:, 2:] - p[:, 1:-1]), axis=2)
        out = area.argmin(1) + 1
        mask = np.ones(alive.shape, bool)
        mask[np.arange(len(pts)), out] = False
        alive = alive[mask].reshape(len(pts), -1)
    return alive


def cover(pts, counts, width, axis, cell=0.0025):
    """How much of each 2.5 mm cell (a pixel at 3 m) the strands hide, seen along one axis."""
    a, b = [i for i in range(3) if i != axis]
    first = np.concatenate([[0], np.cumsum(counts)[:-1]])
    last = np.zeros(len(pts), bool)
    last[first + counts - 1] = True
    i = np.flatnonzero(~last)
    p, q = pts[i][:, [a, b]], pts[i + 1][:, [a, b]]
    span = np.linalg.norm(q - p, axis=1)
    steps = 4
    lo = pts[:, [a, b]].min(0)
    size = np.ceil((pts[:, [a, b]].max(0) - lo) / cell).astype(int) + 1
    total = np.zeros(size[0] * size[1])
    for k in range(steps):
        c = ((p + (q - p) * (k + 0.5) / steps - lo) / cell).astype(int)
        total += np.bincount(c[:, 0] * size[1] + c[:, 1], span * width[i] / 100 / steps / cell ** 2, len(total))
    return total


def seen(roots, heads, rng):
    """The strands in the order the play version drops them (last first). Random, but the ones that hide the scalp where it would show,
    along a parting, round the crown and at the hairline, are three times as likely to stay. heads: where each strand is 2 cm on."""
    from scipy.spatial import cKDTree
    way = heads - roots
    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    some = rng.permutation(len(roots))[:8000]
    near = cKDTree(roots[some]).query(roots, k=24)[1]
    together = np.linalg.norm(way[some][near].mean(1), axis=1)                       # neighbours that part from each other: small
    aside = np.linalg.norm(roots[some][near].mean(1) - roots, axis=1)                # neighbours on one side only: the hairline
    edge = (together < np.quantile(together, 0.15)) | (aside > np.quantile(aside, 0.88))
    return np.argsort(rng.random(len(roots)) ** 0.5 / np.where(edge, 3.0, 1.0) + (np.arange(len(roots)) > len(roots) * 0.67) * 1.0)


def thin(g, strands, points):
    """The play version of a groom: strands from the first two thirds of the file (flyaways are last in it), those of the parting and the hairline first, fewer points, and one factor on
    the width, found so that the hair hides as much of the background as the full one, seen from the front, the side and above."""
    drawn = np.flatnonzero(g["guide"] == 0)
    first = np.concatenate([[0], np.cumsum(g["counts"])[:-1]])
    on = first[drawn] + np.minimum(g["counts"][drawn] - 1, np.maximum(1, g["counts"][drawn] // 6))
    order = drawn[seen(g["points"][first[drawn]], g["points"][on], np.random.default_rng(3))]
    keep = np.concatenate([order[:strands], np.flatnonzero(g["guide"] == 1)])
    pick, counts = [None] * len(keep), np.minimum(g["counts"][keep], points)
    for n in np.unique(g["counts"][keep]):
        rows = np.flatnonzero(g["counts"][keep] == n)
        at = first[keep[rows]][:, None] + np.arange(n)
        left = simpler(g["points"][at], points) if n > points else np.tile(np.arange(n), (len(rows), 1))
        for r, x in zip(rows, np.take_along_axis(at, left, 1)):
            pick[r] = x
    at = np.concatenate(pick)
    out = {"points": g["points"][at], "counts": counts, "width": g["width"][at].copy(),
           **{k: g[k][keep] for k in ("guide", "group", "root_uv", "clump") if k in g}}
    full_at = np.concatenate([np.arange(first[i], first[i] + g["counts"][i]) for i in drawn])
    n = min(strands, len(drawn))
    m = counts[:n].sum()
    pairs = [(cover(g["points"][full_at], g["counts"][drawn], g["width"][full_at], ax), cover(out["points"][:m], counts[:n], out["width"][:m], ax)) for ax in range(3)]
    target = np.mean([(1 - np.exp(-a)).sum() for a, _ in pairs])
    lo, hi = 1.0, len(drawn) / n
    for _ in range(20):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if np.mean([(1 - np.exp(-b * mid)).sum() for _, b in pairs]) < target else (lo, mid)
    out["width"] *= lo
    print(f"play version: {n} of {len(drawn)} strands, {m} of {len(full_at)} points, strands {lo:.2f} times as wide")
    return out


def convert(npz, abc, strands=0, points=0):
    g = dict(np.load(npz))
    faults = check(g)
    if faults:
        raise SystemExit(f"{npz}: " + "; ".join(faults))
    if strands:
        g = thin(g, strands, points)
    pts = g["points"].astype("<f4") * np.array([100, -100, 100], "<f4")
    abc = pathlib.Path(abc).resolve()
    abc.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        raw = pathlib.Path(d) / "g.bin"
        with open(raw, "wb") as f:
            np.array([len(g["counts"]), len(pts)], "<i4").tofile(f)
            g["counts"].astype("<i4").tofile(f)
            pts.tofile(f)
            g["width"].astype("<f4").tofile(f)
            g["guide"].astype("<i2").tofile(f)
            g["group"].astype("<i4").tofile(f)
            g["root_uv"].astype("<f4").tofile(f)
        subprocess.run([str(writer()), str(raw), str(abc)], check=True)
    drawn = g["guide"] == 0
    print(f"{abc.name}: {drawn.sum()} strands, {(~drawn).sum()} guides, {g['counts'][drawn].sum()} drawn points, "
          f"{len(np.unique(g['group']))} group(s), {abc.stat().st_size / 1e6:.1f} MB")
    return abc


if __name__ == "__main__":
    convert(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:5]))
