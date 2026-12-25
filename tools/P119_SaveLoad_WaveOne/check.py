#!/usr/bin/env python3
"""P119: saves a game, quits the process, loads it in a new one and compares what is there before and after.

    python tools\\P119_SaveLoad_WaveOne\\check.py            all steps into work\\gated\\P119\\<run>
    ... check.py --steps load,car --run <folder>            some steps again in a finished run

The game runs with its own -UserDir inside the run folder: no save or option of anybody's is read or written.
Steps (MASaveProbe in the game): new (play, change one of each, quit), load (+ damaged and older files, main menu
exit), car / car2 (quit sitting in a car, load it), wipe (the group dies: the slot is gone).
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
STEPS = ("new", "load", "car", "car2", "wipe")


PACKAGED = False  # the installed game instead of the editor's build


def game(run, step, slot):
    engine = unreal_dir()
    log = run / f"{step}.log"
    log.unlink(missing_ok=True)
    command = [sys.executable, str(ROOT / "tools" / "night" / "turn.py"), "--ue", "--wait-only", "--no-watch", "--",
               str(engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"), str(ROOT / "unreal" / "MakeAlive.uproject"),
               "/Game/Maps/Menu", "-game", f"-MASaveProbe={run}", f"-MASaveStep={step}", f"-abslog={log}",
               f"-UserDir={run / 'profile'}", f"-MAOptionsFile={run / 'options.txt'}",
               "-ini:Game:[MACity]:bRuntimeCity=True", "-MASeed=7", "-ResX=1600", "-ResY=900",
               "-ForceRes", "-unattended", "-CrashForUAT", "-NoMetaHumanAccountPortalLoginFallback", "-nosplash", "-NoSound",
               "-RenderOffScreen"]
    if PACKAGED:
        exe = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "MakeAlive" / "Windows" / "MakeAlive" / "Binaries" / "Win64" / "MakeAlive.exe"
        at = command.index("--") + 1
        command[at:at + 3] = [str(exe), "/Game/Maps/Menu"]
        command.remove("-game")
    if slot:
        command.append(f"-MASaveSlot={slot}")
    process = subprocess.Popen(command, cwd=ROOT)
    started = None
    while process.poll() is None:
        time.sleep(2)
        if started is None and log.exists():
            started = time.time()  # waiting for the one Unreal slot does not count
        if started and time.time() - started > 15 * 60:
            print(f"{step}: FAILED, no end after 15 minutes")
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            break
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    wanted = ("SAVEPROBE", "LogMASave", "LOAD screen", "STREET spawned", "Fatal error", "Ensure condition", "LogMA: Error", ": Error:")
    print(f"--- {step} (exit {process.returncode})")
    for line in text.splitlines():
        if any(w in line for w in wanted):
            print("  " + line[30:260])
    return text


def saves(run):
    found = list((run / "profile").rglob("*.sav"))
    return {p.stem: p for p in found}


def compare(before, after, path="", out=None):
    out = [] if out is None else out
    for key in sorted(set(before) | set(after)):
        a, b, name = before.get(key), after.get(key), f"{path}{key}"
        if isinstance(a, dict) and isinstance(b, dict):
            compare(a, b, name + ".", out)
            continue
        same = a == b
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            # the game runs for two seconds before it is looked at: stamina, stress, wounds and the clock move
            slack = {"played": 30, "health": 6, "stamina": 30, "stress": 2, "infection": 0.6, "fatigue": 1, "yaw": 3,
                     "car_yaw": 3, "car_fuel": 0.1}.get(key, 0.01)
            same = abs(a - b) <= slack
        elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            gap = math.dist(a, b)
            same = gap <= 25
        out.append((name, a, b, same))
    return out


def report(run, first, second):
    a, b = run / f"{first}.json", run / f"{second}.json"
    if not a.exists() or not b.exists():
        print(f"compare {first} / {second}: missing")
        return False
    rows = compare(json.loads(a.read_text(encoding="utf-8")), json.loads(b.read_text(encoding="utf-8")))
    wrong = [r for r in rows if not r[3]]
    print(f"compare {first} / {second}: {len(rows)} values, {len(wrong)} differ")
    for name, x, y, _ in wrong:
        print(f"  {name}: {x} -> {y}")
    return not wrong


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run")
    parser.add_argument("--steps", default=",".join(STEPS))
    parser.add_argument("--packaged", action="store_true", help="the installed game instead of the editor's build")
    args = parser.parse_args()
    global PACKAGED
    PACKAGED = args.packaged
    run = Path(args.run or ROOT / "work" / "gated" / "P119" / time.strftime("%m-%d_%H%M%S")).resolve()
    run.mkdir(parents=True, exist_ok=True)
    print(f"run folder {run}")
    steps = args.steps.split(",")
    slot_file = run / "slot.txt"
    slot = slot_file.read_text() if slot_file.exists() else ""
    for step in steps:
        if step == "load":
            # a damaged file and one of an older version beside the good one
            live = saves(run)[slot]
            data = bytearray(live.read_bytes())
            bad = live.with_name("MakeAlive_damaged.sav")
            data[len(data) // 2] ^= 0x55
            bad.write_bytes(data)
            # and one whose last save is damaged, with the one before it good
            live.with_name("MakeAlive_half.bak").write_bytes(live.read_bytes())
            half = live.with_name("MakeAlive_half.sav")
            half.write_bytes(data)
            older = live.with_name("MakeAlive_older.sav")
            older.write_bytes(live.read_bytes().replace(b"MAKEALIVE-SAVE 1 ", b"MAKEALIVE-SAVE 0 ", 1))
            for path, age in ((half, 1800), (bad, 3600), (older, 7200)):
                os.utime(path, (time.time() - age,) * 2)
        game(run, step, slot)
        if step == "new":
            made = sorted(saves(run))
            print("saves after new:", [f"{k} {v.stat().st_size} B" for k, v in saves(run).items()])
            if not made:
                sys.exit("no save was written")
            slot = made[0]
            slot_file.write_text(slot)
            shutil.copy(saves(run)[slot], run / "save_after_new.sav")
        print("slots now:", sorted(p.name for p in (run / "profile").rglob("MakeAlive_*") if p.is_file()))
    ok = True
    if "load" in steps:
        ok &= report(run, "observed_before", "observed_after")
    if "car2" in steps:
        ok &= report(run, "observed_car", "observed_car2")
    print("SAME" if ok else "DIFFERENT", run)


if __name__ == "__main__":
    main()
