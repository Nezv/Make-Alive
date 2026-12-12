r"""Usage watchdog for the master thread.

  python tools\watchdog.py            one sample + report, exit
  python tools\watchdog.py --wait     sample every 5 min; exit (= wake the master) at the next
                                      round hour, or earlier on: a worker thread changing state,
                                      an account reaching its 5h/weekly stop line.

Run `--wait` as a background command from the master: its exit is the wake-up.
Every sample goes to library/gated/weekly/usage_log.jsonl; the last report to
library/gated/weekly/watchdog_status.md.

Pacing: ratio = weekly points one full 5h window costs (measured from the log, bootstrap
RATIO_GUESS until CALIBRATE_5H points of 5h use were seen). Per account:
  windows_left = hours until weekly reset / 5
  budget       = (WEEK_STOP - weekly%) / windows_left      weekly points per window
  ceiling_5h   = min(STOP_5H, 100 * budget / ratio)         % of a 5h window we may burn
If ceiling_5h < MIN_USEFUL the account is parked until the weekly reset.
"""
import argparse, json, subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "library" / "gated" / "weekly"
LOG = OUT / "usage_log.jsonl"
STATUS = OUT / "watchdog_status.md"
EMBER = r"C:\Users\Nez\.gemini\config\skills\claude-ember\scripts\ember_ctl.py"

STOP_5H = 85.0        # CLAUDE.md: do not start complex work past this
WEEK_STOP = 95.0      # keep 5 points as reserve
MIN_USEFUL = 15.0     # a 5h ceiling below this is not worth starting a window
RATIO_GUESS = 5.0     # weekly points per full 5h window until measured (Nez 12-11: 20% hourly = 1% weekly)
CALIBRATE_5H = 25.0   # points of 5h use needed before trusting the measured ratio
POLL = 300
SETTLED = {"idle", "done", "ended", "failed"}   # a worker that stopped = needs the master


def run(args):
    r = subprocess.run([sys.executable, EMBER, *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout


def sample():
    d = json.loads(run(["usage"]))
    now = datetime.fromisoformat(d["now"])
    accts = {}
    for a in d["accounts"]:
        f, w = a["fiveHour"], a["sevenDay"]
        f_reset = datetime.fromisoformat(f["resetsAt"])
        accts[a["id"]] = {
            "h5": 0.0 if f_reset <= now else float(f["percent"]),   # a passed window is empty
            "h5_reset": f["resetsAt"],
            "wk": float(w["percent"]),
            "wk_reset": w["resetsAt"],
            "threads": a.get("activeThreads", 0),
        }
    return {"t": d["now"], "accounts": accts}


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
    return [json.loads(l) for l in LOG.read_text("utf-8").splitlines() if l.strip()]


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
        ceiling = min(STOP_5H, 100.0 * budget / r)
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
                          measured=measured, ceiling_5h=ceiling, windows_fit=fits, state=state)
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
    return "\n".join(L)


def next_round_hour(now):
    return (now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)).replace(microsecond=0)


def take(why):
    OUT.mkdir(parents=True, exist_ok=True)
    s = sample()
    log = load_log()
    rows = evaluate(s, log)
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
    a = ap.parse_args()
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
