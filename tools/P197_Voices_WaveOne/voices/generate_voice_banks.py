"""S131 Stage 1: Qwen3-TTS VoiceDesign persona auditions (offline, pre-generated audio only).

Run with the project Python or the Qwen venv Python; if `qwen_tts` is not importable it
re-execs itself under the installed Qwen3-TTS venv:

    python tools\\P197_Voices_WaveOne\\voices\\generate_voice_banks.py smoke
    python tools\\P197_Voices_WaveOne\\voices\\generate_voice_banks.py audition --takes 4

Modes:
  smoke     one persona, one take, into work/gated/S131/smoke/ (pipeline + timing check)
  audition  every persona in personas.json x N takes, into work/gated/S131/audition/
  doc       render m4_lines.json into the single-character markdown (work/gated/S131/m4_character_and_lines.md)
  lines     generate m4_lines.json lines with the character base instruct + per-line delivery,
            into work/gated/S131/m4_lines/ (--only id,id to subset, e.g. scream experiments)

Per take: a 24 kHz WAV master (the future clone reference, Stage 2) and an OGG preview
(Nez chose OGG for the shipped banks; masters stay WAV). Stats + timings land in
*audition_manifest.json / .md* next to the audio. Existing takes are skipped unless --force.

The model is the locally installed Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign at
%LOCALAPPDATA%\\Programs\\qwen3-tts\\models\\VoiceDesign (override: --model / $QWEN3_TTS_MODEL).
Loaded in bf16 on cuda:0 with attn_implementation=None: flash-attn is not installed on this PC.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VENV_PYTHON = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "qwen3-tts" / ".venv" / "Scripts" / "python.exe"
DEFAULT_MODEL = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "qwen3-tts" / "models" / "VoiceDesign"


def _ensure_runtime() -> None:
    try:
        import qwen_tts  # noqa: F401
        import soundfile  # noqa: F401
        import torch  # noqa: F401
        return
    except ImportError:
        pass
    if os.environ.get("MA_QWEN_REEXEC") == "1" or not VENV_PYTHON.is_file():
        raise SystemExit("qwen_tts not importable and venv python not found at %s; "
                         "run with %%LOCALAPPDATA%%\\Programs\\qwen3-tts\\.venv\\Scripts\\python.exe" % VENV_PYTHON)
    env = dict(os.environ, MA_QWEN_REEXEC="1")
    print(f"[voices] qwen_tts missing under {sys.executable}; re-exec under {VENV_PYTHON}", flush=True)
    sys.exit(subprocess.run([str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]], env=env).returncode)


def _stats(wav, sr: int) -> dict:
    import numpy as np
    x = np.asarray(wav, dtype=np.float32).reshape(-1)
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    rms = float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0
    import math
    above = np.flatnonzero(np.abs(x) > 0.01)
    lead = (int(above[0]) / sr) if above.size else 0.0
    trail = ((x.size - 1 - int(above[-1])) / sr) if above.size else 0.0
    return {
        "sample_rate": int(sr),
        "duration_s": round(x.size / sr, 3) if sr else 0.0,
        "peak": round(peak, 4),
        "rms_dbfs": round(20 * math.log10(rms), 2) if rms > 0 else None,
        "clipped_samples": int(np.count_nonzero(np.abs(x) >= 0.999)),
        "leading_silence_s": round(lead, 3),
        "trailing_silence_s": round(trail, 3),
    }


def _render_character_doc(data: dict, out_path: Path) -> Path:
    ch = data["character"]
    out = [f"# {ch['display']}", "",
           "Single-character voice definition for Make Alive (S131). When audio is enabled it is",
           "pre-generated offline with Qwen3-TTS VoiceDesign; each line's full instruct = character base + per-line delivery,", "",
           f"**Base instruct:** {ch['base_instruct']}", ""]
    if ch.get("background"):
        out += [f"**Background (roster past):** {ch['background']}", ""]
    psy = ch.get("psychology")
    if psy:
        out += ["## Psychology (archetype layer)", "",
                f"- **Archetype:** {psy['archetype']}",
                f"- **Neuroticism:** {psy['neuroticism']}",
                f"- **Dominant defence:** {psy['defence']}",
                f"- **Freudian tilt:** {psy['freud']}",
                f"- **Autosuggestion (self-talk mantra):** \"{psy['mantra']}\"",
                f"- **Shadow/wound:** {psy['shadow_wound']}", ""]
    out += ["## Personality", ""]
    out += [f"{i}. {p}" for i, p in enumerate(data.get("personality", []), 1)]
    out += ["", f"> {data.get('production_note', '')}", ""]
    current = None
    for line in data["lines"]:
        if line["category"] != current:
            current = line["category"]
            out += [f"## {current}", ""]
        marker = "" if line["kind"] == "speech" else f" · *{line['kind']} ×{line.get('takes', 1)}*"
        out += [f"- **{line['id']}** — {line['situation']}{marker}",
                f"  > \"{line['text']}\"",
                f"  *Delivery: {line['delivery']}*"]
    out += ["", "## Non-speech / scream experiments", "",
            "Lines marked *scream*, *nonspeech*, *pain* or *shout* above are tests of what the speech",
            "model does with non-word vocalisations. Judge by ear in `m4_lines/`; if they fail,",
            "pure screams/groans should come from the project's existing CC0 scream/moans assets",
            "(`assets/sounds/CREDITS.md`) and only shouted words from TTS.", ""]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return out_path


def _run_lines(args) -> int:
    import numpy as np
    import soundfile as sf
    import torch
    data = json.loads((ROOT / "tools" / "P197_Voices_WaveOne" / "voices" / "m4_lines.json").read_text(encoding="utf-8")) \
        if not args.lines else json.loads(Path(args.lines).read_text(encoding="utf-8"))
    base = data["character"]["base_instruct"].rstrip()
    selected = data["lines"]
    if args.only:
        wanted = {p.strip() for p in args.only.split(",") if p.strip()}
        selected = [ln for ln in selected if ln["id"] in wanted]
        if not selected:
            raise SystemExit(f"no lines matched --only {args.only!r}")
    out_dir = Path(args.out) if args.out else ROOT / "work" / "gated" / "S131" / "m4_lines"
    out_dir.mkdir(parents=True, exist_ok=True)
    model_path = Path(args.model) if args.model else Path(os.environ.get("QWEN3_TTS_MODEL", DEFAULT_MODEL))
    if not (model_path / "config.json").is_file():
        raise SystemExit(f"VoiceDesign model not found at {model_path}")
    print(f"[voices] loading {model_path} on cuda:0 {args.dtype} (no flash-attn) ...", flush=True)
    model, load_s, load_peak_mb, gen_defaults = _load_model(model_path, args.dtype)
    print(f"[voices] loaded in {load_s:.1f}s, VRAM peak at load {load_peak_mb:.0f} MB", flush=True)
    entries = []
    for line in selected:
        takes = args.takes if args.takes else int(line.get("takes", 1))
        full_instruct = f"{base} {line['delivery']}".strip()
        cap = 384 if line["kind"] in ("scream", "nonspeech", "pain") else 512
        for take in range(1, takes + 1):
            stem = f"{line['id']}_take{take}"
            wav_path, ogg_path = out_dir / f"{stem}.wav", out_dir / f"{stem}.ogg"
            if wav_path.is_file() and ogg_path.is_file() and not args.force:
                wav, sr = sf.read(str(wav_path), dtype="float32")
                entries.append({"file": stem, "id": line["id"], "category": line["category"],
                                "situation": line["situation"], "text": line["text"], "kind": line["kind"],
                                "delivery": line["delivery"], "instruct": full_instruct,
                                "take": take, "skipped_existing": True, "gen_s": None, "vram_peak_mb": None,
                                **_stats(wav, sr), "wav_bytes": wav_path.stat().st_size,
                                "ogg_bytes": ogg_path.stat().st_size})
                print(f"[voices] skip existing {stem}", flush=True)
                continue
            t0 = time.perf_counter()
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
            wavs, sr = model.generate_voice_design(
                text=line["text"], language="English", instruct=full_instruct,
                max_new_tokens=min(args.max_new_tokens, cap))
            gen_s = time.perf_counter() - t0
            vram_mb = torch.cuda.max_memory_allocated() / (1024 * 1024) if torch.cuda.is_available() else 0.0
            wav = np.clip(np.asarray(wavs[0], dtype=np.float32).reshape(-1), -0.999, 0.999)
            sf.write(str(wav_path), wav, sr, subtype="PCM_16")
            sf.write(str(ogg_path), wav, sr, format="OGG", subtype="VORBIS")
            st = _stats(wav, sr)
            entries.append({"file": stem, "id": line["id"], "category": line["category"],
                            "situation": line["situation"], "text": line["text"], "kind": line["kind"],
                            "delivery": line["delivery"], "instruct": full_instruct,
                            "take": take, "gen_s": round(gen_s, 2), "vram_peak_mb": round(vram_mb), **st,
                            "wav_bytes": wav_path.stat().st_size, "ogg_bytes": ogg_path.stat().st_size})
            print(f"[voices] {stem} ({line['kind']}): gen {gen_s:.1f}s, {st['duration_s']}s audio, "
                  f"peak {st['peak']}, VRAM {vram_mb:.0f} MB", flush=True)
    manifest = {"mode": "lines", "character": data["character"]["id"], "model": str(model_path),
                "dtype": args.dtype, "load_s": round(load_s, 2), "load_vram_peak_mb": round(load_peak_mb),
                "generation_config": gen_defaults, "entries": entries}
    (out_dir / "lines_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# S131 M4 lines manifest", "",
          f"- Character: `{data['character']['id']}` · Model: `{model_path}` ({args.dtype}, loaded {load_s:.1f}s, VRAM {load_peak_mb:.0f} MB)", "",
          "| file | situation | kind | text | dur s | peak | RMS dBFS | lead/trail s | gen s | VRAM MB |", "|---|---|---|---|---|---|---|---|---|---|"]
    for e in entries:
        md.append(f"| {e['file']} | {e['situation']} | {e['kind']} | {e['text']} | {e['duration_s']} | {e['peak']} | "
                  f"{e['rms_dbfs']} | {e['leading_silence_s']}/{e['trailing_silence_s']} | {e['gen_s']} | {e['vram_peak_mb']} |")
    (out_dir / "lines_manifest.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[voices] DONE {len(entries)} takes -> {out_dir}", flush=True)
    return 0


def _load_model(model_path: Path, dtype_name: str = "bfloat16"):
    import torch
    from qwen_tts import Qwen3TTSModel
    dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}[dtype_name]
    t0 = time.perf_counter()
    model = Qwen3TTSModel.from_pretrained(
        str(model_path), device_map="cuda:0", dtype=dtype, attn_implementation=None)
    load_s = time.perf_counter() - t0
    peak_mb = torch.cuda.max_memory_allocated() / (1024 * 1024) if torch.cuda.is_available() else 0.0
    gen_defaults = {}
    gc = model_path / "generation_config.json"
    if gc.is_file():
        gen_defaults = json.loads(gc.read_text(encoding="utf-8"))
    return model, load_s, peak_mb, gen_defaults


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["smoke", "audition", "doc", "lines"])
    ap.add_argument("--takes", type=int, default=None, help="takes per persona (smoke: 1, audition: 4)")
    ap.add_argument("--personas", default=None, help="comma-separated persona ids (default: all)")
    ap.add_argument("--model", default=None, help="local VoiceDesign model dir (default: installed qwen3-tts copy)")
    ap.add_argument("--out", default=None, help="output dir (default depends on mode)")
    ap.add_argument("--lines", default=None, help="lines JSON (lines mode; default tools/P197_Voices_WaveOne/voices/m4_lines.json)")
    ap.add_argument("--only", default=None, help="comma-separated line ids (lines mode subset, e.g. experiments)")
    ap.add_argument("--dtype", choices=["bfloat16", "float16", "float32"], default="float16",
                    help="default float16: measured ~2x faster than bf16 at equal VRAM on the RTX 3050")
    ap.add_argument("--max-new-tokens", type=int, default=1024)
    ap.add_argument("--force", action="store_true", help="regenerate existing takes")
    args = ap.parse_args()

    if args.mode == "doc":
        data = json.loads((Path(args.lines) if args.lines else HERE / "m4_lines.json").read_text(encoding="utf-8"))
        out = Path(args.out) if args.out else ROOT / "work" / "gated" / "S131" / "m4_character_and_lines.md"
        print(f"[voices] character doc -> {_render_character_doc(data, out)} ({len(data['lines'])} lines)")
        return 0

    _ensure_runtime()
    if args.mode == "lines":
        return _run_lines(args)
    import numpy as np
    import soundfile as sf
    import torch

    data = json.loads((HERE / "personas.json").read_text(encoding="utf-8"))
    personas = data["personas"]
    if args.personas:
        wanted = {p.strip() for p in args.personas.split(",") if p.strip()}
        personas = [p for p in personas if p["id"] in wanted]
        if not personas:
            raise SystemExit(f"no personas matched {args.personas!r}")
    if args.mode == "smoke":
        personas, takes = personas[:1], 1
        out_dir = Path(args.out) if args.out else ROOT / "work" / "gated" / "S131" / "smoke"
    else:
        takes = args.takes or 4
        out_dir = Path(args.out) if args.out else ROOT / "work" / "gated" / "S131" / "audition"
    out_dir.mkdir(parents=True, exist_ok=True)

    model_path = Path(args.model) if args.model else Path(os.environ.get("QWEN3_TTS_MODEL", DEFAULT_MODEL))
    if not (model_path / "config.json").is_file():
        raise SystemExit(f"VoiceDesign model not found at {model_path} (see --model / $QWEN3_TTS_MODEL)")
    print(f"[voices] loading {model_path} on cuda:0 {args.dtype} (no flash-attn) ...", flush=True)
    model, load_s, load_peak_mb, gen_defaults = _load_model(model_path, args.dtype)
    print(f"[voices] loaded in {load_s:.1f}s, VRAM peak at load {load_peak_mb:.0f} MB, defaults {gen_defaults}", flush=True)

    entries = []
    for persona in personas:
        for take in range(1, takes + 1):
            stem = f"{persona['id']}_take{take}"
            wav_path, ogg_path = out_dir / f"{stem}.wav", out_dir / f"{stem}.ogg"
            if wav_path.is_file() and ogg_path.is_file() and not args.force:
                wav, sr = sf.read(str(wav_path), dtype="float32")
                entries.append({"file": stem, "persona": persona["id"], "take": take, "skipped_existing": True,
                                  "gen_s": None, "vram_peak_mb": None, **_stats(wav, sr),
                                  "wav_bytes": wav_path.stat().st_size, "ogg_bytes": ogg_path.stat().st_size})
                print(f"[voices] skip existing {stem}", flush=True)
                continue
            t0 = time.perf_counter()
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
            wavs, sr = model.generate_voice_design(
                text=data["reference_text"], language=data.get("language", "English"),
                instruct=persona["instruct"], max_new_tokens=args.max_new_tokens)
            gen_s = time.perf_counter() - t0
            vram_mb = torch.cuda.max_memory_allocated() / (1024 * 1024) if torch.cuda.is_available() else 0.0
            wav = np.clip(np.asarray(wavs[0], dtype=np.float32).reshape(-1), -0.999, 0.999)
            sf.write(str(wav_path), wav, sr, subtype="PCM_16")
            sf.write(str(ogg_path), wav, sr, format="OGG", subtype="VORBIS")
            st = _stats(wav, sr)
            entries.append({"file": stem, "persona": persona["id"], "label": persona["label"], "take": take,
                            "instruct": persona["instruct"], "reference_text": data["reference_text"],
                            "gen_s": round(gen_s, 2), "vram_peak_mb": round(vram_mb), **st,
                            "wav_bytes": wav_path.stat().st_size, "ogg_bytes": ogg_path.stat().st_size})
            print(f"[voices] {stem}: gen {gen_s:.1f}s, {st['duration_s']}s audio @ {sr} Hz, "
                  f"peak {st['peak']}, VRAM {vram_mb:.0f} MB, wav {wav_path.stat().st_size//1024} KB, "
                  f"ogg {ogg_path.stat().st_size//1024} KB", flush=True)

    manifest = {"mode": args.mode, "model": str(model_path), "dtype": args.dtype, "load_s": round(load_s, 2),
                "load_vram_peak_mb": round(load_peak_mb), "generation_config": gen_defaults,
                "cuda": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
                "entries": entries}
    (out_dir / "audition_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"# S131 audition manifest ({args.mode})", "",
             f"- Model: `{model_path}` (loaded in {load_s:.1f}s, VRAM peak {load_peak_mb:.0f} MB)",
             f"- GPU: {manifest['cuda']}; generation defaults: `{gen_defaults}`", "",
             "| file | persona | take | dur s | peak | RMS dBFS | clip | lead/trail s | gen s | VRAM MB | WAV KB | OGG KB |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in entries:
        lines.append(f"| {e['file']} | {e['persona']} | {e['take']} | {e['duration_s']} | {e['peak']} | "
                     f"{e['rms_dbfs']} | {e['clipped_samples']} | {e['leading_silence_s']}/{e['trailing_silence_s']} | "
                     f"{e['gen_s']} | {e['vram_peak_mb']} | {e['wav_bytes']//1024} | {e['ogg_bytes']//1024} |")
    (out_dir / "audition_manifest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    total_ogg = sum(e["ogg_bytes"] for e in entries)
    print(f"[voices] DONE {len(entries)} takes -> {out_dir} (OGG total {total_ogg/1024:.0f} KB); "
          f"manifest audition_manifest.md", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
