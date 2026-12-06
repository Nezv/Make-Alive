"""Everything before a commit, in one call (S036).

    python tools/wrapup.py                      restore rewritten .import files, check line ends, redraw the
                                                pages, show what is changed
    python tools/wrapup.py -m "S036: ..."       the same, then commit every changed and new file
    python tools/wrapup.py -m "..." a.gd b.md   commit only these
    --fix-eol   give flipped files their line ends back      --main   allow a commit on branch main

A second -m adds a paragraph. Nothing is committed while a file's line ends are flipped. Never merges or pushes."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_ws(root):
    for folder in (root, *root.parents):
        p = folder / "Workstation" / "ws.py"
        if p.is_file():
            return p
    return None


def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if r.returncode:
        raise SystemExit("git %s: %s" % (" ".join(args), r.stderr.decode("utf-8", "replace").strip()))
    return r.stdout.decode("utf-8", "replace")


def status(root):
    """[(two-letter state, path)] of the working tree."""
    out = git(root, "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames")
    return [(e[:2], e[3:]) for e in out.split("\0") if e]


def restore_imports(root):
    """Puts back the tracked .import files a run rewrote; returns their paths."""
    changed = [p for s, p in status(root) if p.endswith(".import") and s[1] == "M" and s[0] == " "]
    if changed:
        git(root, "restore", "--worktree", "--", *changed)
    return changed


def stray_imports(entries):
    """New .import files whose asset is not new or changed with them: a run's leftovers."""
    paths = {p for _, p in entries}
    return [p for s, p in entries if s == "??" and p.endswith(".import") and p[:-len(".import")] not in paths]


def ws(root, *args):
    script = find_ws(root)
    if not script:
        return 0, "ws.py not found: skipped ws %s" % args[0]
    r = subprocess.run([sys.executable, str(script), *args], cwd=root, capture_output=True)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").strip()


def main(argv, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-m", dest="message", action="append", help="commit with this message")
    ap.add_argument("--fix-eol", action="store_true")
    ap.add_argument("--main", action="store_true", help="allow a commit on branch main")
    ap.add_argument("paths", nargs="*", help="commit only these")
    a = ap.parse_args(argv)

    restored = restore_imports(root)
    if restored:
        print("restored %d rewritten .import file(s)" % len(restored))
    code, text = ws(root, "eol", *(["--fix"] if a.fix_eol else []))
    flipped = code != 0
    if flipped or "fixed " in text:
        print(text)
    code, text = ws(root, "pages")
    if code:
        print("ws pages failed:\n" + text)

    entries = status(root)
    branch = git(root, "branch", "--show-current").strip()
    strays = stray_imports(entries)
    print("branch %s, %d changed or new:" % (branch or "(detached)", len(entries)))
    for s, p in entries[:40]:
        print("  %s %s%s" % (s, p, "   <- stray .import, left out" if p in strays else ""))
    if len(entries) > 40:
        print("  ... %d more" % (len(entries) - 40))
    stat = git(root, "diff", "--stat", "HEAD").strip().splitlines()
    if stat:
        print(stat[-1].strip())

    if not a.message:
        return 1 if flipped else 0
    if flipped:
        print("not committed: line ends flipped (add --fix-eol)")
        return 1
    if branch in ("main", "master") and not a.main:
        print("not committed: this is branch %s (workers commit on their own branch; --main to commit here)" % branch)
        return 1
    paths = a.paths or [p for _, p in entries if p not in strays]
    if not paths:
        print("nothing to commit")
        return 0
    git(root, "add", "-A", "--", *paths)
    msg = [x for m in a.message for x in ("-m", m)]
    git(root, "commit", "-q", *msg, "--", *paths)
    print("committed %s %s" % (git(root, "rev-parse", "--short", "HEAD").strip(), a.message[0].splitlines()[0]))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
