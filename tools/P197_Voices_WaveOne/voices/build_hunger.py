"""Single-voice infected calls from the project's VoiceDesign recordings."""
import numpy as np
import soundfile as sf
from scipy import ndimage, signal

from zombie_retouch_ui import SRC_DIR

SR = 48000
SOURCES = {
    "roar": "growl_roar_e_take1", "groan": "groan_long_d_take2",
    "bark": "long_scream_b_take2", "cry": "long_scream_a_take2",
    "wail": "wail_f_take2", "snarl": "shriek_c_take1",
}
# Source, start, end, speed, effort. Floats between phrases are rests.
CALLS = {
    "01_scent": [("groan", .67, 1.15, .91, .54), .095, ("roar", .02, 1.61, .59, 1)],
    "02_scramble": [("bark", 1.17, 1.67, .64, .81), .07,
                    ("bark", 1.88, 2.49, .67, 1), .105, ("bark", 2.69, 3.87, .61, .97)],
    "03_lunge": [("roar", 1.93, 2.59, .68, 1)],
    "04_starved": [("roar", 1.9, 3.68, .55, 1)],
    "05_snap": [("bark", .045, .46, .59, .9), .135, ("snarl", .03, .55, .56, 1)],
    "06_choke": [("groan", .65, 1.57, .96, 1), .05, ("groan", 2.77, 3.36, .94, .76)],
    "07_pursuit": [("wail", 0, 1.53, .63, 1), .13, ("wail", 2.47, 3.17, .62, .91)],
    "08_frenzy": [("cry", .18, .57, .55, .7), .08, ("cry", 1.77, 4.06, .53, 1)],
}


def shape_vowels(x, speed, openness):
    """Move the smooth spectral envelope independently of the glottal pulse."""
    f, t, z = signal.stft(x, SR, nperseg=2048, noverlap=1792)
    mag = abs(z)
    envelope = ndimage.gaussian_filter(np.log(mag + mag.max()*1e-4), (6, 2))
    for i, u in enumerate(t / t[-1]):
        # Restore some of the mouth resonance lost when slowing the voice.
        target = np.interp(u, [0,.16,.47,.74,1], [.75,.87,.82,.85,.73])
        ratio = 1 + openness*(target/speed - 1)
        env = envelope[:, i]
        change = np.interp(f/ratio, f, env) - env
        z[:, i] *= np.exp(np.clip(change, -1.1, 1.1)*np.clip((5200-f)/2000, 0, 1))
    return signal.istft(z, SR, nperseg=2048, noverlap=1792)[1][:len(x)]


def phrase(key, start, end, speed, effort):
    raw, sr = sf.read(SRC_DIR / (SOURCES[key]+".ogg"))
    x = raw[round(start*sr):round(end*sr)]
    u = np.linspace(0, 1, round(len(x)*SR/(sr*speed)))
    rate = np.interp(u, [0,.105,.29,.48,.7,.91,1], [.85,1.04,1,.935,1.03,.98,.84])
    pos = np.cumsum(rate)
    y = np.interp(pos*(len(x)-1)/pos[-1], np.arange(len(x)), x)
    y = shape_vowels(y, speed, .36 if key == "groan" else .78)
    y = signal.sosfilt(signal.butter(2, 64, fs=SR, btype="highpass", output="sos"), y)
    # Compress only peaks. Leave quiet consonants and the decay intact.
    power = ndimage.uniform_filter1d(y*y, SR//14)
    norm = np.percentile(power, 83)
    y /= np.sqrt(norm) * np.maximum(1, power/norm)**.32
    attack = min(.032, len(y)/SR*.08)
    release = min(.18, len(y)/SR*.21)
    edge = np.minimum(u/attack, (1-u)/release)*len(y)/SR
    return effort*np.sin(np.minimum(1, edge)*np.pi/2)**2 * .78*np.tanh(.37*y)


def main():
    reel = []
    for name, parts in CALLS.items():
        y = np.concatenate([phrase(*p) if isinstance(p, tuple) else np.zeros(round(p*SR))
                            for p in parts])
        path = SRC_DIR / f"hunger_{name}.ogg"
        with sf.SoundFile(path, "w", SR, 1, subtype="VORBIS", compression_level=.12) as out:
            for j in range(0, len(y), 8192):
                out.write(y[j:j+8192])
        decoded, sr = sf.read(path)
        assert sr == SR and len(decoded) == len(y) and np.max(abs(decoded)) < 1
        print(name, round(len(y)/SR, 2), round(np.max(abs(decoded)), 3))
        reel.extend([decoded, np.zeros(SR//2)])
    sf.write(SRC_DIR.parent / "hunger_v2_review.wav", np.concatenate(reel[:-1]), SR)


if __name__ == "__main__":
    main()
