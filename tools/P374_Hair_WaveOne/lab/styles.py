"""Style files to finished groom assets, in one go: full (the new-game screen, close views), play (survivors) and crowd (everybody else).

    python styles.py all | F_loose,M_curtains [--files]       --files: only the Alembic files, for the game's own editor to import

Reads work/gated/P374/styles/<style>.npz, writes work/gated/P374/abc/<full|play|crowd>/<style>.abc, then makes /Game/Full, /Game/Play and
/Game/Crowd in the lab in one editor run. How far a style is thinned comes from lods.json by its length and curl."""
import json
import pathlib
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import groom_abc

HERE = pathlib.Path(__file__).resolve().parent
WORK = groom_abc.ROOT / "work/gated/P374"
VERSIONS = json.loads((HERE / "lods.json").read_text())["versions"]


def kind(g):
    drawn = g["guide"] == 0
    first = np.concatenate([[0], np.cumsum(g["counts"])[:-1]])
    last = first + g["counts"] - 1
    step = np.linalg.norm(np.diff(g["points"], axis=0), axis=1)
    run = np.concatenate([[0], np.cumsum(step)])
    long = (run[last] - run[first])[drawn]
    straight = np.linalg.norm(g["points"][last] - g["points"][first], axis=1)[drawn]
    if np.median(g["counts"][drawn]) > 32 and np.median(straight / np.maximum(long, 1e-6)) < 0.85:
        return "curls"
    reach = np.percentile(long, 90)
    return "short" if reach < 0.14 else "medium" if reach < 0.32 else "long"


def files(style):
    npz = WORK / f"styles/{style}.npz"
    how = kind(dict(np.load(npz)))
    groom_abc.convert(npz, WORK / f"abc/full/{style}.abc")
    for version in ("play", "crowd"):
        groom_abc.convert(npz, WORK / f"abc/{version}/{style}.abc", *VERSIONS[version][how])
    return f"{style}: {how}"


if __name__ == "__main__":
    names = sys.argv[1]
    names = sorted(p.stem for p in (WORK / "styles").glob("[FM]_*.npz")) if names == "all" else names.split(",")
    groom_abc.writer()
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(files, names):
            print(line, flush=True)
    if "--files" not in sys.argv:
        sys.exit(subprocess.run([sys.executable, str(HERE / "ue.py"), "editor", str(HERE / "ue_groom.py"), "STYLES=" + ",".join(names),
                                 "PROFILE=full,play,crowd", f"SRC={(WORK / 'abc').as_posix()}", "DEST=/Game"]).returncode)
