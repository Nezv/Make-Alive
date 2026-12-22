"""Build tools/project_map.html: the weekly plan as one 1920x1080 mind map.

    python tools/project_map.py                              redraw
    python tools/project_map.py --progress                   the same map drawn from PROGRESS.md: tools/progress_map.html
    python tools/project_map.py --set P197 partial "note"    an agent delivering its task (then it redraws)

Reads the phases, titles and `Owner:` lines from docs/prompts/WEEKLY_200_MASTER_PLAN.md and each task's
state from `ember_ctl.py list`, then applies STATUS below and tools/map_status.json (what agents set when they
deliver: it wins over Ember). Statuses: done, partial, running, todo, skipped.
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLAN = ROOT / "docs/prompts/WEEKLY_200_MASTER_PLAN.md"
OUT = ROOT / "tools/project_map.html"
CACHE = ROOT / "work/gated/weekly/project_map_status.json"
SET = ROOT / "tools/map_status.json"
ALIASES_FILE = ROOT / "tools/id_aliases.json"
STATES = ("done", "partial", "running", "todo", "skipped")
EMBER = pathlib.Path(r"C:\Users\Nez\.gemini\config\skills\claude-ember\scripts\ember_ctl.py")

# Old ids (S###, W###, E###, HS##, B###, MAP_unify) -> P###, one scheme since P221.
ALIASES = json.loads(ALIASES_FILE.read_text("utf-8")) if ALIASES_FILE.exists() else {}
_OLD = re.compile(r"\b(" + "|".join(sorted((re.escape(k) for k in ALIASES), key=len, reverse=True)) + r")\b") if ALIASES else None


def resolve(ident):
    """An old or new id -> its P### (None if unknown)."""
    if re.fullmatch(r"P\d{3}", ident):
        return ident
    return ALIASES.get(ident)


def only_p(text):
    """Text with every old id replaced by its P, so the map never shows S/W/E/HS ids."""
    return _OLD.sub(lambda m: ALIASES[m.group(1)], text) if _OLD else text


def clean_tag(tag):
    """Plan tag without its 'was ...' / old-id parts: 'ZOM-01 / S045' -> 'ZOM-01'."""
    parts = [x.strip() for x in tag.split("/")]
    keep = [x for x in parts if not x.startswith("was ") and not re.match(r"S\d{3}(?:[.-]\w+)?$", x)]
    return " / ".join(keep) if keep else ""


# Short names for the area nodes, in plan order (Phase 0-11).
AREAS = [
    ("Baseline & unblock", "#9aa5b8"),
    ("Physics & ballistics", "#5b9cf0"),
    ("Zombies", "#ef6a4c"),
    ("Animation", "#f2b134"),
    ("Core mechanics", "#4cc38a"),
    ("Water & swimming", "#3cc6d6"),
    ("Foliage & outskirts", "#9bd05a"),
    ("Characters & props", "#f08fb8"),
    ("World, weather & map", "#b48cf2"),
    ("Companions & co-op", "#e98f4c"),
    ("Research lab", "#7fd1c0"),
    ("Capstone", "#e8d36a"),
    ("City & landmarks", "#d9a066"),
    ("Survivor minds", "#e07ad0"),
]

# What Ember's thread list cannot tell: older threads with other titles,
# Nez's skips, partial results. Wins over Ember.
STATUS = {
    **{p: ("done", "") for p in "P001 P002 P003 P004".split()},
    "P013": ("partial", "Sanity walk only partly done (blocked, retried)."),
    "P032": ("skipped", "Skipped by Nez: he tests ragdolls himself."),
    "P033": ("skipped", "Skipped by Nez: walking every door is not a useful test."),
    **{p: ("skipped", "Agent hair cleared 12-13: Astra's wave 2 (work/gated/S109/reference) replaces it.") for p in "P155 P156 P157".split()},
}


def plan():
    text = PLAN.read_text("utf-8").replace("\r\n", "\n")
    tasks, area = [], -1
    for line in text.split("\n"):
        m = re.match(r"### Phase (\d+) ", line)
        if m:
            area = int(m.group(1))
            continue
        m = re.match(r"### (P\d{3}) · \[([^\]]*)\] (.*)", line)
        if m:
            title = only_p(re.sub(r"\s*\([^)]*`[^)]*\)", "", m.group(3)).replace("`", "").strip())
            short = re.split(r" — | \(|: ", title)[0].strip()
            while len(short) > 50 and re.search(r"(, | & | \+ )", short):
                short = re.sub(r"(, | & | \+ )(?!.*(, | & | \+ )).*$", "", short)
            tasks.append({"id": m.group(1), "area": area, "tag": clean_tag(m.group(2)),
                          "title": title, "short": short, "gate": m.group(2).startswith("GATE"),
                          "astra": False, "owner": "", "status": "todo", "note": ""})
        elif line.startswith("> **Owner:** `Astra`") and tasks:
            tasks[-1]["astra"], tasks[-1]["owner"] = True, "Astra"
        elif line.startswith("> **Slot:**") and tasks and "**Owner:**" in line:
            owner = re.search(r"\*\*Owner:\*\* `?([^`]*)`?", line).group(1).strip()
            tasks[-1]["owner"] = owner
            tasks[-1]["astra"] = "Astra" in owner
    return tasks


def ember():
    """P### -> (status, note) from the thread list; newest thread wins."""
    try:
        out = subprocess.run([sys.executable, str(EMBER), "list"], capture_output=True,
                             text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    found = {}
    for line in out.splitlines():
        m = re.search(r"#(\d+)\s+\[\w+\s*\]\s+(\w+)\s+\S+?\s*/\S+\s+(?:S\d+\s+(?=P\d{3}))?(\S+)\s(.*?)(?:\| report=(\w+))?$", line)
        if not m:
            continue
        tok, part = m.group(3), None
        pid = resolve(tok)                               # P###, or an old id (a thread title may still say S/W/E/HS)
        if pid is None:
            pp = re.fullmatch(r"(P\d{3})([a-z])", tok)    # P202a, P202b: parts of one task
            if not pp:
                continue                                 # follow-ups such as P046H, P155W2, or no id at all
            pid, part = pp.group(1), pp.group(2)
        state, report = m.group(2), m.group(5)
        if state in ("working", "idle", "starting"):
            st = "running"
        elif state == "done" and report == "done":
            st = "done"
        elif state == "done":
            st = "partial"
        else:
            continue                      # ended/stopped threads say nothing
        if part and st == "done":
            st = "partial"                # one part delivered; the task is done when an agent sets it
        found[pid] = (st, f"Thread #{m.group(1)}" + (f" (part {part})" if part else ""))
    return found


def main():
    tasks = plan()
    assert len(tasks) >= 200, len(tasks)
    for bad in [t["id"] for t in tasks if not re.fullmatch(r"P\d{3}", t["id"])]:
        raise SystemExit(f"{bad} is not a P id")
    ids = [t['id'] for t in tasks]
    assert len(ids) == len(set(ids)), 'a P number is used twice in the plan'
    agent_set = {resolve(k) or k: v for k, v in (json.loads(SET.read_text("utf-8")) if SET.exists() else {}).items()}
    live = ember()
    if live:
        CACHE.write_text(json.dumps(live), "utf-8")
    elif CACHE.exists():
        live = {k: tuple(v) for k, v in json.loads(CACHE.read_text("utf-8")).items()}
        print("Ember unreachable: using the last saved statuses")
    for t in tasks:
        if t["id"] in live:
            t["status"], t["note"] = live[t["id"]]
        if t["id"] in STATUS:
            t["status"], t["note"] = STATUS[t["id"]]
        if t["id"] in agent_set:
            t["status"], t["note"] = agent_set[t["id"]]
        t["note"] = only_p(t["note"])
    data = {"areas": [{"name": n, "color": c} for n, c in AREAS], "tasks": tasks}
    html = TEMPLATE.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False))
    OUT.write_text(html, "utf-8", newline="\n")
    counts = {}
    for t in tasks:
        counts[t["status"]] = counts.get(t["status"], 0) + 1
    print(OUT, counts, "astra", sum(t["astra"] for t in tasks))


TEMPLATE = r"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Make Alive · Project map</title>
<style>
html,body{margin:0;height:100%;background:#19191c;overflow:hidden}
body{color:#f6f1e9;font:13px system-ui}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0}
svg{position:absolute;inset:0;width:1920px;height:1080px;pointer-events:none}
.box{position:absolute;box-sizing:border-box;border-radius:8px;padding:3px 7px;font-size:10.5px;line-height:12px;
 overflow:hidden;cursor:default;border:1.5px solid;transition:opacity .15s}
.box b{font-size:10.5px;margin-right:4px}
.box span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.done{color:#19191c}
.todo{background:#232326;color:#a9a3a6}
.running{background:#232326;color:#f6f1e9;border-width:2.5px;animation:glow 1.6s ease-in-out infinite}
@keyframes glow{50%{box-shadow:0 0 10px var(--c)}}
.partial{color:#f6f1e9}
.skipped{background:#1d1d20;color:#6f6a6d;border-style:dashed}
.skipped span{text-decoration:line-through}
.astra:not(.done)::after{content:"";position:absolute;inset:0;background:repeating-linear-gradient(135deg,#ffffff10 0 4px,transparent 4px 9px);pointer-events:none}
.tag{position:absolute;font-style:normal;right:3px;top:2px;background:#c9a3ff;color:#19191c;border-radius:6px;font:700 8.5px system-ui;padding:0 3px}
.tag.opus{background:#9ad0ff}
.gate{box-shadow:inset 0 0 0 1.5px #19191c, 0 0 0 1.5px #f6f1e9}
.area{position:absolute;box-sizing:border-box;width:140px;height:50px;border-radius:25px;display:flex;flex-direction:column;
 align-items:center;justify-content:center;font-weight:650;font-size:13px;color:#19191c;text-align:center;line-height:15px;padding:0 8px}
.area small{font-weight:500;font-size:11px;opacity:.75}
#core{position:absolute;left:902px;top:482px;width:116px;height:116px;border-radius:58px;text-align:center;line-height:22px;background:#f6f1e9;color:#19191c;
 display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:750;font-size:22px}
#core small{font-weight:500;font-size:12px;opacity:.7;margin-top:3px}
h1{position:absolute;left:0;right:0;top:14px;margin:0;text-align:center;font-size:22px}
#legend{position:absolute;left:400px;width:1120px;top:46px;display:flex;flex-wrap:nowrap;gap:4px;justify-content:center}
#legend button{background:#29292c;color:#f6f1e9;border:0;border-radius:16px;padding:4px 7px;font:11px system-ui;white-space:nowrap;cursor:pointer;display:flex;gap:4px;align-items:center}
#legend button[aria-pressed=true]{background:#f4a2ac;color:#231f21}
#legend i{display:inline-block;width:18px;height:11px;border-radius:4px;border:1.5px solid #9aa5b8}
#tip{position:fixed;display:none;max-width:340px;background:#29292c;border-radius:10px;padding:10px 12px;font:13px/1.35 system-ui;
 color:#f6f1e9;box-shadow:0 6px 24px #000a;pointer-events:none;z-index:9}
#tip p{margin:4px 0 0;color:#c4bdc0}
.dim{opacity:.13}
</style>
<div id="stage"><svg></svg><h1>Make Alive · plan</h1><div id="core">Make Alive<small></small></div><div id="legend"></div></div>
<div id="tip"></div>
<script>
const DATA=/*DATA*/null
const W=1920,H=1080,TOP=78,BOTTOM=1066,COLS=4,BW=168,GAP=5,PW=140,stage=document.querySelector('#stage'),svg=document.querySelector('svg')
const LABEL={done:'Done',running:'Running now',partial:'Partly done',todo:'To do',skipped:'Skipped by Nez'}
const areas=DATA.areas.map((a,i)=>({...a,i,tasks:DATA.tasks.filter(t=>t.area===i)}))
areas.forEach(a=>a.rows=Math.ceil(a.tasks.length/COLS))
// right side: areas 0-3 and 12 top to bottom; left side: 4-11 top to bottom
const TW=COLS*BW+(COLS-1)*GAP
const sides=[{x0:12,spine:12+TW+11,pill:728,list:areas.slice(4,12)},{x0:W-12-TW,spine:W-12-TW-11,pill:W-728-PW,list:[...areas.slice(0,4),...areas.slice(12)]}]
const span=BOTTOM-TOP
const pitch=Math.min(34,...sides.map(s=>(span-(s.list.length-1)*16)/s.list.reduce((n,a)=>n+a.rows,0)))
const bh=pitch-4
const el=(tag,attrs)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const k in attrs)e.setAttribute(k,attrs[k]);svg.append(e);return e}
const curve=(x1,y1,x2,y2,c,w)=>{const m=(x1+x2)/2;el('path',{d:`M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`,stroke:c,'stroke-width':w,fill:'none'})}
const boxes=[]
sides.forEach((s,side)=>{
 const rows=s.list.reduce((n,a)=>n+a.rows,0), gap=s.list.length>1?Math.min(60,(span-rows*pitch)/(s.list.length-1)):0
 let y=TOP+(span-rows*pitch-gap*(s.list.length-1))/2
 const pillTops=[]
 s.list.forEach(a=>{
  const h=a.rows*pitch, mid=y+h/2-2, c=a.color
  a.tasks.forEach((t,k)=>{
   const r=Math.floor(k/COLS), col=k%COLS
   const b=document.createElement('div')
   b.className=`box ${t.status}${t.astra?' astra':''}${t.gate?' gate':''}`
   b.style.cssText=`left:${s.x0+col*(BW+GAP)}px;top:${y+r*pitch}px;width:${BW}px;height:${bh}px;border-color:${c};--c:${c}`
   if(t.status==='done')b.style.background=c
   if(t.status==='partial')b.style.background=`linear-gradient(90deg,${c}66 50%,#232326 50%)`
   b.innerHTML=`<span><b>${t.id.slice(1)}</b>${t.short}</span>`+(t.owner?`<em class="tag${t.astra?'':' opus'}">${t.astra?'ASTRA':'OPUS'}</em>`:'')
   b.dataset.status=t.status;b.dataset.astra=t.astra;b.dataset.area=a.i
   b.onmouseenter=e=>tip(e,t,a);b.onmousemove=move;b.onmouseleave=()=>tipEl.style.display='none'
   stage.append(b);boxes.push(b)
  })
  // spine with a tick per row
  el('line',{x1:s.spine,y1:y+bh/2,x2:s.spine,y2:y+h-pitch+bh/2,stroke:c,'stroke-width':2})
  for(let r=0;r<a.rows;r++){const yy=y+r*pitch+bh/2;el('line',{x1:s.spine,y1:yy,x2:side?s.x0:s.x0+TW,y2:yy,stroke:c,'stroke-width':1.5})}
  a.mid=mid;a.y=y;a.h=h;pillTops.push(a)
  y+=h+gap
 })
 // area pills: near their cluster, spread so they never overlap
 const ph=50,minGap=8;let last=112-ph-minGap
 pillTops.forEach(a=>{a.py=Math.max(a.mid-ph/2,last+ph+minGap);last=a.py})
 const over=last+ph-(H-14); if(over>0)pillTops.forEach(a=>a.py-=over)
 pillTops.forEach(a=>{
  const p=document.createElement('div'), done=a.tasks.filter(t=>t.status==='done').length
  p.className='area';p.style.cssText=`left:${s.pill}px;top:${a.py}px;background:${a.color}`
  p.innerHTML=`${a.name}<small>${done}/${a.tasks.length} done</small>`
  p.onclick=()=>filter('area',String(a.i));p.style.cursor='pointer'
  stage.append(p)
  const px=side?s.pill+PW:s.pill, cy=a.py+ph/2
  curve(px,cy,s.spine,a.mid+2,a.color,2.5)
  curve(side?1012:908,540,side?s.pill:s.pill+PW,cy,a.color,3)
 })
})
const total=DATA.tasks.length,done=DATA.tasks.filter(t=>t.status==='done').length
document.querySelector('#core small').textContent=`${done}/${total} done`
const run=DATA.tasks.filter(t=>t.status==='running').map(t=>t.id)
document.title=`Make Alive · ${done}/${total} done`
document.querySelector('#stage h1').textContent=`Make Alive · ${total}-task plan`
// legend
const legend=document.querySelector('#legend')
legend.insertAdjacentHTML('beforeend','<span style="color:#8d878a;font-size:11px;align-self:center;margin-left:6px">Hover a box for its full title · click a legend item or an area to pick it out</span>')
const items=[['status','done','Done','background:#9aa5b8'],['status','running','Running','border-width:2.5px;border-color:#f6f1e9'],['status','partial','Partly done','background:linear-gradient(90deg,#9aa5b866 50%,#232326 50%)'],['status','todo','To do','background:#232326'],['status','skipped','Skipped','border-style:dashed'],['astra','true','Astra\'s','background:repeating-linear-gradient(135deg,#c9a3ff99 0 3px,transparent 3px 6px);border-color:#c9a3ff'],['gate','','Gate','box-shadow:0 0 0 1.5px #f6f1e9;border-color:#19191c']]
let active=null
items.forEach(([k,v,label,css])=>{
 const b=document.createElement('button');b.innerHTML=`<i style="${css}"></i>${label} <small>${count(k,v)}${v==='running'?' · '+run.join(', '):''}</small>`
 b.onclick=()=>filter(k,v,b);legend.append(b)
})
function count(k,v){return DATA.tasks.filter(t=>k==='gate'?t.gate:k==='astra'?t.astra:t.status===v).length}
function filter(k,v,btn){
 const key=k+v
 active=active===key?null:key
 legend.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b===btn&&active!==null))
 boxes.forEach(b=>{
  const hit=k==='gate'?b.classList.contains('gate'):b.dataset[k]===v
  b.classList.toggle('dim',active!==null&&!hit)
 })
}
const tipEl=document.querySelector('#tip')
function tip(e,t,a){
 tipEl.innerHTML=`<b>${t.id} · ${t.title}</b><p>${a.name} · ${t.tag}</p><p>${LABEL[t.status]}${t.owner?' · owner: '+t.owner:''}${t.gate?' · milestone gate':''}${t.note?' · '+t.note:''}</p>`
 tipEl.style.display='block';move(e)
}
function move(e){
 const r=tipEl.getBoundingClientRect()
 tipEl.style.left=Math.min(e.clientX+14,innerWidth-r.width-8)+'px'
 tipEl.style.top=Math.min(e.clientY+14,innerHeight-r.height-8)+'px'
}
function fit(){
 const k=Math.min(innerWidth/W,innerHeight/H)
 stage.style.transform=`translate(${(innerWidth-W*k)/2}px,${(innerHeight-H*k)/2}px) scale(${k})`
}
addEventListener('resize',fit);fit()
</script>
"""

def set_status(pid, state, note):
    """What an agent runs when it delivers: its task's state and a one-line note, kept in tools/map_status.json."""
    pid = resolve(pid) or pid                  # an old id (S###, W###, E###, HS##) is stored as its P
    assert re.fullmatch(r"P\d{3}", pid), f"{pid}: a plan number is P followed by three digits (or an old id of tools/id_aliases.json)"
    assert state in STATES, f"{state}: one of {', '.join(STATES)}"
    assert any(t["id"] == pid for t in plan()), f"{pid} is not in the plan: add its ### {pid} entry under the right phase first"
    got = json.loads(SET.read_text("utf-8")) if SET.exists() else {}
    got[pid] = [state, only_p(note)]
    SET.write_text(json.dumps(dict(sorted(got.items())), indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
    print(f"map: {pid} {state}")


# ---- the map of PROGRESS.md (--progress) ----------------------------------------------------------------------------
# Its sections are too long to be nodes, so its items are grouped by subject here. Left side first, then the right.
PROGRESS = ROOT / "PROGRESS.md"
PROGRESS_OUT = ROOT / "tools/progress_map.html"
SUBJECTS = [
    ("left", "Foundations", "#9aa5b8", "1.1.1-7 1.2.1 1.3.23"),
    ("left", "Core play & menus", "#4cc38a", "1.2.6-8 1.2.35 1.2.38-42 1.3.6"),
    ("left", "Survivors & clothes", "#f08fb8", "1.2.9-17 1.3.1"),
    ("left", "Companions & minds", "#e07ad0", "1.3.9 1.3.18 1.3.21 1.3.22 1.3.24"),
    ("left", "Zombies", "#ef6a4c", "1.3.2-5 1.3.7 1.3.8 1.3.25"),
    ("left", "Weapons", "#5b9cf0", "1.2.19-21 1.2.24 1.2.28 1.2.29"),
    ("right", "Rework (now)", "#e8d36a", "1.4.1-12"),
    ("right", "City & buildings", "#d9a066", "1.2.2-5 1.2.18 1.2.37 1.3.17"),
    ("right", "Runtime city", "#b48cf2", "1.3.16 1.3.26-34"),
    ("right", "Nature & outskirts", "#9bd05a", "1.3.10-15"),
    ("right", "Light, rain & sound", "#3cc6d6", "1.2.22 1.2.23 1.2.25-27 1.2.30-32"),
    ("right", "Performance", "#f2b134", "1.2.33 1.2.34 1.2.36"),
    ("right", "Vehicles", "#e98f4c", "1.3.19 1.3.20"),
    ("right", "Research lab", "#7fd1c0", "2.1.1-3"),
]


def numbers(spec):
    """'1.1.1-3 1.2.1' -> {'1.1.1', '1.1.2', '1.1.3', '1.2.1'}"""
    got = set()
    for part in spec.split():
        head, last = part.rsplit(".", 1)
        first, _, end = last.partition("-")
        got |= {f"{head}.{n}" for n in range(int(first), int(end or first) + 1)}
    return got


def progress_items():
    text = PROGRESS.read_text("utf-8-sig").replace("\r\n", "\n").replace("\u00c2\u00b7", "\u00b7")
    where = {n: i for i, (_, _, _, spec) in enumerate(SUBJECTS) for n in numbers(spec)}
    items = []
    for line in text.split("\n"):
        m = re.match(r"### \[(.)\] ([\d.]+) \S+ (.*)", line)
        if m:
            title = m.group(3).replace("`", "").strip()
            short = re.sub(r"\s*\([^)]*\)", "", title)
            items.append({"id": m.group(2), "area": where.get(m.group(2), -1), "tag": "", "title": title, "short": short,
                          "gate": False, "astra": False, "owner": "", "note": "", "sub": [],
                          "status": {"x": "done", "~": "partial"}.get(m.group(1), "todo")})
        elif items and line.startswith("> id:"):
            pid = re.search(r"P\d{3}", line)
            items[-1]["tag"] = pid.group(0) if pid else ""
        elif items and re.match(r"- \[.\] ", line):
            items[-1]["sub"].append(line[3] == "x")
        elif line.startswith("#"):
            items.append({"id": None, "sub": []})        # a section: the lines under it belong to no item
    items = [t for t in items if t["id"]]
    lost = [t["id"] for t in items if t["area"] < 0]
    if lost:
        raise SystemExit(f"not in SUBJECTS yet: {', '.join(lost)}")
    return items


def progress_main():
    items, live = progress_items(), ember()
    for t in items:
        sub = t.pop("sub")
        if sub:
            t["note"] = f"{sum(sub)} of {len(sub)} parts ticked"
            if t["status"] == "todo" and any(sub):
                t["status"] = "partial"
        if live.get(t["tag"], ("",))[0] == "running" and t["status"] != "done":
            t["status"], t["note"] = "running", live[t["tag"]][1]
    left = sum(side == "left" for side, *_ in SUBJECTS)
    data = {"areas": [{"name": n, "color": c} for _, n, c, _ in SUBJECTS], "tasks": items}
    html = TEMPLATE
    for old, new in [
        ("/*DATA*/null", json.dumps(data, ensure_ascii=False)),
        ("COLS=4,BW=168", "COLS=3,BW=225"),
        ("list:areas.slice(4,12)", f"list:areas.slice(0,{left})"),
        ("list:[...areas.slice(0,4),...areas.slice(12)]", f"list:areas.slice({left})"),
        ("Math.min(34,", "Math.min(46,"),
        ("padding:3px 7px;font-size:10.5px;line-height:12px", "padding:4px 8px;font-size:13px;line-height:16px"),
        (".box b{font-size:10.5px", ".box b{font-size:13px"),
        ("${t.id.slice(1)}", "${t.id}"),
        ("`Make Alive · ${total}-task plan`", "`Make Alive · PROGRESS.md, ${total} items`"),
        ("const items=[['status'", "const items=[['status'"),        ("run=DATA.tasks.filter(t=>t.status==='running').map(t=>t.id)", "run=DATA.tasks.filter(t=>t.status==='running').map(t=>t.tag)"),
    ]:
        assert old in html, old
        html = html.replace(old, new)
    html = re.sub(r",\['status','skipped'.*?\]\]\n", "]\n", html, count=1)
    PROGRESS_OUT.write_text(html, "utf-8", newline="\n")
    print(PROGRESS_OUT, {s: sum(t["status"] == s for t in items) for s in STATES})


if __name__ == "__main__":
    if sys.argv[1:2] == ["--progress"]:
        progress_main()
        raise SystemExit
    if len(sys.argv) > 1 and sys.argv[1] == "--set":
        set_status(sys.argv[2], sys.argv[3], " ".join(sys.argv[4:]))
    main()
