"""S091's scratch project: python tools/night/S091/run.py [setup] [compile] [content] [shots] [bench] [clean]

Every Unreal run takes the one Unreal turn (tools/night/turn.py --ue). No window ever opens.
setup    models/night/S091/proj: the game's project files, the game worktree's content, this plugin
content  M_Scope (copied back into the plugin, committed) and the two scoped guns
shots    pictures into models/night/S091/shots     bench    frame times into models/night/S091/bench.log
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / "tools/night/S091"
OUT = ROOT / "models/night/S091"
PROJ = OUT / "proj"
UPROJECT = PROJ / "MakeAlive.uproject"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
PLUGIN = PROJ / "Plugins/MakeAliveScope"


def free_gb():
    return shutil.disk_usage(ROOT).free / 1e9


def turn(args):
    return subprocess.call([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--", *map(str, args)],
                           stdout=(OUT / "last.out").open("w"), stderr=subprocess.STDOUT)


def setup():
    OUT.mkdir(parents=True, exist_ok=True)
    PROJ.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "unreal/MakeAlive.uproject", UPROJECT)
    for part in ("Config", "Source"):
        shutil.copytree(ROOT / "unreal" / part, PROJ / part, dirs_exist_ok=True)
    content = ROOT / ".worktrees/game/unreal/Content"
    for part in ("Maps", "Street"):  # all the street needs
        if not (PROJ / "Content" / part).exists():
            shutil.copytree(content / part, PROJ / "Content" / part)
    sync_plugin()
    print(f"setup done, {free_gb():.1f} GB free")


def sync_plugin():
    shutil.copytree(HERE / "Plugin", PLUGIN, dirs_exist_ok=True)
    text = UPROJECT.read_text()
    if "MakeAliveScope" not in text:
        UPROJECT.write_text(text.replace('"Plugins": [', '"Plugins": [\n\t\t{ "Name": "MakeAliveScope", "Enabled": true },', 1))


def compile_():
    if free_gb() < 8:
        sys.exit(f"only {free_gb():.1f} GB free: not building")
    sync_plugin()
    code = turn([ENGINE / "Engine/Build/BatchFiles/Build.bat", "MakeAliveEditor", "Win64", "Development",
                 f"-Project={UPROJECT}", "-WaitMutex", "-NoUBA"])
    lines = (OUT / "last.out").read_text(errors="replace").splitlines()
    shutil.copy2(OUT / "last.out", OUT / "compile.log")
    for line in [l for l in lines if "error" in l.lower() or "warning C" in l][:30] + lines[-4:]:
        print(line)
    if code:
        sys.exit(f"compile failed ({code})")


def editor(name, more, proof):
    log = OUT / f"{name}.log"
    log.unlink(missing_ok=True)
    code = turn([EDITOR, UPROJECT, *more, "-unattended", "-nosplash", "-nopause", "-NoSound", f"-abslog={log}"])
    lines = log.read_text(errors="replace").splitlines() if log.exists() else []
    wanted = [l for l in lines if "SCOPE" in l or "Fatal error" in l or "LogPython: Error" in l
              or ("M_Scope" in l and ("rror" in l or "ailed" in l))]
    for line in wanted[:60]:
        print(line.split("]")[-1])
    if not any(proof in l for l in lines):
        sys.exit(f"{name} failed (exit {code}); log: {log}")


def content():
    sync_plugin()
    script = (HERE / "make_content.py").as_posix()
    editor("content", ["-run=pythonscript", f"-script={script}"], "SCOPE content done")
    (HERE / "Plugin/Content").mkdir(exist_ok=True)
    shutil.copy2(PLUGIN / "Content/M_Scope.uasset", HERE / "Plugin/Content/M_Scope.uasset")


def game(name, flags):
    sync_plugin()
    editor(name, ["/Game/Maps/Street", "-game", "-RenderOffScreen", "-ResX=1920", "-ResY=1080", "-ForceRes",
                  "-NoVSync", *flags], "SCOPE done")


def shots():
    folder = OUT / "shots"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    game("shots", [f"-ScopeShots={folder.as_posix()}"])


def bench():
    game("bench", ["-ScopeBench"])


def clean():
    for part in (PROJ / "Intermediate", PLUGIN / "Intermediate"):
        shutil.rmtree(part, ignore_errors=True)
    print(f"cleaned, {free_gb():.1f} GB free")


for step in sys.argv[1:]:
    {"setup": setup, "compile": compile_, "content": content, "shots": shots, "bench": bench, "clean": clean}[step]()
