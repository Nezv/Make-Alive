"""What the background `claude` tasks are doing, live: python tools\\watch_tasks.py [--once]

A task is a `claude -p` fed from a brief in library\\prompts (CLAUDE.md, top). `claude -p` prints nothing until it ends, so this
follows each task's session log instead. Ctrl+C stops watching; the tasks keep running.
"""
import json
import pathlib
import re
import subprocess
import sys
import time
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "library" / "prompts"
LOGS = pathlib.Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(ROOT))


def running():
    """Brief names of the tasks running now, from the `cmd /c claude -p < brief` that holds each."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process -Filter 'Name=''cmd.exe''' | ForEach-Object CommandLine"],
                         capture_output=True, text=True, errors="replace").stdout
    return set(re.findall(r"claude -p[^\n]*<\s*library\\prompts\\([\w.-]+)\.md", out))


def heading(brief):
    try:
        return (PROMPTS / (brief + ".md")).read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError):
        return None


def first_prompt(log):
    with open(log, encoding="utf-8", errors="replace") as f:
        for _, line in zip(range(60), f):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("type") == "user":
                content = entry.get("message", {}).get("content")
                if isinstance(content, list):
                    content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
                return (content or "").lstrip()
    return ""


def log_of(brief, seen):
    """The newest session log that was started with this brief."""
    title = heading(brief)
    if not title:
        return None
    day_ago = time.time() - 86400
    for log in sorted(LOGS.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        if log.stat().st_mtime < day_ago:
            return None
        if log not in seen:
            text = first_prompt(log)
            if not text:
                continue
            seen[log] = text[:300]
        if seen[log].startswith(title):
            return log
    return None


def actions(line):
    try:
        entry = json.loads(line)
    except ValueError:
        return
    if entry.get("type") != "assistant":
        return
    try:
        when = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).astimezone().strftime("%H:%M:%S")
    except (KeyError, ValueError):
        when = "        "
    for block in entry.get("message", {}).get("content", []):
        if block.get("type") == "text" and block["text"].strip():
            yield when, "says: " + " ".join(block["text"].split())[:160]
        elif block.get("type") == "tool_use":
            name, got = block.get("name", ""), block.get("input", {})
            if got.get("file_path"):
                what = f"{name} {pathlib.Path(got['file_path']).name}"
            else:
                what = (got.get("description") or got.get("command") or got.get("query") or got.get("url")
                        or got.get("pattern") or name)
            yield when, " ".join(str(what).split())[:160]


def read_new(log, offsets):
    """The actions written since the last look; the first look gives the last three."""
    size = log.stat().st_size
    first = log not in offsets
    start = max(0, size - 3_000_000) if first else offsets[log]
    with open(log, "rb") as f:
        f.seek(start)
        data = f.read(size - start)
    end = data.rfind(b"\n") + 1
    offsets[log] = start + end
    found = [a for line in data[:end].decode("utf-8", "replace").splitlines() for a in actions(line)]
    return found[-3:] if first else found


def main():
    sys.stdout.reconfigure(errors="replace")
    once = "--once" in sys.argv
    seen, offsets, watched = {}, {}, set()
    while True:
        live = running()
        for brief in sorted(live | watched):
            label = brief.replace("_task_", " ")
            log = log_of(brief, seen)
            if log:
                for when, what in read_new(log, offsets):
                    print(f"{when}  {label:10}  {what}", flush=True)
            if brief not in live:
                print(f"          {label:10}  ENDED (its report is the {brief.split('_task_')[-1]} _out.txt under library\\gated)", flush=True)
        watched = live
        if not live:
            print("No tasks are running.")
            return
        if once:
            print("Running: " + ", ".join(sorted(b.replace("_task_", " ") for b in live)))
            return
        time.sleep(10)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
