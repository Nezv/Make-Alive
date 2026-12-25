"""The lab's timings as a table: card time by pass (median of the frames), from the CSV captures of runs/<plan>.

    python times.py <plan> [shot of the baseline]      python times.py summary <plan> ..."""
import csv
import json
import pathlib
import re
import statistics
import sys

RUNS = pathlib.Path(__file__).resolve().parents[3] / "work/gated/P374/runs"


# The laptop's quiet mode halves the card's clock at random, in the middle of a shot too. (ms at the fast clock, about 1760 MHz; the passes), at
# 1920 x 1080. The best look's smoothing (TSR) is not among them: it takes longer when there is hair.
OLD, NEW = ("TAA", "SSAO", "Postprocessing"), ("Postprocessing", "SkyAtmosphereLUTs")
STEADY = {"start_play": (1.297, OLD), "start_close": (1.62, OLD), "best_play": (0.45, NEW), "best_close": (0.44, NEW),
          "dlss_play": (0.085, ("SkyAtmosphereLUTs",))}


def frames(path):
    """A capture as {column: [a value a frame]}."""
    rows = [r for r in csv.reader(open(path, encoding="utf-8", errors="replace")) if r]
    head = rows[0]
    if "GPUTime" not in head and "GPUTime" in rows[-2]:
        head = rows[-2]          # a capture can put the names last
    cols = {}
    for r in rows[1:]:
        if len(r) < 5 or r[0] == head[0] or r[0].startswith("["):
            continue
        for k, v in zip(head, r):
            try:
                cols.setdefault(k, []).append(float(v))
            except ValueError:
                cols.setdefault(k, []).append(0.0)
    return cols


def steady(look, cols):
    """What the passes that have nothing to do with hair took, frame by frame: they say how fast the card's clock was."""
    use = [cols["GPU/" + k] for k in STEADY[look][1] if "GPU/" + k in cols]
    return [sum(v) for v in zip(*use)]


def read(path):
    """The medians of a capture, every frame put on the fast clock; and by how much the frames were slowed."""
    cols = frames(path)
    look = re.match(r"[a-z]+_[a-z]+", path.stem)[0]
    slow = [max(x / STEADY[look][0], 0.05) for x in steady(look, cols)]
    out = {}
    for k, v in cols.items():
        n = min(len(v), len(slow))
        out[k] = statistics.median([a / b for a, b in zip(v[:n], slow)] if k == "GPUTime" or k.startswith("GPU/") else v)
    return out, statistics.median(slow)


def table(plan, base=None):
    folder = RUNS / plan
    data = {s["name"]: s for s in json.loads((folder / "results.json").read_text())["shots"]}
    got, slow = {}, {}
    for name in data:
        f = folder / f"{name}.csv"
        if f.exists():
            got[name], slow[name] = read(f)
    first = got.get(base, {})
    for name, g in got.items():
        gpu = {k: v for k, v in g.items() if k.startswith("GPU/") or k == "GPUTime"}
        hair = {k[4:]: v for k, v in gpu.items() if "air" in k and v > 0.005}
        line = f"{name:28s} clock /{slow[name]:.2f}  card {g.get('GPUTime', 0):6.2f}"
        if first and name != base:
            line += f"  over {base} {g.get('GPUTime', 0) - first.get('GPUTime', 0):+6.2f}"
        mem = g.get("GPUMem/LocalUsedMB")
        line += f"  hair passes {sum(hair.values()):5.2f}  vram {mem or 0:.0f} MB"
        print(line)
        print("      " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(hair.items(), key=lambda x: -x[1])))
        if first and name != base:
            other = sorted(((v - first.get(k, 0), k[4:]) for k, v in gpu.items() if k != "GPUTime" and "air" not in k), key=lambda x: -abs(x[0]))[:6]
            print("      other: " + ", ".join(f"{k} {d:+.2f}" for d, k in other if abs(d) > 0.02))
    return got


def summary(plan):
    """Every kind of shot against the same heads without hair: the median and the spread of its rounds."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        got = table(plan)
    rows = {}
    for k, v in got.items():
        rows.setdefault(re.sub(r"_r\d$", "", k), []).append(v)
    mid = lambda v: statistics.median(v) if v else 0
    vram = lambda v: mid([x.get("GPUMem/LocalUsedMB", 0) for x in v])
    for k, v in rows.items():
        m = re.match(r"(\w+?_(?:play|close)\d+)_", k)
        none = rows.get(m[1] + "_none", []) if m else []
        base = mid([x["GPUTime"] for x in none])
        over = [x["GPUTime"] - base for x in v]
        print(f"{k:32s} without {base:5.2f}  over it {mid(over):+5.2f} ms ({min(over):+.2f} to {max(over):+.2f})  video memory {vram(v) - vram(none):+5.0f} MB")


if __name__ == "__main__":
    if sys.argv[1] == "summary":
        for one in sys.argv[2:]:
            print("##", one)
            summary(one)
    else:
        table(*sys.argv[1:3])
