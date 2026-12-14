"""P054: the top view of the steering test (library/gated/weekly/P054_steering_data.json -> P054_steering_top.png), 2 views:
the whole approach (navmesh dots, trails from the starts, final positions) and the ring at the target (rings 95/157/220 cm, the zombies as 72 cm capsules)."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

OUT = Path("library/gated/weekly")
TAG = sys.argv[1] if len(sys.argv) > 1 else ""
VIEW = float(sys.argv[2]) if len(sys.argv) > 2 else 3800.0
d = json.load(open(OUT / f"P054_steering_data{TAG}.json"))
tx, ty = d["target"]
fig, axs = plt.subplots(1, 2, figsize=(17, 8.5))

ax = axs[0]
nav = d["navmesh"]
ax.scatter([p[0] for p in nav], [p[1] for p in nav], s=max(2, 6 * (3800 / VIEW) ** 2 / 4), c="#d9d9d9", marker="s", linewidths=0)
for i, trail in enumerate(d["trails"]):
    ax.plot([p[0] for p in trail], [p[1] for p in trail], "-", c="#2c7fb8", lw=0.9, alpha=0.8)
ax.scatter([p[0] for p in d["starts"]], [p[1] for p in d["starts"]], s=22, c="#2c7fb8", label="start")
ax.scatter([p[0] for p in d["final"]], [p[1] for p in d["final"]], s=26, c="#d7301f", label="final", zorder=5)
if d.get("off"):
    ax.scatter([p[0] for p in d["off"]], [p[1] for p in d["off"]], s=40, facecolors="none", edgecolors="k", label="off navmesh > 20 cm", zorder=6)
ax.plot([tx], [ty], "k*", ms=14, label="survivor", zorder=7)
ax.set_aspect("equal"); ax.set_xlim(tx - VIEW, tx + VIEW); ax.set_ylim(ty - VIEW, ty + VIEW)
ax.set_title("approach: navmesh (grey, 1 m grid), trails, final"); ax.legend(loc="upper right", fontsize=8)
ax.set_xlabel("x (cm)"); ax.set_ylabel("y (cm)")

ax = axs[1]
v = 330
sel = [p for p in nav if abs(p[0] - tx) < v and abs(p[1] - ty) < v]
ax.scatter([p[0] for p in sel], [p[1] for p in sel], s=70, c="#ececec", marker="s", linewidths=0)
for r in (d["ring_inner"], (d["ring_inner"] + d["ring_outer"]) / 2, d["ring_outer"]):
    ax.add_patch(Circle((tx, ty), r, fill=False, ls="--", ec="#888", lw=0.8))
for x, y in d["final"]:
    ax.add_patch(Circle((x, y), 36, fill=True, fc="#d7301f", ec="#7f0000", alpha=0.35, lw=1))
    ax.plot([x], [y], ".", c="#7f0000", ms=4)
ax.plot([tx], [ty], "k*", ms=14)
ax.set_aspect("equal"); ax.set_xlim(tx - v, tx + v); ax.set_ylim(ty - v, ty + v)
ax.set_title("the ring: 72 cm capsules on 95 / 157 / 220 cm (dashed)")
fig.tight_layout()
fig.savefig(OUT / f"P054_steering_top{TAG}.png", dpi=75)
print("wrote", OUT / f"P054_steering_top{TAG}.png")
