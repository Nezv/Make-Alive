"""Ends picture games (shots.py) that logged their end but stay half-closed, holding the one Unreal slot: SHOT DONE and the
DLSS shutdown line in their -abslog, and the log idle for 25 s. Prints what it ended. Usage: reap_zombies.py [seconds to keep watching]"""
import re
import subprocess
import sys
import time
from pathlib import Path

POWERSHELL = ("Get-CimInstance Win32_Process -Filter \"name='UnrealEditor.exe'\" | ForEach-Object "
              "{ '' + $_.ProcessId + '|' + $_.CommandLine }")


def once():
    out = subprocess.run(["powershell", "-NoProfile", "-Command", POWERSHELL], capture_output=True, text=True).stdout
    for line in out.splitlines():
        pid, _, cmd = line.partition("|")
        m = re.search(r'-abslog=([^"]+?\.log)', cmd)
        if not pid.strip() or not m or "-game" not in cmd:
            continue
        log = Path(m.group(1))
        if not log.exists() or time.time() - log.stat().st_mtime < 25:
            continue
        text = log.read_text(errors="replace")
        if "SHOT DONE" in text and "ShutdownModule Leave" in text:
            subprocess.run(["taskkill", "/F", "/PID", pid.strip()], capture_output=True)
            print("ended finished picture game", pid.strip(), log.name, flush=True)


end = time.time() + (float(sys.argv[1]) if len(sys.argv) > 1 else 0)
once()
while time.time() < end:
    time.sleep(10)
    once()
