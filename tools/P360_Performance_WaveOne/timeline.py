"""P360: a run's engine CSV as a timeline: medians per block of frames. timeline.py <csv> <from> <to> <block> [column ...]"""
import statistics, sys
from session import read_csv, number
header, rows = read_csv(sys.argv[1])
a, b, n = map(int, sys.argv[2:5])
cols = sys.argv[5:] or ["FrameTime", "GPUTime", "GameThreadTime", "RenderThreadTime", "RHIThreadTime", "CPUUsage_Process", "CPUUsage_Idle",
                        "Ticks/Total", "ActorCount/TotalActorCount", "GPUMem/LocalUsedMB", "RHI/DrawCalls"]
idx = [header.index(c) for c in cols]
print("frame  sec   " + " ".join(f"{c.split('/')[-1][:11]:>11s}" for c in cols))
ft = header.index("FrameTime")
t = sum(number(r, ft) for r in rows[:a]) / 1000
for i in range(a, min(b, len(rows)), n):
    part = rows[i:i + n]
    print(f"{i:5d} {t:6.1f} " + " ".join(f"{statistics.median(number(r, k) for r in part):11.2f}" for k in idx))
    t += sum(number(r, ft) for r in part) / 1000
