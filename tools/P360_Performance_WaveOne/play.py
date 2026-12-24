#!/usr/bin/env python3
"""P360: real play, timed. The game plays itself (Dev/MAPlayBot.cpp): it shoots zombies with the survivor's own gun, reloads,
backs off and takes the next survivor through the TAB wheel every 8 s, with 12 hunters or more kept near. 20 s to warm up,
then 60 s measured, then three pictures of the same fight.

    python tools\\night\\turn.py --ue -- python tools\\P360_Performance_WaveOne\\play.py <name> --look start|best
        [--exe <stage.py's exe>] [--cvars "r.Nanite=0,..."] [--options "Dlss=2"] [--seconds 60] [--userdir <kept profile>]
    python tools\\P360_Performance_WaveOne\\play.py table <name>...
    python tools\\P360_Performance_WaveOne\\play.py quiet <minutes>        waits until no Blender, editor, cook or compile runs

Writes work\\gated\\P360\\<name>\\: play.json, engine.csv.gz, gpu.csv, cpu.csv, game.log, shot<n>.jpg.
Drawn off screen at 1920 x 1080 with the player's own look (Lighting 5 = start, 6 = best), sound mixed but not heard.
"""
import argparse
import gzip
import json
import re
import statistics as st
import subprocess
import sys
import threading
import time
from pathlib import Path

import session as s

LOOKS = {"start": "Lighting=5", "best": "Lighting=6"}
# in DefaultEngine.ini since 12-24, not yet in the installed package whose files a staged game uses
ENGINE = "-ini:Engine:[SystemSettings]:p.Chaos.AccelerationStructureCacheOverlappingLeaves=0,[/Script/Engine.PhysicsSettings]:bSubstepping=False"


def laptop():
    """The laptop's performance mode, fans and temperatures, from Breeze's helper."""
    try:
        with open(r"\\.\pipe\shell-breeze", "r+b", buffering=0) as p:
            p.write(b'{"cmd":"status"}\n')
            line = b""
            while not line.endswith(b"\n"):
                line += p.read(1) or b"\n"
        got = json.loads(line)["status"]
        return {"mode": got["modeName"], "fans": got["fans"], "cpu": got["sample"]["cpuTemp"], "gpu": got["sample"]["gpuTemp"]}
    except OSError as error:
        return {"mode": f"unknown ({error})"}


def others():
    """Programs that make a timing worthless: Blender, the editor, a cook or a compile."""
    import psutil
    names = {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}
    return sorted(n for n in names if n in ("blender.exe", "unrealeditor.exe", "unrealeditor-cmd.exe", "shadercompileworker.exe", "cl.exe", "qemu-system-x86_64-headless.exe"))


def quiet(minutes, spell=6):
    """Waits until none of them has run for a while."""
    began = calm = time.time()
    while time.time() - calm < spell:
        if others():
            calm = time.time()
        if time.time() - began > minutes * 60:
            sys.exit(f"play: not quiet in {minutes} minutes ({', '.join(others())}): not timed")
        time.sleep(2)


def numbers(run):
    header, rows = s.read_csv(run / "engine.csv.gz")
    at = {}
    for i, name in enumerate(header):
        at.setdefault(name, i)
    col = lambda name: [s.number(r, at[name]) for r in rows] if name in at else [0.0]
    ft = col("FrameTime")
    worst = sorted(ft)[-max(1, len(ft) // 100):]
    switches = [i for i, r in enumerate(rows) if "PLAYBOT switched" in r[0]]
    return {"frames": len(ft), "seconds": round(sum(ft) / 1000, 1), "fps": round(1000 / st.fmean(ft), 1),
            "fps_low_1pct": round(1000 / st.fmean(worst), 1), "ms_median": round(st.median(ft), 2),
            "ms_p95": round(sorted(ft)[int(len(ft) * .95)], 1), "ms_max": round(max(ft), 1),
            "over_16_7": round(100 * sum(t > 16.7 for t in ft) / len(ft), 1), "over_33": sum(t > 33.3 for t in ft),
            "gpu": round(st.fmean(col("GPUTime")), 2), "game": round(st.fmean(col("GameThreadTime")), 2),
            "render": round(st.fmean(col("RenderThreadTime")), 2), "vram": round(st.median(col("GPUMem/LocalUsedMB"))),
            "switches": len(switches), "switch_worst_ms": round(max((max(ft[i:i + 5]) for i in switches), default=0), 1)}


def table(names):
    keys = ["fps", "fps_low_1pct", "ms_median", "ms_p95", "ms_max", "over_16_7", "over_33", "gpu", "game", "render", "vram", "kills", "switches", "switch_worst_ms"]
    print(f"{'run':22s}" + "".join(f"{k[:11]:>12s}" for k in keys) + "  laptop")
    for name in names:
        d = json.loads((s.OUT / name / "play.json").read_text(encoding="utf-8"))
        lap = d["laptop_after"]
        print(f"{name:22s}" + "".join(f"{d['numbers'].get(k, d.get(k, '')):>12}" for k in keys) + f"  {lap.get('mode')}, {lap.get('fans')}, {lap.get('cpu')}/{lap.get('gpu')} C" + (f"  NOT CLEAN: {', '.join(d['beside'])}" if d.get("beside") else ""))


def main():
    if sys.argv[1:2] == ["table"]:
        return table(sys.argv[2:])
    if sys.argv[1:2] == ["quiet"]:  # before asking for the Unreal slot, so nobody waits for it meanwhile
        return quiet(float(sys.argv[2]))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--look", choices=LOOKS, default="start")
    ap.add_argument("--exe", default="")
    ap.add_argument("--options", default="", help="more lines of options.txt, e.g. Dlss=2")
    ap.add_argument("--cvars", default="", help="console variables set at the start: a=1,b=2")
    ap.add_argument("--extra", default="")
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--warm", type=int, default=20)
    ap.add_argument("--near", type=int, default=12)
    ap.add_argument("--city", type=int, default=2611)
    ap.add_argument("--userdir", default=str(s.OUT / "stage" / "profile"))
    args = ap.parse_args()
    if s.nez_plays():
        sys.exit("play: Make Alive is running: time nothing")
    s.full_speed(s.os.getpid())
    run = s.OUT / args.name
    run.mkdir(parents=True)
    profile, log = Path(args.userdir).resolve(), run / "game.log"
    for old in ("Saved/Profiling", "Saved/Screenshots"):
        s.shutil.rmtree(profile / old, ignore_errors=True)
    options = [LOOKS[args.look], "DevHour=120", *args.options.split()]
    (run / "options.txt").write_text("\n".join(options) + "\n", encoding="utf-8")
    exe = Path(args.exe).resolve() if args.exe else s.PACKAGED
    cmd = [str(exe), f"-MAVerify={run}", "-MAPlayBot", f"-MAPlayWarm={args.warm}", f"-MAPlaySeconds={args.seconds}", f"-MAPlayNear={args.near}",
           f"-abslog={log}", f"-UserDir={profile}", f"-MAOptionsFile={run / 'options.txt'}", "-ini:Game:[MACity]:bRuntimeCity=True", ENGINE,
           "-ResX=1920", "-ResY=1080", "-ForceRes", "-unattended", "-CrashForUAT", "-NoMetaHumanAccountPortalLoginFallback", "-nosplash",
           "-RenderOffScreen", "-MAVerifyGroup=7", "-MASeed=7", f"-MACitySeed={args.city}", f"-MAVerifyCity={args.city}", "-csvGpuStats",
           "-dpcvars=" + ",".join(["MA.Loading.Timeout=900"] + [c for c in args.cvars.split(",") if c])] + args.extra.split()
    before, speed = laptop(), s.cpu_speed()
    stop = threading.Event()
    samplers = [threading.Thread(target=f, args=(run / n, stop)) for f, n in ((s.sample_gpu, "gpu.csv"), (s.sample_cpu, "cpu.csv"))]
    for t in samplers:
        t.start()
    game = subprocess.Popen(cmd, cwd=s.ROOT)
    s.full_speed(game.pid)
    began, status, text, after, beside = time.time(), "ended", "", before, set()
    window = ended = ""
    try:
        while game.poll() is None:
            time.sleep(1)
            text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            if "PLAYBOT measuring" in text and "PLAYBOT measured" not in text:
                beside.update(others())
                window = window or time.strftime("%Y/%m/%d %H:%M:%S")
            if "PLAYBOT measured" in text and after is before:
                after, ended = laptop(), time.strftime("%Y/%m/%d %H:%M:%S")
            for sign, name in (("PLAYBOT end", "done"), ("GPU crash", "CRASHED"), ("Fatal error", "CRASHED")):
                if sign in text:
                    status = name
            if s.nez_plays():
                status = "NEZ PLAYS"
            if time.time() - began > 540:
                status = "TIMEOUT"
            if status != "ended":
                time.sleep(4)
                break
    finally:
        subprocess.run(["taskkill", "/PID", str(game.pid), "/T", "/F"], capture_output=True)
        stop.set()
        for t in samplers:
            t.join()
    print(f"play: {args.name} {status} after {time.time() - began:.0f} s", flush=True)
    files = sorted(profile.rglob("Profiling/CSV/*.csv"), key=lambda f: f.stat().st_mtime)
    if status != "done" or not files:
        sys.exit(f"play: no result, see {log}")
    with gzip.open(run / "engine.csv.gz", "wb") as z:
        z.write(files[-1].read_bytes())
    from PIL import Image
    for shot in run.glob("shot*.png"):
        Image.open(shot).convert("RGB").save(shot.with_suffix(".jpg"), quality=90)
        shot.unlink()
    # another program that took over 8 % of the processor in the measured minute (Windows Defender: freezes of 0.3 s)
    for line in (run / "cpu.csv").read_text(encoding="utf-8").splitlines():
        if window <= line[:19] <= ended:
            beside.update(n for n, v in re.findall(r"(\S+)=(\d+)", line) if int(v) > 8 and n != "MakeAlive.exe")
    said = re.search(r"PLAYBOT measured: (\d+) zombies killed, (\d+) switches, (\d+) shots, (\d+) reloads, (\d+) zombies near", text)
    out = {"when": time.strftime("%Y-%m-%d %H:%M"), "look": args.look, "options": options, "cvars": args.cvars, "exe": str(exe), "city": args.city,
           "laptop_before": before, "laptop_after": after, "cpu_speed": [speed, s.cpu_speed()], "beside": sorted(beside), "stray_groups": bool(re.search(r"NPC GROUPS placed [1-9]", text.split("PLAYBOT measured")[0])), "pipelines_timeout": "LOADING TIMEOUT" in text,
           **dict(zip(("kills", "switched", "shots", "reloads", "near_at_end"), map(int, said.groups()))), "numbers": numbers(run)}
    (run / "play.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    table([args.name])


if __name__ == "__main__":
    main()
