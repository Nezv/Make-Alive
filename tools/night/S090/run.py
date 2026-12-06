"""The scratch project in models/night/S090/proj: set up, compile, render the demo. Unreal takes its turn.

    python tools/night/S090/run.py setup compile demo

setup: copies the game's project (and .worktrees/game's built street) and this plugin, nothing else touched.
compile: the editor build, no UBA. demo: no window, no sound card (-deterministicaudio -RenderOffScreen);
the takes land in models/night/S090/takes/.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / "models/night/S090"
PROJ = WORK / "proj"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
TURN = [sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--"]


def free_gb():
    return shutil.disk_usage(ROOT).free / 1e9


def setup():
    PROJ.mkdir(parents=True, exist_ok=True)
    # The game's code before the night plugins joined it (44ea61a): the scratch project holds only this plugin,
    # so it must not need the others. Needs the tree's Content to match (.worktrees/game's).
    if not (PROJ / "Source/MakeAlive/Walker.cpp").exists():
        old = WORK / "_old"
        old.mkdir(exist_ok=True)
        archive = subprocess.run(["git", "archive", "44ea61a", "unreal/Source", "unreal/Config", "unreal/MakeAlive.uproject"],
                                 cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(old)], input=archive, check=True)
        shutil.copy2(old / "unreal/MakeAlive.uproject", PROJ)
        for part in ("Config", "Source"):
            shutil.copytree(old / "unreal" / part, PROJ / part, dirs_exist_ok=True)
        shutil.rmtree(old)
    content = ROOT / ".worktrees/game/unreal/Content"
    if not (PROJ / "Content/Maps/Street.umap").exists():
        shutil.copytree(content, PROJ / "Content", dirs_exist_ok=True)
    shutil.copytree(HERE / "Plugin/StreetAcoustics", PROJ / "Plugins/StreetAcoustics", dirs_exist_ok=True)
    print(f"setup done, {free_gb():.1f} GB free")


def compile_():
    if free_gb() < 8:
        sys.exit(f"only {free_gb():.1f} GB free: not building")
    log = WORK / "compile.log"
    with open(log, "w") as out:
        code = subprocess.call(TURN + [
            str(ENGINE / "Engine/Build/BatchFiles/Build.bat"), "MakeAliveEditor", "Win64", "Development",
            f"-Project={PROJ / 'MakeAlive.uproject'}", "-WaitMutex", "-NoUBA", "-MaxParallelActions=4"],
            stdout=out, stderr=subprocess.STDOUT)
    lines = log.read_text(errors="replace").splitlines()
    for line in [l for l in lines if " error" in l.lower() or "fatal" in l.lower()][:30] + lines[-6:]:
        print(line)
    if code:
        sys.exit(f"compile failed ({code}); {log}")


def demo():
    takes = WORK / "takes"
    shutil.rmtree(takes, ignore_errors=True)
    takes.mkdir(parents=True)
    log = WORK / "demo.log"
    code = subprocess.call(TURN + [
        str(ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"), str(PROJ / "MakeAlive.uproject"),
        "/Game/Maps/Street", "-game", f"-AcousticsDemo={takes}", "-deterministicaudio", "-RenderOffScreen",
        "-ResX=320", "-ResY=180", "-ForceRes", "-usefixedtimestep", "-fps=60",  # not -benchmark: it turns audio off
        "-unattended", "-nosplash", "-nopause",
        f"-abslog={log}"], stdout=subprocess.DEVNULL, timeout=3600)
    for line in log.read_text(errors="replace").splitlines():
        if any(k in line for k in ("LogAcousticsDemo", "LogStreetAcoustics", "Fatal error", "Non-realtime", "Registering submix Acoustics")):
            print(line.split("]")[-1])
    report = takes / "report.txt"
    print(report.read_text() if report.exists() else f"no report (exit {code}); {log}")


for step in sys.argv[1:]:
    {"setup": setup, "compile": compile_, "demo": demo}[step]()
