#!/usr/bin/env python3
"""P375: New Game again and again, to catch a crash that comes only sometimes. Each start gets its own profile and seed, goes
through the change from the menu to the city (where the game crashed on 12-23 and 12-25) and is ended when the city stands
or, with --only-change, a few seconds after the change.

    python tools\\P375_Port_WaveOne\\new_games.py <count> [--exe <a game's exe>] [--only-change] [--extra "-stompmalloc"]

Logs in work\\gated\\P375\\new_games\\<time>\\. Prints one line a start and the sum; exit 1 if one crashed.
"""
import argparse
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALLED = Path.home() / "AppData/Local/Programs/MakeAlive/Windows/MakeAlive/Binaries/Win64/MakeAlive.exe"
CRASH = re.compile(r"Fatal error|Unhandled Exception|GPU crash|Assertion failed|Ensure condition failed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("count", type=int)
    ap.add_argument("--exe", default=str(INSTALLED))
    ap.add_argument("--only-change", action="store_true")
    ap.add_argument("--extra", default="")
    ap.add_argument("--seed", type=int, default=2611)
    ap.add_argument("--limit", type=float, default=8, help="minutes a start may take")
    ap.add_argument("--in-slot", action="store_true")
    args = ap.parse_args()
    if not args.in_slot:
        return subprocess.call([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--no-watch", "--", sys.executable, __file__, *sys.argv[1:], "--in-slot"])
    out = ROOT / "work/gated/P375/new_games" / time.strftime("%m-%d_%H%M%S")
    out.mkdir(parents=True)
    done = "LoadMap: /Game/Maps/RuntimeCity" if args.only_change else "CITYPROBE spawn:"
    good, bad = 0, []
    for i in range(1, args.count + 1):
        log = out / f"{i:02d}.log"
        game = subprocess.Popen([args.exe, "-MAProbeNewGame", f"-MACityProbe={out / f'{i:02d}'}", "-MACityProbeQuit", f"-MASeed={args.seed + i - 1}", f"-UserDir={out / 'profile'}",
                                 "-RenderOffScreen", "-ResX=1280", "-ResY=720", "-ForceRes", "-unattended", "-nosplash", "-NoSound", "-CrashForUAT", f"-abslog={log}", *args.extra.split()])
        began, seen, ended = time.time(), 0.0, "ran out of time"
        while time.time() - began < args.limit * 60:
            time.sleep(1)
            text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            if CRASH.search(text):
                time.sleep(3)
                ended = "CRASHED: " + next(l for l in text.splitlines() if CRASH.search(l))[30:230]
                break
            if game.poll() is not None:
                ended = "ok" if done in text else f"ENDED EARLY (exit {game.returncode})"
                break
            if done in text:
                seen = seen or time.time()
                if time.time() - seen > 12:
                    ended = "ok"
                    break
        subprocess.run(["taskkill", "/PID", str(game.pid), "/T", "/F"], capture_output=True)
        print(f"new game {i}: seed {args.seed + i - 1}, {time.time() - began:.0f} s, {ended}", flush=True)
        if ended == "ok":
            good += 1
            log.unlink(missing_ok=True)
            shutil.rmtree(out / f"{i:02d}", ignore_errors=True)
        else:
            bad.append(i)
    shutil.rmtree(out / "profile", ignore_errors=True)
    print(f"new games: {good} of {args.count} good, not good: {bad or 'none'}; {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
