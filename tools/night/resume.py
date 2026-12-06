"""Continue the night wave with 14 fresh main workers: python tools/night/resume.py [--at 03:01]"""
import ast
import argparse
import datetime
import pathlib
import subprocess
import sys
import time

WORKER = pathlib.Path.home() / "Desktop/GitHub/Workstation/worker.py"
IDS = """c7a578d3 ff2db5e8 e1bfdac2 30b94246 54e7c7ef c8dfb7d3 b13983a6 8ceabeb8
a05af72f bd94eb29 f36646bb 3162a585 edb3f714 93af9aaf
d50d9611 50066dac 8e8e944b 860538de d551c5dd
55b39566 dd1146a1 0b34a2ab 3cad1c9f 0a6b1aa0""".split()
# the same tasks as the launch, read from it without running it
LAUNCH = pathlib.Path(__file__).with_name("launch.py")
JOBS = next(ast.literal_eval(n.value) for n in ast.parse(LAUNCH.read_text(encoding="utf-8")).body
            if isinstance(n, ast.Assign) and n.targets[0].id == "JOBS")
CONTINUE = (" A first worker on this item was cut off by the usage limit. Continue its work, don't start over: "
            "the packed night game exists (read library/gated/S097/REPORT.md and the 'Night plugins' section of CLAUDE.md; "
            "the live plugins are in unreal/Plugins, your scratch copy and reports in tools/night/<item>). Read your item's own "
            "folders, `git log` and `git status` for what was done, finish your piece and join it into the game as that report "
            "describes, prove it with tools/unreal.ps1 -Compile, -Check and -Package, commit, and report. Any 23:00 deadline in "
            "the brief belonged to the first run: ignore it.")

p = argparse.ArgumentParser()
p.add_argument("--at", help="HH:MM, the next time the clock shows it")
p.add_argument("--only", nargs="+", metavar="S###", help="relaunch just these items")
a = p.parse_args()
if a.at:
    h, m = map(int, a.at.split(":"))
    now = datetime.datetime.now()
    when = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if when <= now:
        when += datetime.timedelta(days=1)
    print(f"waiting until {when:%a %H:%M}", flush=True)
    while datetime.datetime.now() < when:
        time.sleep(30)


def worker(*args):
    return subprocess.call([sys.executable, str(WORKER), "--account", "main", *args])


for i in IDS:
    worker("stop", i)  # the first run's workers, so no two work on one item
failed = 0
SKIP = ("S076", "S077", "S078", "S079", "S080")  # old guns kept, melee finished (Nez)
JOBS = [j for j in JOBS if j[0] not in SKIP and (not a.only or j[0] in a.only)]
for item, title, task in JOBS:
    prompt = f"Read tools/night/BRIEF.md and follow it. Your item is {item}. {task}{CONTINUE}"
    failed += bool(worker("start", "--item", item, "--title", title, "--parallel", "--prompt", prompt))
print(f"started {len(JOBS) - failed} of {len(JOBS)}")
