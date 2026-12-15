"""Run OpenCode (Muse) briefs from a queue, at most N at a time, each after the items it depends on.

    python tools/oc_queue.py library/gated/runtime_city/queue.json [--max 3]

The queue is a JSON list of {"id": "P284", "deps": ["P283"]}. An item's brief is
library/prompts/weekly/<id>_oc_go.md; it is done when library/gated/weekly/<id>_oc_report.md exists.
Every `opencode run` on the PC counts toward the cap, also ones this script did not start.
A run that stopped without a report on the free limit (`free-limit` in its jsonl) is tried again after 75 min;
any other stop is logged as DEAD and left for the master. Log: <queue>.log next to the queue.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Always name the model: without -m, `opencode run` takes the last model picked in the OpenCode app (12-14 that was the
# paid deepseek/deepseek-flash, which ran every brief from 18:43 until its balance ran out).
WEEKLY = ROOT / "library" / "gated" / "weekly"


def running_titles():
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | "
          "Where-Object { $_.CommandLine -match 'opencode run' } | ForEach-Object { $_.CommandLine }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
    # only real runs: this query's own command line also contains 'opencode run'
    return [line for line in out.splitlines() if "--title" in line and "Get-CimInstance" not in line]


def launch(pid):
    inner = (f"Set-Location '{ROOT}'; opencode run -m opencode/muse-ember-1.1-free#max --format json --title '{pid} OpenCode' "
             f"(Get-Content -Raw 'library\\prompts\\weekly\\{pid}_oc_go.md') *> 'library\\gated\\weekly\\{pid}_oc.jsonl'")
    cmd = ("Start-Process -WindowStyle Hidden powershell -ArgumentList "
           f"'-NoProfile','-Command',\"{inner}\"")
    subprocess.run(["powershell", "-NoProfile", "-Command", cmd])


def hit_limit(pid):
    f = WEEKLY / f"{pid}_oc.jsonl"
    try:
        return "free-limit" in f.read_bytes()[-6000:].decode("utf-16", "ignore")
    except OSError:
        return False


def main():
    qpath = Path(sys.argv[1])
    cap = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 3
    log = qpath.with_suffix(".log")
    queue = json.loads(qpath.read_text(encoding="utf-8"))
    state = {q["id"]: "waiting" for q in queue}
    retry_at = {}
    launched_at = {}

    def note(msg):
        with log.open("a", encoding="utf-8") as fh:
            fh.write(time.strftime("%m-%d %H:%M ") + msg + "\n")

    def done(pid):
        return (WEEKLY / f"{pid}_oc_report.md").exists()

    note(f"start, cap {cap}, {len(queue)} items")
    for t in running_titles():  # a restart adopts the runs already going
        for q in queue:
            if f"'{q['id']} OpenCode'" in t:
                state[q["id"]] = "running"
                note(f"{q['id']} already running")
    while True:
        titles = running_titles()
        for q in queue:
            pid = q["id"]
            alive = any(f"'{pid} OpenCode'" in t for t in titles) or time.time() - launched_at.get(pid, 0) < 180
            if state[pid] == "running" and not alive:
                if done(pid):
                    state[pid] = "done"
                    note(f"{pid} done")
                elif hit_limit(pid):
                    state[pid] = "waiting"
                    retry_at[pid] = time.time() + 75 * 60
                    note(f"{pid} hit the free limit, again after 75 min")
                else:
                    state[pid] = "dead"
                    note(f"{pid} DEAD: stopped without a report")
            elif state[pid] == "waiting" and done(pid):
                state[pid] = "done"
        free = cap - max(len(titles), sum(1 for k, v in state.items() if v == "running"))
        for q in queue:
            pid = q["id"]
            if free <= 0:
                break
            ready = all(state.get(d, "done") == "done" or done(d) for d in q["deps"])
            if state[pid] == "waiting" and ready and time.time() >= retry_at.get(pid, 0):
                launch(pid)
                launched_at[pid] = time.time()
                state[pid] = "running"
                free -= 1
                note(f"{pid} launched")
        if all(s in ("done", "dead") for s in state.values()):
            note("queue finished: " + ", ".join(f"{k} {v}" for k, v in state.items()))
            return
        time.sleep(60)


if __name__ == "__main__":
    main()
