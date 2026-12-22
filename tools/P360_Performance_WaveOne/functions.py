"""P360: the functions of a traced stretch. functions.py <trace_*.csv> [frames=150] [top=45]: ms per frame, inclusive and exclusive."""
import csv
import sys

rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig", errors="replace")))
frames, top = float(sys.argv[2]) if len(sys.argv) > 2 else 150, int(sys.argv[3]) if len(sys.argv) > 3 else 45
incl, excl = next(k for k in rows[0] if k.startswith("Incl")), next(k for k in rows[0] if k.startswith("Excl"))
for key in (incl, excl):
    print("--", key)
    for r in sorted(rows, key=lambda r: -float(r[key] or 0))[:top]:
        print(f"{float(r[key]) * 1000 / frames:9.3f} {float(r['Count']) / frames:9.1f}  {r['Name'][:110]}")
