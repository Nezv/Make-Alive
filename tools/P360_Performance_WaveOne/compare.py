"""P360: what each step of a run saved against the baselines round it (the mean of the base before and the base after).
compare.py <run> [parts]  parts: also the GPU passes that moved most. Noise = the largest gap between two bases next to each other."""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "work" / "gated" / "P360"


def rows(run):
    steps = json.loads((OUT / run / "result.json").read_text(encoding="utf-8"))["steps"]
    bases = [i for i, s in enumerate(steps) if s["label"].startswith("base")]
    keys = ("GPUTime", "FrameTime", "RenderThreadTime", "GameThreadTime", "RHI/DrawCalls", "GPUMem/LocalUsedMB")
    out = []
    for i, s in enumerate(steps):
        near = [max((b for b in bases if b <= i), default=bases[0]), min((b for b in bases if b >= i), default=bases[-1])]
        base = {k: sum(steps[b].get(k, 0) for b in near) / 2 for k in set(steps[near[0]]) | set(s) if isinstance(steps[near[0]].get(k, 0), (int, float)) and isinstance(s.get(k, 0), (int, float))}
        out.append((s, base, {k: s.get(k, 0) - base.get(k, 0) for k in keys}))
    gaps = {k: max((abs(steps[a].get(k, 0) - steps[b].get(k, 0)) for a, b in zip(bases, bases[1:])), default=0) for k in keys}
    return out, gaps


if __name__ == "__main__":
    out, gaps = rows(sys.argv[1])
    print(f"{'step':28s} {'GPU':>7s} {'dGPU':>7s} {'frame':>7s} {'dframe':>7s} {'dRender':>7s} {'dGame':>7s} {'draws':>7s} {'dVRAM':>6s}")
    for s, base, d in out:
        print(f"{s['label'][:28]:28s} {s['GPUTime']:7.2f} {d['GPUTime']:+7.2f} {s['FrameTime']:7.2f} {d['FrameTime']:+7.2f} {d['RenderThreadTime']:+7.2f} {d['GameThreadTime']:+7.2f} {s['RHI/DrawCalls']:7.0f} {d['GPUMem/LocalUsedMB']:+6.0f}")
        if len(sys.argv) > 2 and not s["label"].startswith("base"):
            moved = sorted(((s.get(k, 0) - v, k) for k, v in base.items() if k.startswith("GPU/")), key=lambda x: -abs(x[0]))[:5]
            print("      " + ", ".join(f"{k[4:]} {v:+.2f}" for v, k in moved))
    print("noise (largest gap between neighbouring bases):", {k: round(v, 2) for k, v in gaps.items()})
