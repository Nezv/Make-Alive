"""What numbers can prove about the scope: python tools/P253_Weapons_WaveThree/S091/check.py
Reads models/night/S091/shots and shots.log; if there is a bench.log, prints the frame times too."""
import math
import re
import statistics
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "models/night/S091"
SHOTS = OUT / "shots"
failed = 0


def check(ok, text):
    global failed
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'} {text}")


def board_width(name):
    """The magenta board's width in pixels."""
    image = Image.open(SHOTS / f"{name}.png").convert("RGB")
    w, h = image.size
    pixels = image.load()
    best = 0
    for y in range(h // 2 - 60, h // 2 + 61, 4):  # rows near the middle, off the reticle's horizontal line
        if abs(y - h // 2) < 6:
            continue
        xs = [x for x in range(w) if (lambda p: p[0] > 150 and p[2] > 150 and p[1] < 90)(pixels[x, y])]
        if xs:
            best = max(best, xs[-1] - xs[0] + 1)
    return best


naked = board_width("board_naked")
check(naked > 20, f"board to the naked eye: {naked} px")
for name, zoom in (("board_t5000", 6), ("board_dragunov", 4), ("board_zoom_quality", 6)):
    seen = board_width(name)
    got = seen / naked if naked else 0
    check(abs(got - zoom) / zoom < 0.04, f"{name}: {seen} px, {got:.2f}x (wants {zoom}x)")

log = (OUT / "shots.log").read_text(errors="replace")
for gun, zoom in (("t5000", 6), ("dragunov", 4)):
    found = re.search(rf"SCOPE shot {gun}_aimed: look x([\d.]+)", log)
    check(bool(found) and math.isclose(float(found[1]), 1 / zoom, abs_tol=0.001),
          f"{gun} aimed: the look turns at x{found[1] if found else '?'} (wants 1/{zoom})")
    found = re.search(rf"SCOPE shot {gun}_hip: look x([\d.]+), second camera ([\d.]+) deg", log)
    check(bool(found) and float(found[1]) == 1 and float(found[2]) == 0,
          f"{gun} at the hip: full look speed and no second camera")
found = re.search(r"SCOPE mouse: 100 counts become ([\d.]+)", log)
check(bool(found) and math.isclose(float(found[1]), 25, abs_tol=0.1),
      f"input modifier through the dragunov: 100 -> {found[1] if found else '?'}")

# The tube: black just outside the glass, left of the eyepiece.
image = Image.open(SHOTS / "t5000_aimed.png").convert("L")
w, h = image.size
radius = 0.82 * h / 2
ring = max(image.getpixel((int(w / 2 - radius * 1.04), h // 2 + dy)) for dy in range(-40, 41, 5))
check(ring < 15, f"tube ring is black ({ring})")

bench = OUT / "bench.log"
if bench.exists():
    rows = {}
    for line in bench.read_text(errors="replace").splitlines():
        found = re.search(r"SCOPE bench (\w+) round \d gpu ([\d.]+) frame ([\d.]+) game ([\d.]+) render ([\d.]+) size (\d+)", line)
        if found:
            rows.setdefault(found[1], []).append([float(v) for v in found.groups()[1:]])
    print("\nframe times, ms, 1920x1080 (middle of three rounds)")
    print(f"{'mode':22}{'GPU':>7}{'frame':>8}{'game':>7}{'render':>8}{'scope px':>10}{'GPU over hip':>14}")
    hip = statistics.median(r[0] for r in rows.get("hip", [[0]]))
    for name, values in rows.items():
        gpu, frame, game, render, size = (statistics.median(column) for column in zip(*values))
        spread = max(v[0] for v in values) - min(v[0] for v in values)
        print(f"{name:22}{gpu:7.2f}{frame:8.2f}{game:7.2f}{render:8.2f}{size:10.0f}{gpu - hip:+10.2f} (±{spread / 2:.1f})")

sys.exit(1 if failed else 0)
