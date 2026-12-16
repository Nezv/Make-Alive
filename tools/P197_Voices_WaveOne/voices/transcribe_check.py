"""S131 QC: transcribe audition takes with faster-whisper and compare to the scripted text.

Uses the AI models already in the HF cache (Systran/faster-whisper-small.en). Run in an
ephemeral env so the Qwen venv is untouched:

    uv run --with faster-whisper --with soundfile python tools\\P197_Voices_WaveOne\\voices\\transcribe_check.py [audio-dir]

Writes transcript_check.json/.md beside the audio. Similarity is a normalized
difflib ratio; <0.85 is flagged for a re-listen (whisper on CPU, int8).
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXPECTED = "Hey, keep your voice down. We'll head back to the safehouse before dark, reload, and check what we have left."


def norm(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9' ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("audio_dir", nargs="?", default=str(ROOT / "work" / "gated" / "S131" / "audition"))
    ap.add_argument("--model", default="small.en")
    ap.add_argument("--expected", default=EXPECTED)
    ap.add_argument("--manifest", default=None,
                    help="lines_manifest.json: per-file expected text from its entries (overrides --expected)")
    args = ap.parse_args()
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise SystemExit("faster_whisper missing: run via `uv run --with faster-whisper python ...`")

    audio_dir = Path(args.audio_dir)
    expected_by_file = {}
    if args.manifest:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        expected_by_file = {e["file"]: e["text"] for e in manifest["entries"]}
        files = [audio_dir / f"{stem}.wav" for stem in expected_by_file if (audio_dir / f"{stem}.wav").is_file()]
    else:
        files = sorted(audio_dir.glob("*.wav"))
    if not files:
        raise SystemExit(f"no .wav files in {audio_dir}")
    import soundfile as sf  # feed the waveform directly: avoids faster-whisper's PyAV decode path

    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    rows = []
    for path in files:
        wav, _sr = sf.read(str(path), dtype="float32")
        segments, _info = model.transcribe(wav, language="en", vad_filter=True)
        heard = " ".join(s.text.strip() for s in segments).strip()
        expected = expected_by_file.get(path.stem, args.expected)
        ratio = difflib.SequenceMatcher(None, norm(expected), norm(heard)).ratio()
        rows.append({"file": path.stem, "expected": expected, "heard": heard,
                     "similarity": round(ratio, 3), "flag": ratio < 0.85})
        print(f"{path.stem}: sim={ratio:.2f} {'FLAG ' if ratio < 0.85 else ''}{heard!r}", flush=True)
    (audio_dir / "transcript_check.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# S131 transcript check", f"- Model: faster-whisper `{args.model}` (cpu int8)", f"- Expected: {args.expected}", "",
          "| file | similarity | flag | heard |", "|---|---|---|---|"]
    md += [f"| {r['file']} | {r['similarity']} | {'FLAG' if r['flag'] else ''} | {r['heard']} |" for r in rows]
    (audio_dir / "transcript_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[voices] flagged {sum(r['flag'] for r in rows)} of {len(rows)} -> {audio_dir / 'transcript_check.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
