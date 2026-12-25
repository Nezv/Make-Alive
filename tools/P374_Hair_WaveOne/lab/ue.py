"""Runs HairLab, headless, in Unreal's one slot. Never the game's project.

    python ue.py editor <script.py> [NAME=value ...]    an editor script (the values are environment variables)
    python ue.py play <plan.json>                       the lab itself: pictures and timings (README.md)
    python ue.py build                                  compiles the lab
    python ue.py chain "build" "editor x.py A=1" "play p.json"     several in one turn of the slot, stopping at the first failure"""
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
LAB = ROOT / "work/gated/P374/HairLab/HairLab.uproject"
EXE = str(unreal_dir() / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
LOG = ROOT / "work/gated/P374/log"


def slot(args, log, env=None, project=LAB):
    LOG.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--no-watch", "--", EXE, str(project), *args,
           "-RenderOffScreen", "-unattended", "-nosplash", "-nosound", "-nop4", "-CrashForUAT", f"-abslog={log}"]
    return subprocess.run(cmd, env={**os.environ, **(env or {})}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def editor(script, **env):
    log = LOG / (pathlib.Path(script).stem + ".log")
    code = slot([f"-ExecutePythonScript={pathlib.Path(script).resolve().as_posix()}"], log, env)
    show(log, ("LogPython", "Error:", "Fatal"), "start-up script|Content Module|test runner|registering <|FailedToSetup")
    return code


def play(plan):
    plan = pathlib.Path(plan).resolve()
    p = json.loads(plan.read_text())
    out = pathlib.Path(p["out"])
    out.mkdir(parents=True, exist_ok=True)
    w, h = p.get("res", [1920, 1080])
    log = LOG / f"play_{plan.stem}.log"
    cmds = ["r.VSync 0", "t.MaxFPS 0", "r.GPUCsvStatsEnabled 1", *p.get("exec", [])]
    # the card's clock beside the timings: in a quiet mode it wanders, and a number without its clock says little
    with open(out / "clock.csv", "w") as f:
        watch = subprocess.Popen(["nvidia-smi", "--query-gpu=timestamp,clocks.gr,clocks.mem,power.draw,utilization.gpu,memory.used", "--format=csv,noheader,nounits", "-lms", "500"], stdout=f)
    code = slot(["/Engine/Maps/Entry", "-game", "-windowed", f"-ResX={w}", f"-ResY={h}", "-ForceRes", f"-LabPlan={plan}", *p.get("args", []),
                 "-ExecCmds=" + ",".join(cmds), "-csvGpuStats"], log, project=LAB.with_name("HairLabDlss.uproject") if p.get("dlss") else LAB)
    watch.kill()
    show(log, ("LogHairLab", "Fatal", "Assertion", "LogHairStrands: Error"))
    return code


def build():
    log = LOG / "build.log"
    LOG.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as f:
        code = subprocess.run([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--no-watch", "--", str(pathlib.Path(EXE).parents[2] / "Build/BatchFiles/Build.bat"),
                               "HairLabEditor", "Win64", "Development", f"-Project={LAB}", "-WaitMutex", "-NoUBA"], stdout=f, stderr=f).returncode
    show(log, (" error ", "Result:"))
    return code


def show(log, words, but="^$"):
    text = pathlib.Path(log).read_text(encoding="utf-8", errors="replace").splitlines() if pathlib.Path(log).exists() else ["no log"]
    lines = [x[30:] if x[:1] == "[" else x for x in text if any(w in x for w in words) and not re.search(but, x)]
    print("\n".join(x[:260] for x in lines[-90:]))


def one(words):
    if words[0] == "build":
        return build()
    if words[0] == "editor":
        return editor(words[1], **dict(a.split("=", 1) for a in words[2:]))
    return play(words[1])


if __name__ == "__main__":
    if sys.argv[1] == "chain":       # the slot is taken once: a run inside turn.py's own run goes straight on
        sys.exit(subprocess.run([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--no-watch", "--", sys.executable, "-u", __file__, "chained", *sys.argv[2:]]).returncode)
    if sys.argv[1] == "chained":
        for step in sys.argv[2:]:
            print("==", step, flush=True)
            if one(shlex.split(step)):
                sys.exit(1)
        sys.exit(0)
    sys.exit(one(sys.argv[1:]))
