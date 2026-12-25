#!/usr/bin/env python3
"""P362: do the survivors' feet stay where they are put? Measured in the game, offscreen, in about a minute.

    python tools\\night\\turn.py --ue -- python tools\\P362_Walking_WaveOne\\gait_check.py [--out DIR] [--only sneak run]
    python tools\\P362_Walking_WaveOne\\gait_check.py --read DIR        the numbers and sheets again, without the game

Into the run folder (default work\\gated\\P362\\run): samples.json, gaits.md (the table), sheet_<who>.png, game.log.
Drift: how far the ball of a foot moves over the ground from the frame it is down to the frame it leaves it, in cm a step.
"""
import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
HERE = Path(__file__).resolve().parent
DOWN = 2.5  # cm over the lowest the ball gets in the phase: the foot is down


def contacts(rows, bone):
    """The spells the ball of a foot is down: lists of rows. A foot swinging past low over the ground goes at three times the
    body's speed, a standing one at none, one that is carried along at the body's own: over 1.6 times is the swing."""
    low = sorted(r[bone][2] - (r["loc"][2] - r["half"]) for r in rows)[len(rows) // 50]
    spells, now = [], []
    for last, row in zip(rows[:1] + rows, rows):
        swings = math.dist(row[bone][:2], last[bone][:2]) > 1.6 * max(math.hypot(*row["vel"][:2]), 30.0) / 60.0
        if row[bone][2] - (row["loc"][2] - row["half"]) < low + DOWN and not swings:
            now.append(row)
        elif now:
            spells.append(now)
            now = []
    return spells + ([now] if now else [])


def measure(rows):
    speed = statistics.mean(math.hypot(*r["vel"][:2]) for r in rows)
    drifts, lengths = [], []
    for bone in ("ball_l", "ball_r"):
        spells = contacts(rows, bone)
        for spell in spells[1:-1] if len(spells) > 2 else spells:  # not the ones cut by the ends
            if len(spell) >= 3:
                drifts.append(math.dist(spell[0][bone][:2], spell[-1][bone][:2]))
        starts = [s[0] for s in spells[1:]]
        lengths += [math.dist(a[bone][:2], b[bone][:2]) for a, b in zip(starts, starts[1:])]
    clip = [r["clip"] for r in rows if "clip" in r]
    head = statistics.mean(r["head"][2] - (r["loc"][2] - r["half"]) for r in rows)
    gait = [r["get_gait"] for r in rows if "get_gait" in r]
    return {"speed": speed, "clip": statistics.mean(clip) if clip else None, "steps": len(drifts),
            "drift": statistics.median(drifts) if drifts else 0.0, "most": max(drifts) if drifts else 0.0,
            "stride": statistics.median(lengths) if lengths else None, "head": head, "gait": gait[-1] if gait else "",
            "anim": rows[0]["anim"]}


def standing(rows):
    """After a stop, or turning on the spot: the fastest and the mean speed over the ground of the foot that is lower, cm/s."""
    speeds = []
    for a, b in zip(rows, rows[1:]):
        bone = "ball_l" if b["ball_l"][2] < b["ball_r"][2] else "ball_r"
        speeds.append(math.dist(a[bone][:2], b[bone][:2]) * 60.0)
    return statistics.mean(speeds), max(speeds)


def read(run):
    samples = json.loads((run / "samples.json").read_text())
    lines = ["| Phase | Who | Speed cm/s | Clip cm/s | Drift a step cm (median) | (most) | Steps | Stride cm | Head cm | Gait |", "|" + "---|" * 10]
    keys = list(dict.fromkeys((r["phase"], r["who"]) for r in samples))
    for phase, who in keys:
        rows = [r for r in samples if (r["phase"], r["who"]) == (phase, who)]
        rows = [r for r in rows if 0.9 <= r["pt"]]
        moving = [r for r in rows if math.hypot(*r["vel"][:2]) > 30.0] or rows
        # a companion speeds up and slows down: its own steady part
        top = statistics.median(math.hypot(*r["vel"][:2]) for r in moving)
        m = measure([r for r in moving if top == 0 or abs(math.hypot(*r["vel"][:2]) - top) < 0.1 * top + 1.0] or rows)
        lines.append("| %s | %s | %.0f | %s | %.1f | %.1f | %d | %s | %.0f | %s |" % (
            phase, who, m["speed"], "%.0f" % m["clip"] if m["clip"] is not None else "-", m["drift"], m["most"], m["steps"],
            "%.0f" % m["stride"] if m["stride"] else "-", m["head"], m["gait"]))
    for phase, since in (("stop", 1.35), ("turn", 0.4)):
        rows = [r for r in samples if r["phase"] == phase and r["who"] == "player" and r["pt"] >= since]
        if rows:
            lines.append("\n%s: the standing foot goes %.1f cm/s in the mean, %.0f at most" % ((phase,) + standing(rows)))
    (run / "gaits.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    from PIL import Image, ImageDraw
    for who in ("player", "companion"):
        phases = [p for p in dict.fromkeys(r["phase"] for r in samples) if (run / "frames" / f"{p}_{who}_0.png").exists()]
        if not phases:
            continue
        board = Image.new("RGB", (240 * 6, 300 * len(phases)))
        for y, phase in enumerate(phases):
            for x in range(6):
                file = run / "frames" / f"{phase}_{who}_{x}.png"
                if file.exists():
                    with Image.open(file) as picture:
                        board.paste(picture.convert("RGB").resize((240, 300)), (240 * x, 300 * y))
            ImageDraw.Draw(board).text((6, 300 * y + 4), phase, fill=(255, 255, 0))
        board.save(run / f"sheet_{who}.png")
        print("sheet", run / f"sheet_{who}.png")


def log_of(run):
    file = run / "game.log"
    return file.read_text(encoding="utf-8", errors="replace") if file.exists() else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(ROOT / "work" / "gated" / "P362" / "run"))
    parser.add_argument("--read")
    parser.add_argument("--only", nargs="*", default=[])
    parser.add_argument("--timeout", type=float, default=8, help="minutes")
    args = parser.parse_args()
    if args.read:
        read(Path(args.read))
        return 0
    run = Path(args.out).resolve()
    run.mkdir(parents=True, exist_ok=True)
    for old in list((run / "frames").glob("*.png")) + [run / "samples.json"]:
        old.unlink(missing_ok=True)
    engine = unreal_dir()
    # one string: Unreal wants the quotes after -ExecCmds=, and splits what is in them at commas
    command = " ".join([f'"{engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"}"', f'"{ROOT / "unreal" / "MakeAlive.uproject"}"',
                        "/Game/Maps/Test/ZombieTest", "-game", "-UseFixedTimeStep", "-FPS=60",
                        """-ExecCmds="py exec(open(__import__('os').environ['GAIT_PROBE']).read())\"""",
                        f'-abslog="{run / "game.log"}"', f'-UserDir="{run / "profile"}"', "-ResX=640", "-ResY=360", "-ForceRes",
                        "-RenderOffScreen", "-unattended", "-nosplash", "-NoSound"]
                       + ([] if "grab" in args.only else ['-dpcvars="MA.Zombie.PoolSize=0,MA.Zombie.ActiveCap=0"']))
    start = time.time()
    process = subprocess.Popen(command, cwd=ROOT, env=dict(os.environ, GAIT_PROBE=str(HERE / "gait_probe.py"), GAIT_OUT=str(run), GAIT_ONLY=" ".join(args.only)))
    while process.poll() is None:
        time.sleep(1)
        late = time.time() - start > 300 and "GAITPROBE registered" not in log_of(run)
        if late or time.time() - start > args.timeout * 60:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)  # our own game only
            print("gait_check: FAILED, " + ("the probe never started" if late else "no end after %.0f minutes" % args.timeout))
            break
    text = (run / "game.log").read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        if ("GAITPROBE" in line and "phase" not in line) or "Fatal error" in line or "Ensure condition failed" in line or "LogMASurvivor: Error" in line:
            print(line[30:400])
    print("gait_check: %.0f s" % (time.time() - start))
    if not (run / "samples.json").exists():
        return 1
    read(run)
    return 0 if "GAITPROBE end: done" in text and "GAITPROBE FAILED" not in text else 1


if __name__ == "__main__":
    sys.exit(main())
