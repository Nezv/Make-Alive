"""S095's scratch project and its runs. No window; every Unreal run takes the one Unreal turn.

    python tools/night/S095/run.py setup            the scratch project in models/night/S095/proj
    python tools/night/S095/run.py plugin           copy the plugin's source again (after editing it)
    python tools/night/S095/run.py compile
    python tools/night/S095/run.py content [street]  the plugin's content (and the grey street, if missing)
    python tools/night/S095/run.py check
    python tools/night/S095/run.py shots
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROJ = ROOT / "models/night/S095/proj"
UPROJECT = PROJ / "MakeAlive.uproject"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
TURN = ROOT / "tools/night/turn.py"
LOGS = PROJ / "Saved/night"


def free_gb():
    return shutil.disk_usage(ROOT).free / 2**30


def plugin():
    to = PROJ / "Plugins/NightGuns"
    for name in ("Source", "NightGuns.uplugin"):
        src = HERE / "Plugin/NightGuns" / name
        if src.is_dir():
            # Only what changed, so the build tool recompiles only that.
            for f in src.rglob("*"):
                if f.is_file():
                    t = to / name / f.relative_to(src)
                    if not t.exists() or t.read_bytes() != f.read_bytes():
                        t.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(f, t)
        else:
            to.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, to / name)


def setup():
    PROJ.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "unreal/MakeAlive.uproject", UPROJECT)
    for name in ("Config", "Source"):
        shutil.copytree(ROOT / "unreal" / name, PROJ / name, dirs_exist_ok=True)
    content = ROOT / ".worktrees/game/unreal/Content"
    if content.exists() and not (PROJ / "Content").exists():
        shutil.copytree(content, PROJ / "Content")
    plugin()
    print(f"scratch project in {PROJ}; {free_gb():.1f} GB free")


def turn(args, log, env=None):
    LOGS.mkdir(parents=True, exist_ok=True)
    out = LOGS / f"{log}.out"
    with open(out, "w", encoding="utf-8", errors="replace") as f:
        code = subprocess.call([sys.executable, str(TURN), "--ue", "--", *map(str, args)], stdout=f,
                               stderr=subprocess.STDOUT, env={**os.environ, **(env or {})})
    return code, out.read_text(encoding="utf-8", errors="replace")


def show(text, pattern, limit=80):
    lines = [re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", ln) for ln in text.splitlines() if re.search(pattern, ln)]
    print("\n".join(lines[:limit]))
    if len(lines) > limit:
        print(f"... {len(lines) - limit} more")


def compile_():
    if free_gb() < 8:
        raise SystemExit(f"only {free_gb():.1f} GB free: not building")
    code, text = turn([ENGINE / "Engine/Build/BatchFiles/Build.bat", "MakeAliveEditor", "Win64", "Development",
                       f"-Project={UPROJECT}", "-WaitMutex", "-NoUBA"], "compile")
    show(text, r"error|warning C|Result:|Total execution", 60)
    return code


def editor(args, log, env=None):
    logfile = LOGS / f"{log}.log"
    code, text = turn([EDITOR, UPROJECT, *args, "-unattended", "-nosplash", "-nopause", "-NoSound",
                       f"-abslog={logfile}"], log, env)
    return code, logfile.read_text(encoding="utf-8", errors="replace") if logfile.exists() else text


def content(street):
    if street and not (PROJ / "Content/Maps/Street.umap").exists():
        raise SystemExit("no street content: copy unreal/Content from a built tree")
    shutil.rmtree(PROJ / "Plugins/NightGuns/Content", ignore_errors=True)
    code, text = editor(["-run=pythonscript", f"-script={(HERE / 'build_content.py').as_posix()}"], "content",
                        {"NIGHTGUNS_ROOT": str(ROOT)})
    show(text, r"NG |LogPython: Error|Fatal error|Failed to compile Material", 60)
    return 0 if "NG CONTENT built" in text else 1


def check():
    code, text = editor(["/Game/Maps/Street", "-game", "-nullrhi", "-benchmark", "-fps=60", "-NightGunsCheck"], "check")
    show(text, r"CHECK |Fatal error|LogNightGuns: (Warning|Error)|Assertion", 220)
    return 0 if "CHECK DONE: 0 failed" in text else 1


def shots():
    out = ROOT / "models/night/S095/shots"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    code, text = editor(["/Game/Maps/Street", "-game", "-RenderOffScreen", "-ResX=960", "-ResY=540", "-ForceRes",
                         "-benchmark", "-fps=30", f"-NightGunsShots={out}"], "shots")
    show(text, r"SHOT |Fatal error|LogNightGuns: (Warning|Error)|Failed to compile|Assertion", 60)
    print(len(list(out.glob("*.png"))), "pictures in", out)
    return 0 if "SHOT DONE" in text else 1


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "setup":
        setup()
    elif what == "plugin":
        plugin()
    elif what == "compile":
        plugin()
        sys.exit(compile_())
    elif what == "content":
        sys.exit(content("street" in sys.argv))
    elif what == "check":
        sys.exit(check())
    elif what == "shots":
        sys.exit(shots())
    else:
        print(__doc__)
