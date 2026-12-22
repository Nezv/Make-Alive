"""P360: the slow frames of a session. hitches.py <run> [ms=60]: time since start, frame, game and render thread ms, and what
grew most in that frame against the frames around it (the CSV profiler's own timers)."""
import csv
import gzip
import statistics
import sys
from pathlib import Path

csv.field_size_limit(2**30)
OUT = Path(__file__).parents[2] / "work" / "gated" / "P360"
run, limit = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 60
rows = list(csv.reader(gzip.open(OUT / run / "engine.csv.gz", "rt", encoding="utf-8", errors="replace")))
head = max(rows[:1] + rows[-3:], key=lambda r: ("FrameTime" in r) * len(r))
at = {n: i for i, n in enumerate(head)}


def num(row, name):
    try:
        return float(row[at[name]])
    except (ValueError, IndexError, KeyError):
        return 0.0


frames = [r for r in rows if r is not head and num(r, "FrameTime") > 0]
skip = ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime", "RHIThreadTime", "MaxFrameTime")
timers = [n for n in head if ("Exclusive/" in n or n.startswith("GPU/")) and n not in skip]
clock = 0
for i, row in enumerate(frames):
    clock += num(row, "FrameTime")
    if num(row, "FrameTime") < limit:
        continue
    near = frames[max(0, i - 12):max(0, i - 2)] or [row]
    grew = sorted(((num(row, n) - statistics.median(num(o, n) for o in near), n) for n in timers), reverse=True)[:5]
    event = row[at["EVENTS"]][:80] if "EVENTS" in at else ""
    print(f"{clock / 1000:7.1f}s #{i:<6} frame {num(row, 'FrameTime'):6.0f} game {num(row, 'GameThreadTime'):6.0f} render {num(row, 'RenderThreadTime'):6.0f}  "
          + ", ".join(f"{n.split('/', 1)[1]} +{d:.0f}" for d, n in grew if d > 5) + ("  | " + event if event else ""))
