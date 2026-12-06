"""Run check groups and print only what matters (S036): no log filtering, no loops, no second run to see an error.

    python tools/run_checks.py combat zombies    each group in turn (through .worktrees/test-turn.ps1 when it exists)
    python tools/run_checks.py all               the whole headless check
    python tools/run_checks.py quick             every plain-Python check
    python tools/run_checks.py --last combat     show that group's last result again, without running it
    python tools/run_checks.py --last combat --grep "ragdoll"   the lines of its last full log that match

One line per group, then its FAIL and script-error lines. Full logs stay in .ws/logs/<group>.log."""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("street", "zombies", "settings", "movement", "guns", "walk", "graphics", "materials", "terrain",
          "weather", "combat", "menu", "survivors")
ERRORS = re.compile(r"SCRIPT ERROR|SHADER ERROR|Parse Error|^Traceback|^ERROR:")
MAX_LINES = 30


def decode(data):
    """A log as text, whether PowerShell wrote it as UTF-8 or UTF-16."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16", "replace")
    else:
        text = data.replace(b"\x00", b"").decode("utf-8", "replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def summarize(group, text, code, seconds=None):
    """(passed, lines to print) from a check's output and exit code."""
    lines = [l for l in text.split("\n") if l.strip()]
    oks = sum(l.startswith("ok ") for l in lines)
    fails = [l for l in lines if l.startswith("FAIL")]
    errors = [i for i, l in enumerate(lines) if ERRORS.search(l)]
    passed = code == 0 and not fails and (group == "quick" or any(l.startswith("RESULT PASS") for l in lines))
    head = "%s %s" % ("PASS" if passed else "FAIL", group)
    if oks:
        head += "  %d ok" % oks
    if fails:
        head += "  %d fail lines" % len(fails)
    if errors:
        head += "  %d error lines" % len(errors)
    if seconds is not None:
        head += "  %.0f s" % seconds
    if code:
        head += "  (exit %d)" % code
    out = [head]
    detail = [l for l in lines if l.startswith(("FAIL", "RESULT FAIL"))]
    if group == "quick":
        detail = [l for l in lines if not l.startswith("ok ")] if not passed else lines[-1:]
    elif not passed:
        for i in errors:
            detail += lines[i:i + 3]   # the error and where it happened
        if not detail:
            detail = lines[-15:]       # nothing marked: the end of the output
    seen = []
    for l in detail:
        if l not in seen:
            seen.append(l)
    out += ["  " + l[:220] for l in seen[:MAX_LINES]]
    if len(seen) > MAX_LINES:
        out.append("  ... %d more lines in the log" % (len(seen) - MAX_LINES))
    return passed, out


def turn_script(root):
    for folder in (root, *root.parents):
        p = folder / ".worktrees" / "test-turn.ps1"
        if p.is_file():
            return p
    return None


def command(group, root):
    ps = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
    check = str(root / "tools" / "check.ps1")
    if group == "quick":
        return ps + [check, "-Quick"]
    turn = turn_script(root)
    if turn:
        return ps + [str(turn)] + ([] if group == "all" else [group]) + ["-Dir", str(root)]
    return ps + [check] + ([] if group == "all" else ["-Filter", group])


def log_path(root, group):
    return root / ".ws" / "logs" / (group + ".log")


def run(group, root, cmd=None):
    started = time.time()
    r = subprocess.run(cmd or command(group, root), cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = decode(r.stdout)
    log = log_path(root, group)
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("exit %d\n%s" % (r.returncode, text), encoding="utf-8")
    return summarize(group, text, r.returncode, time.time() - started)


def last(group, root, grep=None):
    log = log_path(root, group)
    if not log.is_file():
        return False, ["%s: not run here yet (no %s)" % (group, log)]
    first, _, text = log.read_text(encoding="utf-8").partition("\n")
    if grep:
        hits = [l[:220] for l in text.split("\n") if re.search(grep, l, re.I)]
        more = ["... %d more" % (len(hits) - MAX_LINES)] if len(hits) > MAX_LINES else []
        return bool(hits), hits[:MAX_LINES] + more or ["no line of the last %s log matches" % group]
    return summarize(group, text, int(first.split()[1]))


def main(argv, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="+", choices=GROUPS + ("all", "quick"), metavar="group",
                    help="%s, all, quick" % ", ".join(GROUPS))
    ap.add_argument("--last", action="store_true", help="show the last run again")
    ap.add_argument("--grep", help="with --last: the log lines matching this")
    a = ap.parse_args(argv)
    failed = 0
    for g in a.groups:
        passed, out = last(g, root, a.grep) if a.last or a.grep else run(g, root)
        print("\n".join(out), flush=True)
        failed += not passed
    return 1 if failed else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
