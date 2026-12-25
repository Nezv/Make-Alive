"""The lab's timings as a table: card time by pass (median of the frames), from the CSV captures of runs/<plan>.

    python times.py <plan> [shot of the baseline]"""
import csv
import datetime as dt
import json
import pathlib
import re
import statistics
import sys

RUNS = pathlib.Path(__file__).resolve().parents[3] / "work/gated/P374/runs"


def read(path):
    rows = [r for r in csv.reader(open(path, encoding="utf-8", errors="replace")) if r]
    head = rows[0]
    if "GPU/Total" not in head and "GPUTime" not in head and "GPUTime" in rows[-2]:
        head = rows[-2]          # a capture can put the names last
    cols = {}
    for r in rows[1:]:
        if len(r) < 5 or r[0] == head[0] or r[0].startswith("["):
            continue
        for k, v in zip(head, r):
            try:
                cols.setdefault(k, []).append(float(v))
            except ValueError:
                pass
    return {k: statistics.median(v) for k, v in cols.items() if v}


FAST = 1762      # MHz, the card's clock when the quiet mode lets it run; every number is put on this clock


def clocks(plan):
    """The card's clock while each shot was drawn: the watcher's samples between the log's "shot done" lines."""
    rows = [r for r in csv.reader(open(RUNS / plan / "clock.csv")) if len(r) > 4]
    at = [(dt.datetime.strptime(r[0].strip(), "%Y/%m/%d %H:%M:%S.%f"), int(r[1]), int(r[4])) for r in rows]
    zone = dt.datetime.now() - dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    out, before = {}, None
    for line in open(RUNS.parent / f"log/play_{plan}.log", encoding="utf-8", errors="ignore"):
        m = re.match(r"\[(\d{4}\.\d\d\.\d\d-\d\d\.\d\d\.\d\d):\d+\].*shot (\S+) done", line)
        if m:
            end = dt.datetime.strptime(m[1], "%Y.%m.%d-%H.%M.%S") + zone
            c = [x[1] for x in at if (before or end - dt.timedelta(seconds=3)) <= x[0] <= end and x[2] > 30]
            out[m[2]], before = (statistics.median(c) if c else 0), end
    return out


def table(plan, base=None):
    folder = RUNS / plan
    data = {s["name"]: s for s in json.loads((folder / "results.json").read_text())["shots"]}
    got = {}
    for name in data:
        f = folder / f"{name}.csv"
        if f.exists():
            got[name] = read(f)
    # The laptop's quiet mode halves the card's clock at random. Passes that have nothing to do with hair say by how much: every
    # shot is put on the same clock by them, and its factor is printed.
    # Shots are compared within one look and camera (the name's first two words): each has its own passes.
    steady = lambda g: sum(g.get("GPU/" + k, 0) for k in ("TAA", "TSR", "SSAO", "Postprocessing", "Tonemap"))
    kind = lambda name: re.match(r"[a-z]+_[a-z]+", name)[0]
    mhz = clocks(plan)
    ref = {}
    for name, g in got.items():
        ref[kind(name)] = min(ref.get(kind(name), (1e9, "")), (steady(g) or 1e9, name))
    slow = {}
    for name, g in got.items():
        least, who = ref[kind(name)]
        # the fastest shot of its kind can itself have been slow: 825 MHz makes the steady passes 1.9 times as long as 1762 does
        slow[name] = max(steady(g) / least, 1e-3) * max(1, FAST / (mhz.get(who) or FAST)) ** 0.85
        for k in g:
            if k == "GPUTime" or k.startswith("GPU/"):
                g[k] /= slow[name]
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


if __name__ == "__main__":
    table(*sys.argv[1:3])
