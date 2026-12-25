#!/usr/bin/env python3
"""P372: do the companions copy the player, keep up, and fight only when they may? Played in the game, offscreen, and measured.

    python tools\\P372_Companions_WaveOne\\check.py [--only fight gaits] [--out DIR]
    python tools\\P372_Companions_WaveOne\\check.py --read DIR        the findings again, without the game

Into the run folder (default work\\gated\\P372\\run): samples.json, frames\\*.png, game.log.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
HERE = Path(__file__).resolve().parent


def show(run):
    """A line a second for each companion."""
    rows = json.loads((run / "samples.json").read_text())
    last = {}
    for r in rows:
        key = (r["scene"], r["who"])
        if r["lead"] or r["t"] - last.get(key, -9) < 2.0:
            continue
        last[key] = r["t"]
        print("%-8s %5.1f %s dist %5d speed %4d max %4d %-6s near %5d %-15s %-10s%s%s%s" % (
            r["scene"], r["t"], r["who"], r["dist"], r["speed"], r["max"], r["gait"], r["near"], r.get("state"), r.get("action"),
            " HELD" if r["held"] else "", " FROZEN" if r["frozen"] else "", " EXHAUSTED" if r["exhausted"] else ""))


def findings(run):
    """What each scene had to show, and whether it did."""
    text = (run / "game.log").read_text(encoding="utf-8", errors="replace")
    rows = json.loads((run / "samples.json").read_text())
    scenes = {}
    for r in rows:
        scenes.setdefault(r["scene"], []).append(r)
    bad = 0

    def say(ok, words):
        nonlocal bad
        bad += not ok
        print("%s  %s" % ("PASS" if ok else "FAIL", words))

    took = [float(x) for x in re.findall(r"COPY \w+: [\w ]+, ([\d.]+) s after", text)]
    if took:
        say(0.08 <= min(took) and max(took) <= 0.55, "%d changes copied %.2f to %.2f s after the leader, %.2f in the middle" % (len(took), min(took), max(took), statistics.median(took)))
    for name, some in scenes.items():
        mine = [r for r in some if not r["lead"]]
        fast = max(r["speed"] for r in mine)
        say(fast <= 885, "%s: a companion's most speed %d cm/s" % (name, fast))
        # a companion's hands and the player's, 0.6 s after any change of the player's
        lead = {r["t"]: r["drawn"] for r in some if r["lead"]}
        since, last, wrong = {}, None, 0
        for t in sorted(lead):
            since[t] = 0.0 if lead[t] != last else since[prev] + t - prev
            last, prev = lead[t], t
        wrong = [r for r in mine if since.get(r["t"], 0) > 0.6 and r["drawn"] != lead[r["t"]]]
        say(not wrong, "%s: weapons as the player's%s" % (name, "" if not wrong else ", but not at %s" % sorted({r["t"] for r in wrong})[:5]))
        if name == "near":
            say(not any(r["drawn"] for r in some) and min(r["near"] for r in mine if r["near"] > 0) < 300,
                "near: a zombie as near as %d cm, nobody drew" % min(r["near"] for r in mine if r["near"] > 0))
        if name == "quiet":
            fired = re.search(r"the player fires at ([\d.]+)", text)
            at = float(fired.group(1)) if fired else 99
            low = {r["who"]: r["rounds"] for r in mine if r["t"] < 1.0}
            early = [r for r in mine if r["t"] < at and r["rounds"] != low[r["who"]]]
            late = {r["who"] for r in mine if r["t"] > at and r["rounds"] < low[r["who"]]}
            say(not early, "quiet: no shot by a companion before the player's at %.1f s" % at)
            say(len(late) > 0 and re.search(r"HIT \w+: \w*Zombie", text.split("COMPPROBE scene quiet")[1].split("COMPPROBE scene ")[0]) is not None,
                "quiet: after it %d of %d companions shot, and hit" % (len(late), len(low)))
            crouched = [r["crouch"] and r["drawn"] for r in mine if 3 < r["t"] < at]
            say(all(crouched), "quiet: they sneak with weapons drawn meanwhile (%d looks)" % len(crouched))
        if name == "gaits":
            order = ["STAND", "WALK", "RUN", "SPRINT"]
            leads = [r for r in some if r["lead"]]
            now = lambda r: "SNEAK" if r["crouch"] else r["gait"] if r["speed"] > 60 else "STAND"
            changed, since = None, {}
            for l in leads:
                if now(l) != changed:
                    changed, at = now(l), l["t"]
                since[l["t"]] = l["t"] - at
            for who in sorted({r["who"] for r in mine}):
                # 0.6 s to copy a change, then 0.4 s to get up to speed or stop
                pairs = [(now(r), now(l), r["t"]) for r, l in zip([x for x in mine if x["who"] == who], leads) if since[l["t"]] > 1.0]
                same = sum(r == l for r, l, _ in pairs)
                wrong = [(t, l, r) for r, l, t in pairs if r != l and not (l in order[1:] and r in order and order.index(r) == order.index(l) + 1)]
                say(not wrong, "gaits: %s in the player's gait %d%% of the time, else one faster to catch up%s" % (who, 100 * same / len(pairs), "" if not wrong else "; but %s" % wrong[:4]))
        if name == "guard":
            told = [r for r in mine if r["state"] == "HOLDING"]
            say(told and max(r["dist"] for r in told) > 1200 and len({tuple(r["loc"][:2]) for r in told if r["t"] > 1}) < 4 and any(r["drawn"] for r in told),
                "guard: stayed while the player went %d m off, and drew with them" % (max(r["dist"] for r in told) / 100 if told else 0))
        if name == "bandage":
            say("bandaged, one Bandage out of the pack" in text and re.search(r"INVENTORY \w+ -1 Bandage \(removed 1\)", text) is not None and "bleeding False" in text,
                "bandage: the bleeding stopped and one Bandage left the pack")
        if name in ("held", "armed"):
            holds, last = [], -9.0
            for r in some:
                if r["lead"] and r["held"]:
                    holds = holds[:-1] + [holds[-1] + r["t"] - last] if r["t"] - last < 0.15 else holds + [0.0]
                    last = r["t"]
            freed = len(re.findall(r"FREED ", text.split("COMPPROBE scene " + name)[1].split("COMPPROBE scene ")[0]))
            say(len(holds) > 1 and statistics.median(holds) < 1.6, "%s: the player was held %d times, %.1f s in the middle (1.8 s is a bite); shoved free %d times" % (
                name, len(holds), statistics.median(holds or [0]), freed))
        if name in ("fight", "bare"):
            go = [float(x) for x in re.findall(r"player run at ([\d.]+)", text.split("scene " + name)[1])][0]
            for who in sorted({r["who"] for r in mine}):
                walk = [r for r in mine if r["who"] == who and r["t"] > go + 5]
                far = [r["dist"] for r in walk]
                say(statistics.median(far) < 600 and sum(d > 1200 for d in far) < 0.05 * len(far), "%s: %s on the way after it: %.1f m in the middle, %.1f m at most, over 12 m %.0f%% of %d s" % (
                    name, who, statistics.median(far) / 100, max(far) / 100, 100 * sum(d > 1200 for d in far) / len(far), walk[-1]["t"] - walk[0]["t"]))
            shots = {w: sum(max(0, a["rounds"] - b["rounds"]) for a, b in zip(o, o[1:])) for w in sorted({r["who"] for r in mine}) for o in [[r for r in mine if r["who"] == w]]}
            loads = {w: sum(b["reload"] and not a["reload"] for a, b in zip(o, o[1:])) for w in shots for o in [[r for r in mine if r["who"] == w]]}
            print("      %s: rounds fired %s, reloads %s" % (name, shots, loads))
            here = text.split("COMPPROBE scene " + name)[1].split("COMPPROBE scene ")[0]
            hits = re.findall(r"HIT (\w+): (\w+) (\w+)", here)
            flesh = [h for h in hits if "Zombie" in h[1]]
            if name == "fight":
                say(sum(shots.values()) > 20 and len(flesh) > 0.4 * sum(shots.values()), "fight: %d of %d rounds hit a zombie, %d of them the head" % (
                    len(flesh), sum(shots.values()), sum(h[2] == "head" for h in flesh)))
            else:
                say(sum(shots.values()) == 0, "bare: no round fired")
    return bad


def sheet(run):
    """All the pictures of a run on one."""
    from PIL import Image, ImageDraw
    files = sorted((run / "frames").glob("*.png"))
    if files:
        board = Image.new("RGB", (640 * 3, 360 * ((len(files) + 2) // 3)))
        for i, file in enumerate(files):
            with Image.open(file) as picture:
                board.paste(picture.convert("RGB").resize((640, 360)), (640 * (i % 3), 360 * (i // 3)))
            ImageDraw.Draw(board).text((640 * (i % 3) + 6, 360 * (i // 3) + 4), file.stem, fill=(255, 60, 0))
        board.save(run / "sheet.jpg", quality=85)
        print("sheet", run / "sheet.jpg")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(ROOT / "work" / "gated" / "P372" / "run"))
    parser.add_argument("--read")
    parser.add_argument("--show", action="store_true", help="a line every two seconds for each companion")
    parser.add_argument("--only", nargs="*", default=[])
    parser.add_argument("--timeout", type=float, default=8, help="minutes")
    args = parser.parse_args()
    run = Path(args.read or args.out).resolve()
    if not args.read:
        run.mkdir(parents=True, exist_ok=True)
        for old in list((run / "frames").glob("*.png")) + [run / "samples.json", run / "game.log"]:
            old.unlink(missing_ok=True)
        engine = unreal_dir()
        command = " ".join([f'"{engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"}"', f'"{ROOT / "unreal" / "MakeAlive.uproject"}"',
                            "/Game/Maps/Test/ZombieTest", "-game", "-UseFixedTimeStep", "-FPS=30",
                            """-ExecCmds="py exec(open(__import__('os').environ['COMP_PROBE']).read())\"""",
                            f'-abslog="{run / "game.log"}"', f'-UserDir="{run / "profile"}"', "-ResX=640", "-ResY=360", "-ForceRes",
                            "-RenderOffScreen", "-unattended", "-nosplash", "-NoSound"])
        start = time.time()
        process = subprocess.Popen(command, cwd=ROOT, env=dict(os.environ, COMP_PROBE=str(HERE / "probe.py"), COMP_HERE=str(HERE), COMP_OUT=str(run), COMP_ONLY=" ".join(args.only)))
        while process.poll() is None:
            time.sleep(1)
            text = (run / "game.log").read_text(encoding="utf-8", errors="replace") if (run / "game.log").exists() else ""
            late = time.time() - start > 300 and "COMPPROBE registered" not in text
            if late or time.time() - start > args.timeout * 60:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)  # our own game only
                print("FAILED, " + ("the probe never started" if late else "no end after %.0f minutes" % args.timeout))
                break
        print("game: %.0f s" % (time.time() - start))
    text = (run / "game.log").read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        if "COMPPROBE" in line or "Fatal error" in line or "Ensure condition failed" in line or "LogMASurvivor: Error" in line or "LogNightGuns: Error" in line:
            print(line[30:500])
    if args.show:
        show(run)
    sheet(run)
    whole = "COMPPROBE end: done" in text and "COMPPROBE FAILED" not in text
    return 1 if not whole or findings(run) else 0


if __name__ == "__main__":
    sys.exit(main())
