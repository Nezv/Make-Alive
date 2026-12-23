"""Build Make-Alive.html, the project's one page: the map of PROGRESS.md and the facts of docs/facts.md.

    python tools/page.py      rebuild it (seconds; nothing in the game runs)

The page is one file with its pictures inside, so it opens anywhere. It is built, so git ignores it.

PROGRESS.md says what is done and what is left: its items are the boxes, grouped by SUBJECTS below. A box is "running"
while an Ember thread works on its P id. docs/facts.md says what the game is now, one tab per `#` heading.
"""
import base64
import datetime
import html
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROGRESS = ROOT / "PROGRESS.md"
FACTS = ROOT / "docs/facts.md"
TEMPLATE = ROOT / "tools/page_template.html"
OUT = ROOT / "Make-Alive.html"
EMBER = pathlib.Path.home() / ".gemini/config/skills/claude-ember/scripts/ember_ctl.py"

# side of the map, name, colour, items
SUBJECTS = [
    ("left", "Foundations", "#9aa5b8", "1.1.1-7 1.2.1 1.3.23"),
    ("left", "Core play & menus", "#4cc38a", "1.2.6-8 1.2.35 1.2.38-42 1.3.6"),
    ("left", "Survivors & clothes", "#f08fb8", "1.2.9-17 1.3.1"),
    ("left", "Companions & minds", "#e07ad0", "1.3.9 1.3.18 1.3.21 1.3.22 1.3.24"),
    ("left", "Zombies", "#ef6a4c", "1.3.2-5 1.3.7 1.3.8 1.3.25"),
    ("left", "Weapons", "#5b9cf0", "1.2.19-21 1.2.24 1.2.28 1.2.29"),
    ("right", "Rework (now)", "#e8d36a", "1.4.1-21"),
    ("right", "City & buildings", "#d9a066", "1.2.2-5 1.2.18 1.2.37 1.3.17"),
    ("right", "Runtime city", "#b48cf2", "1.3.16 1.3.26-34"),
    ("right", "Nature & outskirts", "#9bd05a", "1.3.10-15"),
    ("right", "Light, rain & sound", "#3cc6d6", "1.2.22 1.2.23 1.2.25-27 1.2.30-32"),
    ("right", "Performance", "#f2b134", "1.2.33 1.2.34 1.2.36"),
    ("right", "Vehicles", "#e98f4c", "1.3.19 1.3.20"),
    ("right", "Research lab", "#7fd1c0", "2.1.1-3"),
]


def numbers(spec):
    """'1.1.1-3 1.2.1' -> 1.1.1, 1.1.2, 1.1.3, 1.2.1"""
    for part in spec.split():
        head, last = part.rsplit(".", 1)
        first, _, end = last.partition("-")
        yield from (f"{head}.{n}" for n in range(int(first), int(end or first) + 1))


def items():
    where = {n: i for i, subject in enumerate(SUBJECTS) for n in numbers(subject[3])}
    got, item = [], None
    for line in PROGRESS.read_text("utf-8-sig").splitlines():
        head = re.match(r"### \[(.)\] ([\d.]+) \S+ (.*)", line)
        part = re.match(r"\s*- \[(.)\] (.*)", line)
        if head:
            title = head[3].replace("`", "").strip()
            item = {"id": head[2], "area": where.get(head[2]), "p": "", "title": title, "parts": [], "thread": "",
                    "short": re.sub(r"\s*\([^)]*\)", "", title),
                    "status": {"x": "done", "~": "partial"}.get(head[1], "todo")}
            got.append(item)
        elif line.startswith("#"):
            item = None
        elif item and line.startswith("> id:"):
            pid = re.search(r"P\d{3}", line)
            item["p"] = pid[0] if pid else ""
        elif item and part:
            text = re.sub(r"^[\d.]+\w*( \([^)]*\))? [·-] ", "", part[2].replace("`", ""))
            item["parts"].append([part[1], text if len(text) < 190 else text[:187].rsplit(" ", 1)[0] + " …"])
    lost = [t["id"] for t in got if t["area"] is None]
    if lost:
        raise SystemExit(f"PROGRESS.md has items that no subject of tools/page.py lists: {', '.join(lost)}")
    return got


def running():
    """P id -> thread number, for the Ember threads at work now. Empty when Ember is closed."""
    try:
        out = subprocess.run([sys.executable, str(EMBER), "list"], capture_output=True, text=True, encoding="utf-8",
                             timeout=30).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return {}
    rows = re.findall(r"#(\d+)\s+\[\w+\s*\]\s+(?:working|starting|idle)\s.*?\b(P\d{3})\b", out)
    return {pid: number for number, pid in rows}


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', text)


def cells(row):
    return [inline(c.strip()) for c in row.strip().strip("|").split("|")]


def facts():
    """[{name, sections: [{name, date, html}]}] of docs/facts.md: headings, paragraphs, tables, lists, pictures."""
    pages = []
    text = re.sub(r"<!--.*?-->", "", FACTS.read_text("utf-8"), flags=re.S)
    for block in re.split(r"\n\s*\n|\n(?=#)|(?<=\n)(?=> as of)", text.replace("\r\n", "\n")):
        lines = block.strip().split("\n")
        if lines == [""]:
            continue
        if lines[0].startswith("# "):
            pages.append({"name": lines[0][2:].strip(), "sections": []})
            continue
        if lines[0].startswith("## "):
            pages[-1]["sections"].append({"name": lines[0][3:].strip(), "date": "", "html": ""})
            lines = lines[1:]
        section = pages[-1]["sections"][-1]
        if lines and lines[0].startswith("> as of "):
            section["date"] = lines[0][8:].strip()
            lines = lines[1:]
        if not lines:
            continue
        picture = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", lines[0])
        if picture:
            if not (ROOT / "docs" / picture[2]).is_file():
                raise SystemExit(f"docs/facts.md: no picture docs/{picture[2]}")
            data = base64.b64encode((ROOT / "docs" / picture[2]).read_bytes()).decode()
            section["html"] += (f'<figure><img loading="lazy" src="data:image/jpeg;base64,{data}" '
                                f'alt="{html.escape(picture[1])}"><figcaption>{inline(picture[1])}</figcaption></figure>')
        elif lines[0].startswith("|"):
            rows = [cells(r) for r in lines if not re.fullmatch(r"[|:\- ]+", r)]
            section["html"] += ('<div class="table"><table><tr>' + "".join(f"<th>{c}</th>" for c in rows[0]) + "</tr>"
                                + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows[1:])
                                + "</table></div>")
        elif lines[0].startswith("- "):
            section["html"] += "<ul>" + "".join(f"<li>{inline(x[2:])}</li>" for x in lines) + "</ul>"
        else:
            section["html"] += f"<p>{inline(' '.join(lines))}</p>"
    return pages


def main():
    plan, live = items(), running()
    for item in plan:
        if item["p"] in live and item["status"] != "done":
            item["status"], item["thread"] = "running", live[item["p"]]
    data = {"built": datetime.date.today().isoformat(), "tasks": plan, "facts": facts(),
            "areas": [{"side": s, "name": n, "color": c} for s, n, c, _ in SUBJECTS]}
    page = TEMPLATE.read_text("utf-8").replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    OUT.write_text(page, "utf-8", newline="\n")
    count = {s: sum(t["status"] == s for t in plan) for s in ("done", "running", "partial", "todo")}
    print(OUT, count, f"{sum(len(p['sections']) for p in data['facts'])} facts sections")


if __name__ == "__main__":
    main()
