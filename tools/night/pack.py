"""Start one worker that packs the night's work into the game: python tools/night/pack.py [--at 05:00]"""
import argparse
import datetime
import pathlib
import subprocess
import sys
import time

WORKER = pathlib.Path.home() / "Desktop/GitHub/Workstation/worker.py"
TASK = r"""Your item is S097: pack the work together. Nez, who is asleep: "I'd like the game to launch at night, with lamps on, and fire the guns."
1. The playable game (survivor body, first and third person, Esc menu, stairs) is committed on branch ue5 (.worktrees/game) and not on main: merge those commits into main. Don't touch uncommitted files in that tree; list them in your report.
2. Bring in, in this order, each only once it compiles and passes: working guns (tools/night/S095), lighting (S089), gun sounds (S096). Read their INTEGRATE.md and tools/night/BRIEF.md. They may be unfinished: finish what is needed. Then rain (S094), ground water (S093), reflections (S092), scopes (S091), reverberation (S090), silencers and ammo (S081): each one that works without trouble.
3. Start puts the player on the street at night with the lamps on, able to take the nine shipped guns (assets/guns) and fire them, with sound.
4. Prove it without any window: tools\unreal.ps1 -Compile, -Build, -Check, then -Package so the Desktop shortcut plays it. Put pictures and, if you can, a GIF of night firing in library/gated/S097/.
Commit after each step that works. Leave out whatever fails and say so first in your report."""

p = argparse.ArgumentParser()
p.add_argument("--at", help="HH:MM, the next time the clock shows it")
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
sys.exit(subprocess.call([sys.executable, str(WORKER), "--account", "sub", "start", "--item", "S097",  # sub: main will be spent by the 3 AM workers
                          "--title", "Pack night game", "--parallel", "--prompt", TASK]))
