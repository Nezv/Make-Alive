#!/usr/bin/env python3
"""P325: the props loot check in the game (Dev/MALootProbe.cpp), offscreen like tools/verify.py.

    python tools\\P325_PropsLoot_WaveOne\\loot_probe.py [--show] [--city-seed N] [--out DIR]

New Game through the dice screen (MAVerify), then in the city a drawer cabinet and an archive shelving are put in front
of the survivor; the survivor's own E scavenges them (countdown, noise hook), takes the pistol and the rifle, and walks
off one scavenge to stop it; then opens and shuts a door, and gets into and out of a car (P351), takes a fallen
companion's pack, climbs a fire escape, goes through a window and talks to a companion (P355): all of it is the one E of
UMAInteractionComponent. Pictures into work\\gated\\P325\\<time>\\, LOOTPROBE lines printed.
Exit 0 when all pictures are there, no expectation FAILED and the probe ended 'done'.

P353: the run has sound (the game is not in front, so the speakers stay quiet), and Audio/MASoundSubsystem.cpp logs one
MASOUND <slot> <asset> line for each sound that really starts. They are counted; exit 1 if one of HEARD never started.
"""
import argparse
import collections
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
SHOTS = ["1_closed", "2_scavenging", "3_open", "3b_open_close", "4_took_p19_close", "5_shelf_scavenging",
         "6_shelf_open", "6b_shelf_open_close", "7_took_ak47_close", "8_door", "9_car", "10_pack", "14_window", "15_window_broken",
         "16_talk", "17_talk_card"]
ESCAPE_SHOTS = ["11_escape", "12_climbing", "13_escape_top"]  # only in a city that has a fire escape
HEARD = ["DoorOpen", "DoorClose", "ScavengeStart", "ScavengeLoop", "ContainerOpened", "ItemTaken"]  # what this walk makes


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--show", action="store_true", help="a window instead of offscreen")
    parser.add_argument("--city-seed", type=int)
    parser.add_argument("--group-seed", type=int)
    parser.add_argument("--out")
    parser.add_argument("--timeout", type=float, default=25, help="minutes")
    args = parser.parse_args()
    run = Path(args.out) if args.out else ROOT / "work" / "gated" / "P325" / time.strftime("%m-%d_%H%M%S")
    run = run.resolve()
    run.mkdir(parents=True, exist_ok=True)
    log = run / "game.log"
    engine = unreal_dir()
    command = [str(engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"), str(ROOT / "unreal" / "MakeAlive.uproject"),
               "/Game/Maps/Menu", "-game", f"-MAVerify={run}", "-MALootProbe", f"-abslog={log}", f"-UserDir={run / 'profile'}",
               "-ini:Game:[MACity]:bRuntimeCity=True", "-ResX=1920", "-ResY=1080", "-ForceRes", "-unattended", "-nosplash",
               "-windowed" if args.show else "-RenderOffScreen"]
    if args.group_seed:
        command.append(f"-MAVerifyGroup={args.group_seed}")
    if args.city_seed:
        command.append(f"-MAVerifyCity={args.city_seed}")
    print(f"loot_probe: run folder {run}", flush=True)
    process = subprocess.Popen(command, cwd=ROOT)
    start = time.time()
    while process.poll() is None:
        time.sleep(2)
        if time.time() - start > args.timeout * 60:
            print(f"loot_probe: FAILED, no end after {args.timeout} minutes", flush=True)
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)  # our own game only
            break
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    for line in text.splitlines():
        if "LOOTPROBE" in line or "LOOT " in line or "INTERACT " in line or "VERIFY control" in line:
            print("  " + line[30:260])
    bad = [ln for ln in text.splitlines() if "Fatal error" in ln or "Ensure condition failed" in ln]
    wanted = SHOTS + ([] if "this city has no fire escape" in text else ESCAPE_SHOTS)
    shots = [run / f"{n}.png" for n in wanted if (run / f"{n}.png").exists()]
    done = "LOOTPROBE end: done" in text
    sounds = [ln.split("MASOUND ", 1)[1].split() for ln in text.splitlines() if "LogMASound: Display: MASOUND " in ln]
    heard = collections.Counter(s[0] for s in sounds)
    for (slot, asset), count in sorted(collections.Counter(tuple(s[:2]) for s in sounds).items()):
        print(f"  MASOUND {slot} {asset} x{count}")
    silent = [slot for slot in HEARD if not heard[slot]]
    errors = [ln for ln in text.splitlines() if "LogMASound: Error" in ln]
    for ln in errors:
        print("  " + ln[30:260])
    print(f"loot_probe: {len(sounds)} sounds started, never started: {', '.join(silent) or 'none'}, {len(errors)} sound errors")
    print(f"loot_probe: {len(shots)} of {len(wanted)} pictures, probe {'done' if done else 'NOT done'}, {len(bad)} fatal/ensure lines")
    return 0 if len(shots) == len(wanted) and done and not bad and not silent and not errors else 1


if __name__ == "__main__":
    sys.exit(main())
