"""P360: the processor's side of a session. threads.py <session> [names...]: per step the frame, the game, render and RHI threads,
the largest timers of the game and render thread, and how many things tick."""
import json
import sys
from pathlib import Path

OUT = Path(__file__).parents[2] / "work" / "gated" / "P360"
steps = json.loads((OUT / sys.argv[1] / "result.json").read_text(encoding="utf-8"))["steps"]
if len(sys.argv) > 2:
    steps = [s for s in steps if s["label"] in sys.argv[2:]]
print(" " * 44 + " ".join(f"{s['label'][:11]:>11}" for s in steps))
numbers = {k for s in steps for k, v in s.items() if isinstance(v, (int, float))}
rows = ["FrameTime", "GPUTime", "GameThreadTime", "RenderThreadTime", "RHIThreadTime", "RHI/DrawCalls", "smi_clock", "smi_temp", "smi_watts", "CPUUsage_Idle"]
for part in ("Exclusive/GameThread/", "Exclusive/RenderThread/", "Ticks/"):
    mine = sorted((k for k in numbers if k.startswith(part)), key=lambda k: -max(s.get(k, 0) for s in steps))
    rows += mine[:16]
for k in rows:
    if k in numbers:
        print(k.replace("Exclusive/", "")[:43].ljust(44) + " ".join(f"{s.get(k, 0):11.2f}" for s in steps))
