"""The takes Unreal rendered -> library/gated/S090/: comparison .wavs, the tail plot, the map of places.

    python tools/night/S090/plots.py

Every curve here is measured from the engine's own output: a place's tail is its take with reverb minus
the same take dry (the renderer is deterministic, so only what the reverb added is left).
"""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[3]
TAKES = ROOT / "models/night/S090/takes"
OUT = ROOT / "library/gated/S090"
SPOTS = json.loads((Path(__file__).resolve().parent / "Plugin/StreetAcoustics/Resources/spots.json").read_text())
SPACES = ["open_street", "between_buildings", "room", "stairwell", "roof"]
NAMES = {"open_street": "Open street", "between_buildings": "Between buildings", "room": "Room",
         "stairwell": "Stairwell", "roof": "Roof"}
# categorical slots 1-5 of a colour-blind-checked order
COLOURS = {"open_street": "#2a78d6", "between_buildings": "#eb6834", "room": "#1baf7a",
           "stairwell": "#4a3aa7", "roof": "#eda100"}
INK, MUTED, GRID, PAPER = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update({"figure.facecolor": PAPER, "axes.facecolor": PAPER, "axes.edgecolor": GRID,
                     "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})


def load(name):
    rate, data = wavfile.read(TAKES / f"{name}.wav")
    return rate, data.astype(float)


def tail(space, sound="click"):
    rate, wet = load(f"{sound}_{space}")
    _, dry = load(f"{sound}_{space}_dry")
    n = min(len(wet), len(dry))
    return rate, wet[:n] - dry[:n], dry[:n]


def onset(x):
    level = np.abs(x).max(axis=1)
    return int(np.argmax(level > 0.1 * level.max()))


def curves(rate, wet, dry):
    """Level over time (10 ms windows, dB below the direct sound's peak window) and the Schroeder curve."""
    start = onset(dry)
    w, d = wet[start:], dry[start:]
    win = rate // 100
    power = lambda x: np.array([(x[i:i + win] ** 2).mean() for i in range(0, len(x) - win, win)])
    ref = power(d).max()
    level = 10 * np.log10(power(w) / ref + 1e-12)
    energy = np.cumsum((w ** 2).sum(axis=1)[::-1])[::-1]
    schroeder = 10 * np.log10(energy / max(energy[0], 1e-20) + 1e-20)
    a, b = np.argmax(schroeder < -5), np.argmax(schroeder < -25)
    ratio = 10 * np.log10((w ** 2).sum() / (d ** 2).sum() + 1e-20)
    return np.arange(len(level)) * 0.01, level, 3 * (b - a) / rate, ratio


def tails_plot():
    fig, axes = plt.subplots(len(SPACES), 2, figsize=(9.6, 9.2), sharex="col",
                             gridspec_kw={"width_ratios": [1.5, 1]})
    numbers = {}
    for row, space in enumerate(SPACES):
        rate, wet, dry = tail(space)
        t, level, rt, ratio = curves(rate, wet, dry)
        numbers[space] = {"rt60_s": round(float(rt), 2), "tail_to_direct_db": round(float(ratio), 1)}
        ax = axes[row][0]
        ax.fill_between(t, -70, np.maximum(level, -70), color=COLOURS[space], linewidth=0)
        ax.set_ylim(-70, 0)
        ax.set_xlim(0, 2.0)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.set_title(f"{NAMES[space]}   ·   RT60 {rt:.2f} s   ·   tail {ratio:+.0f} dB to the direct sound",
                     loc="left", color=INK, fontsize=9.5)
        ax.set_ylabel("dB")
        # the spectrogram of what the place adds to a gunshot
        rate, wet, _ = tail(space, "shot")
        mono = wet.mean(axis=1) + 1e-9
        sp = axes[row][1]
        sp.specgram(mono, NFFT=1024, Fs=rate, noverlap=768, cmap="Blues", vmin=-130, vmax=-50)
        sp.set_ylim(0, 8000)
        sp.set_xlim(0, 2.0)
        sp.set_yticks([0, 4000, 8000], ["0", "4 kHz", "8 kHz"])
        if row == 0:
            sp.set_title("What it adds to a gunshot", loc="left", color=MUTED, fontsize=9)
    for ax in axes[-1]:
        ax.set_xlabel("seconds")
    fig.suptitle("Each place's tail, rendered by Unreal (a click, the dry sound subtracted)", x=0.01, ha="left",
                 fontsize=12, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT / "tails.png", dpi=100)
    plt.close(fig)
    return numbers


def decay_plot():
    fig, ax = plt.subplots(figsize=(9.6, 4.2))
    for space in SPACES:
        rate, wet, dry = tail(space)
        start = onset(dry)
        energy = np.cumsum((wet[start:] ** 2).sum(axis=1)[::-1])[::-1]
        total = (dry[start:] ** 2).sum()
        db = 10 * np.log10(energy / total + 1e-20)
        t = np.arange(len(db)) / rate
        ax.plot(t, db, color=COLOURS[space], linewidth=2, label=NAMES[space])
    ax.set_xlim(0, 2.0)
    top = ax.get_ylim()[1]
    ax.set_ylim(top - 65, top)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_xlabel("seconds")
    ax.set_ylabel("tail energy still to come, dB (0 = the direct sound)")
    ax.set_title("The five tails on one scale: how loud, and how long", loc="left", fontsize=12)
    ax.legend(frameon=False, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(OUT / "decay.png", dpi=100)
    plt.close(fig)


def map_plot():
    rows = list(csv.DictReader(open(TAKES / "map.csv")))
    xs = sorted({float(r["x"]) for r in rows})
    ys = sorted({float(r["y"]) for r in rows})
    keys = ["open", "between", "room", "stairwell", "roof"]
    rgb = np.array([[int(COLOURS[s][i:i + 2], 16) / 255 for i in (1, 3, 5)] for s in SPACES])
    image = np.zeros((len(xs), len(ys), 3))
    for r in rows:
        w = np.array([float(r[k]) for k in keys])
        image[xs.index(float(r["x"])), ys.index(float(r["y"]))] = (w / max(w.sum(), 1e-6)) @ rgb
    street = json.loads((ROOT / "models/street/street.json").read_text())
    fig, ax = plt.subplots(figsize=(9.6, 6.4))
    # the street runs left to right: along it is Unreal -Y, across it X
    ax.imshow(image, origin="lower", interpolation="nearest",
              extent=(-(ys[0]) / 100, -(ys[-1]) / 100, xs[0] / 100, xs[-1] / 100)) if False else None
    ax.pcolormesh([-y / 100 for y in ys], [x / 100 for x in xs], image, shading="nearest")
    for b in street["buildings"]:
        pts = b["footprint"] + [b["footprint"][0]]
        ax.plot([-p[1] for p in pts], [p[0] for p in pts], color=INK, linewidth=0.8)
    for space in SPACES[:4]:
        x, y, z = SPOTS[space]["source"]
        ax.plot(-y / 100, x / 100, "o", color="white", markeredgecolor=INK, markersize=7)
        ax.annotate(NAMES[space], (-y / 100, x / 100), xytext=(6, 5), textcoords="offset points", fontsize=8,
                    color=INK, bbox={"boxstyle": "round,pad=0.2", "fc": PAPER, "ec": "none"})
    ax.set_aspect("equal")
    ax.set_xlabel("along the street, m")
    ax.set_ylabel("across, m")
    ax.set_title("Which place the plugin hears, 1.9 m above the road (outlines: the buildings)", loc="left",
                 fontsize=11)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOURS[s]) for s in SPACES[:4]]
    ax.legend(handles, [NAMES[s] for s in SPACES[:4]], frameon=False, ncol=4, loc="upper center",
              bbox_to_anchor=(0.5, -0.12), labelcolor=INK)
    fig.tight_layout()
    fig.savefig(OUT / "places_map.png", dpi=100)
    plt.close(fig)


def join(names, path, gain, gap=0.35):
    parts, rate = [], 48000
    for name in names:
        rate, data = load(name)
        parts += [data, np.zeros((int(gap * rate), 2))]
    mix = np.concatenate(parts) * gain
    wavfile.write(path, rate, (np.clip(mix, -1, 1) * 32767).astype("<i2"))
    return len(mix) / rate


def wavs():
    """One gain per sound, so loudness differences between places stay as the engine made them."""
    (OUT / "wav").mkdir(exist_ok=True)
    listing = []
    walls = sorted({p.stem.split("_", 1)[1] for p in TAKES.glob("shot_wall*.wav")})
    for sound in ("shot", "steps", "voice"):
        names = [f"{sound}_{SPACES[0]}_dry"] + [f"{sound}_{s}" for s in SPACES]
        extra = [f"{sound}_{w}" for w in walls if (TAKES / f"{sound}_{w}.wav").exists()]
        peak = max(np.abs(load(n)[1]).max() for n in names + extra)
        gain = 0.94 / peak
        length = join(names, OUT / "wav" / f"{sound}_places.wav", gain)
        listing.append(f"wav/{sound}_places.wav ({length:.0f} s): dry, open street, between buildings, room, stairwell, roof")
        for where in ("room", "open_street"):
            there = [f"{sound}_wall{k}_from_{where}" for k in range(3)]
            there = [n for n in there if (TAKES / f"{n}.wav").exists()]
            if there:
                length = join(there, OUT / "wav" / f"{sound}_walls_{where}.wav", gain)
                said = ", ".join(("clear line", "one wall", "two or more walls")[int(n.split("wall")[1][0])] for n in there)
                listing.append(f"wav/{sound}_walls_{where}.wav ({length:.0f} s): source in the {where.replace('_', ' ')}: {said}")
    return listing


def muffle_plot():
    walls = [f"shot_wall{k}_from_room" for k in range(3)]
    walls = [n for n in walls if (TAKES / f"{n}.wav").exists()]
    if not walls:
        return
    fig, ax = plt.subplots(figsize=(9.6, 3.8))
    for name, colour in zip(walls, ("#2a78d6", "#eb6834", "#1baf7a")):
        rate, data = load(name)
        mono = data.mean(axis=1)
        mono = mono[onset(data):][:rate]
        power = np.abs(np.fft.rfft(mono, rate)) ** 2
        f = np.fft.rfftfreq(rate, 1 / rate)
        edges = np.geomspace(60, 16000, 48)
        db = [10 * np.log10(power[(f >= a) & (f < b)].mean() + 1e-12) for a, b in zip(edges[:-1], edges[1:])]
        k = int(name.split("wall")[1][0])
        ax.plot(np.sqrt(edges[:-1] * edges[1:]), db, color=colour, linewidth=2,
                label=("clear line", "one wall between", "two or more walls")[k])
    ax.set_xscale("log")
    ax.set_xticks([100, 300, 1000, 3000, 10000], ["100 Hz", "300 Hz", "1 kHz", "3 kHz", "10 kHz"])
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_ylabel("level, dB")
    ax.set_title("A gunshot in the room, heard through walls", loc="left", fontsize=12)
    ax.legend(frameon=False, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(OUT / "walls.png", dpi=100)
    plt.close(fig)


OUT.mkdir(parents=True, exist_ok=True)
numbers = tails_plot()
decay_plot()
map_plot()
muffle_plot()
listing = wavs()
measured = ["| place | RT60 | tail against the direct sound |", "|---|---|---|"]
measured += [f"| {NAMES[s]} | {n['rt60_s']} s | {n['tail_to_direct_db']} dB |" for s, n in numbers.items()]
(OUT / "measured.md").write_text("\n".join(measured + [""] + listing + ["", (TAKES / "report.txt").read_text()]))
print((OUT / "measured.md").read_text())
