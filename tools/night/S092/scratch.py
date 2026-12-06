"""The scratch project for S092: models/night/S092/proj, a copy of unreal/ with this plugin in it.

    python tools/night/S092/scratch.py setup | compile | assets | shots <shots.json> | clean
Every Unreal and Blender run takes its turn through tools/night/turn.py.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
WORK = ROOT / "models/night/S092"
PROJ = WORK / "proj"
UPROJECT = PROJ / "MakeAlive.uproject"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
TURN = [sys.executable, str(ROOT / "tools/night/turn.py")]


def setup():
    PROJ.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "unreal/MakeAlive.uproject", UPROJECT)
    for name in ("Config", "Source"):
        shutil.copytree(ROOT / "unreal" / name, PROJ / name, dirs_exist_ok=True)
    built = ROOT / ".worktrees/game/unreal/Content"
    for name in ("Maps", "Street"):
        shutil.copytree(built / name, PROJ / "Content" / name, dirs_exist_ok=True)
    plugin()


def plugin():
    """Copy the plugin's committed files over the scratch project's (its built Content stays)."""
    src = HERE / "Plugin/NightGlass"
    dst = PROJ / "Plugins/NightGlass"
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("Content", "Binaries", "Intermediate"))


def free_gb():
    return shutil.disk_usage(ROOT).free / 1e9


def run(args, log, env=None):
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        code = subprocess.call(TURN + ["--ue", "--"] + args, stdout=f, stderr=subprocess.STDOUT, env=env)
    print(f"exit {code}, log {log}")
    return log.read_text(encoding="utf-8", errors="replace")


def compile_():
    if free_gb() < 8:
        raise SystemExit("under 8 GB free: not building")
    plugin()
    text = run([str(ENGINE / "Engine/Build/BatchFiles/Build.bat"), "MakeAliveEditor", "Win64", "Development",
                f"-Project={UPROJECT}", "-WaitMutex", "-NoUBA"], WORK / "compile.log")
    for line in text.splitlines():
        if "error" in line.lower() or line.startswith("Result") or "Total execution" in line:
            print(line[:300])


def editor(args, log, env=None):
    return run([str(EDITOR), str(UPROJECT)] + args + ["-unattended", "-nosplash", "-nopause", "-NoSound",
                                                      f"-abslog={log}"], log.with_suffix(".out"), env)


def assets():
    plugin()
    env = dict(os.environ, NIGHTGLASS_TEST=str(WORK / "glb"))
    script = (HERE / "build_assets.py").as_posix()
    log = WORK / "assets.log"
    editor([f"-ExecCmds=py '{script}'", "-RenderOffScreen"], log, env)
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if "NGBUILD" in line or "LogPython: Error" in line or "Failed to compile" in line or "LogMaterial: Warning" in line:
            print(line[:400])


def shots(file):
    log = WORK / "shots.log"
    editor(["/Game/Maps/Street", "-game", "-RenderOffScreen", "-ResX=960", "-ResY=540", "-ForceRes",
            f"-NightGlassShots={Path(file).resolve()}"], log)
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in ("SHOT ", "NIGHTGLASS", "LogNightGlass", "Failed to compile", "Fatal error")):
            print(line[:300])


def clean():
    for p in (PROJ / "Intermediate", PROJ / "Plugins/NightGlass/Intermediate"):
        shutil.rmtree(p, ignore_errors=True)


if __name__ == "__main__":
    what = sys.argv[1]
    {"setup": setup, "compile": compile_, "assets": assets, "clean": clean,
     "shots": lambda: shots(sys.argv[2])}[what]()
    print(f"{free_gb():.1f} GB free")
