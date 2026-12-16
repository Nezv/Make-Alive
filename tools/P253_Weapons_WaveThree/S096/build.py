"""S096: every gun sound, into assets/sounds/weapons/<folder>/<name>_<n>.wav (48 kHz mono 16 bit).

    python -I tools/P253_Weapons_WaveThree/S096/build.py          (fetches the CC0 recordings first if they are not cached)

Shots and handling are cut and layered from CC0 recordings (sources.py); cases and dropped magazines are
mostly synthesised (struck modes). Deterministic: the same sources give the same files.
Needs numpy, scipy, soundfile.
"""
import json
import pathlib
import shutil
import sys
import zlib

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sources  # noqa: E402

ROOT = sources.ROOT
OUT = ROOT / "work" / "gated" / "S096"
WAV = ROOT / "assets" / "sounds" / "weapons"
SR = 48000

manifest = {}  # "folder/name" -> {"files": [...], "sources": [...]}


def rng_for(*key):
    return np.random.default_rng(zlib.crc32("/".join(map(str, key)).encode()))


# --- Loading and working samples ---------------------------------------------------

_cache = {}


def load(key, name):
    """Source `key`'s file whose path ends with `name`, mono, at SR."""
    if (key, name) not in _cache:
        folder = sources.fetch(key)
        found = [p for p in sorted(folder.rglob("*")) if p.is_file() and p.as_posix().endswith("/" + name)
                 and "__MACOSX" not in p.as_posix()]
        if not found:
            raise SystemExit(f"{key}: no file {name}")
        x, rate = sf.read(found[0], always_2d=True)
        x = x.mean(axis=1)
        if rate != SR:
            g = np.gcd(rate, SR)
            x = signal.resample_poly(x, SR // g, rate // g)
        _cache[(key, name)] = x.astype(np.float64)
    return _cache[(key, name)].copy()


def peak(x, level=1.0):
    return x * (level / max(np.abs(x).max(), 1e-9))


def lp(x, hz, order=2):
    return signal.sosfilt(signal.butter(order, hz, "lowpass", fs=SR, output="sos"), x)


def hp(x, hz, order=2):
    return signal.sosfilt(signal.butter(order, hz, "highpass", fs=SR, output="sos"), x)


def bp(x, low, high, order=2):
    return signal.sosfilt(signal.butter(order, [low, high], "bandpass", fs=SR, output="sos"), x)


def fade(x, into=0.001, out=0.02):
    x = x.copy()
    a, b = min(int(into * SR), len(x)), min(int(out * SR), len(x))
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b) ** 2
    return x


def drive(x, amount):
    """Soft saturation: denser and louder with the same peak."""
    return np.tanh(peak(x) * amount) / np.tanh(amount)


def pitch(x, factor):
    """Played back `factor` as fast: lower and longer below 1."""
    return x.copy() if factor == 1.0 else signal.resample(x, max(int(len(x) / factor), 8))


def sized(x, seconds):
    n = int(seconds * SR)
    return np.pad(x, (0, max(n - len(x), 0)))[:n]


def put(buf, x, at=0.0, gain=1.0):
    i = int(at * SR)
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i:i + n] += x[:n] * gain


def mix(seconds, parts):
    """parts: (samples, at seconds, gain); each part is brought to peak 1 first."""
    buf = np.zeros(int(seconds * SR))
    for x, at, gain in parts:
        put(buf, peak(x), at, gain)
    return buf


def decay(x, rate):
    return x * np.exp(-rate * np.arange(len(x)) / SR)


def onset(x, share=0.05, pre=0.002):
    """From just before the sound first reaches `share` of its peak."""
    loud = np.flatnonzero(np.abs(x) > np.abs(x).max() * share)
    return x[max(loud[0] - int(pre * SR), 0):] if len(loud) else x


def cut_tail(x, floor=0.004):
    loud = np.flatnonzero(np.abs(x) > np.abs(x).max() * floor)
    return x[:loud[-1] + 1] if len(loud) else x


def events(x, level=0.1, gap=0.12, least=0.02, longest=0.45):
    """The separate sounds in a recording."""
    env = np.abs(x) > np.abs(x).max() * level
    idx = np.flatnonzero(env)
    out, start, last = [], idx[0], idx[0]
    for j in list(idx[1:]) + [None]:
        if j is None or j - last > gap * SR:
            if last - start >= least * SR:
                a = max(start - int(0.003 * SR), 0)
                end = last + int(0.06 * SR) if j is None else min(last + int(0.06 * SR), j)
                out.append(fade(x[a:min(end, a + int(longest * SR))], 0.001, 0.015))
            if j is not None:
                start = j
        if j is not None:
            last = j
    return out


def save(folder, name, x, level, used, tail=0.015):
    """One more variant of folder/name."""
    entry = manifest.setdefault(f"{folder}/{name}", {"files": [], "sources": []})
    rel = f"{folder}/{name}_{len(entry['files']) + 1}.wav"
    x = hp(x, 28.0)
    x = peak(fade(cut_tail(x), 0.0005, tail), level)
    path = WAV / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, x, SR, subtype="PCM_16")
    entry["files"].append(rel)
    entry["sources"] = sorted(set(entry["sources"]) | set(used))


# --- Synthesis ----------------------------------------------------------------------

def noise(seconds, rng):
    return rng.standard_normal(int(seconds * SR))


def modes(partials, seconds, rng, detune=0.02):
    """A struck thing: [(Hz, loudness, decay per second)] ringing together."""
    t = np.arange(int(seconds * SR)) / SR
    out = np.zeros(len(t))
    for hz, amp, rate in partials:
        f = hz * (1.0 + rng.uniform(-detune, detune))
        if f < SR * 0.45:
            out += amp * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi)) * np.exp(-rate * t)
    return out


def tick(rng, low, high, ms=4.0):
    n = noise(ms / 1000.0 * 3, rng)
    return bp(decay(n, 1000.0 / ms * 2.0), low, min(high, SR * 0.45))


def thump(hz_from, hz_to, seconds, rate):
    """The push of the blast: a low note falling."""
    t = np.arange(int(seconds * SR)) / SR
    hz = hz_to + (hz_from - hz_to) * np.exp(-t * 22.0)
    return np.sin(2 * np.pi * np.cumsum(hz) / SR) * np.exp(-rate * t) * np.clip(t / 0.002, 0, 1)


# --- The guns -------------------------------------------------------------------------
# rec: the recorded gun (Free Firearm Sound Library folder, near take, mid take).
# size: pitch of its working parts (small guns click higher) · weight: how much body thud they have
# ring: how much bare metal rings (stamped receivers) · thump: (Hz from, Hz to, decay, loudness)
GUNS = {
    "p19": dict(dry_after=9.0, name="P19", rec=("Walther PPQ", "X_39P", "X_31P"), seconds=0.6, bass=0.5, hard=2.2,
                size=1.22, weight=0.15, ring=0.10, thump=(190, 75, 30, 0.35), action=0.10),
    "p90": dict(dry_after=9.0, name="P90", rec=("Carl Gustav M45", "G_31P", "G_20P"), seconds=0.5, bass=0.35, hard=2.0, speed=1.10,
                size=1.10, weight=0.10, ring=0.03, thump=(210, 90, 36, 0.25), action=0.16),
    "type95": dict(dry_after=5.0, name="Type 95", rec=("AR-15", "D_32P", "D_24P"), seconds=0.85, bass=0.6, hard=2.4,
                   size=1.00, weight=0.30, ring=0.08, thump=(170, 60, 20, 0.45), action=0.10),
    "ak47": dict(dry_after=4.5, name="AK47", rec=("AK-47", "C_28P", "C_31P"), seconds=0.95, bass=0.8, hard=2.6,
                 size=0.88, weight=0.45, ring=0.22, thump=(150, 52, 17, 0.55), action=0.14),
    "asval": dict(dry_after=9.0, name="AS Val", rec=("Savage 10 .300 Blackout", "T_27P", "T_17P"), seconds=0.42, bass=0.7, hard=1.4,
                  size=0.96, weight=0.35, ring=0.06, thump=(130, 60, 34, 0.4), action=0.45, quiet=True),
    "usas12": dict(dry_after=3.5, name="USAS-12", rec=("Model 12", "K_22P", "K_17P"), seconds=1.2, bass=1.0, hard=2.8,
                   size=0.80, weight=0.65, ring=0.12, thump=(125, 40, 11, 0.8), action=0.14),
    "spas12": dict(dry_after=2.5, name="SPAS-12", rec=("Nova", "O_21P", "O_17P"), seconds=1.35, bass=1.3, hard=3.0, speed=0.93,
                   size=0.84, weight=0.55, ring=0.18, thump=(115, 36, 9, 0.9), action=0.0),
    "t5000": dict(dry_after=0.0, name="Orsis T-5000", rec=("Tikka", "W_29P", "W_24P"), seconds=1.9, bass=0.9, hard=2.8,
                  size=0.80, weight=0.40, ring=0.14, thump=(120, 38, 8, 0.85), action=0.0, roll=True),
    "dragunov": dict(dry_after=3.5, name="Dragunov", rec=("Mosin Nagant", "M_21P", "M_26P"), seconds=1.4, bass=0.8, hard=2.6,
                     size=0.90, weight=0.40, ring=0.18, thump=(135, 45, 13, 0.65), action=0.12),
}
SHELL_FED = ["spas12"]
BOLT = ["t5000"]
NO_SELECTOR = ["p19", "spas12", "t5000", "dragunov"]


def takes(folder, take, seconds):
    """Every shot in a recorded take, from just before its bang."""
    x = load("firearms", f"{folder}/{take}.wav")
    top = np.abs(x).max()
    out, i = [], 0
    while True:
        loud = np.flatnonzero(np.abs(x[i:]) > top * 0.3)
        if len(loud) == 0:
            return out
        at = max(i + loud[0] - int(0.002 * SR), 0)
        out.append(x[at:at + int(seconds * SR)])
        i = at + int(1.2 * SR)


class Parts:
    """The recorded handling sounds, in pools."""

    def __init__(self):
        self.clicks = events(load("clicks", "equipment_clicks3.wav"), 0.1, 0.12, 0.012, 0.3)
        self.reload = events(load("handgun", "reload.wav"), 0.08, 0.15, 0.001, 0.45)
        rack = load("shotgun", "Rack.mp3")
        self.rack = onset(rack, 0.1)
        self.shells = []
        for n in ["4 Shell Reload.mp3", "5 Shell Reload.mp3"]:
            self.shells += events(load("shotgun", n), 0.12, 0.2, 0.15, 0.5)

    def click(self, n):
        return self.clicks[n % len(self.clicks)]

    @staticmethod
    def ken(name):
        return onset(load("kenney", f"OGG/{name}.ogg"), 0.06)


def shaped(x, gun, g, rng, seconds):
    """Give a handling sound the gun's own size, weight and ring."""
    s = g["size"] * rng.uniform(0.96, 1.04)
    y = sized(pitch(x, s), seconds)
    if g.get("quiet"):      # the AS Val's parts: stamped steel in a rubbery, damped body
        y = lp(y, 5200.0)
    y = peak(y)
    if g["weight"]:
        y = y + peak(lp(y, 380.0)) * g["weight"] * 0.7
    if g["ring"]:
        start = np.flatnonzero(np.abs(y) > 0.4)
        at = start[0] / SR if len(start) else 0.0
        ring = modes([(1850 * s, 1.0, 32), (2710 * s, 0.6, 40), (4380 * s, 0.4, 55)], 0.22, rng)
        put(y, peak(ring), at, g["ring"])
    return y


def shots(gun, g):
    folder, near_take, mid_take = g["rec"]
    seconds = g["seconds"]
    near = takes(folder, near_take, seconds)
    mid = takes(folder, mid_take, max(seconds, 1.0))
    parts_used = ["firearms", "clicks"]
    for k in range(3):
        rng = rng_for(gun, "shot", k)
        n, m = near[k % len(near)], mid[k % len(mid)]
        speed = g.get("speed", 1.0) * (1.0 + (k - 1) * 0.012)
        x = sized(peak(n), seconds) * 0.85 + sized(peak(m), seconds) * 0.6      # the crack, and the body
        x = sized(pitch(x, speed), seconds)
        x = hp(x, 55.0)
        x = x + lp(x, 170.0) * g["bass"] * 0.35
        x = x + hp(x, 1800.0) * 1.1                                               # the crack is what carries
        f0, f1, rate, loud = g["thump"]
        put(x, thump(f0, f1, min(seconds, 0.6), rate), 0.0, 0.45 * loud * np.abs(x).max())
        put(x, hp(sized(peak(n), 0.02), 2500.0), 0.0, 0.6 * np.abs(x).max())      # a harder edge
        blast = bp(decay(noise(0.08, rng), 60.0), 900.0, 9000.0)                  # the muzzle blast's hiss
        put(x, peak(blast), 0.0, 0.4 * np.abs(x).max())
        if g.get("roll"):                                                          # the big rifle rolls back
            base = lp(x, 900.0)
            for delay, amount in [(0.24, 0.30), (0.51, 0.19), (0.83, 0.11), (1.17, 0.06)]:
                put(x, base, delay, amount)
        x = drive(x, g["hard"])
        x = x + hp(x, 2200.0) * 0.5
        t = np.arange(len(x)) / len(x)
        x *= np.clip((1.0 - t) / 0.6, 0, 1) ** 1.5
        if not g.get("roll"):    # hold the range's own slap-back down: echoes are the reverberation's job
            x *= np.exp(-g["dry_after"] * np.clip(np.arange(len(x)) / SR - 0.09, 0, None))
        if g["action"]:                                                            # the bolt or slide cycling
            clack = shaped(P.click(4 + k), gun, g, rng, 0.14)
            put(x, hp(clack, 700.0), 0.028 + 0.004 * k, g["action"])
        if g.get("quiet"):                                                         # suppressed as built
            muffled = decay(lp(x, 1400.0, 4), 10.0)
            x = peak(muffled)
            put(x, hp(shaped(P.click(5 + k), gun, g, rng, 0.14), 900.0), 0.022, 0.55)
            put(x, bp(decay(noise(0.12, rng), 38.0), 500.0, 3500.0), 0.0, 0.12)   # gas
            save(gun, f"{gun}_shot", x, 0.62, parts_used)
        else:
            save(gun, f"{gun}_shot", x, 0.97, parts_used)

    for k in range(2):
        rng = rng_for(gun, "far", k)
        body = sized(peak(mid[k % len(mid)]), max(seconds, 0.8))
        body = lp(body + lp(body, 120.0) * g["bass"], 620.0 - 90.0 * k, 4)
        # a short smear of ground reflections; the street's own echo is the reverberation plugin's job
        ir = lp(noise(0.5, rng) * np.exp(-11.0 * np.arange(int(0.5 * SR)) / SR), 700.0)
        ir[:int(0.02 * SR)] = 0
        wet = signal.fftconvolve(drive(body, 1.5), peak(ir))
        out = np.zeros(len(wet))
        put(out, peak(body), 0.0, 0.7)
        out += peak(wet) * 0.55
        save(gun, f"{gun}_far", out, 0.30 if g.get("quiet") else 0.6, ["firearms"], 0.15)

    if gun == "asval":
        return
    for k in range(2):
        rng = rng_for(gun, "sup", k)
        n = sized(peak(near[(k + 1) % len(near)]), 0.35)
        n = decay(lp(hp(n, 90.0), 1500.0, 4), 12.0)
        x = peak(n)
        put(x, bp(decay(noise(0.1, rng), 45.0), 600.0, 4000.0), 0.0, 0.18)
        put(x, thump(120, 60, 0.15, 30), 0.0, 0.3 * g["bass"])
        put(x, hp(shaped(P.click(4 + k), gun, g, rng, 0.14), 900.0), 0.024, 0.28)
        save(gun, f"{gun}_sup", x, 0.5, parts_used)


def handling(gun, g, index):
    """Every part this gun has. `index` shifts which recordings it takes, so no two guns click alike."""
    def one(part, build, level, used, count=2, tail=0.015):
        for k in range(count):
            rng = rng_for(gun, part, k)
            save(gun, f"{gun}_{part}", build(k, rng), level, used, tail)

    def made(x, rng, seconds):
        return shaped(x, gun, g, rng, seconds)

    i = index
    one("dry", lambda k, r: made(onset(P.click(7 + i + 4 * k), 0.2)[:int(0.07 * SR)], r, 0.1), 0.45, ["clicks"])
    cloth = ["cloth1", "cloth2", "cloth3", "cloth4"]
    one("draw", lambda k, r: made(mix(0.5, [(P.ken(cloth[(i + k) % 4]), 0.0, 0.7),
                                            (P.ken(f"beltHandle{1 + k}"), 0.05, 0.5),
                                            (P.click(9 + i + k), 0.22 + 0.01 * i, 0.55)]), r, 0.5),
        0.45, ["kenney", "clicks"], tail=0.06)
    one("holster", lambda k, r: made(mix(0.5, [(P.ken(cloth[(i + k + 2) % 4]), 0.0, 1.0),
                                               (P.ken(f"beltHandle{2 - k}"), 0.1, 0.55),
                                               (P.click(14 + i + k), 0.2, 0.25)]), r, 0.55),
        0.38, ["kenney", "clicks"], tail=0.06)
    one("aim_in", lambda k, r: made(mix(0.2, [(P.ken(cloth[(i + k) % 4])[:int(0.16 * SR)], 0.0, 0.8),
                                              (P.click(18 + i + k)[:int(0.03 * SR)], 0.09, 0.3)]), r, 0.2),
        0.18, ["kenney", "clicks"], tail=0.05)
    one("aim_out", lambda k, r: made(mix(0.2, [(P.ken(cloth[(i + k + 1) % 4])[:int(0.16 * SR)], 0.0, 0.9),
                                               (P.click(23 + i + k)[:int(0.03 * SR)], 0.05, 0.2)]), r, 0.2),
        0.15, ["kenney", "clicks"], tail=0.05)
    if gun not in NO_SELECTOR:
        one("selector", lambda k, r: made(mix(0.14, [(P.click(11 + i + k)[:int(0.05 * SR)], 0.0, 1.0),
                                                     (P.ken("metalClick")[:int(0.05 * SR)], 0.025, 0.4)]), r, 0.14),
            0.4, ["clicks", "kenney"])

    if gun in SHELL_FED:
        for k in range(5):
            r = rng_for(gun, "shell_in", k)
            save(gun, f"{gun}_shell_in", made(P.shells[k % len(P.shells)], r, 0.5), 0.65, ["shotgun"], 0.04)
        split = int(0.17 * SR)
        one("pump_back", lambda k, r: made(mix(0.28, [(P.rack[:split], 0.0, 1.0),
                                                      (P.click(2 + k), 0.09 + 0.01 * k, 0.35)]), r, 0.26),
            0.8, ["shotgun", "clicks"])
        one("pump_fwd", lambda k, r: made(mix(0.32, [(P.rack[split:split + int(0.3 * SR)], 0.0, 1.0),
                                                     (P.click(3 + k), 0.015, 0.3)]), r, 0.3),
            0.85, ["shotgun", "clicks"])
        return

    one("mag_release", lambda k, r: made(P.reload[0] if k == 0 and i % 3 == 0 else P.click(3 + 2 * i + 7 * k), r, 0.16),
        0.4, ["handgun", "clicks"])
    one("mag_out", lambda k, r: made(mix(0.4, [(P.click(8 + i + 4 * k), 0.0, 1.0),
                                               (bp(noise(0.14, r) * np.hanning(int(0.14 * SR)), 900, 4500), 0.025, 0.2),
                                               (P.ken("cloth2"), 0.07, 0.3)]), r, 0.38),
        0.55, ["clicks", "kenney"], tail=0.04)
    one("mag_in", lambda k, r: made(mix(0.35, [(P.click(2 + i + 3 * k), 0.0, 0.55),
                                               (P.reload[1], 0.045, 1.0),
                                               (thump(200, 90, 0.08, 55), 0.045, 0.7 * g["weight"])]), r, 0.34),
        0.75, ["clicks", "handgun"])
    one("mag_slap", lambda k, r: made(mix(0.28, [(lp(P.ken("dropLeather"), 1700.0), 0.0, 0.9),
                                                 (P.reload[1] if k else P.click(10 + i), 0.008, 0.6),
                                                 (thump(170, 80, 0.1, 40), 0.0, 0.5)]), r, 0.28),
        0.65, ["kenney", "handgun", "clicks"])
    if gun in BOLT:
        for part, first, second, level in [("bolt_up", 0, 14, 0.5), ("bolt_back", 6, 16, 0.7),
                                           ("bolt_fwd", 10, 28, 0.75), ("bolt_down", 1, 20, 0.55)]:
            def build(k, r, part=part, first=first, second=second):
                parts = [(P.click(second if k else first), 0.0, 1.0)]
                if part in ("bolt_back", "bolt_fwd"):   # the bolt sliding in its raceway
                    slide = bp(noise(0.09, r) * np.hanning(int(0.09 * SR)), 1200, 6000)
                    parts = [(slide, 0.0, 0.3), (parts[0][0], 0.06, 1.0)]
                return made(mix(0.3, parts), r, 0.28)
            one(part, build, level, ["clicks"])
        # the whole bolt worked at once, for the end of a reload from empty
        one("bolt_rack", lambda k, r: made(mix(0.42, [(P.click(6 + 10 * k), 0.0, 0.9),
                                                      (bp(noise(0.09, r) * np.hanning(int(0.09 * SR)), 1200, 6000), 0.07, 0.25),
                                                      (P.click(10 + 18 * k), 0.17, 1.0),
                                                      (P.click(1 + 19 * k), 0.27, 0.5)]), r, 0.42),
            0.75, ["clicks"], tail=0.03)
        return
    if gun == "p19":      # the slide let go
        one("bolt_rack", lambda k, r: made(mix(0.3, [(P.reload[2], 0.0, 1.0), (P.click(4 + k), 0.0, 0.4)]), r, 0.3),
            0.75, ["handgun", "clicks"])
    else:                 # the charging handle drawn and let fly
        one("bolt_rack", lambda k, r: made(mix(0.42, [
            (P.click(4 + i + k), 0.0, 0.8),
            (bp(noise(0.1, r) * np.hanning(int(0.1 * SR)), 1000, 5000), 0.03, 0.22),
            (P.reload[2], 0.14 + 0.012 * k, 1.0),
            (P.click(5 + i + k), 0.15 + 0.012 * k, 0.45)]), r, 0.42),
            0.8, ["clicks", "handgun"], tail=0.03)


# --- Cases and magazines ---------------------------------------------------------------
# kind: (partials of the case, ring seconds, level, first bounce gap)
CASES = {
    "pistol": ([(3900, 1.0, 38), (5600, 0.7, 50), (8900, 0.5, 70), (12400, 0.25, 90)], 0.16, 0.26, 0.11),
    "rifle": ([(2900, 1.0, 26), (4350, 0.8, 34), (6900, 0.55, 48), (9800, 0.3, 70)], 0.22, 0.34, 0.13),
    "heavy": ([(2050, 1.0, 20), (3180, 0.8, 26), (5100, 0.6, 38), (7600, 0.3, 55)], 0.28, 0.42, 0.15),
    # a plastic hull on a brass base: a hollow knock, little ring
    "shell": ([(690, 1.0, 75), (1150, 0.7, 90), (2400, 0.3, 120), (3600, 0.12, 140)], 0.09, 0.38, 0.14),
}


def hit_ground(ground, strength, r):
    """What the ground adds when something small and hard strikes it."""
    if ground == "concrete":
        return mix(0.06, [(tick(r, 1500, 11000, 3.0), 0.0, 0.5 * strength)])
    if ground == "metal":
        sheet = fade(pitch(small_hit("metal_sheet_04"), 0.8 * r.uniform(0.95, 1.05))[:int(0.25 * SR)], 0.0003, 0.08)
        return mix(0.3, [(sheet, 0.0, 0.7 * strength), (tick(r, 2000, 12000, 2.0), 0.0, 0.4 * strength)])
    if ground == "wood":
        knock = modes([(230, 1.0, 55), (510, 0.7, 70), (940, 0.4, 90)], 0.1, r, 0.08)
        return mix(0.1, [(knock, 0.0, 0.7 * strength), (tick(r, 600, 4000, 4.0), 0.0, 0.3 * strength)])
    return mix(0.1, [(lp(decay(noise(0.09, r), 60.0), 650.0), 0.0, 0.8 * strength)])


# F007: the cases were sums of clean sine partials ("electronic": no noise at all between the partials, a spectrum
# 10^6 times peakier than a recording of a small metal thing struck). They are now made of recorded small metal
# hits (rubberduck's CC0 keys, hammer and metal hits), pitched to the case's size, one different hit for each
# bounce, with the ground's own tick under them. The old partials stay as a very quiet ring, so a case still has
# its note.
HITS = ["keys_01", "keys_04", "keys_05", "metal_hit_01", "metal_hit_02", "metal_hit_04", "metal_hit_05",
        "hammer_01", "hammer_02", "hammer_03", "metal_sheet_04"]
# kind: (pitch of the recorded hits, how long a hit is let ring in seconds, level of the old partials)
CASE_HITS = {"pistol": (1.35, 0.09, 0.10), "rifle": (1.08, 0.11, 0.10), "heavy": (0.86, 0.14, 0.10), "shell": (1.1, 0.10, 0.05)}


def small_hit(name):
    """The first hit of a recording of something small struck, from just before it."""
    x = load("woodmetal", f"{name}.ogg")
    found = events(x, 0.1, 0.12, 0.004, 0.35)
    return peak(found[0] if found else x[:int(0.2 * SR)])


def casings():
    pool = {n: small_hit(n) for n in HITS}
    hull = [small_hit("wood_hammer_01"), small_hit("wood_hammer_02")]
    for kind, (partials, ring, level, gap) in CASES.items():
        pitch_of, ring_of, old = CASE_HITS[kind]
        for ground in ["concrete", "metal", "wood", "dirt"]:
            for k in range(3):
                r = rng_for("case", kind, ground, k)
                x = np.zeros(int(0.9 * SR))
                at, strength, wait = 0.0, 1.0, gap * r.uniform(0.8, 1.2)
                bounces = 1 if ground == "dirt" else int(r.integers(4, 6))
                for b in range(bounces):
                    damp = {"dirt": 0.2, "wood": 0.75, "metal": 1.0, "concrete": 1.0}[ground]
                    name = HITS[int(r.integers(len(HITS)))]
                    hit = pitch(pool[name], pitch_of * r.uniform(0.93, 1.1) * (1.0 + 0.04 * b))
                    hit = fade(hit[:int(ring_of * (1.0 - 0.18 * b) * SR)], 0.0003, 0.03)
                    if kind == "shell":     # a plastic hull on a brass base: a hollow knock with a short ring on it
                        knock = pitch(hull[int(r.integers(len(hull)))], 1.5 * r.uniform(0.95, 1.1))
                        knock = fade(knock[:int(0.07 * SR)], 0.0003, 0.02)
                        hit = knock * 0.9 + sized(hit, 0.07) * 0.3 if len(knock) else hit
                    if ground == "dirt":
                        hit = lp(hit, 2600.0)
                    put(x, peak(hit), at, strength * (0.4 if ground == "dirt" else 0.9))
                    # a trace of the old ring, with a little noise, so each case keeps its own note
                    body = modes([(f * skew, a * r.uniform(0.25, 1.0), d * r.uniform(0.8, 1.6) / damp)
                                  for f, a, d in partials for skew in (1.0, 1.013)], ring, r, 0.012 if b == 0 else 0.03)
                    put(x, peak(body), at, strength * old)
                    put(x, hit_ground(ground, 1.0, r), at, strength * (1.0 if ground == "dirt" else 0.6))
                    if ground != "dirt":
                        put(x, peak(tick(r, 2500, 16000, 1.5)), at, strength * 0.45)
                    at += wait * r.uniform(0.8, 1.25)
                    wait *= r.uniform(0.55, 0.72)
                    strength *= r.uniform(0.45, 0.65)
                if ground != "dirt":     # the last little roll
                    for j in range(5):
                        bit = fade(pitch(pool[HITS[int(r.integers(len(HITS)))]], 1.6 * pitch_of)[:int(0.022 * SR)], 0.0003, 0.008)
                        put(x, peak(bit), at + j * r.uniform(0.012, 0.022), strength * 0.4 * (1 - j / 6))
                save("casings", f"case_{kind}_{ground}", x, level * (0.55 if ground == "dirt" else 1.0), ["woodmetal"], 0.03)

    for ground in ["concrete", "metal", "wood", "dirt"]:
        for k in range(3):
            r = rng_for("magdrop", ground, k)
            x = np.zeros(int(0.8 * SR))
            at, strength = 0.0, 1.0
            for b in range(1 if ground == "dirt" else 3):
                shell = modes([(310, 0.8, 38), (760, 1.0, 45), (1720, 0.6, 55), (3350, 0.35, 70)], 0.14, r, 0.07)
                clack = onset(load("woodmetal", f"metal_hit_0{1 + (k + b) % 5}.ogg"), 0.1)[:int(0.12 * SR)]
                one = mix(0.2, [(shell, 0.0, 0.7), (decay(clack, 25.0), 0.0, 0.35),
                                (thump(160, 70, 0.1, 40), 0.0, 0.8)])
                if ground == "dirt":
                    one = lp(one, 900.0)
                put(x, one, at, strength)
                put(x, hit_ground(ground, 1.0, r), at, strength * 0.8)
                at += r.uniform(0.09, 0.16) * (1.0 - 0.3 * b)
                strength *= r.uniform(0.35, 0.5)
            save("casings", f"magdrop_{ground}", x, 0.62 if ground != "dirt" else 0.4, ["woodmetal"], 0.04)


# --- Bullet impacts -----------------------------------------------------------------------

def impacts():
    def br(name):
        return onset(load("breaking", f"bfh1_{name}.ogg"), 0.08)

    def cc(name):
        return onset(load("cc0sfx", f"{name}.ogg"), 0.08)

    def crack(r, low, high, ms=6.0):
        return tick(r, low, high, ms)

    def debris(x, r, amount, low=700, high=7000, grains=26, spread=0.3):
        for _ in range(grains):
            at = 0.012 + r.exponential(spread / 3.0)
            put(x, tick(r, low, high, r.uniform(0.6, 3.0)), at, amount * r.uniform(0.15, 1.0) * np.exp(-at * 7.0))

    for k in range(4):
        r = rng_for("impact", "concrete", k)
        x = mix(0.6, [(crack(r, 900, 14000), 0.0, 1.0), (decay(br(["hit_01", "hit_03", "hit_05", "hit_07"][k]), 16.0), 0.0, 0.5),
                      (br("rock_hit_01"), 0.004, 0.45), (thump(190, 70, 0.1, 45), 0.0, 0.55)])
        debris(x, r, 0.35)
        if k == 3:       # one in four sings off
            t = np.arange(int(0.45 * SR)) / SR
            hz = 3400.0 * np.exp(-t * 1.7) + 500.0
            whine = np.sin(2 * np.pi * np.cumsum(hz) / SR) * np.exp(-t * 8.0) * (1 + 0.3 * np.sin(2 * np.pi * 38 * t))
            put(x, whine, 0.015, 0.22)
        save("impacts", "impact_concrete", x, 0.75, ["breaking"], 0.08)

        r = rng_for("impact", "metal", k)
        ring = modes([(820 + 130 * k, 0.8, 9), (1930 + 90 * k, 1.0, 12), (3140, 0.6, 16), (4870, 0.4, 22), (7300, 0.2, 30)],
                     0.55, r, 0.05)
        x = mix(0.7, [(crack(r, 1500, 16000, 4.0), 0.0, 0.9), (br(f"metal_hit_0{1 + k}"), 0.0, 0.7), (ring, 0.0, 0.55),
                      (thump(240, 110, 0.07, 60), 0.0, 0.35)])
        save("impacts", "impact_metal", x, 0.72, ["breaking"], 0.12)

        r = rng_for("impact", "wood", k)
        x = mix(0.5, [(crack(r, 500, 9000), 0.0, 0.8), (br(f"wood_hit_0{1 + k % 3}") if k < 3 else onset(load("woodmetal", "wood_hit_04.ogg")), 0.0, 0.8),
                      (modes([(180, 1.0, 40), (420, 0.7, 55), (880, 0.35, 75)], 0.14, r, 0.1), 0.0, 0.5)])
        debris(x, r, 0.3, 400, 4500, 14, 0.2)
        save("impacts", "impact_wood", x, 0.7, ["breaking", "woodmetal"], 0.08)

        r = rng_for("impact", "glass", k)
        x = mix(1.0, [(crack(r, 3000, 18000, 3.0), 0.0, 0.7), (br(f"glass_hit_0{1 + k % 2}"), 0.0, 0.8),
                      (br(f"glass_falling_0{1 + k}"), 0.05, 0.4),
                      (onset(load("glassbreak", "glass_breaking.wav"), 0.1)[:int((0.2 + 0.12 * k) * SR)], 0.002, 0.45)])
        debris(x, r, 0.25, 4000, 15000, 18, 0.4)
        save("impacts", "impact_glass", x, 0.7, ["breaking", "glassbreak"], 0.15)

        r = rng_for("impact", "dirt", k)
        x = mix(0.45, [(lp(crack(r, 200, 3000, 12.0), 2800.0), 0.0, 0.8), (lp(br(f"hit_0{2 + k}"), 1200.0), 0.0, 0.5),
                       (thump(150, 55, 0.12, 35), 0.0, 0.8)])
        debris(x, r, 0.25, 250, 2500, 20, 0.22)
        save("impacts", "impact_dirt", x, 0.55, ["breaking"], 0.08)

        r = rng_for("impact", "water", k)
        splash = pitch(cc(f"splash_0{1 + k % 2}"), [1.25, 1.15, 1.45, 1.35][k])
        x = mix(0.7, [(crack(r, 700, 9000, 9.0), 0.0, 0.6), (splash[:int(0.65 * SR)], 0.004, 0.8),
                      (thump(260, 90, 0.08, 45), 0.0, 0.4)])
        debris(x, r, 0.12, 1500, 8000, 22, 0.45)
        save("impacts", "impact_water", x, 0.6, ["cc0sfx"], 0.15)


P = None


def main():
    global P
    for key in sources.SOURCES:
        sources.fetch(key)
    if WAV.exists():
        shutil.rmtree(WAV)
    P = Parts()
    print(f"recorded parts: {len(P.clicks)} clicks, {len(P.reload)} reload, {len(P.shells)} shells", flush=True)
    for index, (gun, g) in enumerate(GUNS.items()):
        shots(gun, g)
        handling(gun, g, index)
        print("built", gun, flush=True)
    casings()
    impacts()
    used = {k for e in manifest.values() for k in e["sources"]}
    doc = {"sample_rate": SR,
           "sources": {k: {"author": sources.SOURCES[k][1], "licence": "CC0", "page": sources.page(k),
                           "file": sources.SOURCES[k][2]} for k in sorted(used)},
           "sounds": dict(sorted(manifest.items()))}
    (OUT / "sounds.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")
    n = sum(len(e["files"]) for e in manifest.values())
    mb = sum(p.stat().st_size for p in WAV.rglob("*.wav")) / 1e6
    print(f"{n} files under {len(manifest)} names, {mb:.1f} MB -> {WAV}")


if __name__ == "__main__":
    main()
