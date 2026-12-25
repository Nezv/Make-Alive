"""P273: the drive check. The game (the editor's files, -game, a visible maximized window) starts New Game on the
Barkhead street; the Walk automation (MakeAliveAutomation/Walk.h) walks the survivor to the parked sedan's driver
door, presses E, F (headlights), runs MA.Vehicles.TestDrive (pull away, a bend, hard brake, handbrake), switches
away and back as TAB does (MA.Vehicles.Switch), presses E to get out, and takes a picture at each step.
    python tools/night/turn.py --ue -- python tools/P202_Vehicles_WaveOne/vehicles_unreal/drive_check.py [--seconds 12]
    python tools/night/turn.py --ue -- python tools/P202_Vehicles_WaveOne/vehicles_unreal/drive_check.py --import [--models sedan,pickup] [--offscreen]
Out: work/gated/P273/drive/<shot>.png, run.log; the DRIVE/DRIVETEST/DRIVEINFO lines printed;
work/gated/P273/P273_drive.png (the pictures, 2 a row).

P319c: the project's default map is the Menu now, so the run names /Game/Maps/Street itself (the walker needs a player survivor).
    ... drive_check.py --spawn sedan,pickup,van    spawns each model 6 m in front of the player (MA.Vehicles.Spawn), then the
        scripted drive in it (MA.Vehicles.TestDrive), in one game, a far-apart spot for each -> work/gated/P319/finish/drive/"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import window  # noqa: E402

ENGINE = unreal_dir()
OUT = ROOT / "work" / "gated" / "P273"
SHEET = ROOT / "tools" / "P245_Lighting_WaveThree" / "lighting" / "sheet.py"

# street metres: x across, y up, z along; the sedan is parked at x 3.2, z -10 facing -z, its driver door towards x 0
ROUTE = """wait 1
jump 1.4 1 -3 -90
wait 2
cmd MA.Vehicles.Info
shot p1_parked
walk 1.8 -10.2
wait 0.6
key E
wait 2
shot p2_seated
key F
wait 0.5
cmd MA.Vehicles.TestDrive {seconds} stay
wait {t1}
shot p3_pulling_away
wait {t2}
shot p4_cruising
wait {t3}
shot p5_braking
wait {t4}
shot p6_stopped
cmd MA.Vehicles.Info
cmd MA.Vehicles.Switch
wait 2.5
shot p7_tab_away
cmd MA.Vehicles.Info
cmd MA.Vehicles.Switch driver
wait 2.5
shot p8_tab_back
key E
wait 2.5
shot p9_out
cmd MA.Vehicles.Info
cmd MA.VehicleLootCheck
wait 1
"""


SPAWN_ROUTE = """wait 1
jump {x} 1 {z} -90
wait 1.5
cmd MA.Vehicles.Spawn {model}
wait 2
shot s_{model}_parked
cmd MA.Vehicles.Info
cmd MA.Vehicles.TestDrive {seconds}
wait {t1}
shot s_{model}_pulling_away
wait {t2}
shot s_{model}_cruising
wait {t3}
shot s_{model}_braking
wait {t4}
shot s_{model}_done
cmd MA.Vehicles.Info
"""
SPOTS = [(1.4, -3), (1.4, -30), (1.4, -50), (-1.4, -20), (-1.4, -40), (1.4, -15)]


def import_standalone(models, offscreen):
    """import_drivable.py in an editor of its own (inside this process's Unreal turn), which quits at the end."""
    script = (ROOT / "tools/P202_Vehicles_WaveOne/vehicles_unreal/import_drivable.py").as_posix()
    log = OUT / "import.log"
    env = dict(os.environ, MODELS=models, P273_QUIT="1")
    cmd = [str(ENGINE / "Engine/Binaries/Win64/UnrealEditor.exe"), str(ROOT / "unreal/MakeAlive.uproject"),
           f"-ExecutePythonScript={script}", "-nosplash", f"-abslog={log}"]
    cmd += ["-RenderOffScreen", "-unattended", "-NoSound"] if offscreen else []
    ed = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not offscreen:
        print(window.show(ed.pid, running=lambda: ed.poll() is None) or "WINDOW none appeared", flush=True)
    try:
        ed.wait(timeout=1800)
    except subprocess.TimeoutExpired:
        ed.kill()
        print("the import hung: killed")
    text = log.read_text(errors="replace") if log.exists() else ""
    for m in re.finditer(r"LogPython: (?:Error: |Warning: )?(\[drivable\].*)", text):
        print(m.group(1)[:900])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--spawn", help="models to spawn and drive, comma separated (instead of the parked sedan's route)")
    ap.add_argument("--offscreen", action="store_true", help="-RenderOffScreen -unattended instead of a visible window")
    ap.add_argument("--map", default="/Game/Maps/Street")
    ap.add_argument("--import", dest="do_import", action="store_true")
    ap.add_argument("--models", default="sedan,pickup,van,taxi,police,ambulance,suv4x4,firetruck,bus,military_truck")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.do_import:
        import_standalone(a.models, a.offscreen)
        return
    folder = (ROOT / "work" / "gated" / "P319" / "finish" / "drive") if a.spawn else OUT / "drive"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.png"):
        old.unlink()
    s = a.seconds
    route = ROUTE.format(seconds=s, t1=round(s * 0.25, 2), t2=round(s * 0.28, 2), t3=round(s * 0.25, 2), t4=round(s * 0.30, 2))
    if a.spawn:
        route = ""
        for i, model in enumerate(a.spawn.split(",")):
            x, z = SPOTS[i % len(SPOTS)]
            route += SPAWN_ROUTE.format(x=x, z=z, model=model, seconds=s, t1=round(s * 0.25, 2), t2=round(s * 0.28, 2),
                                        t3=round(s * 0.25, 2), t4=round(s * 0.30 + 1.5, 2))
    route_file = OUT / "drive_route.txt"
    route_file.write_text(route, encoding="utf-8")
    log = folder / "run.log"
    log.unlink(missing_ok=True)
    cmd = [str(ENGINE / "Engine/Binaries/Win64/UnrealEditor.exe"), str(ROOT / "unreal/MakeAlive.uproject"), a.map, "-game",
           f"-MAWalk={folder}", f"-MAWalkRoute={route_file}", "-MASeed=3", "-MATime=noon", "-windowed", "-ResX=1920", "-ResY=1080",
           "-NoSound", "-nosplash", f"-abslog={log}"] + (["-RenderOffScreen", "-unattended"] if a.offscreen else [])
    game = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not a.offscreen:
        print(window.show(game.pid, running=lambda: game.poll() is None) or "WINDOW none appeared", flush=True)
    deadline = time.monotonic() + 600
    while game.poll() is None:
        if time.monotonic() > deadline:
            game.kill()
            print("the drive check hung: killed")
            break
        time.sleep(3)
    text = log.read_text(errors="replace") if log.exists() else ""
    lines = [m.group(1) for m in re.finditer(r"Log(?:MADrive|MAWalk|MAVehicleLoot\w*|Temp): (?:Display: |Warning: )?((?:DRIVE|WALK|VEHICLE|Vehicle|\[).*)", text)]
    for line in lines:
        print(line)
    for m in re.finditer(r"^.*(?:Error|error).*(?:MADrive|Drivable|Chaos).*$", text, re.M):
        print("ERR", m.group(0)[:300])
    shots = sorted(folder.glob("s_*.png" if a.spawn else "p*.png"))
    if shots:
        subprocess.run([sys.executable, str(SHEET), str((folder.parent / "drive_sheet.png") if a.spawn else (OUT / "P273_drive.png")), "2", "|".join(["", ""]),
                        *[str(p) for p in shots], "--captions", "|".join(p.stem for p in shots)], check=False)
    print(f"{len(shots)} pictures in {folder}")


main()
