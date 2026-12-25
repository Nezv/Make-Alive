#!/usr/bin/env python3
"""P375: P360's play.py for both looks, with the laptop in a known state: Balanced, fans 40 % (what Nez allows for tests,
no more), and back to what it was afterwards, also when a run fails.

    python tools\\P375_Port_WaveOne\\timed.py <name> --exe <a staged copy's exe> [play.py's options]
        (not the installed game itself: play.py takes that for somebody playing and stops)
    python tools\\P375_Port_WaveOne\\timed.py --restore      puts back what a killed run left

It takes the Unreal slot itself, and gives it back for a while when Blender or a cook runs beside it. For each look a short run that is
not counted (the graphics driver makes its pipelines) and the measured one: work\\gated\\P360\\<name>_start, <name>_best.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAY = ROOT / "tools" / "P360_Performance_WaveOne" / "play.py"
FOUND = ROOT / "work" / "gated" / "P375" / "laptop_found.json"
MODE, FANS = 1, "40%"  # Balanced
BUSY = 75


def ask(**command):
    with open(r"\\.\pipe\shell-breeze", "r+b", buffering=0) as pipe:
        pipe.write(json.dumps(command).encode() + b"\n")
        line = b""
        while not line.endswith(b"\n"):
            line += pipe.read(1) or b"\n"
    answer = json.loads(line)
    if not answer.get("ok"):
        raise SystemExit(f"timed: {command}: {answer}")
    return answer["status"]


def restore():
    if FOUND.exists():
        found = json.loads(FOUND.read_text())
        ask(cmd="setFans", fans=found["fans"])
        ask(cmd="setMode", mode=found["mode"])
        now = ask(cmd="status")
        FOUND.unlink()
        print(f"timed: laptop back to {now['modeName']}, fans {now['fans']} (found {found['modeName']}, {found['fans']})", flush=True)


def main():
    if sys.argv[1:] == ["--restore"]:
        return restore()
    if sys.argv[1] != "--in-slot":
        while True:
            code = subprocess.call([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--no-watch", "--",
                                    sys.executable, __file__, "--in-slot", *sys.argv[1:]])
            if code != BUSY:
                return code
            time.sleep(60)
    name, more = sys.argv[2], sys.argv[3:]
    if subprocess.call([sys.executable, str(PLAY), "quiet", "6"]):  # Blender or a cook runs beside: give the slot back
        return BUSY
    restore()
    code = 0
    status = ask(cmd="status")
    FOUND.parent.mkdir(parents=True, exist_ok=True)
    FOUND.write_text(json.dumps({k: status[k] for k in ("mode", "modeName", "fans")}))
    try:
        ask(cmd="setMode", mode=MODE)
        ask(cmd="setFans", fans=FANS)
        time.sleep(30)  # the fans settle
        now = ask(cmd="status")
        print(f"timed: {now['modeName']}, fans {now['fans']}, {now['sample']['cpuTemp']}/{now['sample']['gpuTemp']} C", flush=True)
        for look in ("start", "best"):
            subprocess.call([sys.executable, str(PLAY), f"{name}_warm_{look}", "--look", look, "--seconds", "5", *more])
            code = subprocess.call([sys.executable, str(PLAY), f"{name}_{look}", "--look", look, *more]) or code
        return code
    finally:
        restore()


if __name__ == "__main__":
    sys.exit(main())
