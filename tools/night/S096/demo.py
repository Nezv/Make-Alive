"""S096 listening files and plots, from library/gated/S096/wav:

    python -I tools/night/S096/demo.py

demo/<gun>.wav   draw, aim, shots at the gun's rate with the cases landing, dry clicks, the empty reload at the
                 game's timings (the SPAS-12 shell by shell), selector, holster
demo/guns_compared.wav, demo/casings_and_impacts.wav
guns.png         each gun's shot (wave and spectrum) beside its demo on a time line
sounds.png       every casing and impact
"""
import pathlib

import matplotlib
import numpy as np
import soundfile as sf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "library" / "gated" / "S096"
WAV = OUT / "wav"
DEMO = OUT / "demo"
SR = 48000

# id: (label, seconds between shots, reload seconds, case) as in game/guns/weapons.gd
GUNS = {
    "p19": ("P19", 0.14, 1.4, "pistol"), "p90": ("P90", 0.067, 2.2, "pistol"),
    "type95": ("Type 95", 0.092, 2.4, "rifle"), "ak47": ("AK47", 0.1, 2.5, "rifle"),
    "asval": ("AS Val", 0.067, 2.2, "rifle"), "usas12": ("USAS-12", 0.24, 3.0, "shell"),
    "spas12": ("SPAS-12", 0.75, 0.5, "shell"), "t5000": ("Orsis T-5000", 1.3, 3.2, "heavy"),
    "dragunov": ("Dragunov", 0.38, 2.8, "heavy"),
}
AUTO = ["p90", "type95", "ak47", "asval", "usas12"]


def read(folder, name, n=0):
    files = sorted((WAV / folder).glob(f"{name}_?.wav"))
    if not files:
        raise SystemExit(f"no sound {folder}/{name}")
    x, sr = sf.read(files[n % len(files)])
    assert sr == SR
    return x


def timeline(gun):
    """[(seconds, name, sound, gain)] for one gun's demo, as the plugin would time it."""
    _label, interval, reload_time, case = GUNS[gun]
    out, t = [], 0.1
    counts = {}

    def add(at, name, folder=gun, key=None, gain=1.0):
        key = key or f"{gun}_{name}"
        counts[key] = counts.get(key, -1) + 1
        out.append((at, name, read(folder, key, counts[key]), gain))

    def cycle(at):
        a, b = 0.18, interval - 0.12
        if gun == "spas12":
            add(at + a + 0.25 * (b - a), "pump_back")
            add(at + a + 0.65 * (b - a), "pump_fwd")
        if gun == "t5000":
            for share, name in [(0.0, "bolt_up"), (0.3, "bolt_back"), (0.6, "bolt_fwd")]:
                add(at + a + share * (b - a), name)
            add(at + b - 0.05, "bolt_down")

    add(t, "draw")
    t += 0.75
    add(t, "aim_in")
    t += 0.55
    count, gap = (8, interval) if gun in AUTO else {"p19": (5, 0.24), "dragunov": (3, 0.55),
                                                    "spas12": (3, 0.95), "t5000": (2, 1.6)}[gun]
    for k in range(count):
        add(t, "shot")
        add(t + 0.5 + (0.45 if gun in ("spas12", "t5000") else 0.0) + 0.013 * (k % 3), "case", "casings",
            f"case_{case}_concrete", 0.9)
        cycle(t)
        t += gap
    t += 1.1
    for _ in range(2):
        add(t, "dry")
        t += 0.35
    t += 0.25
    if gun == "spas12":
        for k in range(5):
            add(t + 0.2 + k * reload_time, "shell_in")
        t += 0.2 + 5 * reload_time + 0.1
        add(t, "pump_back")
        add(t + 0.15, "pump_fwd")
        t += 0.8
    else:
        moves = [(0.05, "mag_release"), (0.13, "mag_out"), (0.5, "mag_in"), (0.62, "mag_slap")]
        moves.append((0.86, "bolt_rack"))
        for share, name in moves:
            add(t + share * reload_time, name)
        add(t + 0.13 * reload_time + 0.5, "magdrop", "casings", "magdrop_concrete", 0.9)
        t += reload_time + 0.35
    if gun not in ("p19", "spas12", "t5000", "dragunov"):
        add(t, "selector")
        t += 0.45
    add(t, "aim_out")
    t += 0.4
    add(t, "holster")
    return out


def render(events, tail=0.4):
    end = max(at + len(x) / SR for at, _n, x, _g in events) + tail
    buf = np.zeros(int(end * SR))
    for at, _name, x, gain in events:
        i = int(at * SR)
        buf[i:i + len(x)] += x * gain
    top = np.abs(buf).max()
    return buf * min(1.0, 0.98 / max(top, 1e-9))


def sequence(parts, gap=0.35):
    out = []
    for x in parts:
        out += [x, np.zeros(int(gap * SR))]
    return np.concatenate(out)


def main():
    DEMO.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(len(GUNS), 3, figsize=(9.6, 15.0), gridspec_kw={"width_ratios": [1, 1, 2.6]})
    for row, (gun, (label, *_)) in enumerate(GUNS.items()):
        events = timeline(gun)
        demo = render(events)
        sf.write(DEMO / f"{gun}.wav", demo, SR, subtype="PCM_16")
        shot = read(gun, f"{gun}_shot")
        a, b, c = axes[row]
        t = np.arange(len(shot)) / SR
        a.plot(t, shot, lw=0.4, color="#333")
        a.set_ylim(-1, 1)
        a.set_xlim(0, 1.9)
        a.set_title(f"{label}: one shot", fontsize=8, loc="left")
        b.specgram(shot + 1e-9, NFFT=512, Fs=SR, noverlap=384, cmap="magma", vmin=-120, vmax=-30)
        b.set_ylim(0, 12000)
        b.set_xlim(0, 1.0)
        b.set_yticks([0, 5000, 10000], ["0", "5k", "10k"])
        b.set_title("its spectrum", fontsize=8, loc="left")
        t = np.arange(len(demo)) / SR
        c.plot(t, demo, lw=0.3, color="#2a5a8a")
        c.set_ylim(-1, 1.9)
        c.set_xlim(0, t[-1])
        c.set_title(f"demo/{gun}.wav", fontsize=8, loc="left")
        seen = None
        level = 0
        for at, name, _x, _g in sorted(events, key=lambda e: e[0]):
            if name in ("case", "aim_in", "aim_out") or name == seen:
                continue
            seen = name
            level = (level + 1) % 3
            c.axvline(at, color="#c66", lw=0.4, ymax=0.66)
            c.text(at, 1.05 + 0.27 * level, name, fontsize=4.6, rotation=0, color="#833")
        for ax in (a, b, c):
            ax.tick_params(labelsize=6)
        a.set_yticks([])
        c.set_yticks([])
    fig.tight_layout(h_pad=0.4, w_pad=0.5)
    fig.savefig(OUT / "guns.png", dpi=100)
    plt.close(fig)

    compared = [read(g, f"{g}_shot") for g in GUNS]
    compared += [np.zeros(SR)] + [read(g, f"{g}_far") for g in GUNS]
    compared += [np.zeros(SR)] + [read(g, f"{g}_sup") for g in GUNS if g != "asval"]
    sf.write(DEMO / "guns_compared.wav", sequence(compared, 0.25), SR, subtype="PCM_16")

    rows = [("case", k, g) for k in ("pistol", "rifle", "heavy", "shell") for g in ("concrete", "metal", "wood", "dirt")]
    rows += [("magdrop", None, g) for g in ("concrete", "metal", "wood", "dirt")]
    rows += [("impact", None, s) for s in ("concrete", "metal", "wood", "glass", "dirt", "water")]
    fig, axes = plt.subplots(7, 4, figsize=(9.6, 9.8))
    parts = []
    for ax, (kind, case, ground) in zip(axes.flat, rows):
        folder = "impacts" if kind == "impact" else "casings"
        name = f"case_{case}_{ground}" if kind == "case" else f"{kind}_{ground}"
        x = read(folder, name)
        parts.append(x)
        ax.specgram(np.pad(x, (0, max(0, int(0.8 * SR) - len(x)))) + 1e-9, NFFT=512, Fs=SR, noverlap=384,
                    cmap="magma", vmin=-125, vmax=-35)
        ax.set_xlim(0, 0.8)
        ax.set_ylim(0, 16000)
        ax.set_yticks([])
        ax.tick_params(labelsize=6)
        ax.set_title(name, fontsize=7, loc="left")
    for ax in axes.flat[len(rows):]:
        ax.axis("off")
    fig.tight_layout(h_pad=0.3, w_pad=0.4)
    fig.savefig(OUT / "sounds.png", dpi=100)
    plt.close(fig)
    sf.write(DEMO / "casings_and_impacts.wav", sequence(parts, 0.3), SR, subtype="PCM_16")
    print("demos and plots in", OUT)


if __name__ == "__main__":
    main()
