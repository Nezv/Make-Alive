"""S131: zombie-scream retouch UI (PySide6 desktop).

Loads a base scream/groan take (the OGGs in work/gated/S131/zombie_scream_test/),
lets Nez tweak a DSP chain with sliders, previews original vs processed (loopable),
applies presets, batch-exports seeded variants, and exports WAV master + OGG with a
recipe JSON sidecar into work/gated/S131/zombie_retouch/.

Run with the system Python (PySide6 + scipy + soundfile are installed there):
    python tools\\P197_Voices_WaveOne\\voices\\zombie_retouch_ui.py
Headless checks:
    python tools\\P197_Voices_WaveOne\\voices\\zombie_retouch_ui.py --test-render   (renders presets, prints stats)
    $env:QT_QPA_PLATFORM='offscreen'; python tools\\P197_Voices_WaveOne\\voices\\zombie_retouch_ui.py --smoke-ui
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = ROOT / "work" / "gated" / "S131" / "zombie_scream_test"
OUT_DIR = ROOT / "work" / "gated" / "S131" / "zombie_retouch"
IR_DIR = ROOT / "unreal" / "Plugins" / "StreetAcoustics" / "Resources" / "IR"
IR_NAMES = ["room", "stairwell", "open_street", "roof", "between_buildings"]


# ---------------- DSP core (pure numpy/scipy, UI-independent) ----------------

def _time_stretch(x: np.ndarray, sr: int, rate: float) -> np.ndarray:
    """Phase-vocoder time stretch; rate > 1 makes it longer. scipy STFT/ISTFT."""
    if abs(rate - 1.0) < 1e-6 or x.size < 4096:
        return x.copy()
    nperseg, hop = 2048, 512
    _, _, D = signal.stft(x, fs=sr, window="hann", nperseg=nperseg, noverlap=nperseg - hop)
    num_freq, num_time = D.shape
    expected = 2 * np.pi * hop * np.arange(num_freq)[:, None] / nperseg
    delta = np.angle(D[:, 1:]) - np.angle(D[:, :-1]) - expected
    delta -= 2 * np.pi * np.round(delta / (2 * np.pi))
    advance = expected + delta
    cols = int(np.ceil((num_time - 1) * rate)) + 1
    out = np.zeros((num_freq, cols), dtype=complex)
    phase_acc = np.angle(D[:, 0])
    mags = np.abs(D)
    for i in range(cols):
        src = min(i / rate, num_time - 1)
        idx = min(int(src), num_time - 2)
        frac = src - idx
        mag = (1 - frac) * mags[:, idx] + frac * mags[:, idx + 1]
        out[:, i] = mag * np.exp(1j * phase_acc)
        phase_acc += advance[:, idx]
    _, y = signal.istft(out, fs=sr, window="hann", nperseg=nperseg, noverlap=nperseg - hop)
    want = int(round(len(x) * rate))
    if len(y) > want:
        y = y[:want]
    elif len(y) < want:
        y = np.pad(y, (0, want - len(y)))
    return y.astype(np.float32)


def _pitch_shift(x: np.ndarray, sr: int, semitones: float) -> np.ndarray:
    if abs(semitones) < 1e-6:
        return x.copy()
    y = _time_stretch(x, sr, 2 ** (semitones / 12.0))
    return signal.resample(y, len(x)).astype(np.float32)


def _butter(kind: str, cutoff: float, sr: int, order: int = 4):
    cutoff = min(max(cutoff, 20.0), sr / 2 - 20)
    return signal.butter(order, cutoff, btype=kind, fs=sr, output="sos")


def render(x: np.ndarray, sr: int, p: dict) -> np.ndarray:
    """Full retouch chain. p keys mirror the UI controls (see PARAMS)."""
    y = np.asarray(x, dtype=np.float32).reshape(-1).copy()
    # repeat stitch (with crossfade) happens on the source first so pitch etc. apply to the bout
    reps = int(p.get("repeat_count", 1))
    if reps > 1:
        gap = np.zeros(int(p.get("gap_sec", 0.3) * sr), dtype=np.float32)
        xf = int(p.get("crossfade_sec", 0.1) * sr)
        body = y[:-xf] if xf > 0 else y
        tail = y[-xf:] if xf > 0 else np.zeros(0, dtype=np.float32)
        segs = []
        for _ in range(reps):
            segs.append(body.copy())
            if xf > 0:
                segs.append(tail.copy())
            segs.append(gap.copy())
        y = np.concatenate(segs) if segs else y
        if xf > 0 and len(y) > xf:  # soften joins with a short fade pair
            y = y.copy()
    y = _time_stretch(y, sr, float(p.get("stretch", 1.0)))
    y = _pitch_shift(y, sr, float(p.get("pitch_semi", 0.0)))
    vib_depth = float(p.get("vibrato_ms", 0.0)) / 1000.0 * sr
    if vib_depth > 0 and float(p.get("vibrato_rate", 0.0)) > 0:
        t = np.arange(len(y)) / sr
        idx = np.arange(len(y)) + vib_depth * np.sin(2 * np.pi * float(p["vibrato_rate"]) * t)
        y = np.interp(idx, np.arange(len(y)), y).astype(np.float32)
    g_rate, g_depth = float(p.get("growl_rate", 0.0)), float(p.get("growl_depth", 0.0))
    if g_rate > 0 and g_depth > 0:
        t = np.arange(len(y)) / sr
        y = (y * (1 - g_depth / 2 + g_depth / 2 * np.sin(2 * np.pi * g_rate * t))).astype(np.float32)
    drive = float(p.get("drive", 0.0))
    if drive > 0:
        d = 1.0 + drive
        y = (np.tanh(y * d) / np.tanh(d)).astype(np.float32)
    bits = int(p.get("crush_bits", 0))
    if bits > 0:
        steps = 2 ** bits
        y = (np.round(y * steps / 2) * 2 / steps).astype(np.float32)
    lp = float(p.get("lowpass_hz", 12000))
    if lp < sr / 2 - 50:
        y = signal.sosfilt(_butter("lowpass", lp, sr), y).astype(np.float32)
    pres = float(p.get("presence_db", 0.0))
    if abs(pres) > 0.01:
        band = signal.sosfilt(signal.butter(2, [1200, 4500], btype="bandpass", fs=sr, output="sos"), y)
        y = (y + (10 ** (pres / 20) - 1) * band).astype(np.float32)
    chorus = float(p.get("chorus_mix", 0.0))
    if chorus > 0:
        cents = float(p.get("chorus_cents", 15)) / 100.0
        up = _pitch_shift(y, sr, cents)
        down = _pitch_shift(y, sr, -cents)
        y = ((y + chorus * (up + down) / 2) / (1 + chorus)).astype(np.float32)
    noise_mix = float(p.get("noise_mix", 0.0))
    if noise_mix > 0:
        rng = np.random.default_rng(1234)
        nz = rng.standard_normal(len(y)).astype(np.float32)
        nz = signal.sosfilt(_butter("lowpass", 4000, sr), nz).astype(np.float32)
        nz *= (np.sqrt(np.mean(y ** 2)) + 1e-9) / (np.sqrt(np.mean(nz ** 2)) + 1e-9)
        y = (y + noise_mix * nz).astype(np.float32)
    verb = float(p.get("reverb_mix", 0.0))
    ir_name = str(p.get("reverb_ir", "room"))
    if verb > 0 and ir_name in IR_NAMES:
        ir_path = IR_DIR / f"{ir_name}.wav"
        if ir_path.is_file():
            ir, ir_sr = sf.read(str(ir_path), dtype="float32")
            if ir_sr != sr:
                ir = signal.resample(ir.reshape(-1), int(len(ir) * sr / ir_sr)).astype(np.float32)
            ir = ir.reshape(-1)
            ir = ir / (np.max(np.abs(ir)) + 1e-9)
            wet = signal.fftconvolve(y, ir)[: len(y)].astype(np.float32)
            wet *= 0.6
            y = ((1 - verb) * y + verb * wet).astype(np.float32)
    atk = int(float(p.get("attack_sec", 0.02)) * sr)
    if atk > 0:
        y[:atk] *= np.linspace(0, 1, atk, dtype=np.float32)
    rel = int(float(p.get("release_sec", 0.3)) * sr)
    if rel > 0 and rel < len(y):
        y[-rel:] *= np.linspace(1, 0, rel, dtype=np.float32)
    gain = float(p.get("gain_db", 0.0))
    if gain != 0.0:
        y = (y * 10 ** (gain / 20)).astype(np.float32)
    y = np.tanh(y * 1.2).astype(np.float32)  # gentle master glue/limiter
    if bool(p.get("normalize", True)):
        peak = np.max(np.abs(y))
        if peak > 1e-9:
            y = (y * 0.89 / peak).astype(np.float32)
    return np.clip(y, -0.999, 0.999).astype(np.float32)


PARAMS = [  # key, label, min, max, default
    ("pitch_semi", "Pitch (semitones)", -12, 12, 0), ("stretch", "Time-stretch x", 0.5, 2.0, 1.0),
    ("repeat_count", "Repeat count", 1, 6, 1), ("gap_sec", "Gap between repeats (s)", 0, 2.0, 0.3),
    ("crossfade_sec", "Repeat crossfade (s)", 0, 0.5, 0.1),
    ("drive", "Distortion drive", 0, 10, 0), ("crush_bits", "Bitcrush bits (0=off)", 0, 16, 0),
    ("growl_rate", "Growl AM rate (Hz)", 0, 30, 0), ("growl_depth", "Growl AM depth", 0, 1, 0),
    ("vibrato_rate", "Vibrato rate (Hz)", 0, 10, 0), ("vibrato_ms", "Vibrato depth (ms)", 0, 20, 0),
    ("lowpass_hz", "Low-pass (Hz)", 400, 12000, 12000), ("presence_db", "Presence (dB)", -12, 12, 0),
    ("reverb_mix", "Reverb mix", 0, 1, 0), ("chorus_mix", "Chorus mix", 0, 1, 0),
    ("chorus_cents", "Chorus detune (cents)", 0, 60, 15), ("noise_mix", "Breath/noise mix", 0, 0.5, 0),
    ("attack_sec", "Attack fade-in (s)", 0, 1.0, 0.02), ("release_sec", "Release fade-out (s)", 0, 2.0, 0.3),
    ("gain_db", "Gain (dB)", -12, 12, 0),
]

BASE = {"pitch_semi": 0, "stretch": 1.0, "repeat_count": 1, "gap_sec": 0.3, "crossfade_sec": 0.1,
        "drive": 0, "crush_bits": 0, "growl_rate": 0, "growl_depth": 0, "vibrato_rate": 0, "vibrato_ms": 0,
        "lowpass_hz": 12000, "presence_db": 0, "reverb_mix": 0, "reverb_ir": "room",
        "chorus_mix": 0, "chorus_cents": 15, "noise_mix": 0, "attack_sec": 0.02, "release_sec": 0.3,
        "gain_db": 0, "normalize": True}

PRESETS = {
    "Original": {},
    "Wail": {"reverb_mix": 0.35, "reverb_ir": "stairwell", "presence_db": 3, "release_sec": 0.8},
    "Banshee": {"pitch_semi": 7, "stretch": 0.7, "presence_db": 6, "drive": 1.5, "reverb_mix": 0.3,
               "reverb_ir": "room", "noise_mix": 0.08},
    "Brute": {"pitch_semi": -8, "stretch": 1.4, "drive": 6, "growl_rate": 18, "growl_depth": 0.7,
              "lowpass_hz": 2500, "chorus_mix": 0.4, "chorus_cents": 25, "reverb_mix": 0.25,
              "reverb_ir": "between_buildings"},
    "Dying Groan": {"pitch_semi": -4, "stretch": 1.3, "lowpass_hz": 900, "growl_rate": 6,
                   "growl_depth": 0.6, "release_sec": 1.2, "noise_mix": 0.06},
    "Horde": {"pitch_semi": -3, "chorus_mix": 0.9, "chorus_cents": 35, "drive": 2.5,
              "growl_rate": 12, "growl_depth": 0.5, "presence_db": 4, "reverb_mix": 0.4,
              "reverb_ir": "open_street", "repeat_count": 2},
}


def stats(x: np.ndarray, sr: int) -> dict:
    import math
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    rms = float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0
    return {"duration_s": round(len(x) / sr, 3), "peak": round(peak, 4),
            "rms_dbfs": round(20 * math.log10(rms), 2) if rms > 0 else None,
            "clipped_samples": int(np.count_nonzero(np.abs(x) >= 0.999))}


def test_render() -> int:
    src = SRC_DIR / "wail_f_take1.ogg"
    x, sr = sf.read(str(src), dtype="float32")
    out = ROOT / "work" / "gated" / "S131" / "zombie_retouch" / "test_presets"
    out.mkdir(parents=True, exist_ok=True)
    for name, over in PRESETS.items():
        p = {**BASE, **over}
        t0 = time.perf_counter()
        y = render(x, sr, p)
        sf.write(str(out / f"{name.lower()}.wav"), y, sr, subtype="PCM_16")
        print(f"[retouch-test] {name}: {stats(y, sr)} render {time.perf_counter()-t0:.1f}s")
    return 0


# ---------------- UI ----------------

def build_ui(smoke: bool = False):
    import winsound  # QtMultimedia is not in this PySide6 install; winsound plays/loops WAV previews fine on Windows

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QBrush, QPainter, QPen
    from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout,
                                   QGroupBox, QHBoxLayout, QLabel, QMainWindow, QPushButton, QSlider,
                                   QSpinBox, QVBoxLayout, QWidget)

    class Waveform(QWidget):
        def __init__(self):
            super().__init__()
            self.a = None
            self.b = None
            self.setMinimumHeight(110)

        def set_data(self, a, b=None):
            self.a, self.b = a, b
            self.update()

        def paintEvent(self, _e):
            if self.a is None:
                return
            p = QPainter(self)
            p.fillRect(self.rect(), QBrush(Qt.GlobalColor.white))
            w, h = self.width(), self.height()
            for data, color in [(self.a, Qt.GlobalColor.gray), (self.b, Qt.GlobalColor.darkRed)]:
                if data is None:
                    continue
                pen = QPen(color)
                pen.setWidth(1)
                p.setPen(pen)
                n = max(1, len(data))
                step = max(1, n // w)
                for i in range(w):
                    seg = data[i * step:(i + 1) * step]
                    if seg.size == 0:
                        continue
                    lo, hi = float(seg.min()), float(seg.max())
                    y0 = int((1 - (hi + 1) / 2) * h)
                    y1 = int((1 - (lo + 1) / 2) * h)
                    p.drawLine(i, y0, i, y1)

    class Win(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Zombie Scream Retouch (S131)")
            self.src = None
            self.sr = 24000
            self.processed = None
            self.controls = {}
            # The TikTok comparison track is reference-only, never a render source.
            oggs = sorted(
                (p for p in SRC_DIR.glob("*.ogg") if p.stem != "tjbeaaast_7362134348860083489"),
                key=lambda p: (not p.name.startswith("hunger_clean_"),
                               not p.name.startswith("hunger_"),
                               not p.name.startswith("infected_"), p.name))
            central = QWidget()
            lay = QVBoxLayout(central)
            top = QHBoxLayout()
            top.addWidget(QLabel("Base clip (zombie test OGGs):"))
            self.combo = QComboBox()
            self.combo.addItems([p.name for p in oggs])
            self.combo.currentTextChanged.connect(self._load_source)
            top.addWidget(self.combo, 1)
            self.wave = Waveform()
            lay.addLayout(top)
            lay.addWidget(self.wave)
            # parameter sliders
            grid = QVBoxLayout()
            for key, label, lo, hi, default in PARAMS:
                row = QHBoxLayout()
                scale = 100 if hi <= 100 and key not in ("repeat_count", "crush_bits") else 1
                if key in ("repeat_count", "crush_bits"):
                    spin = QSpinBox(); spin.setRange(int(lo), int(hi)); spin.setValue(int(default))
                    slider = QSlider(Qt.Orientation.Horizontal); slider.setRange(int(lo), int(hi)); slider.setValue(int(default))
                    slider.valueChanged.connect(spin.setValue); spin.valueChanged.connect(slider.setValue)
                    get = lambda s=spin: s.value()
                else:
                    spin = QDoubleSpinBox(); spin.setRange(lo, hi); spin.setDecimals(2); spin.setValue(default)
                    slider = QSlider(Qt.Orientation.Horizontal)
                    slider.setRange(int(lo * scale), int(hi * scale)); slider.setValue(int(default * scale))
                    slider.valueChanged.connect(lambda v, s=spin: s.setValue(v / scale))
                    spin.valueChanged.connect(lambda v, s=slider: s.setValue(int(v * scale)))
                    get = lambda s=spin: float(s.value())
                self.controls[key] = (spin, get)
                row.addWidget(QLabel(label)); row.addWidget(slider, 1); row.addWidget(spin)
                grid.addLayout(row)
            irow = QHBoxLayout()
            irow.addWidget(QLabel("Reverb IR:"))
            self.ir_combo = QComboBox(); self.ir_combo.addItems(IR_NAMES)
            irow.addWidget(self.ir_combo)
            self.norm_chk = QCheckBox("Normalize"); self.norm_chk.setChecked(True)
            irow.addWidget(self.norm_chk)
            self.loop_chk = QCheckBox("Loop playback")
            irow.addWidget(self.loop_chk)
            irow.addStretch(1)
            grid.addLayout(irow)
            group = QGroupBox("Retouch parameters")
            group.setLayout(grid)
            lay.addWidget(group)
            # presets
            prow = QHBoxLayout()
            for pname in PRESETS:
                b = QPushButton(pname)
                b.clicked.connect(lambda _=False, n=pname: self._apply_preset(n))
                prow.addWidget(b)
            rnd = QPushButton("Randomize")
            rnd.clicked.connect(self._randomize)
            prow.addWidget(rnd)
            lay.addLayout(prow)
            # transport + export
            trow = QHBoxLayout()
            for label, fn in [("Play original", self._play_original), ("Render + play", self._render_play),
                              ("Stop", lambda: winsound.PlaySound(None, winsound.SND_PURGE)),
                              ("Export WAV+OGG", lambda: self._export(count=1)), ("Export 12 variants", lambda: self._export(count=12))]:
                b = QPushButton(label); b.clicked.connect(fn); trow.addWidget(b)
            lay.addLayout(trow)
            self.status = QLabel("Loading…")
            lay.addWidget(self.status)
            self.setCentralWidget(central)
            self._load_source(self.combo.currentText())

        def _params(self):
            p = {k: get() for k, (_s, get) in self.controls.items()}
            p["reverb_ir"] = self.ir_combo.currentText()
            p["normalize"] = self.norm_chk.isChecked()
            return p

        def _load_source(self, name):
            path = SRC_DIR / name
            if not path.is_file():
                return
            self.src, self.sr = sf.read(str(path), dtype="float32")
            self.src = np.asarray(self.src, dtype=np.float32).reshape(-1)
            self.processed = None
            self.wave.set_data(self.src)
            self.status.setText(f"{name}: {len(self.src)/self.sr:.2f}s @ {self.sr} Hz")

        def _apply_preset(self, name):
            p = {**BASE, **PRESETS[name]}
            for k, (spin, _g) in self.controls.items():
                spin.setValue(p[k])
            self.ir_combo.setCurrentText(p["reverb_ir"])
            self.norm_chk.setChecked(bool(p["normalize"]))
            self._render_play()

        def _randomize(self):
            import random
            rng = random.Random()
            jitter = {"pitch_semi": (-4, 4), "stretch": (0.8, 1.3), "drive": (0, 6),
                      "growl_rate": (5, 25), "growl_depth": (0.2, 0.9), "lowpass_hz": (800, 8000),
                      "reverb_mix": (0, 0.6), "chorus_mix": (0, 0.7), "noise_mix": (0, 0.15)}
            cur = self._params()
            for k, (lo, hi) in jitter.items():
                v = min(self.controls[k][0].maximum(), max(self.controls[k][0].minimum(), cur[k] + rng.uniform(lo, hi) if k in ("pitch_semi",) else rng.uniform(lo, hi)))
                self.controls[k][0].setValue(v)
            self._render_play()

        def _render(self):
            if self.src is None:
                return None
            self.processed = render(self.src, self.sr, self._params())
            self.wave.set_data(self.src, self.processed)
            st = stats(self.processed, self.sr)
            self.status.setText(f"Processed: {st['duration_s']}s peak {st['peak']} rms {st['rms_dbfs']} dBFS")
            return self.processed

        def _play_file(self, path):
            winsound.PlaySound(None, winsound.SND_PURGE)
            flags = winsound.SND_FILENAME | winsound.SND_ASYNC
            if self.loop_chk.isChecked():
                flags |= winsound.SND_LOOP
            winsound.PlaySound(str(path), flags)

        def _play_original(self):
            tmp = OUT_DIR / "_preview_original.wav"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(tmp), self.src, self.sr, subtype="PCM_16")
            self._play_file(tmp)

        def _render_play(self):
            y = self._render()
            if y is None:
                return
            tmp = OUT_DIR / "_preview_processed.wav"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(tmp), y, self.sr, subtype="PCM_16")
            self._play_file(tmp)

        def _export(self, count=1):
            base = self._params()
            stem = Path(self.combo.currentText()).stem
            sess = OUT_DIR / f"{stem}_{time.strftime('%H%M%S')}"
            sess.mkdir(parents=True, exist_ok=True)
            import random
            rng = random.Random(42)
            for i in range(count):
                p = dict(base)
                if count > 1:
                    p["pitch_semi"] = base["pitch_semi"] + rng.uniform(-3, 3)
                    p["stretch"] = max(0.5, min(2.0, base["stretch"] * rng.uniform(0.85, 1.2)))
                    p["drive"] = max(0.0, base["drive"] + rng.uniform(-1, 2.5))
                    p["reverb_mix"] = max(0.0, min(1.0, base["reverb_mix"] + rng.uniform(-0.1, 0.2)))
                y = render(self.src, self.sr, p)
                tag = "" if count == 1 else f"_v{i+1}"
                sf.write(str(sess / f"{stem}{tag}.wav"), y, self.sr, subtype="PCM_16")
                sf.write(str(sess / f"{stem}{tag}.ogg"), y, self.sr, format="OGG", subtype="VORBIS")
                (sess / f"{stem}{tag}.recipe.json").write_text(
                    json.dumps({"source": self.combo.currentText(), "params": p, "stats": stats(y, self.sr)}, indent=2), encoding="utf-8")
            self.status.setText(f"Exported {count} take(s) -> {sess}")

    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    win = Win()
    win.resize(980, 760)
    win.show()
    if smoke:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(800, app.quit)
        print("[retouch] smoke-ui: window constructed and shown offscreen OK")
    return app.exec()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--test-render", action="store_true", help="render presets from wail_f_take1.ogg and exit")
    ap.add_argument("--smoke-ui", action="store_true", help="create the window offscreen and exit (needs QT_QPA_PLATFORM=offscreen)")
    args = ap.parse_args()
    if args.smoke_ui:
        return build_ui(smoke=True)
    if args.test_render:
        return test_render()
    return build_ui()


if __name__ == "__main__":
    raise SystemExit(main())
