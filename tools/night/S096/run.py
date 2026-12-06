"""S096's scratch project: python tools/night/S096/run.py [setup] [compile] [content] [selftest] [clean]

Every Unreal run takes the one Unreal turn (tools/night/turn.py --ue). No window opens, no sound plays.
setup     models/night/S096/proj: the game's project files and this plugin
content   the wav files imported into the plugin as sound waves
selftest  the game with no window and no audio device: every sound loaded, every event fired
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / "tools/night/S096"
OUT = ROOT / "models/night/S096"
PROJ = OUT / "proj"
UPROJECT = PROJ / "MakeAlive.uproject"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
PLUGIN = PROJ / "Plugins/GunSounds"


def free_gb():
    return shutil.disk_usage(ROOT).free / 1e9


def turn(args, out):
    with open(out, "w") as f:
        return subprocess.call([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--", *map(str, args)],
                               stdout=f, stderr=subprocess.STDOUT)


def setup():
    PROJ.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "unreal/MakeAlive.uproject", UPROJECT)
    for part in ("Config", "Source"):
        shutil.copytree(ROOT / "unreal" / part, PROJ / part, dirs_exist_ok=True)
    sync_plugin()
    print(f"setup done, {free_gb():.1f} GB free")


def sync_plugin():
    shutil.copytree(HERE / "Plugin", PLUGIN, dirs_exist_ok=True, ignore=shutil.ignore_patterns("Content"))
    (PLUGIN / "Content").mkdir(exist_ok=True)


def compile_():
    if free_gb() < 8:
        sys.exit(f"only {free_gb():.1f} GB free: not building")
    sync_plugin()
    log = OUT / "compile.log"
    code = turn([ENGINE / "Engine/Build/BatchFiles/Build.bat", "MakeAliveEditor", "Win64", "Development",
                 f"-Project={UPROJECT}", "-WaitMutex", "-NoUBA"], log)
    lines = log.read_text(errors="replace").splitlines()
    for line in [l for l in lines if "error" in l.lower() or "warning C" in l][:30] + lines[-4:]:
        print(line)
    if code:
        sys.exit(f"compile failed ({code})")


def editor(name, more, proof):
    log = OUT / f"{name}.log"
    log.unlink(missing_ok=True)
    code = turn([EDITOR, UPROJECT, *more, "-unattended", "-nosplash", "-nopause", "-NoSound", f"-abslog={log}"],
                OUT / f"{name}.out")
    lines = log.read_text(errors="replace").splitlines() if log.exists() else []
    wanted = [l for l in lines if "GUNSOUND" in l or "LogGunSounds" in l or "Fatal error" in l or "LogPython: Error" in l]
    for line in wanted[:50]:
        print(line.split("]")[-1])
    if not any(proof in l for l in lines):
        sys.exit(f"{name} failed (exit {code}); log: {log}")


def content():
    sync_plugin()
    script = (HERE / "import_sounds.py").as_posix()
    editor("content", ["-run=pythonscript", f"-script={script}"], "GUNSOUND IMPORT DONE")


def selftest():
    sync_plugin()
    editor("selftest", ["/Engine/Maps/Entry?game=/Script/Engine.GameModeBase", "-game", "-nullrhi", "-benchmark",
                        "-fps=60", "-ExecCmds=GunSounds.SelfTest"], "GUNSOUND SELFTEST DONE")


def clean():
    for part in (PROJ / "Intermediate", PLUGIN / "Intermediate"):
        shutil.rmtree(part, ignore_errors=True)
    print(f"cleaned, {free_gb():.1f} GB free")


for step in sys.argv[1:]:
    {"setup": setup, "compile": compile_, "content": content, "selftest": selftest, "clean": clean}[step]()
