"""P360: which engine counters moved between two blocks of frames of one run. drift.py <engine.csv.gz> <from1> <from2> [frames=150] [top=30] [prefix]"""
import sys
from statistics import fmean
from session import number, read_csv
header, rows = read_csv(sys.argv[1])
a, b = int(sys.argv[2]), int(sys.argv[3])
n = int(sys.argv[4]) if len(sys.argv) > 4 else 150
top = int(sys.argv[5]) if len(sys.argv) > 5 else 30
prefix = sys.argv[6] if len(sys.argv) > 6 else ""
out = []
for i, name in enumerate(header):
    if name and name.startswith(prefix):
        x, y = (fmean(number(r, i) for r in rows[f:f + n]) for f in (a, b))
        out.append((y - x, name, x, y))
for d, name, x, y in sorted(out, key=lambda o: -abs(o[0]))[:top]:
    print(f"{name:60s} {x:10.2f} {y:10.2f} {d:+10.2f}")
