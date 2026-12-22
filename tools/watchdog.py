r"""Usage watchdog for the master thread.

  python tools\watchdog.py            one sample + report, exit
  python tools\watchdog.py --wait     sample every 5 min; exit (= wake the master) at the next
                                      round hour, or earlier on: a worker thread changing state,
                                      an account reaching its 5h/weekly stop line.

Run `--wait` as a background command from the master: its exit is the wake-up.
Every sample goes to work/gated/weekly/usage_log.jsonl; the last report to
work/gated/weekly/watchdog_status.md.

Pacing: ratio = weekly points one full 5h window costs (measured from the log, bootstrap
RATIO_GUESS until CALIBRATE_5H points of 5h use were seen). Per account:
  windows_left = hours until weekly reset / 5
  budget       = (WEEK_STOP - weekly%) / windows_left      weekly points per window
  ceiling_5h   = min(STOP_5H, 100 * budget / ratio)         % of a 5h window we may burn
If ceiling_5h < MIN_USEFUL the account is parked until the weekly reset.

Task cost (Nez, 12-13: "don't spawn 4 agents at 80% and get 4 agents stuck on the limit"):
  pct_per_usd = 5h points per dollar of Ember cost on that account (measured from the log's
                `cost` column, bootstrap PCT_PER_USD_GUESS until CALIBRATE_USD dollars were seen)
  task_usd    = average dollar cost of the last TASK_WINDOW finished Ember threads of that effort
                (thread_costs.json caches them; account does not matter for dollars)
  task_pct    = task_usd * pct_per_usd                         5h points one task is expected to take
  owed        = running threads * RUNNING_OWES * task_pct      what the running ones still need
  room        = floor((ceiling_5h - h5 - owed) / task_pct)     new threads this window can pay for

  python tools\watchdog.py --can-spawn sub 3 --effort high   exit 0 if 3 fit, 1 if not (prints why)
"""
import argparse, json, subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "work" / "gated" / "weekly"
LOG = OUT / "usage_log.jsonl"
STATUS = OUT / "watchdog_status.md"
EMBER = r"C:\Users\Nez\.gemini\config\skills\claude-ember\scripts\ember_ctl.py"

STOP_5H = 85.0        # CLAUDE.md: do not start complex work past this
WEEK_STOP = 95.0      # keep 5 points as reserve
MIN_USEFUL = 15.0     # a 5h ceiling below this is not worth starting a window
PACE_WEEKLY = False   # Nez 12-13: use every 5h window in full instead of spreading the weekly over all windows
                      # (unused night windows are lost anyway); only the weekly room itself stops an account.
RATIO_GUESS = 7.5     # weekly points per full 5h window until measured (12-12 log: main 7.1, sub 7.8; 1% weekly = ~13-14% hourly)
CALIBRATE_5H = 25.0   # points of 5h use needed before trusting the measured ratio
POLL = 300
SETTLED = {"idle", "done", "ended", "failed"}   # a worker that stopped = needs the master
COSTS = OUT / "thread_costs.json"
PCT_PER_USD_GUESS = 6.0   # 12-13 00:15-01:00: sub 60 points for ~$11.3 (5.3), main 66 for $7.3 (9, incl. the master chat)
CALIBRATE_USD = 3.0       # dollars of logged cost needed before trusting the measured pct_per_usd
TASK_WINDOW = 20          # finished threads averaged per effort level
TASK_USD_GUESS = {"high": 3.0, "medium": 1.0, "low": 0.5}
RUNNING_OWES = 0.5        # a running thread is assumed half done
# Nez 12-13: the master (Opus chat on main) keeps 20 points of main's window; a task costs at least what threads
# really took (Sonnet high 15-18 pts of a 5h window; an Opus worker ~40, P202a burned ~30 in its first 17 min).
MASTER_RESERVE = {"main": 20.0}
TASK_PCT_FLOOR = {"high": 18.0, "medium": 12.0, "low": 6.0, "opus": 40.0}


def run(args):
    r = subprocess.run([sys.executable, EMBER, *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout


def sample():
    d = json.loads(run(["usage"]))
    now = datetime.fromisoformat(d["now"])
    accts = {}
    for a in d["accounts"]:
        f, w = a["fiveHour"], a["sevenDay"]
        f_reset = datetime.fromisoformat(f["resetsAt"]) if f and f.get("resetsAt") else now   # no window open: empty
        accts[a["id"]] = {
            "h5": 0.0 if f_reset <= now else float(f["percent"]),   # a passed window is empty
            "h5_reset": f_reset.isoformat(),
            "wk": float(w["percent"]),
            "wk_reset": w["resetsAt"],
            "threads": a.get("activeThreads", 0),
            "cost": float((a.get("month") or {}).get("cost", 0.0)),   # cumulative $, live (running threads too)
        }
    return {"t": d["now"], "accounts": accts}


def pct_per_usd(log, acct):
    """5h points per dollar on one account, per whole 5h window: last h5 / (last cost - first cost).
    Pairs of samples were too noisy: Ember's 5h percent lags its live dollar cost by minutes."""
    wins = {}
    for s in log:
        x = s["accounts"].get(acct)
        if not x or "cost" not in x:
            continue
        w = wins.setdefault(x["h5_reset"], {"c0": x["cost"], "c1": x["cost"], "h5": 0.0})
        w["c1"], w["h5"] = x["cost"], max(w["h5"], x["h5"])
    p = usd = 0.0
    for w in wins.values():
        if w["c1"] - w["c0"] > 0.5 and w["h5"] > 0:
            p += w["h5"]
            usd += w["c1"] - w["c0"]
    if usd >= CALIBRATE_USD and p > 0:
        return p / usd, True
    return PCT_PER_USD_GUESS, False


def task_costs():
    """Dollar cost of finished Ember threads, cached; only threads not seen yet are asked for."""
    try:
        cache = json.loads(COSTS.read_text("utf-8")) if COSTS.exists() else {}
    except (ValueError, OSError):        # e.g. truncated when the disk filled up (12-13): rebuild it
        cache = {}
    for line in run(["list"]).splitlines():
        if not line.startswith("id=") or "]" not in line:
            continue
        num = line.split("#")[1].split()[0]
        i = line.index("]")
        rest = line[i + 1:].split()
        state, effort = rest[0], (rest[1:3] or ["", "/high"])[1].lstrip("/")
        if state not in {"done", "ended", "failed"} or num in cache:
            continue
        try:
            d = json.loads(run(["status", num]))
        except Exception:
            continue
        cost = float((d.get("usage") or {}).get("cost") or 0.0)
        if cost > 0:
            cache[num] = {"acct": d.get("account"), "effort": d.get("effort") or effort,
                          "usd": round(cost, 3), "title": d.get("title", "")}
    COSTS.write_text(json.dumps(cache, indent=1), "utf-8")
    return cache


def task_usd(cache, effort):
    xs = [v["usd"] for k, v in sorted(cache.items(), key=lambda kv: int(kv[0])) if v["effort"] == effort][-TASK_WINDOW:]
    if len(xs) >= 3:
        return sum(xs) / len(xs), len(xs)
    return TASK_USD_GUESS.get(effort, 3.0), 0


def worker_ppu(log, accts=("main", "sub")):
    """Both accounts are the same plan, so a worker dollar costs the same 5h points on either. main's 5h
    also carries the master desktop chat, which Ember's dollars don't see: its own ratio overstates a task.
    Take the lowest measured ratio."""
    got = [pct_per_usd(log, a) for a in accts]
    measured = [p for p, m in got if m]
    return (min(measured), True) if measured else (PCT_PER_USD_GUESS, False)


def room(row, effort, cache, log, acct, model="sonnet"):
    """New threads of this effort (and model) the account's 5h window can still pay for, after the master's reserve."""
    ppu, measured = worker_ppu(log)
    usd, n = task_usd(cache, effort)
    tp = max(usd * ppu, TASK_PCT_FLOOR["opus" if model == "opus" else effort])
    owed = row["threads"] * RUNNING_OWES * max(task_usd(cache, "high")[0] * ppu, TASK_PCT_FLOOR["high"])
    free = min(row["ceiling_used"], STOP_5H) - row["h5"] - owed - MASTER_RESERVE.get(acct, 0.0)
    return dict(pct_per_usd=ppu, ppu_measured=measured, task_usd=usd, task_n=n, task_pct=tp,
                owed=owed, room=max(int(free // tp), 0) if tp > 0 else 0)


def thread_states():
    st = {}
    for line in run(["list"]).splitlines():
        p = line.split()
        if len(p) > 4 and p[0].startswith("id="):
            # "id=  1  #1  [sub ]  done  sonnet /high ..." -> number, state
            try:
                i = line.index("]")
                st[line[:i].split("#")[1].split()[0]] = line[i + 1:].split()[0]
            except Exception:
                pass
    return st


def load_log():
    if not LOG.exists():
        return []
    out = []
    for l in LOG.read_text("utf-8").splitlines():
        try:
            out.append(json.loads(l)) if l.strip() else None
        except ValueError:               # a line cut short when the disk filled up (12-13)
            pass
    return out


def ratio(log, acct):
    """Weekly points per full 5h window, from positive deltas in the log."""
    c5 = cw = 0.0
    for a, b in zip(log, log[1:]):
        x, y = a["accounts"].get(acct), b["accounts"].get(acct)
        if not x or not y:
            continue
        d5 = y["h5"] - x["h5"] if y["h5"] >= x["h5"] else y["h5"]   # window rolled: new value is use
        dw = y["wk"] - x["wk"]
        if d5 > 0:
            c5 += d5
            cw += max(dw, 0.0)
    if c5 >= CALIBRATE_5H and cw > 0:
        return cw / c5 * 100.0, True, c5
    return RATIO_GUESS, False, c5


def evaluate(s, log):
    now = datetime.fromisoformat(s["t"])
    rows = {}
    for name, a in s["accounts"].items():
        hrs = max((datetime.fromisoformat(a["wk_reset"]) - now).total_seconds() / 3600, 0.0)
        wins = hrs / 5.0
        r, measured, c5 = ratio(log + [s], name)
        room = max(WEEK_STOP - a["wk"], 0.0)
        budget = room / wins if wins > 0.2 else room
        ceiling = min(STOP_5H, 100.0 * (budget if PACE_WEEKLY else room) / r)
        fits = room / r                                   # full 5h windows the weekly room pays for
        if a["wk"] >= WEEK_STOP:
            state = "STOP-WEEK"
        elif a["h5"] >= STOP_5H:
            state = "PAUSE-5H"
        elif ceiling < MIN_USEFUL:
            state = "PARK"
        else:
            state = "GO"
        rows[name] = dict(a, hours_to_week_reset=hrs, windows_before_reset=wins, ratio=r,
                          measured=measured, ceiling_5h=ceiling, windows_fit=fits, state=state,
                          # room counts against the full window (STOP_5H) unless the weekly can't pay for it
                          ceiling_used=min(STOP_5H, 100.0 * fits))
    return rows


def add_room(rows, log, cache):
    for name, r in rows.items():
        r["own_ppu"] = pct_per_usd(log, name)
        r["room_high"] = room(r, "high", cache, log, name)
        r["room_medium"] = room(r, "medium", cache, log, name)
    return rows


def report(rows, s, why):
    L = [f"# Watchdog {s['t']}  (wake: {why})", "",
         "| acct | 5h | weekly | week resets in | ratio (wk pts / 5h win) | 5h ceiling | full windows the weekly pays | state |",
         "|---|---|---|---|---|---|---|---|"]
    for n, r in rows.items():
        L.append(f"| {n} | {r['h5']:.0f}% | {r['wk']:.0f}% | {r['hours_to_week_reset']:.1f} h "
                 f"| {r['ratio']:.1f} {'measured' if r['measured'] else 'guess'} | {r['ceiling_5h']:.0f}% "
                 f"| {r['windows_fit']:.1f} of {r['windows_before_reset']:.1f} left | **{r['state']}** |")
    go = [n for n, r in rows.items() if r["state"] == "GO"]
    L += ["", "Dispatch on: " + (", ".join(f"{n} (stop its window at {rows[n]['ceiling_5h']:.0f}% 5h)" for n in go) or "nobody; wait")]
    if all("room_high" in r for r in rows.values()):
        L += ["", "| acct | 5h per worker $ (own ratio) | task high: $ / 5h pts | task medium: $ / 5h pts | running (owe) | new threads that fit (high / medium) |",
              "|---|---|---|---|---|---|"]
        for n, r in rows.items():
            h, m = r["room_high"], r["room_medium"]
            own = r.get("own_ppu", (0.0, False))
            L.append(f"| {n} | {h['pct_per_usd']:.1f} {'measured' if h['ppu_measured'] else 'guess'} ({own[0]:.1f}) "
                     f"| ${h['task_usd']:.2f} / {h['task_pct']:.0f} (n={h['task_n']}) "
                     f"| ${m['task_usd']:.2f} / {m['task_pct']:.0f} (n={m['task_n']}) "
                     f"| {r['threads']} ({h['owed']:.0f} pts) | **{h['room']} / {m['room']}** |")
        L += ["", f"Fit = (min({STOP_5H:.0f}, what the weekly pays) - 5h% - owed by running threads) / points per task. "
                  "Spawn no more than that; `--can-spawn <acct> <n> --effort <e>` checks it."]
    return "\n".join(L)


def next_round_hour(now):
    return (now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)).replace(microsecond=0)


def take(why):
    OUT.mkdir(parents=True, exist_ok=True)
    s = sample()
    log = load_log()
    rows = add_room(evaluate(s, log), log + [s], task_costs())
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(s) + "\n")
    text = report(rows, s, why)
    STATUS.write_text(text, "utf-8")
    print(text, flush=True)
    return s, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--until", help="HH:MM today/tomorrow: sleep quietly to then (ignores thread/state events)")
    ap.add_argument("--can-spawn", nargs="+", metavar=("ACCT", "N"), help="exit 0 if N new threads fit on ACCT's window")
    ap.add_argument("--effort", default="high", choices=["high", "medium", "low"])
    ap.add_argument("--model", default="sonnet", choices=["sonnet", "opus", "haiku"])
    a = ap.parse_args()
    if a.can_spawn:
        acct, n = a.can_spawn[0], int(a.can_spawn[1]) if len(a.can_spawn) > 1 else 1
        s, rows = take(f"can-spawn {acct} {n} {a.effort}")
        r = rows[acct]
        fit = room(r, a.effort, task_costs(), load_log(), acct, a.model)
        ok = r["state"] == "GO" and fit["room"] >= n
        print(f"CAN-SPAWN {acct} {n} x {a.model} {a.effort}: {'YES' if ok else 'NO'} (fits {fit['room']}, "
              f"~{fit['task_pct']:.0f} pts each, 5h {r['h5']:.0f}%, running owe {fit['owed']:.0f})")
        sys.exit(0 if ok else 1)
    if not a.wait:
        take("manual")
        return
    s, rows = take("start")
    prev = thread_states()
    wake_at = next_round_hour(datetime.fromisoformat(s["t"]))
    quiet = False
    if a.until:
        h, m = map(int, a.until.split(":"))
        t0 = datetime.fromisoformat(s["t"])
        wake_at = t0.replace(hour=h, minute=m, second=0, microsecond=0)
        if wake_at <= t0:
            wake_at += timedelta(days=1)
        quiet = True
    prev_state = {n: r["state"] for n, r in rows.items()}
    while True:
        time.sleep(POLL)
        cur = thread_states()
        changed = {k: (prev.get(k), v) for k, v in cur.items() if prev.get(k) != v and v in SETTLED}
        now = datetime.now(wake_at.tzinfo)
        why = None
        if changed:
            why = "threads: " + ", ".join(f"#{k} {o}->{n}" for k, (o, n) in changed.items())
        if now >= wake_at:
            why = (why + "; " if why else "") + "round hour"
        if quiet and now < wake_at:
            prev = cur
            continue
        if why is None:
            s2 = sample()
            r2 = evaluate(s2, load_log())
            moved = {n: r["state"] for n, r in r2.items() if r["state"] != prev_state.get(n)}
            if moved:
                why = "state: " + ", ".join(f"{n}->{v}" for n, v in moved.items())
        if why:
            take(why)
            return
        prev = cur


if __name__ == "__main__":
    main()
