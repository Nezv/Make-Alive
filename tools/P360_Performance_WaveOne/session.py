#!/usr/bin/env python3
"""P360: one game session, many settings. Starts the game offscreen with a private profile, parks the camera at one view,
and walks through a plan of console-variable steps by CSV-profiler frame number, so every step is measured in the same
session at the same view. Settings of the player (options.txt) are never read or written.

    python tools\\night\\turn.py --ue -- python tools\\P360_Performance_WaveOne\\session.py <name> --plan <key of plans.py>
        --view street --options "Lighting=5 DevHour=120" [--build packaged|editor] [--extra "-foo"] [--quiet]

A plan is a list of steps {"label": str, "cmds": [console commands]} (plans.py); the engine runs them through -csvExecCmds. Each
step: --settle frames, then --frames measured, then a picture (console command Shot), then the next step.
To compare builds: --exe (stage.py) and one --userdir for all runs; first an unmeasured run with it (--warm), so the
graphics driver has the pipelines. Nothing is timed while the installed game runs.

Writes work\\gated\\P360\\<name>\\: result.json (one row per step), gpu.csv (nvidia-smi each second), cpu.csv,
game.log, pictures <n>_<label>.jpg. The engine's own CSV is kept as engine.csv.gz (timeline.py reads it).
"""
import argparse
import csv
import gzip
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
OUT = ROOT / "work" / "gated" / "P360"
PACKAGED = Path.home() / "AppData/Local/Programs/MakeAlive/Windows/MakeAlive.exe"
EDITOR = unreal_dir() / "Engine/Binaries/Win64/UnrealEditor.exe"
SMI = "timestamp,clocks.gr,clocks.mem,temperature.gpu,power.draw,memory.used,utilization.gpu,pstate,clocks_event_reasons.active"
MAIN = ["FrameTime", "GPUTime", "GameThreadTime", "GameThreadTime_CriticalPath", "RenderThreadTime",
        "RenderThreadTime_CriticalPath", "RHIThreadTime", "RHI/DrawCalls", "RHI/PrimitivesDrawn", "GPUMem/LocalUsedMB",
        "GPUMem/LocalBudgetMB", "GPUMem/SystemUsedMB", "TextureStreaming/StreamingPool", "TextureStreaming/WantedMips",
        "TextureStreaming/CachedMips", "TextureStreaming/NonStreamingMips", "TextureStreaming/ResidentMeshMem",
        "RenderTargetPoolSize", "TransientMemoryUsedMB", "DistanceField/AtlasMB", "GPUSceneInstanceCount",
        "PhysicalUsedMB", "Ticks/Total", "ActorCount/TotalActorCount", "CPUUsage_Process", "CPUUsage_Idle"]


def sample_gpu(path, stop):
    with open(path, "w", encoding="utf-8") as f:
        p = subprocess.Popen(["nvidia-smi", f"--query-gpu={SMI}", "--format=csv,nounits", "-l", "1"], stdout=f)
        stop.wait()
        p.kill()


def sample_cpu(path, stop):
    """How busy the PC is without the game (other agents' Blender jobs change every CPU number)."""
    import psutil
    seen = {}
    with open(path, "w", encoding="utf-8") as f:
        while not stop.wait(5):
            total, busy = psutil.cpu_percent(), {}
            for p in psutil.process_iter(["name"]):
                try:
                    q = seen.setdefault(p.pid, p)
                    busy[p.info["name"]] = busy.get(p.info["name"], 0) + q.cpu_percent() / psutil.cpu_count()
                except psutil.Error:
                    continue
            busy.pop("System Idle Process", None)
            top = sorted(busy.items(), key=lambda x: -x[1])[:5]
            f.write(f"{time.strftime('%Y/%m/%d %H:%M:%S')}, {total:.0f}, " + " ".join(f"{n}={v:.0f}" for n, v in top) + "\n")
            f.flush()


def full_speed(pid):
    """Windows runs a process without a window in "efficiency mode", on the slow cores at a low clock: the game drawn
    off screen then takes up to twice as long as the one somebody plays. Switch that off for a timed process."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    state = (wintypes.ULONG * 3)(1, 1, 0)  # version, control: execution speed, state: not throttled
    handle = kernel.OpenProcess(0x0200, False, pid)
    if not handle or not kernel.SetProcessInformation(handle, 4, ctypes.byref(state), ctypes.sizeof(state)):
        sys.exit(f"session: cannot switch efficiency mode off ({ctypes.get_last_error()})")
    kernel.CloseHandle(handle)


def cpu_speed():
    """Millions of loop turns a second on one core: the laptop's mode and heat change every CPU number."""
    best = 0.0
    for _ in range(3):
        t = time.perf_counter()
        for _ in range(3_000_000):
            pass
        best = max(best, 3.0 / (time.perf_counter() - t))
    return round(best)


def nez_plays():
    """The installed game is running: somebody is playing, and no time measured beside it can be trusted."""
    import psutil
    home = str(PACKAGED.parents[1]).lower()
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower() == "makealive.exe" and p.exe().lower().startswith(home):
                return True
        except psutil.Error:
            continue
    return False


def conditions(args):
    import psutil
    battery = psutil.sensors_battery()
    scheme = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True).stdout.strip()
    head = subprocess.run(["git", "log", "-1", "--format=%h %cd", "--date=iso"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    others = []
    for p in psutil.process_iter(["pid", "name"]):
        if (p.info["name"] or "").lower() in ("blender.exe", "unrealeditor.exe", "unrealeditor-cmd.exe", "shadercompileworker.exe"):
            others.append(f"{p.info['name']}:{p.info['pid']}")
    return {"when": time.strftime("%Y-%m-%d %H:%M"), "power_scheme": scheme, "on_ac": battery.power_plugged if battery else None,
            "head": head, "build": args.build, "exe": args.exe, "view": args.view, "options": args.options, "extra": args.extra,
            "city": args.city, "other_processes": sorted(set(others)), "cpu_speed": cpu_speed(),
            "commit_gb": round(psutil.swap_memory().used / 2**30, 1), "ram_free_gb": round(psutil.virtual_memory().available / 2**30, 1)}


def read_csv(path):
    """Rows of the engine's CSV. The header is repeated (complete) at the end; columns can appear twice."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace", newline="") as f:
        rows = list(csv.reader(f))
    header = max((r for r in rows if r and r[0] == "EVENTS"), key=len)
    return header, [r for r in rows if r and r[0] != "EVENTS" and not r[0].startswith("[")]


def number(row, i):
    try:
        return float(row[i])
    except (IndexError, ValueError):
        return 0.0


def summarise(header, rows, start, count):
    first = {}
    for i, name in enumerate(header):
        first.setdefault(name, i)
    # the verify routine takes its own picture every 7.5 s (half a second in one frame): not the game's time
    picture = first.get("Exclusive/GameThread/ViewportMisc")
    part = [r for r in rows[start:start + count] if picture is None or number(r, picture) < 100]
    out = {}
    for name, i in first.items():
        if name in MAIN or name.startswith(("GPU/", "DrawCall/", "Exclusive/GameThread/", "Exclusive/RenderThread/", "Ticks/", "View/Pos", "LightCount", "SceneCulling")):
            values = [number(r, i) for r in part]
            if values and any(values):
                # times of parts are means (they add up); the headline numbers are medians
                out[name] = round(statistics.median(values) if name in MAIN else statistics.fmean(values), 3)
    if part:
        ft = sorted(number(r, first["FrameTime"]) for r in part)
        # Keep the original median for compare.py. The slowest 1% is a mean, not a percentile.
        out["FrameTime_mean"] = round(statistics.fmean(ft), 3)
        out["FrameTime_worst_1pct"] = round(statistics.fmean(ft[-((len(ft) + 99) // 100):]), 3)
        out["FrameTime_p95"] = round(ft[int(len(ft) * 0.95)], 2)
        out["FrameTime_max"] = round(ft[-1], 2)
        out["frames"] = len(part)
        out["city_loaded"] = out.get("ActorCount/TotalActorCount", 0) > 10000
    return out


def main():
    if sys.argv[1:2] == ["export"]:
        return export_trace(OUT / sys.argv[2])
    if sys.argv[1:2] == ["digest"]:
        return digest(OUT / sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--plan", required=True, help="a key of plans.py")
    ap.add_argument("--view", default="street")
    ap.add_argument("--views", default=str(Path(__file__).with_name("views.json")))
    ap.add_argument("--options", default="")
    ap.add_argument("--build", choices=("packaged", "editor"), default="packaged")
    ap.add_argument("--extra", default="", help="more launch flags")
    ap.add_argument("--first", default="", help="console commands for the first step, separated by ';'")
    ap.add_argument("--exe", default="", help="a staged game (stage.py) instead of the installed one")
    ap.add_argument("--userdir", default="", help="a profile kept from run to run (default: a new one, deleted after)")
    ap.add_argument("--warm", action="store_true", help="only to fill the caches: quits when the loading screen goes")
    ap.add_argument("--city", type=int, default=2611)
    ap.add_argument("--quiet", action="store_true", help="no zombies from the start (the pool and the cap at 0)")
    ap.add_argument("--no-npc", action="store_true", help="without the 4 stray survivor groups")
    ap.add_argument("--no-clutter", action="store_true", help="without the street clutter (read when the city is built)")
    ap.add_argument("--trace", action="store_true", help="for the plan 'trace': Insights function times per step, trace_<step>_<thread>.csv")
    ap.add_argument("--start", type=int, default=4500, help="CSV frame of the first step")
    ap.add_argument("--settle", type=int, default=90)
    ap.add_argument("--frames", type=int, default=150)
    ap.add_argument("--timeout", type=float, default=15, help="minutes")
    ap.add_argument("--no-shots", action="store_true")
    args = ap.parse_args()
    full_speed(os.getpid())

    from plans import PLANS, QUIET
    plan = PLANS[args.plan]
    if nez_plays():
        sys.exit("session: Make Alive is running: time nothing")
    run = OUT / args.name
    if run.exists():
        sys.exit(f"session: {run} exists")
    run.mkdir(parents=True)
    cond = conditions(args)
    (run / "options.txt").write_text("\n".join(args.options.split()) + "\n", encoding="utf-8")
    log = run / "game.log"

    each = args.settle + args.frames + 25
    # the menu runs at 135 FPS for half a minute and t.MaxFPS does not hold there, so the first step waits for frame 4500
    commands, marks = [], []
    if args.trace:
        commands.append("5:Trace.Pause")
        args.extra += ' -statnamedevents -trace=cpu,frame'
    if args.quiet:
        commands += [f"5:{c}" for c in QUIET]
    if args.no_clutter:
        commands.append("5:MA.City.StreetClutter 0")
    if args.no_npc:
        commands.append("5:MA.NPC.Groups 0")
    commands += [f"{args.start - 200}:{c}" for c in args.first.split(";") if c]
    for i, step in enumerate(plan):
        at = args.start + i * each
        commands += [f"{at}:{c}" for c in step["cmds"]]
        commands += [f"{at + offset}:{c}" for offset, c in step.get("at", [])]  # inside the step, by frame
        marks.append(at + args.settle)
        if not args.no_shots:
            commands.append(f"{at + args.settle + args.frames + 3}:Shot")
    end = args.start + len(plan) * each
    commands.append(f"{end}:CsvProfile STOP")
    assert not any("," in c for c in commands), "a command may not hold a comma"

    profile = Path(args.userdir).resolve() if args.userdir else run / "profile"
    for old in ("Saved/Profiling", "Saved/Screenshots"):
        shutil.rmtree(profile / old, ignore_errors=True)
    exe = [str(Path(args.exe).resolve() if args.exe else PACKAGED)] if args.build == "packaged" else [str(EDITOR), str(ROOT / "unreal/MakeAlive.uproject"), "/Game/Maps/Menu", "-game"]
    cmd = exe + [f"-MAVerify={run}", f"-abslog={log}", f"-UserDir={profile}", f"-MAOptionsFile={run / 'options.txt'}",
                 "-ini:Game:[MACity]:bRuntimeCity=True", "-ResX=1920", "-ResY=1080", "-ForceRes", "-unattended", "-CrashForUAT",
                 "-NoMetaHumanAccountPortalLoginFallback", "-nosplash", "-NoSound", "-RenderOffScreen", "-MAVerifyGroup=7",
                 # The menu and stray groups read the launch seeds before Verify rolls the dice.
                 "-dpcvars=MA.Loading.Timeout=900", "-MASeed=7", f"-MACitySeed={args.city}", f"-MAVerifyCity={args.city}", "-csvCaptureFrames=200000", "-csvGpuStats",
                 "-csvExecCmds=" + ",".join(commands)] + args.extra.split()
    if args.trace:
        cmd.append(f"-tracefile={run / 'cpu.utrace'}")
    stop = threading.Event()
    sampler = threading.Thread(target=sample_gpu, args=(run / "gpu.csv", stop))
    sampler.start()
    cpu = threading.Thread(target=sample_cpu, args=(run / "cpu.csv", stop))
    cpu.start()
    print(f"session: {args.name}, {len(plan)} steps, frames {args.start}..{end}", flush=True)
    game = subprocess.Popen(cmd, cwd=ROOT)
    full_speed(game.pid)
    began, given, status, text = time.time(), False, "ended", ""
    try:
        while game.poll() is None:
            time.sleep(1)
            text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            if nez_plays():
                status = "NEZ PLAYS"
                break
            if args.warm and "LOADING done" in text:
                status = "warm"
                break
            if not given and "VERIFY ready" in text:
                view = json.loads(Path(args.views).read_text(encoding="utf-8"))[args.view]
                view["name"] = "v"
                # the routine moves on every 7.5 s and then quits: give it the same view many times over
                again = {k: v for k, v in view.items() if k != "stand"}
                tmp = run / "views.tmp"
                tmp.write_text(json.dumps({"views": [view] + [again] * 400}), encoding="utf-8")
                tmp.replace(run / "views.json")
                given = True
            if "GPU crash" in text or "Fatal error" in text or "device removed" in text.lower():
                status = "CRASHED"
                time.sleep(5)
                break
            if "Capture Ended" in text or "Capture Stop" in text.replace("CsvExecCommand", ""):
                status = "done"
                time.sleep(4)
                break
            if time.time() - began > args.timeout * 60:
                status = "TIMEOUT"
                break
    finally:
        subprocess.run(["taskkill", "/PID", str(game.pid), "/T", "/F"], capture_output=True)
        stop.set()
        sampler.join()
        cpu.join()
    print(f"session: {status} after {time.time() - began:.0f} s", flush=True)
    (run / "run.json").write_text(json.dumps({"plan": plan, "marks": marks, "commands": commands, "frames": args.frames,
                                              "cond": cond, "status": status, "profile": str(profile)}), encoding="utf-8")
    loading = [ln.split("LogMALoading: ")[-1] for ln in text.splitlines() if re.search(r"LOADING (done|TIMEOUT|city build over)", ln)]
    print("session: " + " | ".join(loading), flush=True)
    print(f"session: processor speed {cond['cpu_speed']} before, {cpu_speed()} after", flush=True)
    if status in ("warm", "NEZ PLAYS"):
        return
    digest(run)
    if args.trace:
        export_trace(run)


def insights(run, lines, log):
    rsp = run / "insights.rsp"
    rsp.write_text("\n".join(lines) + "\n", encoding="ascii")
    # one string: Unreal wants the quotes after the equals sign, and a list would have them escaped
    subprocess.run(f'"{EDITOR.with_name("UnrealInsights.exe")}" -OpenTraceFile="{(run / "cpu.utrace").as_posix()}" '
                   f'-ExecOnAnalysisCompleteCmd="@={rsp.as_posix()}" -abslog="{log.as_posix()}" -AutoQuit -NoUI -unattended -NoSplash',
                   check=False, timeout=300)
    rsp.unlink()


def export_trace(run):
    """Timer statistics of the game and render threads for each step before the trace's stop; the raw trace is then deleted."""
    saved = json.loads((run / "run.json").read_text(encoding="utf-8"))
    header, rows = read_csv(run / "engine.csv.gz")
    ft = header.index("FrameTime")
    stop = next(i for i, r in enumerate(rows) if "Trace.Stop" in r[0])
    log = run / "insights.log"
    insights(run, [f'TimingInsights.ExportThreads "{(run / "threads.csv").as_posix()}"'], log)
    m = re.search(r"Analysis has completed.*?session duration:\s*(?:(\d+)m\s*)?([\d.]+)s", log.read_text(encoding="utf-8", errors="replace"))
    total = int(m.group(1) or 0) * 60 + float(m.group(2))
    lines = []
    for step, mark in zip(saved["plan"], saved["marks"]):
        if mark >= stop:
            break
        a = total - sum(number(r, ft) for r in rows[mark:stop]) / 1000
        b = a + sum(number(r, ft) for r in rows[mark:mark + saved["frames"]]) / 1000
        for thread in ("GameThread", "RenderThread*", "*"):
            target = run / f"trace_{re.sub('[^a-z]+', '_', step['label'])}_{thread.strip('*') or 'all'}.csv"
            lines.append(f'TimingInsights.ExportTimerStatistics "{target.as_posix()}" -threads="{thread}" -startTime={a:.2f} -endTime={b:.2f}')
    insights(run, lines, log)
    (run / "cpu.utrace").unlink()


def digest(run):
    """result.json from the raw files of a run (also: session.py digest <name>, while its profile folder is still there)."""
    saved = json.loads((run / "run.json").read_text(encoding="utf-8"))
    plan, marks, commands, frames, cond, status = (saved[k] for k in ("plan", "marks", "commands", "frames", "cond", "status"))
    text = (run / "game.log").read_text(encoding="utf-8", errors="replace")

    profile = Path(saved.get("profile") or run / "profile")
    files = sorted(profile.rglob("Profiling/CSV/*.csv"), key=lambda f: f.stat().st_mtime)
    if not files:
        sys.exit("session: no CSV, see " + str(run / "game.log"))
    header, rows = read_csv(files[-1])
    ev = {}
    for i, r in enumerate(rows):
        for m in re.finditer(r"CsvExecCommand : ([^;]+)", r[0]):
            ev.setdefault(m.group(1).strip(), []).append(i)
    # Rows can lag the frame counter by one or two: line them up on the commands' own events.
    shift = 0
    for c in [c for c in commands if int(c.split(':')[0]) >= marks[0] - 400]:
        frame, what = c.split(":", 1)
        hits = ev.get(what.strip())
        if hits:
            shift = min(hits, key=lambda h: abs(h - int(frame))) - int(frame)
            break
    out = {"conditions": cond, "status": status, "csv_shift": shift, "steps": [],
           "loading_timed_out": "LOADING TIMEOUT" in text}
    # world time of a CSV row, to cut the nvidia-smi samples per step: the last row is the stop
    smi = list(csv.reader(open(run / "gpu.csv", encoding="utf-8")))[1:]
    ft = header.index("FrameTime")
    stamps = [r for r in smi if len(r) == 9]
    stop_line = next((ln for ln in reversed(text.splitlines()) if "CsvProfile STOP" in ln or "Capture Ended" in ln), None)
    for step, mark in zip(plan, marks):
        row = {"label": step["label"], "cmds": step["cmds"], **summarise(header, rows, mark + shift, frames)}
        if stop_line and stamps:
            tail = sum(number(r, ft) for r in rows[mark + shift + frames:]) / 1000
            long = sum(number(r, ft) for r in rows[mark + shift:mark + shift + frames]) / 1000
            m = re.match(r"\[(\d+)\.(\d+)\.(\d+)-(\d+)\.(\d+)\.(\d+):(\d+)\]", stop_line)
            if m:
                import calendar
                y, mo, d, h, mi, s, ms = map(int, m.groups())
                t1 = calendar.timegm((y, mo, d, h, mi, s)) + ms / 1000 - tail
                part = [r for r in stamps if t1 - long <= time.mktime(time.strptime(r[0].strip()[:19], "%Y/%m/%d %H:%M:%S")) <= t1]
                for k, name in ((1, "clock"), (2, "mem_clock"), (3, "temp"), (4, "watts"), (5, "vram_all_mb"), (6, "util")):
                    v = [number(r, k) for r in part]
                    if v:
                        row["smi_" + name] = round(statistics.fmean(v), 1)
                row["smi_reasons"] = sorted({r[8].strip() for r in part})
        out["steps"].append(row)
    with gzip.open(run / "engine.csv.gz", "wb") as z:
        z.write(files[-1].read_bytes())
    shots = sorted(profile.rglob("ScreenShot*.png"))
    try:
        from PIL import Image
        for i, (step, shot) in enumerate(zip(plan, shots)):
            Image.open(shot).convert("RGB").save(run / f"{i:02d}_{re.sub(r'[^A-Za-z0-9]+', '_', step['label'])}.jpg", quality=93)
    except ImportError:
        pass
    for p in run.glob("[0-9]*_*.png"):
        p.unlink()
    shutil.rmtree(run / "profile", ignore_errors=True)
    (run / "result.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    table(out)


def table(out):
    print(json.dumps(out["conditions"]))
    print(f"{'step':26s} {'median':>6s} {'mean':>6s} {'worst1%':>7s} {'p95':>6s} {'GPU':>6s} {'game':>6s} {'rend':>6s} {'RHI':>5s} {'draws':>6s} {'ktri':>6s} {'VRAM':>5s} {'MHz':>5s} {'W':>5s} {'C':>3s}")
    for s in out["steps"]:
        g = lambda k: s.get(k, 0) or 0
        print(f"{s['label'][:25] + ('' if s.get('city_loaded', True) else '!'):26s} {g('FrameTime'):6.2f} {g('FrameTime_mean'):6.2f} {g('FrameTime_worst_1pct'):7.2f} "
              f"{g('FrameTime_p95'):6.1f} {g('GPUTime'):6.2f} {g('GameThreadTime'):6.2f} {g('RenderThreadTime'):6.2f} "
              f"{g('RHIThreadTime'):5.1f} {g('RHI/DrawCalls'):6.0f} {g('RHI/PrimitivesDrawn') / 1000:6.0f} {g('GPUMem/LocalUsedMB'):5.0f} {g('smi_clock'):5.0f} {g('smi_watts'):5.1f} {g('smi_temp'):3.0f}")


if __name__ == "__main__":
    main()
