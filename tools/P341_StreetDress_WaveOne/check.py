"""P341 static checks (no Unreal compile): species tables, weight sizes, clutter tables, brace balance.

    python tools/P341_StreetDress_WaveOne/check.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "unreal" / "Source" / "MakeAlive" / "City"
RUNTIME = SRC / "Runtime"
GEN = SRC / "Generate"
errors = []


def need(cond, msg):
    if cond:
        print("ok  ", msg)
    else:
        errors.append(msg)
        print("FAIL", msg)


def read(p):
    return p.read_text(encoding="utf-8", errors="replace")


def braces_balanced(text, name):
    depth = 0
    paren = 0
    i = 0
    n = len(text)
    in_s = None
    in_line = False
    in_block = False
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


# --- pines in corridor trees ---
corr = read(RUNTIME / "MACityCorridorProps.cpp")
gs = re.search(r"GSpecies\[(\d+)\]\s*=\s*\{(.*?)\n\t\};", corr, re.S)
need(gs is not None, "GSpecies array found")
if gs:
    entries = re.findall(r"\{TEXT\(\"(\w+)\"\),\s*([0-9.]+)\}", gs.group(2))
    need(len(entries) == int(gs.group(1)) == 7, f"GSpecies declared {gs.group(1)}, parsed {len(entries)}, expect 7")
    ids = [e[0] for e in entries]
    for want in ("pine_01_a", "pine_01_b", "pine_01_c"):
        need(want in ids, f"corridor species has {want}")
    need(not re.search(r"Sp\s*<\s*4\b", corr), "no hard-coded Sp < 4 loops")
    need("for (int32 Sp = 0; Sp < NumSpecies; ++Sp)" in corr, "species loop uses NumSpecies")
    need("NumSpecies = (int32)(sizeof(GSpecies)" in corr, "NumSpecies derived from GSpecies")
    # species pick thresholds stay inside [0,1] and end at 6
    picks = re.findall(r"Pick < ([0-9.]+) \? (\d)", corr)
    need(len(picks) >= 12, f"species pick thresholds present ({len(picks)})")
    for thr, sp in picks:
        need(0.0 < float(thr) < 1.0 and int(sp) <= 6, f"pick threshold {thr} -> {sp} valid")

# --- GenCity species list and weights ---
gen1 = read(GEN / "MACityGenCity.cpp")
gen2 = read(GEN / "MACityGenCity2.cpp")
slist = re.search(r"SpeciesList\(\)\s*\{(.*?)\n\t\}", gen1, re.S)
need(slist is not None, "SpeciesList found")
n_species = len(re.findall(r"L\.Add\(TEXT\(\"(\w+)\"\)\)", slist.group(1))) if slist else 0
need(n_species == 9, f"SpeciesList has {n_species} entries (expect 9)")
for fn in ("TreeWeightFringe", "TreeWeightInner"):
    m = re.search(fn + r"\(\)\s*\{\s*static TArray<double> W = \{([^}]*)\};", gen1)
    need(m is not None, f"{fn} found")
    if m:
        ws = [float(x) for x in m.group(1).split(",")]
        need(len(ws) == n_species, f"{fn} has {len(ws)} weights for {n_species} species")
        need(sum(ws) > 0 and all(0 < w <= 10 for w in ws), f"{fn} weights sane")
        if len(ws) == 9:
            pine_share = sum(ws[6:9]) / sum(ws)
            need(pine_share >= 0.35, f"{fn} pine_01 share {pine_share:.2f} >= 0.35")
            print(f"      {fn}: pine_01 share {pine_share:.2f}")

# park accents use pine_01 and choice index matches table size
opt = re.search(r"SpeciesOpt\[(\d+)\]\s*=\s*\{([^}]*)\}", gen2)
need(opt is not None, "park accent species table found")
if opt:
    n_opt = len([x for x in opt.group(2).split(",") if x.strip()])
    need(int(opt.group(1)) == n_opt == 5, f"SpeciesOpt[{opt.group(1)}] has {n_opt} entries")
    need("pine_01_a" in opt.group(2) and "pine_01_c" in opt.group(2), "park accents include pines")
    need("RngF.ChoiceIndex(5)" in gen2, "park accent choice index 5")

# --- street clutter tables ---
cl = read(RUNTIME / "MACityStreetClutter.cpp")
en = re.search(r"enum ScEPiece : int32\s*\{(.*?)\};", cl, re.S)
need(en is not None, "ScEPiece enum found")
if en:
    body = re.sub(r"//.*", "", en.group(1))
    names = [x.strip() for x in body.replace("\n", " ").split(",") if x.strip()]
    need(names[-1] == "ScPieceCount", "enum ends in ScPieceCount")
    count = len(names) - 1
    print(f"      ScPieceCount = {count}")
    for arr in ("ScLooks", "ScRoughness", "ScRoadDensity", "ScSideDensity", "ScPatchStrength", "ScEdgeShare"):
        m = re.search(arr + r"\[ScPieceCount\]\s*=\s*\{(.*?)\};", cl, re.S)
        need(m is not None, f"{arr}[ScPieceCount] declared")
    # each initializer's element count (ScLooks is struct rows)
    looks = re.search(r"const ScFLook ScLooks\[ScPieceCount\]\s*=\s*\{(.*?)\n\t\};", cl, re.S)
    if looks:
        rows = re.findall(r"\{\s*TEXT\(\"\w+\"\)\s*,", looks.group(1))
        need(len(rows) == count, f"ScLooks has {len(rows)} rows for {count} pieces")
    for arr in ("ScRoughness", "ScRoadDensity", "ScSideDensity", "ScPatchStrength", "ScEdgeShare"):
        m = re.search(arr + r"\[ScPieceCount\]\s*=\s*\{([^}]*)\}", cl)
        if m:
            vals = [x for x in m.group(1).split(",") if x.strip()]
            need(len(vals) == count, f"{arr} has {len(vals)} values for {count} pieces")
    for piece in ("ScPaperSheet", "ScCardboard", "ScPuddle"):
        need(piece in cl, f"piece {piece} handled")
need("Waste_Bags%d" in cl and "Waste_BoxesClosed" in cl and "Waste_BoxesOpen" in cl, "solid clutter components emitted")
need("cardboard_box_closed/cardboard_box_closed" in cl and "cardboard_box_open/cardboard_box_open" in cl, "carton meshes loaded")
need("ScSolidCap" in cl and "SetCullDistances" in cl, "solid clutter cap + cull set")

for p in (RUNTIME / "MACityCorridorProps.cpp", RUNTIME / "MACityStreetClutter.cpp", GEN / "MACityGenCity.cpp", GEN / "MACityGenCity2.cpp"):
    braces_balanced(read(p), p.name)

print("P341 static checks:", "PASS" if not errors else f"FAIL ({len(errors)})")
sys.exit(1 if errors else 0)
