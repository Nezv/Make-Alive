"""S131 curiosity experiment: can Qwen3-TTS VoiceDesign do long zombie screams/groans?

Generates a handful of non-speech vocalisation variants (long sustained screams,
shrieks, groans, growls) with the installed 1.7B VoiceDesign model on cuda:0 fp16,
writing WAV masters + OGG previews and duration/level stats to
library/gated/S131/zombie_scream_test/. No game assets are produced by this test.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VENV_PYTHON = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "qwen3-tts" / ".venv" / "Scripts" / "python.exe"
MODEL = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "qwen3-tts" / "models" / "VoiceDesign"

VARIANTS = [
    {"id": "long_scream_a", "text": "Aaaaahhhhhhh!",
     "instruct": "A zombie screaming in agony, one long sustained agonized scream held for several seconds, raw and tearing, no words"},
    {"id": "long_scream_b", "text": "Aaaaah! Aaaaah! Aaaaaaaahhhh!",
     "instruct": "A wounded zombie shrieking repeatedly in pain, long agonized screams rising and falling, animalistic, no clear words"},
    {"id": "shriek_c", "text": "Eeeee-yahhh!",
     "instruct": "A female zombie shrieking in rage, a piercing long high scream, feral and furious, no words"},
    {"id": "groan_long_d", "text": "Uuuuurrrrggghhh...",
     "instruct": "A zombie groaning for a long time in hunger and pain, deep guttural moaning held for several seconds, no words"},
    {"id": "growl_roar_e", "text": "Raaaaaahhh!",
     "instruct": "A huge zombie roaring in anger, a long deep monstrous bellow, throat tearing, no words"},
    {"id": "wail_f", "text": "Aaaaah... aaaaah...",
     "instruct": "A zombie wailing mournfully in agony, a long sorrowful cry fading out, ghostly and pained, no words"},
]


def _stats(wav, sr):
    import math
    import numpy as np
    x = np.asarray(wav, dtype=np.float32).reshape(-1)
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    rms = float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0
    return {"sample_rate": int(sr), "duration_s": round(x.size / sr, 3) if sr else 0.0,
            "peak": round(peak, 4), "rms_dbfs": round(20 * math.log10(rms), 2) if rms > 0 else None,
            "clipped_samples": int(np.count_nonzero(np.abs(x) >= 0.999))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--takes", type=int, default=2)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    try:
        import qwen_tts  # noqa: F401
    except ImportError:
        if os.environ.get("MA_QWEN_REEXEC") == "1" or not VENV_PYTHON.is_file():
            raise SystemExit("run with the qwen3-tts venv python")
        env = dict(os.environ, MA_QWEN_REEXEC="1")
        return subprocess.run([str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]], env=env).returncode

    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    out_dir = Path(args.out) if args.out else ROOT / "library" / "gated" / "S131" / "zombie_scream_test"
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    model = Qwen3TTSModel.from_pretrained(str(MODEL), device_map="cuda:0", dtype=torch.float16, attn_implementation=None)
    print(f"[zombie] loaded in {time.perf_counter()-t0:.1f}s", flush=True)
    entries = []
    for v in VARIANTS:
        for take in range(1, args.takes + 1):
            stem = f"{v['id']}_take{take}"
            t0 = time.perf_counter()
            torch.cuda.reset_peak_memory_stats()
            wavs, sr = model.generate_voice_design(text=v["text"], language="English",
                                                   instruct=v["instruct"], max_new_tokens=2048)
            gen_s = time.perf_counter() - t0
            wav = np.clip(np.asarray(wavs[0], dtype=np.float32).reshape(-1), -0.999, 0.999)
            sf.write(str(out_dir / f"{stem}.wav"), wav, sr, subtype="PCM_16")
            sf.write(str(out_dir / f"{stem}.ogg"), wav, sr, format="OGG", subtype="VORBIS")
            st = _stats(wav, sr)
            e = {"file": stem, "text": v["text"], "instruct": v["instruct"], "take": take,
                 "gen_s": round(gen_s, 2), **st}
            entries.append(e)
            print(f"[zombie] {stem}: {st['duration_s']}s audio, gen {gen_s:.1f}s, peak {st['peak']}, rms {st['rms_dbfs']} dBFS", flush=True)
    manifest = {"mode": "zombie_scream_test", "model": str(MODEL), "dtype": "float16", "entries": entries}
    (out_dir / "lines_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# Zombie scream test (Qwen3-TTS VoiceDesign, curiosity experiment)", "",
          "| file | text | dur s | peak | RMS dBFS | gen s |", "|---|---|---|---|---|---|"]
    md += [f"| {e['file']} | {e['text']} | {e['duration_s']} | {e['peak']} | {e['rms_dbfs']} | {e['gen_s']} |" for e in entries]
    (out_dir / "lines_manifest.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[zombie] DONE {len(entries)} -> {out_dir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
