#!/usr/bin/env python3
"""P375: New Game again and again, to catch a crash that comes only sometimes. Each start gets its own profile and seed, goes
through the change from the menu to the city (where the game crashed on 12-23 and 12-25) and is ended when the city stands
or, with --only-change, a few seconds after the change.

    python tools\\P375_Port_WaveOne\\new_games.py <count> [--exe <a game's exe>] [--only-change] [--cold] [--extra=-stompmalloc]

--cold: each start as on a computer that never ran this build. The graphics driver keeps the finished pipelines by the
exe's name, so each start runs a copy (hard links, no disk used) with a name of its own. Without it only the first start
after a cook is cold, and 5 to 12 seconds of pipelines then lie in the way of leaving the menu.

The options are a copy of this PC's own (its player's look decides which shaders run); --options another file, or "none".
Logs in work\\gated\\P375\\new_games\\<time>\\. Prints one line a start and the sum; exit 1 if one crashed.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPTIONS = Path.home() / "AppData/Local/MakeAlive/options.txt"
DRIVER = Path.home() / "AppData/Local/NVIDIA/DXCache"
INSTALLED = Path.home() / "AppData/Local/Programs/MakeAlive/Windows/MakeAlive/Binaries/Win64/MakeAlive.exe"
CRASH = re.compile(r"Fatal error|Unhandled Exception|GPU crash|Assertion failed|Ensure condition failed")


def left_menu(text):
    """Seconds from leaving the menu to the city's empty map: under 1 with finished pipelines, 5 and more without."""
    at = []
    for sign in ("BeginTearingDown for /Game/Maps/Menu", r"LoadMap\(/Game/Maps/RuntimeCity\)"):
        found = re.search(r"-(\d+)\.(\d+)\.(\d+):(\d+)\][^\n]*" + sign, text)
        if not found:
            return "?"
        h, m, sec, ms = map(int, found.groups())
        at.append(h * 3600 + m * 60 + sec + ms / 1000)
    return f"{(at[1] - at[0]) % 86400:.1f}"


def driver_files():
    return {f.name for f in DRIVER.glob("*.nvph")} if DRIVER.is_dir() else set()


def staged(exe, code):
    """A copy of the game by hard links, with another build of its exe if given; answers its folder of exes."""
    stage, home = ROOT / "work/gated/P375/cold", Path(exe).parents[3]
    shutil.rmtree(stage, ignore_errors=True)
    for folder, _, files in os.walk(home):
        to = stage / Path(folder).relative_to(home)
        to.mkdir(parents=True)
        for name in files:
            if not name.endswith(".log"):
                os.link(Path(folder) / name, to / name)
    if code:  # the game target alone, Build.bat MakeAlive Win64 Development: minutes instead of a cook
        (stage / "MakeAlive/Binaries/Win64/MakeAlive.exe").unlink()
        shutil.copy2(code, stage / "MakeAlive/Binaries/Win64/MakeAlive.exe")
    return stage / "MakeAlive/Binaries/Win64"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("count", type=int)
    ap.add_argument("--exe", default=str(INSTALLED))
    ap.add_argument("--only-change", action="store_true")
    ap.add_argument("--cold", action="store_true")
    ap.add_argument("--code", default="", help="with --cold: another build of the exe, on the same cooked files")
    ap.add_argument("--options", default=str(OPTIONS))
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
    good, bad, own = 0, [], []
    if args.options != "none" and Path(args.options).is_file():
        shutil.copy(args.options, out / "options.txt")
        own = [f"-MAOptionsFile={out / 'options.txt'}"]
    folder = staged(args.exe, args.code) if args.cold else None
    for i in range(1, args.count + 1):
        log = out / f"{i:02d}.log"
        exe, before = args.exe, driver_files()
        if folder:
            exe = folder / f"MakeAlive_{time.strftime('%d%H%M%S')}.exe"
            os.link(folder / "MakeAlive.exe", exe)
        game = subprocess.Popen([str(exe), "-MAProbeNewGame", f"-MACityProbe={out / f'{i:02d}'}", "-MACityProbeQuit", f"-MASeed={args.seed + i - 1}", f"-UserDir={out / 'profile'}",
                                 "-RenderOffScreen", "-ResX=1920", "-ResY=1080", "-ForceRes", "-unattended", "-nosplash", "-NoSound", "-CrashForUAT", f"-abslog={log}", *own, *args.extra.split()])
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
                if time.time() - seen > 7:
                    ended = "ok"
                    break
        subprocess.run(["taskkill", "/PID", str(game.pid), "/T", "/F"], capture_output=True)
        game.wait()
        time.sleep(2)  # Windows lets go of its files
        if folder:  # the driver's half a gigabyte for an exe name that never comes back
            for name in driver_files() - before:
                try:
                    (DRIVER / name).unlink()
                except OSError:
                    pass
        print(f"new game {i}: seed {args.seed + i - 1}, {time.time() - began:.0f} s, menu to city {left_menu(text)} s, {ended}", flush=True)
        if ended == "ok":
            good += 1
            shutil.rmtree(out / f"{i:02d}", ignore_errors=True)
        else:
            bad.append(i)
    shutil.rmtree(out / "profile", ignore_errors=True)
    shutil.rmtree(ROOT / "work/gated/P375/cold", ignore_errors=True)
    print(f"new games: {good} of {args.count} good, not good: {bad or 'none'}; {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
