"""Buildings by number of floors, before and after: the library's models, and what stands in the cities (P370).

python tools/P370_City_WaveFive/floors_chart.py --out chart.png --library before.json after.json
    --before city_a.json city_b.json --after city_a.json city_b.json"""
import argparse
import collections
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BEFORE, AFTER = "#f47230", "#257de0"      # slots 2 and 1 of the validated palette (light surface)
INK, SOFT, GRID = "#191919", "#666666", "#e6e6e6"


def floors_of(path):
    d = json.load(open(path, encoding="utf-8"))
    return {e["id"]: int(e.get("floors") or e.get("storeys") or 0) for e in d["entries"]}


def standing(layouts, floors):
    n = collections.Counter()
    for p in layouts:
        for b in json.load(open(p, encoding="utf-8"))["buildings"]:
            n[floors.get(b.get("mesh") or b.get("library") or b.get("arch"), 0)] += 1
    return n


def style(ax, top):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#b5b5b5")
    ax.tick_params(length=0, colors=SOFT, labelsize=9)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_xlim(0.3, top + 0.7)
    ax.set_xticks(range(1, top + 1))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a.add_argument("--library", nargs=2, required=True)
    a.add_argument("--before", nargs="+", required=True)
    a.add_argument("--after", nargs="+", required=True)
    o = a.parse_args()
    lib = [floors_of(p) for p in o.library]
    models = [collections.Counter(f.values()) for f in lib]
    city = [standing(p, f) for p, f in ((o.before, lib[0]), (o.after, lib[1]))]
    top = max(max(c) for c in models + city)

    plt.rcParams["font.family"] = "Segoe UI"
    fig, (up, down) = plt.subplots(2, 1, figsize=(13, 8.2), dpi=120, facecolor="white")
    fig.subplots_adjust(left=0.055, right=0.985, top=0.86, bottom=0.07, hspace=0.42)
    w = 0.38
    for ax, pair, log in ((up, models, False), (down, city, True)):
        style(ax, top)
        for k, (counts, colour) in enumerate(zip(pair, (BEFORE, AFTER))):
            xs = [f for f in range(1, top + 1) if counts.get(f)]
            ys = [counts[f] for f in xs]
            if log:                       # a bar has no honest foot on a log scale: dots
                ax.plot(xs, ys, "o", ms=8.5, color=colour, mec="white", mew=1.6, zorder=3 + k)
            else:
                ax.bar([x + (k - 0.5) * (w + 0.04) for x in xs], ys, w, color=colour, zorder=3)
        if log:
            ax.set_yscale("log")
            ax.set_ylim(0.8, max(max(c.values()) for c in pair) * 2)
            ax.set_yticks([1, 10, 100, 1000], ["1", "10", "100", "1,000"])
            ax.minorticks_off()
            for f in range(1, top + 1):
                if pair[1].get(f) and f >= 8:
                    ax.annotate(f"{pair[1][f]:,}", (f, pair[1][f]), xytext=(0, 9), textcoords="offset points",
                                ha="center", fontsize=8.5, color=INK)
        else:
            ax.set_ylim(0, max(max(c.values()) for c in pair) * 1.12)
            for f in range(1, top + 1):
                if pair[1].get(f):
                    ax.annotate(str(pair[1][f]), (f + 0.5 * (w + 0.04), pair[1][f]), xytext=(0, 3),
                                textcoords="offset points", ha="center", fontsize=8.5, color=INK)
        ax.set_xlabel("floors", color=SOFT, fontsize=9.5)
    n = [sum(c.values()) for c in models]
    m = [sum(c.values()) for c in city]
    up.set_title(f"Building models in the library: {n[0]} before, {n[1]} now", loc="left", fontsize=12, color=INK, pad=10)
    down.set_title(f"Buildings standing in the same {len(o.after)} cities: {m[0]:,} before, {m[1]:,} now "
                   "(each step up is ten times more)", loc="left", fontsize=12, color=INK, pad=10)
    fig.text(0.055, 0.945, "From one floor to forty", fontsize=17, color=INK, weight="semibold")
    for x, colour, word in ((0.80, BEFORE, "before"), (0.88, AFTER, "now")):
        fig.patches.append(FancyBboxPatch((x, 0.951), 0.011, 0.014, boxstyle="round,pad=0,rounding_size=0.002",
                                          transform=fig.transFigure, fc=colour, ec="none"))
        fig.text(x + 0.016, 0.9505, word, fontsize=11, color=INK, va="bottom")
    fig.savefig(o.out, facecolor="white")
    for word, c in (("models before", models[0]), ("models now", models[1]), ("city before", city[0]), ("city now", city[1])):
        print(word, dict(sorted(c.items())))


if __name__ == "__main__":
    main()
