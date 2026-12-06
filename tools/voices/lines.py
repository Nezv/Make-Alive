"""Character lines with Qwen3-TTS VoiceDesign (S037): a voice is described in words, never cloned from a person.

    & "$env:LOCALAPPDATA\\Programs\\qwen3-tts\\.venv\\Scripts\\python.exe" tools\\voices\\lines.py [lines.json] [out folder]

lines.json: {"voices": {name: description}, "lines": {name: [text, how it is said]}}. Writes <voice>_<line>.wav.
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

MODEL = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "qwen3-tts" / "models" / "VoiceDesign"
HERE = Path(__file__).resolve().parent

source = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "lines.json"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE.parents[1] / "library" / "gated" / "S037" / "voices"
data = json.loads(source.read_text(encoding="utf-8"))
out.mkdir(parents=True, exist_ok=True)

start = time.time()
model = Qwen3TTSModel.from_pretrained(str(MODEL), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")
print(f"model loaded in {time.time() - start:.0f} s")

for voice, description in data["voices"].items():
    for name, (text, manner) in data["lines"].items():
        torch.manual_seed(2611)
        start = time.time()
        wavs, rate = model.generate_voice_design(text=text, language="English", instruct=f"{description} {manner}",
                                                 max_new_tokens=512)
        sf.write(out / f"{voice}_{name}.wav", wavs[0], rate)
        print(f"{voice}_{name}: {len(wavs[0]) / rate:.1f} s of sound in {time.time() - start:.0f} s")

print(f"peak graphics memory {torch.cuda.max_memory_reserved() / 2**30:.1f} GB")
