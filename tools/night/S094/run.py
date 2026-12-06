"""S094 rain: the scratch project, the compile, the assets, the checks and pictures. No window.

    python tools/night/S094/run.py setup            scratch project models/night/S094/proj (copies, never touches unreal/)
    python tools/night/S094/run.py compile          the editor modules, the plugin among them
    python tools/night/S094/run.py assets           the plugin's materials (assets.py)
    python tools/night/S094/run.py shots [name...]  checks, costs and pictures (all, or only the named shots)
    python tools/night/S094/run.py sheet            the picture sheet and GIF into library/gated/S094/
    python tools/night/S094/run.py clean            delete the scratch Intermediate folders
compile, assets and shots take the one Unreal turn (tools/night/turn.py) by themselves.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / "models/night/S094"
PROJ = WORK / "proj"
UPROJECT = PROJ / "MakeAlive.uproject"
OUT = WORK / "out"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
QUIET = ["-unattended", "-nosplash", "-nopause", "-NoSound"]


def free_gb():
    return shutil.disk_usage(ROOT).free / 2**30


def setup():
    PROJ.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "unreal/MakeAlive.uproject", UPROJECT)
    for part in ("Config", "Source"):
        shutil.copytree(ROOT / "unreal" / part, PROJ / part, dirs_exist_ok=True)
    built = ROOT / ".worktrees/game/unreal/Content"   # read only: the grey street, already built
    for part in ("Maps", "Street"):
        shutil.copytree(built / part, PROJ / "Content" / part, dirs_exist_ok=True)
    plugin = PROJ / "Plugins/NightRain"
    shutil.rmtree(plugin / "Source", ignore_errors=True)
    shutil.copytree(HERE / "Plugin/NightRain", plugin, dirs_exist_ok=True)
    print(f"setup done, {free_gb():.1f} GB free")


def held(step, rest):
    """Run a step while holding the Unreal turn."""
    if free_gb() < 8:
        sys.exit(f"only {free_gb():.1f} GB free: stopping")
    return subprocess.call([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--",
                            sys.executable, str(Path(__file__).resolve()), f"_{step}", *rest])


def unreal_run(args, log, minutes):
    p = subprocess.Popen(f'"{EDITOR}" "{UPROJECT}" {args} {" ".join(QUIET)} -abslog="{log}"',
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return p.wait(timeout=minutes * 60)
    except subprocess.TimeoutExpired:
        subprocess.call(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL)
        print(f"hung after {minutes} minutes; log {log}")
        return 1


def lines_of(log, *words):
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    return [l.split("]", 2)[-1] for l in text.splitlines() if any(w in l for w in words)]


def compile_():
    bat = ENGINE / "Engine/Build/BatchFiles/Build.bat"
    log = WORK / "compile.log"
    with open(log, "w") as f:
        code = subprocess.call([str(bat), "MakeAliveEditor", "Win64", "Development", f"-Project={UPROJECT}",
                                "-WaitMutex", "-NoUBA", "-MaxParallelActions=4"], stdout=f, stderr=subprocess.STDOUT)
    text = log.read_text(errors="replace")
    print("\n".join(l for l in text.splitlines() if "error" in l.lower() or "warning C" in l)[:6000])
    print("\n".join(text.splitlines()[-6:]))
    print(f"compile exit {code}")
    return code


def assets():
    log = WORK / "assets.log"
    shutil.rmtree(PROJ / "Plugins/NightRain/Content", ignore_errors=True)   # a clean start: the script cannot replace a loaded asset
    script = (HERE / "assets.py").as_posix()
    unreal_run(f'-run=pythonscript -script="{script}"', log, 20)
    for l in lines_of(log, "RAINASSETS", "LogPython: Error", "Fatal error", "Failed to compile", "LogMaterial: Warning",
                      "LogMaterial: Error")[:60]:
        print(l)
    ok = bool(lines_of(log, "RAINASSETS done"))
    print("assets", "ok" if ok else "FAILED", log)
    return 0 if ok else 1


# --- what the pictures and checks look at (UE centimetres: street along -Y, X across) -----------------
def lamps():
    out = []
    for y in range(-300, -8400, -1400):
        out += [f"lamp -520 {y} 430 55", f"lamp 520 {y - 700} 430 55"]
    out.append("lamp -1350 -330 270 5")   # one dim bulb in the room the indoor view stands in
    return out


SHOTS = {  # name: (mode, eye, target, fov, strike yaw or None)
    "street_day": ("day", (0, 320, 170), (0, -3000, 330), 85, None),
    "street_night": ("night", (0, 320, 170), (0, -3000, 330), 85, None),
    "lightning": ("night", (0, 320, 170), (0, -3000, 480), 85, -93),
    "indoor_night": ("night", (-1230, -143, 205), (-500, -143, 165), 80, None),
    "indoor_day": ("day", (-1230, -143, 205), (-500, -143, 165), 80, None),
    "drips": ("night", (-80, 250, 200), (-420, 630, 235), 70, None),
    "drips_day": ("day", (-80, 250, 200), (-420, 630, 235), 70, None),
    "facade": ("night", (-150, -1500, 170), (800, -3000, 520), 75, None),
    "roof": ("day", (1750, -6000, 1260), (900, -6500, 1000), 80, None),
    "splashes": ("night", (-420, -1900, 150), (-520, -2300, 20), 70, None),
}


def plan(only):
    p = ["storm 0", "rain 1", "wet 1"] + lamps() + ["wait 10"]
    if not only or "check" in only:
        p += ["height road 0 -2000 0 6", "height pavement 550 -2000 12 6", "height roof -1500 -143 1400 350",
              "cover road 0 -2000 150 0", "cover pavement 550 -2000 150 0", "cover indoors -1200 -143 150 1",
              "cover above_roof -1500 -143 2500 0", "drips 200",
              "wet 0", "rain 1", "wait 300", "wetness after_10s_rain 0.42 0.6",
              "rain 0", "wait 300", "wetness 10s_after_it_stops 0.38 0.58",
              "rain 0.8", "strike_check", "rain 1", "wet 1"]
    for name, (mode, eye, target, fov, strike) in SHOTS.items():
        if only and name not in only:
            continue
        extra = "" if strike is None else f" {strike}"
        p.append(f"shot {name} {mode} {' '.join(map(str, eye + target))} {fov}{extra}")
    if not only or "film" in only:
        p.append("film film night 0 320 170 0 -3000 380 85 60 26 -96")
    if not only or "cost" in only:
        p += ["shot costview night 0 320 170 0 -3000 330 85", "rain 0", "wet 0", "cost off 120", "rain 1", "wet 1",
              "cost on 120", "rain 0", "wet 0", "cost off 120", "rain 1", "wet 1", "cost on 120"]
    return "\n".join(p) + "\n"


def shots(only):
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        if (not only) or old.stem in only or ("film" in only and old.stem.startswith("film_")):
            old.unlink()
    plan_file = WORK / "plan.txt"
    plan_file.write_text(plan(only))
    log = WORK / "shots.log"
    unreal_run(f'/Game/Maps/Street -game -RenderOffScreen -ResX=960 -ResY=540 -ForceRes -benchmark -fps=30 '
               f'-ExecCmds="r.VSync 0" -NightRainPlan="{plan_file}" -NightRainOut="{OUT}"', log, 25)
    for l in lines_of(log, "RAIN ", "RAINCHECK", "RAINCOST", "Fatal error", "LogMaterial: Warning", "LogMaterial: Error",
                      "Failed to compile")[:80]:
        print(l)
    done = lines_of(log, "RAINCHECK DONE")
    return 0 if done and " 0 failed" in done[-1] else 1


def clean():
    for folder in [PROJ / "Intermediate", PROJ / "Plugins/NightRain/Intermediate", PROJ / "DerivedDataCache"]:
        shutil.rmtree(folder, ignore_errors=True)
    print(f"clean done, {free_gb():.1f} GB free")


if __name__ == "__main__":
    step, rest = sys.argv[1], sys.argv[2:]
    if step == "setup":
        setup()
    elif step in ("compile", "assets", "shots"):
        sys.exit(held(step, rest))
    elif step == "_compile":
        sys.exit(compile_())
    elif step == "_assets":
        sys.exit(assets())
    elif step == "_shots":
        sys.exit(shots(rest))
    elif step == "sheet":
        sys.exit(subprocess.call([sys.executable, str(HERE / "sheet.py")]))
    elif step == "clean":
        clean()
    else:
        sys.exit(__doc__)
