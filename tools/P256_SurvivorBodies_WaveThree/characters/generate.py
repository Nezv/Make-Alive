"""Procedural survivors (S100): many faces and builds, all looking normal.

    python tools/P256_SurvivorBodies_WaveThree/characters/generate.py --seed 7 --count 50            parameter files into pool/ + pool/manifest.json
    python tools/P256_SurvivorBodies_WaveThree/characters/generate.py --seed 7 --count 50 --build    ... then builds them (tools\\unreal.ps1 -Hero -HeroScript build_pool.py)

Plain Python, no Unreal: one parameter file per person, in the format of hero_female.json (build_hero.py reads them all,
env HERO_SPECS). Same seed, same people. Every number a person is drawn from is in the table below: widen or narrow a
range THERE (the contact sheets of S100 say which one was narrowed). Nothing moves a vertex: a face is a weighted blend of
Epic's presets, a body is the parametric body's constraints, the rest is the editor's own sliders.

Where the numbers come from: `presets_info.json` (probe_presets.py) holds what each shipped preset is. A preset is blended
only into people of its own sex, by its Masculine/Feminine value; Aoi (-0.59), Asha (-0.13) and Kelvin (-0.40) sit near the
middle and are never blended.
"""
import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
POOL = HERE / "pool"

# =============================================================================================================
# THE RANGES. A bell is (mean, sd, low, high): a normal draw cut off at low and high, so the ends are rare.
# =============================================================================================================
SEX_FEMALE = 0.5
AGE = (36, 10, 20, 60)                                   # years
BMI = {"female": (24.0, 3.6, 17.5, 33.0), "male": (25.0, 3.4, 18.5, 34.0)}
HEIGHT = {"female": (163, 6.0, 150, 180), "male": (176, 6.5, 160, 194)}   # cm
LEG_RATIO = (0.455, 0.012, 0.42, 0.49)                   # inseam / height
MUSCLE = {"female": (-0.15, 0.30, -0.8, 0.7), "male": (0.15, 0.32, -0.7, 1.0)}   # the editor's unit-less Muscularity
MASC_FEM = {"female": (0.70, 0.20, 0.35, 1.10), "male": (-1.05, 0.22, -1.5, -0.65)}   # presets: women 0.3..1.1, men -0.8..-1.5
FAT_FROM_BMI = (22.5, 4.0, -1.0, 1.6)                    # fat = (bmi - a) / b, cut off at c..d (presets: -1.5 .. 1.65)
HEAD_SCALE = (1.0, 0.012, 0.97, 1.03)
FACE_PRIMARY_WEIGHT = (0.55, 0.12, 0.38, 0.75)           # the other two presets share the rest
SKIN_NOISE = (0.0, 0.07, -0.14, 0.14)                    # added to the blended presets' tone (u and v)
SKIN_U_RANGE = (0.12, 0.97)
FRECKLE_CHANCE = 0.22                                    # for u below 0.5
FACE_TEXTURE_AGE = 42                                    # from here on the face texture set is 1 (middle-aged, NOTES.md) by chance
BROWN_EYES = 0.60                                        # share of brown eyes (the editor's default 0.90, 0.56); 0.92 when u > 0.7
EYE_NOISE = (0.0, 0.03, -0.06, 0.06)
HAIR_MELANIN_DARK = (0.96, 0.03, 0.88, 1.0)
HAIR_MELANIN_LIGHT = (0.45, 0.25, 0.08, 0.9)             # for 30% of the lighter-skinned
HAIR_REDNESS_CHANCE = 0.04
GREY_FROM_AGE = (34, 30, 0.95)                           # whiteness = (age - a) / b, early or late by sd 0.15, at most c
BEARD_CHANCE = 0.45                                      # men: any facial hair
BALDING_FROM_AGE = 44                                    # men: receding and short styles weigh x3 from this age
# =============================================================================================================

# (wardrobe item, hair texture, weight). Left out on purpose: Mohawk, FauxMohawk (not who walks the street), long hair on men
# beyond Afro/braids. Coily styles go with deeper skin tones (the tone stands for the face's ancestry here).
HAIR = {
    "female": [
        ("Hair_L_Straight", "wavy", 4), ("Hair_L_StraightBangs", "straight", 3), ("Hair_L_MessyClumps", "wavy", 2),
        ("Hair_M_BobStraight", "straight", 3), ("Hair_M_BobBangs", "straight", 3), ("Hair_M_BobCurly", "curly", 3),
        ("Hair_M_BobMessy", "wavy", 2), ("Hair_M_Layered", "wavy", 4), ("Hair_M_SideSweptFringe", "wavy", 2),
        ("Hair_S_LowPonytail", "wavy", 4), ("Hair_S_PulledBack", "wavy", 3), ("Hair_S_Updo", "wavy", 2), ("Hair_S_UpdoBuns", "wavy", 2),
        ("Hair_S_Messy", "wavy", 2), ("Hair_S_BobLayered", "straight", 2), ("Hair_S_Pixie", "wavy", 1), ("Hair_S_Casual", "wavy", 2),
        ("Hair_L_AfroCurly", "coily", 3), ("Hair_S_Coil", "coily", 2), ("Hair_S_UpdoBraids", "coily", 2), ("Hair_S_Cornrows", "coily", 1),
        ("Hair_M_TwistedBraids", "coily", 2), ("Hair_S_CoilBuzzCut", "coily", 1),
    ],
    "male": [
        ("Hair_S_Casual", "wavy", 4), ("Hair_S_Clean", "straight", 3), ("Hair_S_Messy", "wavy", 3), ("Hair_S_SideSweptFringe", "wavy", 3),
        ("Hair_S_SlickBack", "straight", 2), ("Hair_S_SweptUp", "wavy", 2), ("Hair_S_BrushCut", "straight", 2), ("Hair_S_BuzzCut", "straight", 3),
        ("Hair_S_PulledBack", "wavy", 1), ("Hair_S_RecedeMessy", "wavy", 2), ("Hair_S_BaldingStubble", "straight", 2), ("Hair_S_HairLoss", "straight", 1),
        ("Hair_M_Layered", "wavy", 2), ("Hair_M_SideSweptFringe", "wavy", 2), ("Hair_S_LowPonytail", "wavy", 1),
        ("Hair_S_AfroFade", "coily", 3), ("Hair_S_CurlyFade", "coily", 3), ("Hair_S_360Waves", "coily", 2), ("Hair_S_Cornrows", "coily", 1),
        ("Hair_S_Coil", "coily", 2), ("Hair_S_CoilBuzzCut", "coily", 2), ("Hair_L_AfroCurly", "coily", 1), ("Hair_M_TwistedBraids", "coily", 1),
    ],
}
BALD_STYLES = {"Hair_S_BaldingStubble", "Hair_S_HairLoss", "Hair_S_RecedeMessy", "Hair_S_BuzzCut", "Hair_S_BrushCut"}
BROWS = {
    "female": [("Eyebrows_M_Natural", 4), ("Eyebrows_M_Fine", 3), ("Eyebrows_M_Thin", 2), ("Eyebrows_M_SlightArch", 3), ("Eyebrows_M_Full", 3),
               ("Eyebrows_M_Shaded", 2), ("Eyebrows_M_Swept", 1), ("Eyebrows_M_Messy", 1), ("Eyebrows_M_Thick", 1), ("Eyebrows_S_FlatThin", 1)],
    "male": [("Eyebrows_M_Thick", 3), ("Eyebrows_M_Dense", 3), ("Eyebrows_M_FlatThick", 3), ("Eyebrows_M_Wide", 2), ("Eyebrows_M_Natural", 3),
             ("Eyebrows_M_Full", 2), ("Eyebrows_M_Messy", 2), ("Eyebrows_M_Unruly", 1), ("Eyebrows_M_Swept", 1)],
}
# (wardrobe folder = slot, item, weight)
BEARDS = [("Beards", "WI_Beard_M_Stubble", 35), ("Beards", "WI_Beard_S_Stubble", 20), ("Beards", "WI_Beard_S_Full", 15),
          ("Beards", "WI_Beard_S_Uneven", 10), ("Beards", "WI_Beard_S_Curly", 4), ("Beards", "WI_Goatee_S_ChinStrap", 6),
          ("Mustaches", "WI_Mustache_S_Stubble", 5), ("Mustaches", "WI_Mustache_S_Full", 5)]
LASHES = {"female": ["LONG_THICK_CURL", "LONG_CURL", "LONG_SLIGHT_CURL"], "male": ["SHORT_FINE", "SHORT_THIN", "LONG_SLIGHT_CURL", "SHORT_SPARSE"]}
EYE_BROWN = (0.90, 0.56)
PRESET_MALE_MAX = -0.8      # a preset goes into a man if its Masculine/Feminine is at most this, into a woman if at least:
PRESET_FEMALE_MIN = 0.33


def bell(rng, spec):
    mean, sd, lo, hi = spec
    for _ in range(100):
        v = rng.gauss(mean, sd)
        if lo <= v <= hi:
            return v
    return min(hi, max(lo, mean))


def pick(rng, rows):
    """rows of (..., weight): one row, by weight."""
    x = rng.random() * sum(r[-1] for r in rows)
    for r in rows:
        x -= r[-1]
        if x <= 0:
            return r
    return rows[-1]


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def load_presets():
    info = json.load(open(HERE / "presets_info.json"))
    out = {"female": {}, "male": {}}
    for name, row in info.items():
        mf = row["body"]["Masculine/Feminine"]
        sex = "female" if mf >= PRESET_FEMALE_MIN else "male" if mf <= PRESET_MALE_MAX else None
        if sex:
            e = row["eye"]
            out[sex][name] = {"u": row["skin"]["u"], "v": row["skin"]["v"],
                              "eye": (e["primary_color_u"], e["primary_color_v"], str(e["pattern"]).split(".")[-1].split(":")[0].strip())}
    return out


def person(rng, index, seed, presets, package="/Game/Characters/Pool", prefix="Pool_"):
    sex = "female" if rng.random() < SEX_FEMALE else "male"
    age = int(round(bell(rng, AGE)))
    pid = "P%03d" % index

    # --- the face: three presets of the person's sex, by weight ---------------------------------------------
    names = rng.sample(sorted(presets[sex]), 3)
    w0 = bell(rng, FACE_PRIMARY_WEIGHT)
    split = rng.uniform(0.5, 0.6)
    weights = {names[0]: w0, names[1]: (1 - w0) * split, names[2]: (1 - w0) * (1 - split)}
    total = sum(weights.values())
    weights = {k: round(v / total, 3) for k, v in weights.items()}

    # --- skin: the blended presets' tone, a little off ------------------------------------------------------
    u = sum(presets[sex][n]["u"] * w for n, w in weights.items()) + bell(rng, SKIN_NOISE)
    v = sum(presets[sex][n]["v"] * w for n, w in weights.items()) + bell(rng, SKIN_NOISE)
    u, v = round(clamp(u, *SKIN_U_RANGE), 3), round(clamp(v, 0.0, 1.0), 3)
    freckles = {"density": 0.0, "strength": 0.0, "saturation": 0.0, "tone_shift": 0.0}
    if u < 0.5 and rng.random() < FRECKLE_CHANCE:
        freckles = {"density": round(rng.uniform(0.1, 0.6), 2), "strength": round(rng.uniform(0.2, 0.6), 2),
                    "saturation": round(rng.uniform(0.2, 0.5), 2), "tone_shift": 0.0}
    face_tex = 1 if age >= FACE_TEXTURE_AGE and rng.random() < 0.5 + (age - FACE_TEXTURE_AGE) / 30.0 else 0
    older = clamp((age - 30) / 30.0, 0.0, 1.0)
    skin = {"u": u, "v": v, "roughness": round(rng.uniform(0.95, 1.1), 3), "face_texture_index": face_tex, "body_texture_index": rng.randrange(0, 9),
            "freckles": freckles,
            "accents": {"cheeks": [round(rng.uniform(-0.05, 0.1), 2), round(rng.uniform(0.1, 0.4), 2), round(rng.uniform(0.25, 0.5), 2)],
                        "lips": [0.0, round(rng.uniform(0.2, 0.4), 2), 0.4],
                        "under_eye": [round(-0.05 - 0.2 * older * rng.random(), 2), round(0.1 + 0.15 * older, 2), 0.3]}}

    # --- the body: BMI first, every measurement follows from it ---------------------------------------------
    bmi = bell(rng, BMI[sex])
    height = bell(rng, HEIGHT[sex])
    fat = clamp((bmi - FAT_FROM_BMI[0]) / FAT_FROM_BMI[1], FAT_FROM_BMI[2], FAT_FROM_BMI[3])
    mus = bell(rng, MUSCLE[sex])
    d = bmi - 20.0
    hs = (height / (163.0 if sex == "female" else 176.0)) ** 0.6
    if sex == "female":
        meas = {"Chest": 82 + 1.6 * d, "Underbust": 69 + 1.5 * d, "Waist": 62 + 2.4 * d + rng.gauss(0, 2.5), "Hip": 88 + 2.2 * d + rng.gauss(0, 3),
                "Thigh": 50 + 1.2 * d, "Neck": 30.5 + 0.35 * d}
    else:
        meas = {"Chest": 93 + 1.8 * d + 5 * mus, "Waist": 74 + 2.6 * d + rng.gauss(0, 2.5), "Hip": 93 + 1.6 * d + rng.gauss(0, 2.5),
                "Thigh": 53 + 1.0 * d + 2 * mus, "Neck": 36 + 0.5 * d + 1.5 * mus}
    meas = {k: round(x * hs, 1) for k, x in meas.items()}
    constraints = {"Height": round(height, 1), "Inseam": round(height * bell(rng, LEG_RATIO), 1), **meas, "Fat": round(fat, 2),
                   "Masculine/Feminine": round(bell(rng, MASC_FEM[sex]), 2), "Muscularity": round(mus, 2)}

    # --- eyes: brown, or the colour of one of the shipped presets of the same sex -----------------------------
    if rng.random() < (0.92 if u > 0.7 else BROWN_EYES):
        eu, ev = EYE_BROWN
        pattern = "IRIS%03d" % rng.randint(1, 9)
    else:
        others = [presets[sex][n]["eye"] for n in sorted(presets[sex])
                  if (round(presets[sex][n]["eye"][0], 2), round(presets[sex][n]["eye"][1], 2)) != EYE_BROWN]
        eu, ev, pattern = rng.choice(others)
    eyes = {"iris_pattern": pattern, "primary_color_u": round(clamp(eu + bell(rng, EYE_NOISE), 0, 1), 3),
            "primary_color_v": round(clamp(ev + bell(rng, EYE_NOISE), 0, 1), 3), "limbal_ring_size": round(rng.uniform(0.3, 0.7), 2),
            "sclera_vascularity_intensity": round(rng.uniform(0.05, 0.3), 2)}

    # --- hair: texture follows the tone, colour follows age ---------------------------------------------------
    coily = rng.random() < clamp((u - 0.55) * 2.2, 0.0, 0.9)
    rows = [r for r in HAIR[sex] if (r[1] == "coily") == coily]
    if sex == "male" and age >= BALDING_FROM_AGE:
        rows = [(n, t, w * (3 if n in BALD_STYLES else 1)) for n, t, w in rows]
    hair = pick(rng, rows)[0]
    melanin = bell(rng, HAIR_MELANIN_DARK) if (u >= 0.55 or rng.random() > 0.3) else bell(rng, HAIR_MELANIN_LIGHT)
    red = round(rng.uniform(0.3, 0.8), 2) if rng.random() < HAIR_REDNESS_CHANCE and u < 0.5 else 0.0
    white = clamp((age - GREY_FROM_AGE[0]) / GREY_FROM_AGE[1] + rng.gauss(0, 0.15), 0.0, GREY_FROM_AGE[2])
    hair_params = {"Melanin": round(melanin, 3), "Redness": red, "Whiteness": round(white, 2), "Roughness": round(rng.uniform(0.5, 0.8), 2), "Lightness": 0.0}
    groom = {"hair": "WI_" + hair, "eyebrows": "WI_" + pick(rng, BROWS[sex])[0], "peachfuzz": "WI_Peachfuzz_M_Thin", "hair_params": hair_params,
             "eyebrow_params": {"Melanin": round(clamp(melanin + 0.03, 0, 1), 3), "Redness": red, "Whiteness": round(white * 0.7, 2)}}
    if sex == "male" and rng.random() < BEARD_CHANCE:
        slot, item, _w = pick(rng, BEARDS)
        groom["beard"] = {"slot": slot, "item": item, "params": {"Melanin": hair_params["Melanin"], "Redness": red,
                                                                   "Whiteness": round(min(0.95, white * 1.15), 2), "Roughness": 0.6}}

    return {
        "_about": "Pool member %s of seed %d (S100). Made by generate.py: change the ranges there, not this file." % (pid, seed),
        "name": prefix + pid, "package": package, "id": pid, "sex": sex, "age": age,
        "face": {"presets": weights, "head_scale": round(bell(rng, HEAD_SCALE), 3)},
        "body": {"constraints": constraints, "bmi": round(bmi, 1)},
        "skin": skin, "eyes": eyes,
        "head_model": {"eyelashes_type": rng.choice(LASHES[sex]), "eyelashes_melanin": hair_params["Melanin"], "eyelashes_enable_grooms": True},
        "makeup": {"lips_opacity": 0.0},
        "groom": groom,
        "build": {"pipeline": "OPTIMIZED", "quality": "MEDIUM", "path": package + "/Built/" + pid,
                  "common": package + "/Built/Common"},
    }


def summary(spec):
    c = spec["body"]["constraints"]
    g = spec["groom"]
    return {"id": spec["id"], "sex": spec["sex"], "age": spec["age"], "height": c["Height"], "bmi": spec["body"]["bmi"],
            "skin_u": spec["skin"]["u"], "hair": g["hair"][3:], "beard": g["beard"]["item"][3:] if "beard" in g else None,
            "asset": spec["package"] + "/MHC_" + spec["name"], "built": spec["build"]["path"]}


def generate(seed, count, package="/Game/Characters/Pool", prefix="Pool_"):
    presets = load_presets()
    rng = random.Random(seed)
    return [person(rng, i + 1, seed, presets, package, prefix) for i in range(count)]


def write(people, seed, out):
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("P*.json"):
        old.unlink()
    for p in people:
        (out / (p["id"] + ".json")).write_text(json.dumps(p, indent=1) + "\n", encoding="utf-8", newline="\n")
    manifest = {"seed": seed, "count": len(people), "people": [summary(p) for p in people]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--count", type=int, default=50)
    ap.add_argument("--out", default=str(POOL))
    ap.add_argument("--package", default="/Game/Characters/Pool", help="the Unreal folder of the assets (the sheets use /Game/Characters/Sheet)")
    ap.add_argument("--prefix", default="Pool_", help="asset name prefix")
    ap.add_argument("--build", action="store_true", help="then build them all in Unreal (tools\\unreal.ps1 -Hero -HeroScript build_pool.py)")
    a = ap.parse_args()
    people = generate(a.seed, a.count, a.package, a.prefix)
    write(people, a.seed, Path(a.out))
    women = sum(p["sex"] == "female" for p in people)
    print("wrote %d people (%d women, %d men) into %s" % (a.count, women, a.count - women, a.out))
    if a.build:
        subprocess.check_call(["powershell", "-NoProfile", "-File", str(HERE.parent.parent / "unreal.ps1"), "-Hero", "-HeroScript", "build_pool.py"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
