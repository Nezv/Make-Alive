"""python make.py <sex_style ...> [--head F=<npz> M=<npz>] [--out <folder>]: assets/hair/strands/<name>.json -> <name>.npz"""
import argparse
import json
import pathlib
import time

import numpy as np

import groom
from headspace import Head

ROOT = pathlib.Path(__file__).resolve().parents[3]
WORK = ROOT / "work/gated/P374"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("styles", nargs="+")
    ap.add_argument("--head", nargs="*", default=[])
    ap.add_argument("--out", default=str(WORK / "styles"))
    ap.add_argument("--draft", action="store_true", help="fewer, thicker strands, for a look while the numbers are set")
    a = ap.parse_args()
    where = {s: next(f for f in (WORK / f"heads/head_{s}.npz", WORK / "styles/dev_head.npz") if f.exists()) for s in "FM"} | dict(h.split("=") for h in a.head)
    heads = {}
    for name in a.styles:
        t = time.time()
        st = json.loads((ROOT / f"assets/hair/strands/{name}.json").read_text())
        if a.draft:
            st |= {"count": st["count"] * 2 // 5, "width": st.get("width", .0085) * 1.6, "packing": st.get("packing", 9) * .4,
                   "spread": min(st.get("spread", 12), 8)}
        if st["sex"] not in heads:
            heads[st["sex"]] = Head(where[st["sex"]], WORK / "styles")
        head = heads[st["sex"]]
        g = groom.make(head, st)
        arrays = groom.pack(g, st, head, np.random.default_rng(5))
        r = groom.check(arrays, head)
        f = pathlib.Path(a.out) / f"{name}.npz"
        part = f.with_suffix(".part.npz")                          # never a half-written file where another looks
        (np.savez if a.draft else np.savez_compressed)(part, **arrays)
        part.replace(f)
        print(name, json.dumps({k: round(v, 3) for k, v in r.items()}), f"{f.stat().st_size / 1e6:.1f} MB {time.time() - t:.0f} s", flush=True)


main()
