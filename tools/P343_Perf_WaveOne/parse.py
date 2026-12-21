#!/usr/bin/env python3
"""P343: turn the two packaged-game profile runs into the attribution tables.

    python tools\\P343_Perf_WaveOne\\parse.py

Reads only work\\gated\\P343\\:
  run1\\game.log            trace run (MAFRAME per view, VERIFY view/shot lines)
  csv\\<view>_{gpu,gt,rt}.csv  Insights TimingInsights.ExportTimerStatistics exports
  run3\\game.log            CSV profiler run (MAFRAME per view)
  csv\\csv_profile.csv      finalized CSV profiler row/columns (DrawCalls, PrimitivesDrawn, per-pass GPU)

Writes next to it: per_view.csv, per_view_passes.csv, top_game_thread.csv,
top_render_thread.csv, top_game_thread_summary.csv, top_render_thread_summary.csv,
findings.md.
"""
import csv
import glob
import os
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "work" / "gated" / "P343"
VIEWS = ["closeup_front", "closeup_full", "closeup_back", "street"]
VIEW_LABEL = {
    "closeup_front": "closeup_front (3)",
    "closeup_full": "closeup_full (4)",
    "closeup_back": "closeup_back (5)",
    "street": "street (6)",
}
FRAME_RE = re.compile(r"wall=([\d.]+) game=([\d.]+) render=([\d.]+) gpu=([\d.]+)")
TS_RE = re.compile(r"^\[(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2}):(\d{3})\]")
WAIT_GT = {
    "Game thread idle time", "WaitForTasks", "WaitUntilTasksComplete",
    "MainThreadWaitingOnAsyncLoadingThread", "GameThreadWaitForTask",
    "Frame Sync Time", "Sync_RenderingThread",
}
WAIT_RT = {
    "WaitForTasks", "FTaskBase::WaitImpl_StateChangeEvent_WaitFor",
    "FWaitingQueue_Unpark_SignalWaitingThread", "Frame Sync Time",
    "Sync_RenderingThread", "Game thread idle time",
}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def log_seconds(line):
    """Seconds since midnight from the [YYYY.MM.DD-HH.MM.SS:mmm] prefix."""
    m = TS_RE.match(line)
    if not m:
        return None
    h, mi, se, ms = int(m.group(4)), int(m.group(5)), int(m.group(6)), int(m.group(7))
    return h * 3600 + mi * 60 + se + ms / 1000.0


def maframe_views(log_path):
    """[(view, wall, game, render, gpu)] for samples the verify.py --combat logic keeps."""
    samples = {v: [] for v in VIEWS}
    view = None
    elapsed = 0.0
    for line in Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines():
        if "VERIFY view " in line:
            view = line.split("VERIFY view ")[1].split(":")[0].strip()
            elapsed = 0.0
        elif "VERIFY shot " in line:
            view = None
        if view in samples and "MAFRAME " in line:
            m = FRAME_RE.search(line.split("MAFRAME ", 1)[1])
            if not m:
                continue
            row = tuple(float(x) for x in m.groups())
            if elapsed >= 1000.0:
                samples[view].append(row)
            elapsed += row[0]
    return samples


def view_times(log_path):
    """Trace/run wall seconds (since midnight) when each view was aimed at and shot."""
    out = {}
    view = None
    for line in Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines():
        t = log_seconds(line)
        if "VERIFY view " in line:
            view = line.split("VERIFY view ")[1].split(":")[0].strip()
            if t is not None:
                out.setdefault(view, {})["aim"] = t
        elif "VERIFY shot " in line and view:
            if t is not None:
                out.setdefault(view, {})["shot"] = t
            view = None
    return out


# ------------------------------------------------------------------ CSV profiler (run3)

def parse_csv_profile():
    """Per-view medians from run3's finalized CSV profiler file, aligned by MAFRAME."""
    csv_path = WORK / "csv" / "csv_profile.csv"
    if not csv_path.exists():
        cands = sorted(glob.glob(str(WORK / "run3" / "profile" / "Saved" / "Profiling" / "CSV" / "*.csv")))
        if not cands:
            return {}
        csv_path = Path(cands[0])
    lines = csv_path.read_text(encoding="utf-8", errors="replace").splitlines()
    hdr_rows = [i for i, ln in enumerate(lines) if ln.startswith("EVENTS,")]
    final_hdr = [h.strip('"') for h in lines[hdr_rows[-1]].split(",")]
    col = {}
    for i, h in enumerate(final_hdr):
        col.setdefault(h, i)
    data = [ln.split(",") for ln in lines[1:hdr_rows[-1]]]

    log_path = WORK / "run3" / "game.log"
    log = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    # Walk the log: MAFRAME index -> (view, included by the 1 s settle rule, wall/game/render/gpu)
    mf = []
    view = None
    elapsed = 0.0
    for line in log:
        if "VERIFY view " in line:
            view = line.split("VERIFY view ")[1].split(":")[0].strip()
            elapsed = 0.0
        elif "VERIFY shot " in line:
            view = None
        if "MAFRAME " in line:
            m = FRAME_RE.search(line.split("MAFRAME ", 1)[1])
            if not m:
                continue
            row = tuple(float(x) for x in m.groups())
            inc = view in VIEWS and elapsed >= 1000.0
            if view in VIEWS:
                elapsed += row[0]
            mf.append((view, inc, row))
    if not mf:
        return {}
    # The first MAFRAME row: its game-thread ms matches GameThreadTime in the CSV row (0.01 ms).
    gti = col["GameThreadTime"]
    first_game = mf[0][2][1]
    base = None
    best = 1e9
    for i, r in enumerate(data):
        if len(r) <= gti:
            continue
        try:
            v = float(r[gti])
        except ValueError:
            continue
        d = abs(v - first_game)
        if d < best:
            best, base = d, i
    if base is None or best > 0.1:
        return {}

    def cell(row, name):
        i = col.get(name)
        if i is None or i >= len(row):
            return None
        try:
            return float(row[i])
        except ValueError:
            return None

    out = {}
    for v in VIEWS:
        idxs = [base + k for k, rec in enumerate(mf) if rec[0] == v and rec[1] and base + k < len(data)]
        if not idxs:
            continue
        def med(name, positive=False):
            vals = [cell(data[k], name) for k in idxs]
            vals = [x for x in vals if x is not None and (not positive or x > 0)]
            return statistics.median(vals) if vals else 0.0
        draws = {}
        for name, i in col.items():
            if name.startswith("DrawCall/") and i < len(data[idxs[0]]):
                vals = []
                for k in idxs:
                    if i < len(data[k]):
                        try:
                            vals.append(float(data[k][i]))
                        except ValueError:
                            pass
                if vals and statistics.median(vals) > 0:
                    draws[name[len("DrawCall/"):]] = statistics.median(vals)
        out[v] = {
            "rows": len(idxs),
            "frame_time": med("FrameTime"),
            "game_thread": med("GameThreadTime"),
            "render_thread": med("RenderThreadTime"),
            "gpu_time": med("GPUTime"),
            "draw_calls": med("RHI/DrawCalls"),
            "triangles": med("RHI/PrimitivesDrawn"),
            "instances": med("GPUSceneInstanceCount"),
            "dynamic_instances": med("SceneCulling/NumDynamicInstances"),
            "draw_categories": draws,
            "csv_passes": {
                "Basepass": med("GPU/Basepass"),
                "Prepass": med("GPU/Prepass"),
                "ShadowDepths": med("GPU/ShadowDepths"),
                "RenderDeferredLighting": med("GPU/RenderDeferredLighting"),
                "Lights": med("GPU/Lights"),
                "VolumetricFog": med("GPU/VolumetricFog"),
                "Translucency": med("GPU/Translucency"),
                "Postprocessing": med("GPU/Postprocessing"),
                "TAA": med("GPU/TAA"),
                "Unaccounted": med("GPU/Unaccounted"),
            },
        }
    return out


# ------------------------------------------------------------------ Insights timer statistics

def gpu_pass_rows(view):
    rows = read_csv(WORK / "csv" / f"{view}_gpu.csv")
    by = {}
    for r in rows:
        by.setdefault(r["Name"], []).append(float(r["I.Avg"]) * 1000.0)  # ms, average per event/frame

    def one(name, mode="max"):
        vals = by.get(name)
        if not vals:
            return 0.0
        if mode == "sum":
            return sum(vals)
        if mode == "max":
            return max(vals)
        return vals[0]

    deferred = one("RenderDeferredLighting", "sum")
    front = one("FrontLayerTranslucency")
    trans = one("Translucency")
    fog = one("VolumetricFog")
    post = one("PostProcessing")
    cloud = one("VolumetricCloud")
    hfog = one("ExponentialHeightFog")
    stoch = one("StochasticLighting")
    prepass = one("PrePass %s %s")
    base = one("BasePass")
    shadows = one("ShadowDepths")
    vtl = one("TranslucencyVolumeLighting")
    gi = one("DiffuseIndirectAndAO")          # big one = compute queue
    lumen_gi = one("LumenScreenProbeGather")
    lumen_scene = one("LumenSceneLighting%s")
    fxpre = one("FXSystemPreRender")
    graphics_sum = prepass + base + shadows + deferred + front + trans + fog + post + cloud + hfog + stoch
    compute_sum = gi + lumen_scene + fxpre
    return {
        "GPU frame (SceneRender)": one("SceneRender"),
        "BasePass": base,
        "PrePass": prepass,
        "Shadows / ShadowDepths": shadows,
        "  Virtual shadow maps (RenderVirtualShadowMaps)": one("RenderVirtualShadowMaps"),
        "  VSM page allocation": one("FVirtualShadowMapArray::BuildPageAllocation"),
        "Deferred lighting (RenderDeferredLighting x2)": deferred,
        "  Lights (DirectLighting)": one("Lights"),
        "  ShadowProjectionOnOpaque": one("ShadowProjectionOnOpaque"),
        "  Lumen reflections (graphics queue)": one("LumenReflections"),
        "Front-layer translucency": front,
        "Translucency (RenderTranslucency)": trans,
        "  of which RenderTranslucency": one("RenderTranslucency"),
        "  of which LumenFrontLayerTranslucencyReflections": one("LumenFrontLayerTranslucencyReflections"),
        "Volumetric fog (ComputeVolumetricFog)": fog,
        "  of which VolumetricFog::LightScattering": one("VolumetricFog::LightScattering"),
        "Volumetric cloud": cloud,
        "Exponential height fog": hfog,
        "Stochastic lighting": stoch,
        "PostProcess (PostProcessing incl. TAA/Bloom)": post,
        "  of which TAA": one("TAA"),
        "Graphics passes listed above (sum)": graphics_sum,
        "COMPUTE LANE: DiffuseIndirectAndAO (Lumen GI)": gi,
        "  LumenScreenProbeGather": lumen_gi,
        "    UpdateWorldRadianceCaches": one("UpdateWorldRadianceCaches"),
        "    ContrastAdaptiveShading": one("ContrastAdaptiveShading"),
        "    Radiosity": one("Radiosity"),
        "    TranslucencyVolumeLighting": vtl,
        "COMPUTE LANE: LumenSceneLighting": lumen_scene,
        "COMPUTE LANE: FXSystemPreRender": fxpre,
        "Compute passes listed above (sum, overlaps graphics)": compute_sum,
    }


def frame_count(view):
    """Game-thread frames in a view window (RenderThread's Frame/Scene rows appear twice per frame)."""
    rows = read_csv(WORK / "csv" / f"{view}_gt.csv")
    for name in ("GameEngine Tick", "Tick_Engine"):
        for r in rows:
            if r["Name"] == name:
                return int(r["Count"])
    return 1


def cpu_functions(view, kind, frames):
    """Per-frame ms for the selected CPU thread, GPU rows removed, wait/idle rows removed."""
    gpu = read_csv(WORK / "csv" / f"{view}_gpu.csv")
    rows = read_csv(WORK / "csv" / f"{view}_{kind}.csv")
    gset = {tuple(sorted(r.items())) for r in gpu}
    cpu = [r for r in rows if tuple(sorted(r.items())) not in gset]
    skip = WAIT_GT if kind == "gt" else WAIT_RT
    agg = {}
    for r in cpu:
        name = r["Name"]
        if name in skip:
            continue
        a = agg.setdefault(name, [0.0, 0.0, 0])
        a[0] += float(r["Excl"])
        a[1] += float(r["Incl"])
        a[2] += int(r["Count"])
    out = {}
    for name, (excl, incl, count) in agg.items():
        out[name] = {
            "excl": excl / frames * 1000.0,
            "incl": incl / frames * 1000.0,
            "count": count,
        }
    # Wait/idle totals kept for the notes.
    waits = {}
    for r in cpu:
        if r["Name"] in skip:
            waits[r["Name"]] = waits.get(r["Name"], 0.0) + float(r["Excl"]) / frames * 1000.0
    return out, waits, frames


def top_table(kind, per_view_data):
    top_per_view = {}
    for v in VIEWS:
        data = per_view_data[v][0]
        top_per_view[v] = sorted(data.items(), key=lambda kv: -kv[1]["excl"])[:10]
    names = set()
    for v in VIEWS:
        names.update(n for n, _ in top_per_view[v])
    summary = []
    for n in names:
        vals = [per_view_data[v][0].get(n, {"excl": 0.0, "incl": 0.0, "count": 0}) for v in VIEWS]
        summary.append({
            "name": n,
            "avg_excl": sum(x["excl"] for x in vals) / len(VIEWS),
            "avg_incl": sum(x["incl"] for x in vals) / len(VIEWS),
            "per_view_excl": [x["excl"] for x in vals],
            "per_view_incl": [x["incl"] for x in vals],
        })
    summary.sort(key=lambda s: -s["avg_excl"])
    return top_per_view, summary[:10]


def main():
    maf1 = maframe_views(WORK / "run1" / "game.log")
    maf3 = maframe_views(WORK / "run3" / "game.log")
    profile = parse_csv_profile()
    passes = {v: gpu_pass_rows(v) for v in VIEWS}
    gt = {}
    rt = {}
    for v in VIEWS:
        nf = frame_count(v)
        gt[v] = cpu_functions(v, "gt", nf)
        rt[v] = cpu_functions(v, "rt", nf)
    top_gt_view, top_gt_sum = top_table("gt", gt)
    top_rt_view, top_rt_sum = top_table("rt", rt)

    metrics = {}
    for v in VIEWS:
        samples = maf1.get(v, [])
        if not samples:
            continue
        wall, game, render, gpu = zip(*samples)
        p = profile.get(v, {})
        metrics[v] = {
            "samples": len(samples),
            "fps": 1000.0 / statistics.mean(wall),
            "wall": statistics.median(wall),
            "game": statistics.median(game),
            "render": statistics.median(render),
            "gpu": statistics.median(gpu),
            "gpu_trace": passes[v]["GPU frame (SceneRender)"],
            "draw_calls": p.get("draw_calls", 0),
            "triangles": p.get("triangles", 0),
            "instances": p.get("instances", 0),
            "dynamic_instances": p.get("dynamic_instances", 0),
            "csv_gpu": p.get("gpu_time", 0),
            "csv_draws": p.get("draw_categories", {}),
            "profile_rows": p.get("rows", 0),
        }

    # ---------------------------------------------------------------- CSVs
    with open(WORK / "per_view.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["view", "samples", "fps", "wall_ms", "game_ms", "render_ms", "gpu_ms", "gpu_trace_ms",
                    "csv_run_gpu_ms", "draw_calls", "triangles_primitives_drawn", "gpu_scene_instances",
                    "dynamic_scene_instances", "csv_run_view_rows"])
        for v in VIEWS:
            if v not in metrics:
                continue
            m = metrics[v]
            w.writerow([v, m["samples"], f"{m['fps']:.1f}", f"{m['wall']:.2f}", f"{m['game']:.2f}",
                        f"{m['render']:.2f}", f"{m['gpu']:.2f}", f"{m['gpu_trace']:.2f}",
                        f"{m['csv_gpu']:.2f}", f"{m['draw_calls']:.0f}", f"{m['triangles']:.0f}",
                        f"{m['instances']:.0f}", f"{m['dynamic_instances']:.0f}", m["profile_rows"]])

    labels = list(passes[VIEWS[0]].keys())
    first_compute = next((i for i, l in enumerate(labels) if l.startswith("COMPUTE LANE")), len(labels))

    def lane_of(i, label):
        if label.startswith(("GPU frame", "Graphics passes", "Compute passes")):
            return "summary"
        return "compute (overlapped)" if i >= first_compute else "graphics"

    with open(WORK / "per_view_passes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["view"] + VIEWS)
        for label in labels:
            w.writerow([label] + [f"{passes[v][label]:.2f}" for v in VIEWS])

    with open(WORK / "per_view_passes_long.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["view", "lane", "pass", "ms"])
        for v in VIEWS:
            for i, (label, val) in enumerate(passes[v].items()):
                lane = lane_of(i, label).replace(" (overlapped)", "")
                w.writerow([v, lane, label, f"{val:.3f}"])

    with open(WORK / "draw_calls_by_pass.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        cats = ["Basepass", "Prepass", "ShadowDepths", "BeginOcclusionTests", "Translucency",
                "FrontLayerTranslucencyGBuffer", "RenderVelocities", "SlateUI", "Lights",
                "DistanceFieldShadows", "Fog"]
        w.writerow(["view"] + cats + ["TOTAL_RHI"])
        for v in VIEWS:
            m = metrics.get(v)
            if not m:
                continue
            w.writerow([v] + [f"{m['csv_draws'].get(c, 0):.0f}" for c in cats] + [f"{m['draw_calls']:.0f}"])

    for kind, top_view, top_sum in (("game_thread", top_gt_view, top_gt_sum),
                                    ("render_thread", top_rt_view, top_rt_sum)):
        with open(WORK / f"top_{kind}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["view", "rank", "function", "excl_ms_per_frame", "incl_ms_per_frame", "count"])
            for v in VIEWS:
                data = gt[v][0] if kind == "game_thread" else rt[v][0]
                for i, (name, d) in enumerate(top_view[v], 1):
                    w.writerow([v, i, name, f"{d['excl']:.3f}", f"{d['incl']:.3f}", d["count"]])
        with open(WORK / f"top_{kind}_summary.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["rank", "function", "avg_excl_ms_per_frame", "avg_incl_ms_per_frame"] +
                       [f"{v}_excl_ms" for v in VIEWS])
            for i, s in enumerate(top_sum, 1):
                w.writerow([i, s["name"], f"{s['avg_excl']:.3f}", f"{s['avg_incl']:.3f}"] +
                           [f"{x:.3f}" for x in s["per_view_excl"]])

    # ---------------------------------------------------------------- findings.md
    L = []
    L.append("# P343: packaged build performance attribution (city 2611, group 7, 4 views)\n")
    L.append("Measured on the installed game (`%LOCALAPPDATA%\\Programs\\MakeAlive\\Windows\\MakeAlive.exe`, 1920x1080, "
             "`-RenderOffScreen -MAVerifyGroup=7 -MAVerifyCity=2611 -MACombatProbe`, views copied from "
             "`work/gated/verify/P332/installed/views.json`).  It inherits the player's "
             "`%LOCALAPPDATA%\\MakeAlive\\options.txt` (**Lighting=6** = Lumen GI + VSM on, AntiAliasing=2, "
             "RenderScale=100, Grass=1, DevHour=120), so this is the SM6/full-lighting baseline, not the SM5 default.\n")
    L.append("Two runs: **run1** = Unreal Insights trace (`-statnamedevents -trace=cpu,frame,bookmark,log,gpu`) "
             "for GPU passes and CPU functions; **run3** = CSV profiler (`-csvCaptureFrames=100000 -csvGpuStats "
             "-csvExecCmds=2630:CsvProfile STOP`) for draw calls / triangles / per-pass GPU medians. "
             "MAFRAME per-view medians are computed exactly as `verify.py --combat` does (skip first 1 s after teleport). "
             "Run1 trace overhead is small here (GPU-bound; trace SceneRender within ~1 ms of CSV GPUTime).\n")
    L.append("## Headline per view\n")
    L.append("| View | FPS | wall ms | game ms | render ms | GPU ms (MAFRAME) | GPU ms (trace avg) | CSV GPU ms | Draw calls | Triangles drawn (primitives) |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v in VIEWS:
        if v not in metrics:
            continue
        m = metrics[v]
        L.append(f"| {VIEW_LABEL[v]} | {m['fps']:.1f} | {m['wall']:.1f} | {m['game']:.1f} | {m['render']:.1f} | "
                 f"{m['gpu']:.1f} | {m['gpu_trace']:.1f} | {m['csv_gpu']:.1f} | {m['draw_calls']:,.0f} | {m['triangles']:,.0f} |")
    if metrics:
        avg_gpu = sum(metrics[v]["gpu"] for v in VIEWS) / len(VIEWS)
        avg_tr = sum(metrics[v]["gpu_trace"] for v in VIEWS) / len(VIEWS)
        avg_d = sum(metrics[v]["draw_calls"] for v in VIEWS) / len(VIEWS)
        avg_t = sum(metrics[v]["triangles"] for v in VIEWS) / len(VIEWS)
        L.append(f"| **mean** | | | | | **{avg_gpu:.1f}** | **{avg_tr:.1f}** | | **{avg_d:,.0f}** | **{avg_t:,.0f}** |")
    L.append("")
    L.append("`Triangles drawn` is `RHI/PrimitivesDrawn` (all GPU passes, triangles); `GPUSceneInstanceCount` in this city is "
             "~730,840 instances (P341 clutter/grass/HISM); `SceneCulling/NumDynamicInstances` ~730,836. "
             "In `closeup_front` the triangle count ramps 373k -> 925k during the first ~2.7 s after teleport (streaming LODs), "
             "so its 1 s..shot median is 647k while settled is ~925k; draw calls and pass ms are stable across the window. "
             "The exact `stat scenerendering` on-screen counters (e.g. culled visible primitives) are not exported by a "
             "dedicated CSV column; the per-pass draw-call split below is the equivalent attribution.\n")
    L.append("## GPU passes (ms, trace average per frame; same run as MAFRAME)\n")
    L.append("GPU frame time is the **graphics queue**: the sum of listed graphics passes + ~2-5 ms RenderGraph/unlisted. "
             "Lumen GI and Lumen Scene Lighting run on **GPU0-Compute0 concurrently** with graphics (sample frame: compute busy "
             "~29.5 ms vs graphics ~42.6 ms), so the compute block is **not additive** to the graphics frame time; it is listed "
             "separately and still shares the same GPU.\n")
    L.append("| Pass | " + " | ".join(VIEW_LABEL[v] for v in VIEWS) + " | lane |\n|---|" +
             "---:|" * len(VIEWS) + "---|")
    for i, label in enumerate(labels):
        lane = lane_of(i, label).replace(" (overlapped)", "")
        vals = " | ".join(f"{passes[v][label]:.2f}" for v in VIEWS)
        name = label.replace("|", "\\|")
        L.append(f"| {name} | {vals} | {lane} |")
    L.append("")
    L.append("Notes: `Lights` (DirectLighting, 3.2-4.2 ms) is inside `RenderDeferredLighting` x2 (6.4-11.9 ms total) which also "
             "carries `ShadowProjectionOnOpaque` (~2.7-3.8 ms), `LumenReflections` graphics part (1.3-2.6 ms per frame, "
             "~0.7 ms per call) and subsurface scattering. `ShadowDepths` includes `RenderVirtualShadowMaps` (VSM, "
             "3.1-7.4 ms). `Translucency` includes `LumenFrontLayerTranslucencyReflections` (0.6-0.9 ms) + `RenderTranslucency` "
             "(0.9-1.2 ms). `PostProcessing` 1.3-1.4 ms includes TAA ~0.5 ms and Bloom ~0.17 ms. `VolumetricCloud` spikes to "
             "2.74 ms in the street view (sky visible) vs 0.05-0.28 ms elsewhere.\n")
    L.append("## Draw calls by pass (CSV profiler medians, run3)\n")
    L.append("| View | Basepass | Prepass | ShadowDepths | BeginOcclusionTests | Translucency | FrontLayerTransGBuffer | RenderVelocities | SlateUI | Lights | DFShadows | Fog | **TOTAL RHI** |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    cats = ["Basepass", "Prepass", "ShadowDepths", "BeginOcclusionTests", "Translucency",
            "FrontLayerTranslucencyGBuffer", "RenderVelocities", "SlateUI", "Lights",
            "DistanceFieldShadows", "Fog"]
    for v in VIEWS:
        m = metrics.get(v)
        if not m:
            continue
        d = m["csv_draws"]
        L.append(f"| {VIEW_LABEL[v]} | " + " | ".join(f"{d.get(c, 0):,.0f}" for c in cats) + f" | {m['draw_calls']:,.0f} |")
    L.append("")
    L.append("Draw calls are dominated by geometry prep + shadow: Basepass + Prepass + ShadowDepths = ~3.1k of 4.0k in "
             "closeup_front and ~4.1k of 5.9k in street (69-70%). `BeginOcclusionTests` is 0.3-1.1k. "
             "The render thread is **not** CPU-bound: it spends 27-33 ms/frame in `WaitForTasks` waiting on the GPU.\n")
    L.append("## Top 10 game-thread functions (ms/frame exclusive, average of 4 views)\n")
    L.append("Per-view top 10s are in `top_game_thread.csv`; averages with per-view columns in `top_game_thread_summary.csv`. "
             "Pure idle/wait rows are excluded (`Game thread idle time` 27-31 ms, `WaitForTasks` etc.).\n")
    L.append("| # | Function | avg excl ms | avg incl ms | " + " | ".join(VIEWS) + " |\n|---:|---|---:|---:|" + "---:|" * len(VIEWS))
    for i, s in enumerate(top_gt_sum, 1):
        L.append(f"| {i} | `{s['name'][:58]}` | {s['avg_excl']:.3f} | {s['avg_incl']:.2f} | " +
                 " | ".join(f"{x:.3f}" for x in s["per_view_excl"]) + " |")
    L.append("")
    L.append(f"Game-thread busy time is only {metrics[VIEWS[0]]['game']:.1f}-{metrics[VIEWS[-1]]['game']:.1f} ms/frame vs "
             "render 36-47 ms (GPU-bound). `ProcessUntilTasksComplete` inclusive 9.6-12.5 ms/frame is mostly waiting for "
             "parallel tasks; the largest real exclusive item is navmesh tile removal "
             "(`STAT_RecastNavMeshGenerator_TileGeneratorRemoval...`, 2.2-2.6 ms on 24-31 of ~100 frames = 0.62-0.73 ms/frame).\n")
    L.append("## Top 10 render-thread functions (ms/frame exclusive, average of 4 views)\n")
    L.append("Per-view top 10s in `top_render_thread.csv`; summary in `top_render_thread_summary.csv`. "
             "Excluded: `WaitForTasks` (27-33 ms/frame waiting on GPU), `FTaskBase::WaitImpl_StateChangeEvent_WaitFor` (1.5-2.6 ms), "
             "`FWaitingQueue_Unpark_SignalWaitingThread` (~0.25 ms).\n")
    L.append("| # | Function | avg excl ms | avg incl ms | " + " | ".join(VIEWS) + " |\n|---:|---|---:|---:|" + "---:|" * len(VIEWS))
    for i, s in enumerate(top_rt_sum, 1):
        L.append(f"| {i} | `{s['name'][:58]}` | {s['avg_excl']:.3f} | {s['avg_incl']:.2f} | " +
                 " | ".join(f"{x:.3f}" for x in s["per_view_excl"]) + " |")
    L.append("")
    L.append("Render-thread CPU work is only ~8-10 ms/frame (MeshCardCapture, transient resource allocation, scene start, "
             "primitive scene info updates, Lumen/VSM dispatch bookkeeping); the other ~30 ms is the GPU wait.\n")
    L.append("## Biggest actionable items\n")
    L.append("1. **Lumen GI is the largest GPU consumer (compute lane, ~32 ms busy):** `LumenScreenProbeGather` 17.0-20.7 ms "
             "(UpdateWorldRadianceCaches 6.3-8.7, ContrastAdaptiveShading 5.1-9.1, Radiosity 5.4-5.8), `LumenSceneLighting` "
             "6.8-7.2 ms, `FXSystemPreRender` 2.4-4.1 ms. It overlaps graphics (graphics is the 36-47 ms critical path), but it "
             "saturates the shared GPU; P346/Lighting review should cut probe/radiosity budget or offer a cheaper daytime GI "
             "preset. Verify against the SM5/`Lighting=5` look before spending elsewhere.")
    L.append("2. **BasePass + PrePass + Shadows are 17-25 ms of the graphics critical path, driven by 4-6k draw calls and "
             "0.5-1.0M triangles:** BasePass 7.8-11.7 ms, PrePass 4.2-7.9 ms, ShadowDepths 4.8-8.9 ms (VSM 3.1-7.4 ms). "
             "Basepass+Prepass+ShadowDepths = 3.1k draws in front, 4.1k of 5.9k in street (69-70%). Targets: P345 material-slot/"
             "Nanite merge, P344 near-detail culling, P346 shadow diet. Street is worst (GPU 46.5 ms, 5,900 draws, "
             "BasePass 11.7 ms, PrePass 7.9 ms) - cull street clutter/HISM and shadow casters first.")
    L.append("3. **`RenderDeferredLighting` x2 = 10.2-11.9 ms** (main lighting ~6.4-6.9 ms incl. Lights 3.2-4.2 ms + "
             "ShadowProjectionOnOpaque 2.7-3.8 ms; second ~3.3-3.8 ms) + **LumenReflections** in graphics 1.3-2.6 ms. "
             "Reduce shadow projection / dynamic light count or Lumen reflection quality.")
    L.append("4. **Street sky/cloud spike:** `VolumetricCloud` 2.74 ms in street (vs 0.05-0.28 elsewhere) and "
             "`ContrastAdaptiveShading` 9.07 ms (+3.5 vs front) - check volumetric cloud cost and VRS/TSR settings for sky-visible views.")
    L.append("5. **CPU is not the bottleneck:** game thread 12-15 ms busy (largest real item nav tile removal ~0.6-0.7 ms/frame, "
             "animation skinning ~0.3-0.7 ms), render thread ~8-10 ms work + 27-33 ms WaitForTasks. No CPU-side fix will move "
             "FPS until GPU passes shrink.")
    L.append("\n## Gaps / caveats\n")
    L.append("- `stat scenerendering`'s on-screen \"visible primitives\" counter is not exported into the CSV profiler columns; "
             "draw calls (`RHI/DrawCalls` + per-pass `DrawCall/*`), triangles (`RHI/PrimitivesDrawn`) and GPU pass ms are "
             "reported from the CSV profiler/trace instead. `GPUSceneInstanceCount` ~730,840 is the loaded instance count, not visible count.")
    L.append("- Run3's CSV capture stopped at frame 2630 (during street settle, 4.7 s after street aim) because the game exits "
             "before an unfinalized capture flushes; street has ~77 samples (median), all four views are covered.")
    L.append("- Trace run (run1) and CSV run (run3) are separate launches; GPU medians agree within ~1-2 ms. "
             "Lumen/VSM run because the global `%LOCALAPPDATA%\\MakeAlive\\options.txt` selects Lighting=6; "
             "a default SM5 profile (`Lighting=5`) will be much cheaper and was not profiled here.")
    (WORK / "findings.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", WORK / "findings.md")
    for v in VIEWS:
        if v in metrics:
            m = metrics[v]
            print(f"{v:<14} fps {m['fps']:5.1f} game {m['game']:5.1f} render {m['render']:5.1f} gpu {m['gpu']:5.1f} "
                  f"trace {m['gpu_trace']:5.1f} draws {m['draw_calls']:6.0f} tris {m['triangles']:8.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
