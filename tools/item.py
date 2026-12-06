"""One item's bookkeeping without reading or rewriting PROGRESS.md and VERIFY.md by hand (S036).

    python tools/item.py show S036              its block in PROGRESS (or FIXES for F###), its VERIFY checks,
                                                its gated files ( --full: the checks' sub-lines too )
    python tools/item.py tick 1.5.6.1 1.5.6.2   tick detail lines
    python tools/item.py state S036 done        the item's box: todo, started, done
    python tools/item.py check S036 s036-report "Where the tokens go" "does the ranking read clearly?" \
            --see "library/gated/S036/*" --make "..." --section "Workflow"
                                                add a VERIFY check (at least one of --see, --make)

Files keep their bytes: line ends are never changed."""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOX = {"todo": " ", "started": "~", "done": "x"}


def read(path):
    """(lines without their end, the file's line end)."""
    data = path.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in data else "\n"
    return data.split(eol), eol


def write(path, lines, eol):
    path.write_bytes(eol.join(lines).encode("utf-8"))


def block(lines, start):
    """The lines from a heading to the next heading of the same or a higher level."""
    level = len(lines[start]) - len(lines[start].lstrip("#"))
    end = start + 1
    while end < len(lines) and not re.match(r"#{1,%d} " % level, lines[end]):
        end += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return lines[start:end]


def heading_of(lines, ident):
    """The line of the heading that is the item: `> id: S###` below it (PROGRESS) or its title (FIXES)."""
    for i, line in enumerate(lines):
        if ident.startswith("F"):
            if re.match(r"## \[.\] %s\b" % ident, line):
                return i
        elif re.match(r"> id: %s\b" % ident, line):
            for j in range(i - 1, -1, -1):
                if lines[j].startswith("#"):
                    return j
    raise SystemExit("%s: no such item" % ident)


def checks(lines, ident):
    """VERIFY checks naming the item: [(head line, sub-lines)]."""
    out = []
    for i, line in enumerate(lines):
        if re.match(r"- \[.\] \*\*", line) and re.search(r"\(%s\)|\b%s-" % (ident, ident.lower()), line):
            sub = []
            for l in lines[i + 1:]:
                if not l.startswith("  "):
                    break
                sub.append(l)
            out.append((line, sub))
    return out


def show(root, ident, full=False):
    name = "FIXES.md" if ident.startswith("F") else "PROGRESS.md"
    lines, _ = read(root / name)
    out = block(lines, heading_of(lines, ident))
    found = checks(read(root / "VERIFY.md")[0], ident)
    out.append("")
    out.append("VERIFY: %d check(s)" % len(found))
    for head, sub in found:
        out.append(head if full else head[:160])
        out += sub if full else []
    gated = root / "library" / "gated" / ident
    files = sorted(p.relative_to(root).as_posix() for p in gated.rglob("*") if p.is_file()) if gated.is_dir() else []
    out.append("library/gated/%s: %d file(s)" % (ident, len(files)))
    out += ["  " + f for f in files[:12]] + (["  ..."] if len(files) > 12 else [])
    return out


def tick(root, numbers):
    path = root / "PROGRESS.md"
    lines, eol = read(path)
    done = []
    for n in numbers:
        hits = [i for i, l in enumerate(lines) if re.match(r"\s*- \[.\] %s · " % re.escape(n), l)]
        if len(hits) != 1:
            raise SystemExit("%s: %d detail lines have this number (nothing written)" % (n, len(hits)))
        lines[hits[0]] = re.sub(r"\[.\]", "[x]", lines[hits[0]], count=1)
        done.append(lines[hits[0]].strip()[:120])
    write(path, lines, eol)
    return done


def state(root, ident, new):
    path = root / ("FIXES.md" if ident.startswith("F") else "PROGRESS.md")
    lines, eol = read(path)
    i = heading_of(lines, ident)
    lines[i], n = re.subn(r"\[.\]", "[%s]" % BOX[new], lines[i], count=1)
    if not n:
        raise SystemExit("%s: its heading has no box" % ident)
    write(path, lines, eol)
    return lines[i]


def add_check(root, ident, check_id, title, judge, see=None, make=None, section=None, note=None):
    if not see and not make:
        raise SystemExit("a check needs a path: --see and/or --make")
    path = root / "VERIFY.md"
    lines, eol = read(path)
    if any("**%s**" % check_id in l for l in lines):
        raise SystemExit("%s: a check with this id exists" % check_id)
    new = ["- [ ] **%s** · %s (%s) — %s" % (check_id, title, ident, judge)]
    for key, value in (("see", see), ("make", make), ("note", note)):
        if value:
            new.append("  - %s: %s" % (key, value))
    while lines and not lines[-1].strip():
        lines.pop()
    heads = [i for i, l in enumerate(lines) if section and l.startswith("## ") and section.lower() in l.lower()]
    if heads:
        end = heads[-1] + len(block(lines, heads[-1]))
        lines[end:end] = new
    else:
        lines += ["", "## %s (%s)" % (section or title, ident), ""] + new
    write(path, lines + [""], eol)
    return new


def main(argv, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show")
    p.add_argument("id")
    p.add_argument("--full", action="store_true")
    p = sub.add_parser("tick")
    p.add_argument("numbers", nargs="+")
    p = sub.add_parser("state")
    p.add_argument("id")
    p.add_argument("state", choices=sorted(BOX))
    p = sub.add_parser("check")
    for name in ("id", "check_id", "title", "judge"):
        p.add_argument(name)
    for name in ("--see", "--make", "--section", "--note"):
        p.add_argument(name)
    a = ap.parse_args(argv)
    if a.cmd == "show":
        out = show(root, a.id.upper(), a.full)
    elif a.cmd == "tick":
        out = tick(root, a.numbers)
    elif a.cmd == "state":
        out = [state(root, a.id.upper(), a.state)]
    else:
        out = add_check(root, a.id.upper(), a.check_id, a.title, a.judge, a.see, a.make, a.section, a.note)
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
