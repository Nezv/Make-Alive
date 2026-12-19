# Make Alive

## Unreal screenshots for agents

1. Default to `python tools\verify.py` for pictures. It runs the game with `-game -RenderOffScreen -unattended`, a private profile and a separate log. Use `--show` only when a visible window is requested.
2. For cars, run `python tools\verify.py --cars --city-seed 4242`. The game exports vehicle positions and the runner chooses four close views. Inspect the PNGs and `game.log` in the printed run folder under `work\gated\verify`.
3. Verification waits for the Unreal slot without closing a shared editor. Leave other sessions and queued jobs alone. Use editor Python only for editor-only work such as imports. Offscreen rendering still needs the GPU. Stop after a GPU crash and inspect the log before retrying.
