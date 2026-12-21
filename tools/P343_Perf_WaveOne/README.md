# P343: packaged-build performance attribution (Wave One)

Profiles the **installed** Make Alive (`%LOCALAPPDATA%\Programs\MakeAlive\Windows\MakeAlive.exe`) at city seed 2611, group seed 7, the 4 teleport views from `work\gated\verify\P332\installed\views.json` (same views as the standard verify run's views 3-6).

## Run

```powershell
python tools\P343_Perf_WaveOne\run.py                 # both runs + Insights exports + parse
python tools\P343_Perf_WaveOne\run.py --skip-trace --skip-csv   # re-parse existing work\gated\P343
python tools\P343_Perf_WaveOne\parse.py               # table generation only
```

Outputs go to `work\gated\P343\`:

| File | Contents |
|---|---|
| `findings.md` | concise per-view table + per-pass GPU ms + draw calls + top-10 CPU tables + actionable items |
| `per_view.csv` | FPS, wall/game/render/GPU ms (MAFRAME median), trace SceneRender avg, CSV GPUTime, draw calls, triangles (`RHI/PrimitivesDrawn`), scene instances |
| `per_view_passes.csv`, `per_view_passes_long.csv` | every GPU pass / aggregate per view (graphics lane and overlapped compute lane) |
| `draw_calls_by_pass.csv` | draw calls per `DrawCall/*` category per view |
| `top_game_thread.csv`, `top_render_thread.csv` | top 10 functions per view (exclusive and inclusive ms/frame) |
| `top_game_thread_summary.csv`, `top_render_thread_summary.csv` | averaged top 10 with per-view columns |
| `csv/<view>_{gpu,gt,rt}.csv` | raw Unreal Insights `TimingInsights.ExportTimerStatistics` exports |
| `csv/csv_profile.csv` | finalized CSV profiler capture (DrawCalls, PrimitivesDrawn, GPU/* pass columns) |
| `run1/game.log`, `run3/game.log` | game logs with MAFRAME per view and VERIFY markers |

The raw `.utrace` is deleted after export (`--keep-trace` keeps it; it was ~154 MB).

## Method

**Run 1 (trace):** installed exe with `-MAVerify=<run1> -MACombatProbe -RenderOffScreen -ResX=1920 -ResY=1080 -MAVerifyGroup=7 -MAVerifyCity=2611 -statnamedevents -trace=cpu,frame,bookmark,log,gpu -tracefile=...`, fresh `-UserDir`, `views.json` copied from P332. Headless `UnrealInsights.exe -OpenTraceFile ... -ExecOnAnalysisCompleteCmd="@=views.rsp" -AutoQuit -NoUI` runs `TimingInsights.ExportTimerStatistics`:
- `-threads=__none__` gives the **GPU lanes only** (GPU0-Graphics0 + GPU0-Compute0 breadcrumbs);
- `-threads=GameThread` and `-threads="RenderThread*"` give CPU timers **plus** the GPU timers, so `parse.py` subtracts rows that match the GPU-only export exactly. Render-thread frame count uses GameThread's `GameEngine Tick` count (RenderThread `Frame` rows appear twice per frame).
- Windows are trace seconds derived from the log `VERIFY view`/`VERIFY shot` timestamps shifted by the session start (exit wall time minus Insights session duration): aim + 1.5 s .. aim + 5.5 s.

**Run 3 (CSV profiler):** same game without trace, `-csvCaptureFrames=100000 -csvGpuStats -csvExecCmds=2630:CsvProfile STOP`. Frame 2630 lands in street settle (~4.7 s after street aim), so capture finalizes before the game exits. If frame rate changes on another machine, adjust `--csv-stop-frame` (or accept the flushed prefix; unfinalized prefix is still parseable). `parse.py` aligns frame rows to MAFRAME by matching the first MAFRAME GameThreadTime, then applies verify.py's 1 s settle skip.

## Important baseline note

The installed package run inherits the player's global `%LOCALAPPDATA%\MakeAlive\options.txt`:
`DevHour=120, Grass=1, Lighting=6, AntiAliasing=2, RenderScale=100, Reflex=1`.
`Lighting=6` turns **Lumen GI + Lumen reflections + virtual shadow maps ON** (`Options.cpp`), so the ~41 ms GPU baseline is the SM6/full-lighting case. The pre-P332 numbers (~17-29 ms) were the SM5/default (`Lighting=5`) look. This is why GPU trace shows `LumenScreenProbeGather` 17-21 ms on the compute queue and `RenderVirtualShadowMaps` 3-7 ms.

## Gaps

- `stat scenerendering`'s on-screen "visible primitives" counter has no CSV-profiler column; draw calls (`RHI/DrawCalls` + `DrawCall/*`), triangles (`RHI/PrimitivesDrawn`) and GPU pass ms are reported instead. `GPUSceneInstanceCount` (~730,840) is the loaded instance count, not visible primitives.
- Run 3's CSV covers views 3-5 fully and street for 77 frames (0-4.7 s of settle); values are stable there.
- Trace run (run1) and CSV run (run3) are separate launches; GPU medians agree within 1-2 ms.
