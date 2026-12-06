"""Run a command when a slot is free: python tools/night/turn.py [--ue] -- <exe> <args>
Three slots for Blender; --ue is the single Unreal slot."""
import msvcrt
import os
import pathlib
import subprocess
import sys
import time

slots = pathlib.Path(__file__).resolve().parents[2] / ".ws" / "turns"
slots.mkdir(parents=True, exist_ok=True)
at = sys.argv.index("--")
cmd = sys.argv[at + 1:]
name, count = ("ue", 1) if "--ue" in sys.argv[:at] else ("slot", 3)
while True:
    for i in range(count):
        f = open(slots / f"{name}{i}", "a+")
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)  # freed by Windows if we die
        except OSError:
            f.close()
            continue
        sys.exit(subprocess.call(cmd))
    time.sleep(3)
