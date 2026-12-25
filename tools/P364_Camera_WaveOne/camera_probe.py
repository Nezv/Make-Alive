#!/usr/bin/env python3
"""P364, P366: the camera check in the game (Dev/MAP364Probe.cpp), offscreen like tools/verify.py.

    python tools\\night\\turn.py --ue -- python tools\\P364_Camera_WaveOne\\camera_probe.py [--out DIR] [--show]

New Game through the dice screen (MAVerify), the same city every time, then the probe puts the survivor at its places.
Pictures into the run folder (default work\\gated\\P366\\<time>\\), walk_sheet.png and
sprintdoor_sheet.png (8 frames through the front door, walked and sprinted),
CAMPROBE lines printed. Exit 0 when the probe ended 'done' with no fatal or ensure line.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402


def sheet(run, walk):
    from PIL import Image
    frames = [run / f"{walk}_{i}.png" for i in range(8)]
    if not all(f.exists() for f in frames):
        return
    board = Image.new("RGB", (640 * 4, 360 * 2))
    for i, frame in enumerate(frames):
        with Image.open(frame) as picture:
            board.paste(picture.convert("RGB").resize((640, 360)), (640 * (i % 4), 360 * (i // 4)))
    board.save(run / f"{walk}_sheet.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--show", action="store_true", help="a window instead of offscreen")
    parser.add_argument("--seed", type=int, default=2611)
    parser.add_argument("--out")
    parser.add_argument("--timeout", type=float, default=25, help="minutes")
    args = parser.parse_args()
    run = Path(args.out) if args.out else ROOT / "work" / "gated" / "P366" / time.strftime("%m-%d_%H%M%S")
    run = run.resolve()
    run.mkdir(parents=True, exist_ok=True)
    log = run / "game.log"
    engine = unreal_dir()
    command = [str(engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"), str(ROOT / "unreal" / "MakeAlive.uproject"),
               "/Game/Maps/Menu", "-game", f"-MAVerify={run}", "-MAP364", f"-MAVerifyGroup={args.seed}", f"-MAVerifyCity={args.seed}",
               f"-abslog={log}", f"-UserDir={run / 'profile'}", "-ini:Game:[MACity]:bRuntimeCity=True", "-ResX=1280", "-ResY=720",
               "-ForceRes", "-unattended", "-nosplash", "-windowed" if args.show else "-RenderOffScreen"]
    print(f"camera_probe: run folder {run}", flush=True)
    process = subprocess.Popen(command, cwd=ROOT)
    start = time.time()
    while process.poll() is None:
        time.sleep(2)
        if time.time() - start > args.timeout * 60:
            print(f"camera_probe: FAILED, no end after {args.timeout} minutes", flush=True)
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)  # our own game only
            break
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    for line in text.splitlines():
        if "CAMPROBE" in line or "CAMERA " in line or "VERIFY control" in line:
            print("  " + line[30:260])
    bad = [ln for ln in text.splitlines() if "Fatal error" in ln or "Ensure condition failed" in ln]
    done = "CAMPROBE end: done" in text
    sheet(run, "walk")
    sheet(run, "sprintdoor")
    print(f"camera_probe: probe {'done' if done else 'NOT done'}, {len(bad)} fatal/ensure lines")
    return 0 if done and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
