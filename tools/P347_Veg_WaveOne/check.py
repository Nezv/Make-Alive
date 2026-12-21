"""P347 static checks (no Unreal): tree tier culls/LOD floors/WPO cutoff, counts, weights, grass cull.

    python tools/P347_Veg_WaveOne/check.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "unreal" / "Source" / "MakeAlive" / "City"
RUNTIME = SRC / "Runtime"
GEN = SRC / "Generate"
errors = []


def need(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        errors.append(msg)


def read(p):
    return p.read_text(encoding="utf-8", errors="replace")


def braces_balanced(text, name):
    depth = paren = 0
    i, n = 0, len(text)
    in_s = None
    in_line = in_block = False
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_line:
            if c == "\n":
                in_line = False
            i += 1
            continue
        if in_block:
            if c == "*" and nxt == "/":
                in_block = False
                i += 2
                continue
            i += 1
            continue
        if in_s:
            if c == "\\":
                i += 2
                continue
            if c == in_s:
                in_s = None
            i += 1
            continue
        if c == "/" and nxt == "/":
            in_line = True
            i += 2
            continue
        if c == "/" and nxt == "*":
            in_block = True
            i += 2
            continue
        if c in "\"'":
            in_s = c
            i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "(":
            paren += 1
        elif c == ")":
            paren -= 1
        i += 1
    need(depth == 0 and paren == 0, f"{name}: braces {depth} parens {paren}")


def const(text, name):
    m = re.search(r"const\s+(?:double|int32|float)\s+" + name + r"\s*=\s*([0-9.]+)", text)
    return float(m.group(1)) if m else None


corr = read(RUNTIME / "MACityCorridorProps.cpp")
corr_h = read(RUNTIME / "MACityCorridorProps.h")
gen1 = read(GEN / "MACityGenCity.cpp")
gen2 = read(GEN / "MACityGenCity2.cpp")
grass = read(RUNTIME / "MACityGrass.cpp")

# --- species table stays 7 and consistent ---
gs = re.search(r"GSpecies\[(\d+)\]\s*=\s*\{(.*?)\n\t\};", corr, re.S)
need(gs is not None, "GSpecies array found")
if gs:
    entries = re.findall(r"\{TEXT\(\"(\w+)\"\),\s*([0-9.]+)\}", gs.group(2))
    need(len(entries) == int(gs.group(1)) == 7, f"GSpecies declared {gs.group(1)}, parsed {len(entries)}, expect 7")
    ids = [e[0] for e in entries]
    for want in ("spruce_tall", "pine_tall", "fir_dense", "pine_sapling", "pine_01_a", "pine_01_b", "pine_01_c"):
        need(want in ids, f"corridor species has {want}")
need((const(corr, "MaxTrees") or 1e9) <= 20000, "MaxTrees reduced to <= 20000")
need("for (int32 Sp = 0; Sp < NumSpecies; ++Sp)" in corr, "species loop uses NumSpecies")
need("NumSpecies = (int32)(sizeof(GSpecies)" in corr, "NumSpecies derived from GSpecies")

# picks monotonic, valid, contiguous to 1.0, species 0..6
picks = re.findall(r"Pick < ([0-9.]+) \? (\d)", corr)
need(len(picks) >= 12, f"species pick thresholds present ({len(picks)})")
for thr, sp in picks:
    need(0.0 < float(thr) <= 1.0 and int(sp) <= 6, f"pick threshold {thr} -> {sp} valid")

# --- tiered cull distances and LOD floors ---
near = const(corr, "NearCullCm")
mid = const(corr, "MidCullCm")
far = const(corr, "FarCullCm")
need(near is not None and near <= 8000, f"NearCullCm tightened to <= 80 m ({near} cm)")
need(mid is not None and mid <= 8000, f"MidCullCm set to <= 80 m ({mid} cm)")
need(far is not None and 10000 <= far <= 60000, f"FarCullCm tightened from 1600 m into 100-600 m ({far} cm)")
need(near and mid and far and near >= mid > 0 and far > mid, "cull distances near >= mid, far > mid")
fc = const(corr, "ForestCullCm")
need(fc is not None and 2000 <= fc <= 10000, f"ForestCullCm tightened ({fc} cm)")
need("Comp->bOverrideMinLOD = true;" in corr, "tier LOD floor override set")
need(re.search(r"Comp->MinLOD\s*=\s*bFar\s*\?\s*2\s*:\s*1;", corr) is not None, "far MinLOD 2 (LOD2 only), mid MinLOD 1 (LOD1/2)")
need("Comp->MarkRenderStateDirty();" in corr, "render state refreshed after MinLOD change")

# --- wind WPO cutoff per tier + forest ---
for name in ("NearWindCm", "MidWindCm", "FarWindCm", "ForestWindCm"):
    v = const(corr, name)
    need(v is not None and 0 < v <= 12000, f"{name} bounded ({v})")
nw, mw, fw = const(corr, "NearWindCm"), const(corr, "MidWindCm"), const(corr, "FarWindCm")
need(nw and mw and fw and nw >= mw >= fw, "wind cutoff shrinks with tier (near keeps wind)")
need("Comp->SetWorldPositionOffsetDisableDistance(" in corr, "corridor HISM wind WPO cutoff wired")
need(re.search(r"StartsWith\(TEXT\(\"Trees_\"\)\).*?SetCullDistances\(0, ForestCullCm\).*?SetWorldPositionOffsetDisableDistance\(ForestWindCm\)", corr, re.S) is not None,
     "forest HISMs get cull + wind WPO cutoff")

# --- forest weights and count ---
slist = re.search(r"SpeciesList\(\)\s*\{(.*?)\n\t\}", gen1, re.S)
n_sp = len(re.findall(r"L\.Add\(TEXT\(\"(\w+)\"\)\)", slist.group(1))) if slist else 0
need(n_sp == 9, f"SpeciesList has {n_sp} entries (expect 9)")
for fn, old_pine in (("TreeWeightFringe", 0.628), ("TreeWeightInner", 0.580)):
    m = re.search(fn + r"\(\)\s*\{\s*static TArray<double> W = \{([^}]*)\};", gen1)
    need(m is not None, f"{fn} found")
    if m:
        ws = [float(x) for x in m.group(1).split(",")]
        need(len(ws) == n_sp, f"{fn} has {len(ws)} weights")
        share = sum(ws[6:9]) / sum(ws) if len(ws) == 9 else 0
        need(0.35 <= share < old_pine, f"{fn} pine_01 share {share:.2f} eased but >= 0.35 (was {old_pine})")
need("ForestAreaKm2 * 5600.0" in gen2, "forest target reduced 6500 -> 5600 / km2")
need("SpeciesOpt[5]" in gen2 and "pine_01_a" in gen2 and "RngF.ChoiceIndex(5)" in gen2, "park accent table untouched")

# --- grass / tufts ---
gn, gf = const(grass, "GrassNearCullCm"), const(grass, "GrassFarCullCm")
need(gn is not None and gf is not None and gn < gf, f"grass cull constants {gn}/{gf}")
need("Comp->SetCullDistances(0, bNear ? GrassNearCullCm : GrassFarCullCm);" in grass, "grass ISM cull distances wired")
need("Cell.bNear ? Tuft : Tuft * 0.5f" in grass, "far ring tufts halved")
need("Comp->SetCastShadow(false);" in grass, "grass still casts no shadow")

# --- trees.json LOD budgets for every corridor species ---
trees = {s["id"]: s for s in json.loads((ROOT / "assets/trees/trees.json").read_text(encoding="utf-8"))}
for sid in ids if gs else []:
    s = trees.get(sid)
    need(s is not None, f"trees.json has {sid}")
    if s:
        lods = s["lods"]
        need(set(lods) == {"lod0", "lod1", "lod2"}, f"{sid} has 3 LODs")
        need(lods["lod2"]["triangles"] <= 200, f"{sid} LOD2 {lods['lod2']['triangles']} tris (~140)")
        need(lods["lod1"]["triangles"] <= 1200, f"{sid} LOD1 {lods['lod1']['triangles']} tris")

# --- header comments & brace balance ---
need("LOD2 only" in corr_h and "35 m wind" in corr_h, "header documents tier budget")
for p in (RUNTIME / "MACityCorridorProps.cpp", RUNTIME / "MACityCorridorProps.h",
          RUNTIME / "MACityGrass.cpp", RUNTIME / "MACityGrass.h",
          GEN / "MACityGenCity.cpp", GEN / "MACityGenCity2.cpp"):
    braces_balanced(read(p), p.name)

print("P347 static checks:", "PASS" if not errors else f"FAIL ({len(errors)})")
sys.exit(1 if errors else 0)
