"""S089's own commands. No window ever opens. Every Unreal run waits for the one Unreal turn.

    python tools/night/S089/run.py setup      the scratch project models/night/S089/proj (copies, not in git)
    python tools/night/S089/run.py compile    build it
    python tools/night/S089/run.py place      materials, lamps, windows into the scratch street map
    python tools/night/S089/run.py shots [views.txt]   pictures into models/night/S089/shots
    python tools/night/S089/run.py clean      delete the scratch Intermediate folders
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "models/night/S089"
PROJ = OUT / "proj"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
LOG = OUT / "unreal_run.log"  # an exact path: a Unreal that will not die can hold the default log open


def turn(cmd, env=None, output=None, timeout=None):
    full = [sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--"] + cmd
    with open(output, "wb") as out:
        return subprocess.call(full, cwd=PROJ, env={**os.environ, **(env or {})}, stdout=out,
                               stderr=subprocess.STDOUT, timeout=timeout)


def free_gb():
    return shutil.disk_usage(ROOT).free / 1e9


def mirror(source, target):
    """Copy what changed; remove what is gone."""
    target.mkdir(parents=True, exist_ok=True)
    kept = set()
    for path in source.rglob("*"):
        rel = path.relative_to(source)
        kept.add(rel)
        if path.is_dir():
            (target / rel).mkdir(exist_ok=True)
        elif not (target / rel).exists() or (target / rel).read_bytes() != path.read_bytes():
            shutil.copy(path, target / rel)
    for path in sorted(target.rglob("*"), reverse=True):
        if path.relative_to(target) not in kept:
            path.rmdir() if path.is_dir() else path.unlink()


def setup():
    PROJ.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "unreal/MakeAlive.uproject", PROJ / "MakeAlive.uproject")
    mirror(ROOT / "unreal/Config", PROJ / "Config")
    mirror(ROOT / "unreal/Source", PROJ / "Source")
    content = ROOT / ".worktrees/game/unreal/Content"
    if not (PROJ / "Content/Maps/Street.umap").exists():
        shutil.copytree(content, PROJ / "Content", dirs_exist_ok=True)
    sync()
    print(f"setup done, {free_gb():.0f} GB free")


def sync():
    plugin = PROJ / "Plugins/MALighting"
    mirror(HERE / "Plugin/MALighting/Source", plugin / "Source")
    shutil.copy(HERE / "Plugin/MALighting/MALighting.uplugin", plugin / "MALighting.uplugin")
    (plugin / "Content").mkdir(exist_ok=True)
    (PROJ / "Content/Python").mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "init_unreal.py", PROJ / "Content/Python/init_unreal.py")


def compile_():
    if free_gb() < 8:
        sys.exit(f"only {free_gb():.0f} GB free: not building")
    sync()
    bat = ENGINE / "Engine/Build/BatchFiles/Build.bat"
    (PROJ / "build.cmd").write_text(
        f'@echo off\r\ncall "{bat}" MakeAliveEditor Win64 Development "-Project=%~dp0MakeAlive.uproject" '
        '-WaitMutex -NoUBA\r\n')
    log = OUT / "compile.log"
    code = turn(["cmd", "/c", str(PROJ / "build.cmd")], output=log)
    text = log.read_text(errors="replace")
    bad = [line for line in text.splitlines() if re.search(r"\berror\b|fatal", line, re.I)]
    print("\n".join(bad[:25]) if code else "compiled")
    if code:
        print(text[-1500:] if not bad else f"log: {log}")
        sys.exit(1)


def lines(pattern):
    if not LOG.exists():
        return []
    found = [l for l in LOG.read_text(errors="replace").splitlines() if re.search(pattern, l)]
    return [re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", l) for l in found]


def editor(args, env, name, timeout):
    try:
        LOG.unlink(missing_ok=True)
    except PermissionError:
        pass
    code = turn([str(EDITOR), str(PROJ / "MakeAlive.uproject")] + args + ["-unattended", "-nosplash", "-nopause", "-NoSound", f"-abslog={LOG}"],
                env=env, output=OUT / f"{name}.out", timeout=timeout)
    if LOG.exists():
        shutil.copy(LOG, OUT / f"{name}.log")
    return code


def place():
    sync()
    env = {"MA_JOB": str(HERE / "place.py"), "MA_STREET": str(ROOT / "models/street")}
    code = editor(["-RenderOffScreen"], env, "place", 2400)
    print("\n".join(lines(r"MAPLACE|MAJOB|LogPython: Error|Fatal error|Material.*[Ee]rror|Failed to compile")[:40]))
    if not lines("MAPLACE done"):
        sys.exit(f"place failed (exit {code}); log: {OUT / 'place.log'}")


def shots(views=HERE / "views.txt"):
    sync()
    where = OUT / "shots"
    where.mkdir(parents=True, exist_ok=True)
    env = {"MA_SHOTS": str(where), "MA_VIEWS": str(Path(views).resolve())}
    code = editor(["/Game/Maps/Street", "-game", "-windowed", "-RenderOffScreen", "-ResX=960", "-ResY=540", "-ForceRes", "-benchmark",
                   "-fps=30"], env, "shots", 2400)
    print("\n".join(lines(r"MALIGHT|SHOT |Fatal error|LogMaterial.*(Error|Warning)|Failed to compile")[:80]))
    if not lines("SHOT DONE"):
        sys.exit(f"shots failed (exit {code}); log: {OUT / 'shots.log'}")


def clean():
    for folder in [PROJ / "Intermediate", PROJ / "Plugins/MALighting/Intermediate"]:
        shutil.rmtree(folder, ignore_errors=True)
    print(f"{free_gb():.0f} GB free")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    {"setup": setup, "compile": compile_, "place": place, "clean": clean,
     "shots": lambda: shots(*sys.argv[2:])}.get(what, lambda: sys.exit(__doc__))()
