#!/usr/bin/env python3
"""P343: reproduce the packaged-build performance attribution for the 4 verify views.

    python tools\\P343_Perf_WaveOne\\run.py
    python tools\\P343_Perf_WaveOne\\run.py --csv-stop-frame 2630 --out work/gated/P343
    python tools\\P343_Perf_WaveOne\\parse.py      # re-parse the existing run without launching the game

Run 1 (trace): installed MakeAlive.exe, group 7, city 2611, the P332 installed views.json,
  -MACombatProbe (MAFRAME per view) -statnamedevents -trace=cpu,frame,bookmark,log,gpu
  -> UnrealInsights.exe headless (TimingInsights.ExportTimerStatistics) exports per-view GPU-pass and
     GameThread/RenderThread timer statistics to work\\gated\\P343\\csv\\<view>_{gpu,gt,rt}.csv,
     then deletes the raw .utrace (--keep-trace keeps it).
Run 3 (CSV profiler): same game without trace, -csvCaptureFrames=100000 -csvGpuStats
  -csvExecCmds=<stop frame>:CsvProfile STOP (default 2630, tuned so capture ends during street settle and
  finalizes before the game exits) -> csv_profile.csv (DrawCalls, PrimitivesDrawn, GPU pass medians).

The game is left read-only: no source/config/content is touched. The new-game view JSON is copied from
work\\gated\\verify\\P332\\installed\\views.json unless --views is given.
"""
import argparse
import glob
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
DEFAULT_OUT = ROOT / "work" / "gated" / "P343"
DEFAULT_VIEWS = ROOT / "work" / "gated" / "verify" / "P332" / "installed" / "views.json"
DEFAULT_EXE = Path.home() / "AppData" / "Local" / "Programs" / "MakeAlive" / "Windows" / "MakeAlive.exe"
INSIGHTS = unreal_dir() / "Engine/Binaries/Win64/UnrealInsights.exe"
VIEW_ORDER = ["closeup_front", "closeup_full", "closeup_back", "street"]
TS_RE = re.compile(r"^\[(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2}):(\d{3})\]")


def ts_seconds(line):
    m = TS_RE.match(line)
    if not m:
        return None
    return (int(m.group(4)) * 3600 + int(m.group(5)) * 60 + int(m.group(6)) + int(m.group(7)) / 1000.0)


def game_command(exe, run, extra):
    return [str(exe), f"-MAVerify={run}", f"-abslog={run / 'game.log'}", f"-UserDir={run / 'profile'}",
            "-ini:Game:[MACity]:bRuntimeCity=True", "-ResX=1920", "-ResY=1080", "-ForceRes",
            "-unattended", "-CrashForUAT", "-NoMetaHumanAccountPortalLoginFallback", "-nosplash",
            "-MACombatProbe", "-RenderOffScreen", "-MAVerifyGroup=7", "-MAVerifyCity=2611"] + extra


def launch_and_wait(cmd, log_path, timeout_min=12.0):
    print("launch:", " ".join(cmd[:6]), "...", flush=True)
    p = subprocess.Popen(cmd)
    started = None
    while p.poll() is None:
        time.sleep(2)
        if log_path.exists():
            if started is None:
                started = time.time()
            elif time.time() - started > timeout_min * 60:
                print("run: TIMEOUT, killing our process tree", flush=True)
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
                break
    return p.returncode


def insights_export(trace_path, rsp_path, log_path):
    if not INSIGHTS.is_file():
        sys.exit(f"run: missing {INSIGHTS}")
    cmd = [str(INSIGHTS), f'-OpenTraceFile="{trace_path.as_posix()}"',
           f'-ExecOnAnalysisCompleteCmd="@={rsp_path.as_posix()}"',
           f'-abslog="{log_path.as_posix()}"', "-AutoQuit", "-NoUI", "-unattended", "-NoSplash", "-Messaging"]
    print("insights:", rsp_path.name, flush=True)
    subprocess.run(cmd, check=False, timeout=600)
    if not log_path.exists():
        sys.exit(f"run: UnrealInsights wrote no log {log_path}")


def session_duration(log_path):
    text = log_path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Analysis has completed.*?session duration:\s*(?:(\d+)m\s*)?([\d.]+)s", text)
    if not m:
        return None
    return int(m.group(1) or 0) * 60.0 + float(m.group(2))


def run_trace(args, out, views_src):
    run = out / "run1"
    run.mkdir(parents=True, exist_ok=True)
    view_dst = run / "views.json"
    if views_src.resolve() != view_dst.resolve():
        shutil.copyfile(views_src, view_dst)
    trace = run / "perf.utrace"
    extra = ["-statnamedevents", "-trace=cpu,frame,bookmark,log,gpu", f"-tracefile={trace}"]
    rc = launch_and_wait(game_command(args.exe, run, extra), run / "game.log")
    if not trace.exists():
        sys.exit("run: trace run produced no .utrace")
    log = run / "game.log"
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    exit_s = None
    for ln in lines:
        if "LogExit: Exiting" in ln or "VERIFY end: done" in ln:
            t = ts_seconds(ln)
            if t is not None:
                exit_s = t
    if exit_s is None:
        for ln in reversed(lines):
            t = ts_seconds(ln)
            if t is not None:
                exit_s = t
                break
    csv_dir = out / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    # Pass 1: thread/timer lists; its log gives the trace duration so wall timestamps map to trace time.
    rsp1 = out / "trace_lists.rsp"
    rsp1.write_text(
        f'TimingInsights.ExportThreads "{(csv_dir / "threads.csv").as_posix()}"\n'
        f'TimingInsights.ExportTimers "{(csv_dir / "timers.csv").as_posix()}"\n', encoding="ascii")
    log1 = out / "insights_lists.log"
    insights_export(trace, rsp1, log1)
    dur = session_duration(log1)
    if dur is None:
        sys.exit("run: could not read trace session duration from Insights log")
    t0 = exit_s - dur
    # Aim/shot wall times.
    views = {}
    cur = None
    for ln in lines:
        t = ts_seconds(ln)
        if "VERIFY view " in ln:
            cur = ln.split("VERIFY view ")[1].split(":")[0].strip()
            views.setdefault(cur, {})["aim"] = t
        elif "VERIFY shot " in ln and cur:
            views.setdefault(cur, {})["shot"] = t
            cur = None
    rsp2 = out / "views.rsp"
    rows = []
    for v in VIEW_ORDER:
        if v not in views or views[v].get("aim") is None or views[v].get("shot") is None:
            sys.exit(f"run: view {v} missing from {log}")
        aim = views[v]["aim"] - t0
        shot = views[v]["shot"] - t0
        start = aim + 1.5
        end = min(aim + 5.5, shot - 0.4)
        rows.append((v, start, end))
    rsp_lines = []
    for v, start, end in rows:
        for kind, thread in (("gpu", "__none__"), ("gt", "GameThread"), ("rt", "RenderThread*")):
            target = (csv_dir / f"{v}_{kind}.csv").as_posix()
            rsp_lines.append(f'TimingInsights.ExportTimerStatistics "{target}" -threads="{thread}" '
                             f"-startTime={start:.2f} -endTime={end:.2f}")
    rsp2.write_text("\n".join(rsp_lines) + "\n", encoding="ascii")
    log2 = out / "insights_views.log"
    insights_export(trace, rsp2, log2)
    missing = [p for p in csv_dir.glob("*_gpu.csv") if p.stat().st_size < 1000]
    if missing:
        sys.exit(f"run: Insights export incomplete: {missing}")
    if not args.keep_trace:
        try:
            trace.unlink()
            print("deleted raw trace", trace.name, flush=True)
        except OSError as e:
            print("warning: could not delete trace:", e)
    print("trace run done", flush=True)


def run_csv(args, out, views_src):
    run = out / "run3"
    run.mkdir(parents=True, exist_ok=True)
    view_dst = run / "views.json"
    if views_src.resolve() != view_dst.resolve():
        shutil.copyfile(views_src, view_dst)
    extra = ["-csvCaptureFrames=100000", "-csvGpuStats", f"-csvExecCmds={args.csv_stop_frame}:CsvProfile STOP"]
    rc = launch_and_wait(game_command(args.exe, run, extra), run / "game.log")
    cands = sorted(glob.glob(str(run / "profile" / "Saved" / "Profiling" / "CSV" / "*.csv")))
    if not cands:
        sys.exit("run: CSV profiler produced no file")
    src = Path(cands[-1])
    data = src.read_bytes()
    if b"HasHeaderRowAtEnd" not in data:
        print("warning: CSV capture was not finalized (game exited before stop frame?); "
              "the flushed prefix is still parseable, adjust --csv-stop-frame", flush=True)
    dst = out / "csv" / "csv_profile.csv"
    shutil.copyfile(src, dst)
    print(f"CSV run done -> {dst} ({dst.stat().st_size / 1e6:.1f} MB), exit {rc}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--views", type=Path, default=DEFAULT_VIEWS)
    ap.add_argument("--csv-stop-frame", type=int, default=2630)
    ap.add_argument("--keep-trace", action="store_true")
    ap.add_argument("--skip-trace", action="store_true")
    ap.add_argument("--skip-csv", action="store_true")
    ap.add_argument("--no-parse", action="store_true")
    args = ap.parse_args()
    if not args.exe.is_file():
        sys.exit(f"run: missing executable {args.exe}")
    if not args.views.is_file():
        sys.exit(f"run: missing views file {args.views}")
    args.out.mkdir(parents=True, exist_ok=True)
    if not args.skip_trace:
        run_trace(args, args.out, args.views)
    if not args.skip_csv:
        run_csv(args, args.out, args.views)
    if not args.no_parse:
        subprocess.run([sys.executable, str(Path(__file__).with_name("parse.py"))], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
