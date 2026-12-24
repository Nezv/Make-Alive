# P360: where a frame's time goes

Measures the installed game (or the editor's build) without changing it: private profile, console variables, the engine's CSV profiler.
The results are in `reports/D06_performance.md`; raw data in `work/gated/P360/<session>/`.

| Script | What |
|---|---|
| `session.py <name> --plan <plan> --view <view> --options "Lighting=5 DevHour=120"` | One game session: New Game, seed 2611, the camera at the view, then the plan's steps by frame number. Each step: settle, 150 measured frames, a picture |
| `plans.py` | The plans: experiments switched on one at a time, the unchanged game measured again after every four |
| `play.py <name> --look start` | **Real play:** the game plays itself (`Dev/MAPlayBot.cpp`): kills zombies, reloads, switches survivor every 8 s; 60 s timed, FPS and the worst 1 % |
| `batch.py <key>` | Several sessions in one turn of the Unreal slot; a session that exists is skipped |
| `compare.py <session> [parts]` | Each step against the unchanged game measured just before and after it, and the noise |
| `hitches.py <session> [ms]` | The slow frames and what grew in them |
| `threads.py <session> [steps]` | The processor side of each step: game thread, waits, animation, movement |
| `functions.py <trace csv> [frames] [top]` | A `--trace` session's slowest functions, ms per frame, with and without what they call |
| `drift.py`, `timeline.py` | What changed between two stretches of a session, and a session over time |

```
python tools/night/turn.py --ue -- python tools/P360_Performance_WaveOne/session.py mine --plan base --view street --options "Lighting=5 DevHour=120" --quiet
python tools/P360_Performance_WaveOne/compare.py mine parts
```

- `--quiet`: no zombies and no stray survivors, so the picture holds still. `--no-npc`: only no stray survivors. `--trace`: function times by thread through Unreal Insights.
- The first step starts at frame 4500: the menu runs at 135 FPS for half a minute and the city shows at about frame 3100.
- Pictures cost 300 to 550 ms each, between the measured frames; `hitches.py` shows them as `ViewportMisc`.
- `cpu.csv` holds the load of other programs. Blender jobs of other agents double the game thread's time: measure it when none runs.
- Render Scale "Auto" (the default) draws at 73 % of 1920 x 1080. `r.ScreenPercentage 100` is the full picture.
