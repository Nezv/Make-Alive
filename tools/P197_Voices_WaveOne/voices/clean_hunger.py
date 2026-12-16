"""Clean the original Hunger reel in place in time, writing separate audition files."""
import numpy as np
import soundfile as sf
from scipy import ndimage, signal

from zombie_retouch_ui import SRC_DIR

# Milliseconds alternating voiced bursts and synthetic breaths, including edges.
SCORE = {
    "01_scent": [105,420,130,1480,160],
    "02_scramble": [145,310,80,250,56,650,160],
    "03_lunge": [185,740,160],
    "04_starved": [145,340,110,2260,160],
    "05_snap": [185,380,190,510,160],
    "06_choke": [105,720,70,270,160],
    "07_pursuit": [185,1390,120,460,160],
    "08_frenzy": [105,290,60,330,90,3240,160],
}


def clean(x, score, sr):
    f, _, z = signal.stft(x, sr, nperseg=2048, noverlap=1792)
    power = abs(z)**2
    # Estimate the broadband bed under local resonances. Smooth the attenuation
    # across time and frequency to avoid isolated ringing bins.
    bed = ndimage.median_filter(power, size=(17, 1), mode="reflect")
    strength = np.interp(f, [0,250,900,2200,6000], [.3,.55,1.15,1.85,2.4])
    gain = np.sqrt(power/(power + strength[:,None]*bed + 1e-14))
    gain = ndimage.gaussian_filter(gain, (.85, 2.2))
    shelf = np.interp(f, [0,900,1800,3500,6500,12000], [1,1,.85,.58,.32,.24])
    z *= (.14 + .86*gain)*shelf[:,None]
    y = signal.istft(z, sr, nperseg=2048, noverlap=1792)[1][:len(x)]
    voiced = np.repeat(np.arange(len(score))%2, np.array(score)*48).astype(float)
    y *= .075 + .925*ndimage.uniform_filter1d(voiced, 960)
    return y * min(np.linalg.norm(x)/np.linalg.norm(y), .88/max(abs(y)))


def main():
    root = SRC_DIR.parent
    reel, sr = sf.read(root / "hunger_review.wav")
    assert sr == 48000 and len(reel) == 48*(sum(map(sum,SCORE.values()))+3500)
    offset = 0
    bank, pairs = [], []
    for name, score in SCORE.items():
        x = reel[offset:offset+sum(score)*48]
        offset += len(x)+sr//2
        y = clean(x, score, sr)
        path = SRC_DIR / f"hunger_clean_{name}.ogg"
        with sf.SoundFile(path, "w", sr, 1, subtype="VORBIS", compression_level=.12) as out:
            for j in range(0,len(y),8192):
                out.write(y[j:j+8192])
        decoded, rate = sf.read(path)
        assert rate == sr and len(decoded)==len(x) and max(abs(decoded)) < 1
        hp = signal.butter(4, 3000, fs=sr, btype="highpass", output="sos")
        def high(a):
            return np.linalg.norm(signal.sosfilt(hp,a))
        print(name, round(20*np.log10(high(decoded)/high(x)),1), round(np.corrcoef(x,decoded)[0,1],3))
        bank.extend([decoded, np.zeros(sr//2)])
        if name[:2] in ("02","04","08"):
            pairs.extend([x, np.zeros(sr//4), decoded, np.zeros(sr*3//4)])
    sf.write(root / "hunger_clean.wav", np.concatenate(bank[:-1]), sr)
    sf.write(root / "hunger_AB.wav", np.concatenate(pairs[:-1]), sr)


if __name__ == "__main__":
    main()
