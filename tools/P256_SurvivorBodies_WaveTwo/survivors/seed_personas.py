"""P215: seeds the 20 survivor personas as /Game/Authored/Data/Personas/DA_Persona_<F1..M10> in the open editor.

    python tools/unreal/live.py run tools/P256_SurvivorBodies_WaveTwo/survivors/seed_personas.py
    python tools/P256_SurvivorBodies_WaveTwo/survivors/seed_personas.py --check        (offline: validates the mapping, prints the 20 rows)

Safe to run again: it fills what is there. Never calls quit_editor (it runs through live.py, which keeps the editor open).

One source feeds voices and game: the label, sex, age phrase, background paragraph and the whole psychology profile
come verbatim from tools/P197_Voices_WaveOne/voices (personas.json + *_lines.json character.background / character.psychology, as
apply_psychology.py writes them). What those files do not carry is read off them here, in BACKGROUNDS below, keyed by
the short catalogue key (f1..m10): former job, home district (a tools/P242_City_WaveFour/buildings/city_layout.py district id),
implied skills, what they lost, the primary archetype and defence (first named in the psychology wording, whose full
text is stored alongside), id/ego/superego weights read from the freud wording (stored alongside, seeded to sum to 1),
and the P109 trait ids that fit the background. Neuroticism (0..1) and the age band are parsed from the catalogue
words by the tables in this file. Roles only, never personal names (SPECS 2.10).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VOICES = ROOT / "tools/P197_Voices_WaveOne/voices"
DATA = "/Game/Authored/Data/Personas"

# The 24 P109 trait ids (MASurvivorData.cpp's DefaultTraitTable, mirrored by TRAITS in seed_authored_data.py):
# a suggested trait outside this set would bend nothing, so build_rows rejects it.
TRAIT_IDS = {
    "steady_hands", "quiet_step", "pack_mule", "former_medic", "track_sprinter", "warehouse_lifter", "scrapper",
    "eagle_eyes", "night_owl", "tinkerer", "people_reader", "early_riser", "stubborn", "cautious", "restless",
    "meticulous", "bad_knee", "poor_eyesight", "clumsy", "asthma", "light_sleeper", "tremor", "hot_temper", "frail",
}

ARCHETYPES = {"Everyman", "Caregiver", "Sage", "Creator", "Hero", "Ruler", "Jester", "Magician", "Trickster", "Lover",
              "Outlaw", "Innocent"}
DEFENCES = {"Denial", "Projection", "Regression", "Suppression", "Rationalisation", "Intellectualisation",
            "Identification", "Compartmentalisation", "Sublimation", "Humour"}

# short key -> former job, home district, implied skills, what they lost, primary archetype/defence (first named in
# psychology.*), suggested P109 traits, and (id, ego, superego) read from psychology.freud. Seed-authored, see docstring.
BACKGROUNDS = {
    "f1": dict(job="Emergency-room nurse", district="northway",
               skills=["triage", "pressure dressings and wound care", "keeping people talking while she works",
                       "rationing meds by need"],
               lost="the hospital, the ER team and their ordered nights",
               archetype="Caregiver", defence="Sublimation", traits=["former_medic", "steady_hands", "meticulous"],
               freud=(0.20, 0.50, 0.30)),
    "f2": dict(job="Long-haul trucker and mechanic", district="charforge",
               skills=["rebuilding trucks and engines", "reading weather, fuel and people",
                       "routing around what cannot be fixed"],
               lost="the road, the truck and twenty years of routes",
               archetype="Creator", defence="Suppression", traits=["tinkerer", "pack_mule", "stubborn"],
               freud=(0.30, 0.50, 0.20)),
    "f3": dict(job="Con artist and day trader", district="centre",
               skills=["reading people, leverage and exits", "spotting liars instantly",
                       "talking groups apart and together"],
               lost="the marks, the trading floors and a world of exits",
               archetype="Trickster", defence="Intellectualisation", traits=["people_reader", "night_owl", "cautious"],
               freud=(0.45, 0.40, 0.15)),
    "f4": dict(job="Fire captain", district="centre",
               skills=["scene command: exits first, hazards second, people counted third",
                       "carrying people out", "assigning sectors under pressure"],
               lost="her crew, the station and the incident structure",
               archetype="Hero", defence="Suppression", traits=["pack_mule", "steady_hands", "eagle_eyes"],
               freud=(0.15, 0.50, 0.35)),
    "f5": dict(job="Electrical engineer and ham radio enthusiast", district="charforge",
               skills=["power systems, wiring and generators", "radios and locks", "reading a room by its wiring"],
               lost="the grid, the radio nets and systems that worked",
               archetype="Sage", defence="Intellectualisation", traits=["tinkerer", "meticulous", "eagle_eyes"],
               freud=(0.20, 0.45, 0.35)),
    "f6": dict(job="Sex worker (streets and clubs)", district="old_town",
               skills=["reading rooms and intentions in seconds", "negotiating anything",
                       "knowing who is about to turn violent"],
               lost="her regulars, her girls and the controlled terms of the work",
               archetype="Lover", defence="Humour", traits=["people_reader", "quiet_step", "cautious"],
               freud=(0.25, 0.45, 0.30)),
    "f7": dict(job="Senior NCO and drill instructor", district="military_outpost",
               skills=["headcounts and weapon checks", "teaching recruits not to die stupidly", "after-action reviews"],
               lost="the army, her recruits and the structure",
               archetype="Ruler", defence="Suppression", traits=["steady_hands", "meticulous", "early_riser"],
               freud=(0.10, 0.30, 0.60)),
    "f8": dict(job="Junior soldier (short enlistment)", district="military_outpost",
               skills=["basic infantry training", "weapon checks and radio words", "volunteering fast"],
               lost="the unit and the seniors she wants to be solid for",
               archetype="Hero", defence="Identification", traits=["track_sprinter", "stubborn", "early_riser"],
               freud=(0.25, 0.40, 0.35)),
    "f9": dict(job="Military officer (staff planner)", district="military_outpost",
               skills=["routes, rotations and contingencies", "thinking in phases and rally points",
                       "noting exits and high ground"],
               lost="the staff, the command structure and certainty",
               archetype="Sage", defence="Intellectualisation", traits=["meticulous", "cautious", "eagle_eyes"],
               freud=(0.15, 0.45, 0.40)),
    "f10": dict(job="Bartender", district="old_town",
                skills=["remembering every order and breaking point", "reading who needs cutting off, feeding or watched",
                        "talking a room down with one sentence"],
                lost="the bar, her regulars and the room she ran",
                archetype="Everyman", defence="Humour", traits=["people_reader", "night_owl", "stubborn"],
                freud=(0.25, 0.45, 0.30)),
    "m1": dict(job="University student", district="west_district",
               skills=["half-remembered lecture facts under pressure", "talking fast and filling silences",
                       "joking through stress"],
               lost="university, semesters and being the student",
               archetype="Everyman", defence="Humour", traits=["night_owl", "restless", "people_reader"],
               freud=(0.30, 0.40, 0.30)),
    "m2": dict(job="Career enlisted soldier, retired senior NCO", district="military_outpost",
               skills=["training cycles and gear inspections", "headcounts, debriefs and sitreps",
                       "staying alive by the numbers"],
               lost="the squad, the missions and the standards",
               archetype="Ruler", defence="Suppression", traits=["steady_hands", "pack_mule", "meticulous"],
               freud=(0.15, 0.25, 0.60)),
    "m3": dict(job="Junior enlisted infantry (short stretch)", district="military_outpost",
               skills=["eyes on corners and weapon checks", "radio words for everything",
                       "moving fast and volunteering"],
               lost="the unit and the training that made him feel solid",
               archetype="Hero", defence="Identification", traits=["track_sprinter", "eagle_eyes", "stubborn"],
               freud=(0.25, 0.45, 0.30)),
    "m4": dict(job="Father (family man)", district="west_district",
               skills=["counting people, food, water and sleep", "practical dad-advice by doing the thing himself",
                       "quiet protectiveness"],
               lost="home and family life before",
               archetype="Caregiver", defence="Sublimation", traits=["pack_mule", "early_riser", "stubborn"],
               freud=(0.20, 0.50, 0.30)),
    "m5": dict(job="Police patrol officer", district="centre",
               skills=["incident reports: positions, witnesses, what was touched", "de-escalation when people panic",
                       "a calm radio voice in chaos"],
               lost="the job, the authority and the by-the-book world",
               archetype="Sage", defence="Intellectualisation", traits=["eagle_eyes", "cautious", "meticulous"],
               freud=(0.15, 0.35, 0.50)),
    "m6": dict(job="Retired widower (lived alone on his street)", district="west_district",
               skills=["keeping a house and fixing what he could", "a lifetime of small stories, deployed like tools",
                       "knowing every neighbour"],
               lost="his wife, the house and the street he knew",
               archetype="Sage", defence="Sublimation", traits=["cautious", "people_reader", "frail"],
               freud=(0.20, 0.55, 0.25)),
    "m7": dict(job="Street drug dealer", district="old_town",
               skills=["reading people fast without raising his voice", "pricing anything, including loyalty",
                       "keeping his own supply separate from the business"],
               lost="the street business, the supply and the old currency",
               archetype="Magician", defence="Rationalisation", traits=["people_reader", "night_owl", "cautious"],
               freud=(0.45, 0.40, 0.15)),
    "m8": dict(job="Criminal (did time for robbery)", district="pear_harbour",
               skills=["reading locks, guards and exits", "carrying weight and walking away from deals",
                       "spotting who wants something from you"],
               lost="his freedom to time inside and any trust in groups",
               archetype="Outlaw", defence="Projection", traits=["quiet_step", "scrapper", "stubborn"],
               freud=(0.60, 0.30, 0.10)),
    "m9": dict(job="Recovering addict (using since young)", district="old_town",
               skills=["working hard when clear", "confessing fast instead of lying badly",
                       "knowing exactly what he costs the group"],
               lost="the clean stretches, his health and the group's trust",
               archetype="Innocent", defence="Denial", traits=["tremor", "light_sleeper", "restless"],
               freud=(0.45, 0.20, 0.35)),
    "m10": dict(job="Functional alcoholic (drank through marriage and work)", district="west_district",
                skills=["kindness and generosity underneath", "clear-headed in a crisis", "a story he swears he has not told you"],
                lost="his marriage, his job and the years he drank through",
                archetype="Lover", defence="Denial", traits=["people_reader", "tremor", "stubborn"],
                freud=(0.40, 0.30, 0.30)),
}

# Verbal neuroticism (psychology.neuroticism) -> 0..1, most specific prefix first ("Low (suppressed)" reads as Low).
NEUROTICISM = [("Very low", 0.10), ("Low-medium", 0.35), ("Medium-low", 0.40), ("Medium-high", 0.65),
               ("High-medium", 0.65), ("High", 0.85), ("Medium", 0.50), ("Low", 0.20)]


def neuroticism_value(text, short):
    for prefix, value in NEUROTICISM:
        if text.startswith(prefix):
            return value
    raise RuntimeError("%s: no neuroticism value for %r" % (short, text))


def age_band(instruct, short):
    """The instruct's age phrase ("in her early thirties") -> EMAPersonaAgeBand. Preferred over the label's age
    words: M1's label says "mid 30s" but his instruct and background say an early-twenties student."""
    m = re.search(r"(early|mid|late)\s+(twenties|thirties|forties|fifties|sixties|seventies)", instruct)
    if not m:
        raise RuntimeError("%s: no age phrase in instruct %r" % (short, instruct[:60]))
    when, decade = m.groups()
    if decade == "twenties":
        return "YoungAdult"
    if decade == "thirties" or (decade == "forties" and when != "late"):
        return "Adult"
    if decade in ("forties", "fifties"):
        return "MiddleAged"
    return "Senior"


def build_rows(root=ROOT):
    """The 20 persona rows, joined personas.json <-> *_lines.json and checked against BACKGROUNDS. Raises on any gap."""
    personas = json.loads((root / "tools/P197_Voices_WaveOne/voices/personas.json").read_text(encoding="utf-8"))["personas"]
    if len(personas) != 20:
        raise RuntimeError("personas.json: expected 20 personas, got %d" % len(personas))
    rows = []
    for persona in personas:
        short_m = re.match(r"([fm]\d+)_", persona["id"])
        if not short_m:
            raise RuntimeError("personas.json: id %r has no short key" % persona["id"])
        short = short_m.group(1)
        if short not in BACKGROUNDS:
            raise RuntimeError("%s: no BACKGROUNDS entry" % short)
        spec = BACKGROUNDS[short]
        catalogue = json.loads((root / ("tools/P197_Voices_WaveOne/voices/%s_lines.json" % short)).read_text(encoding="utf-8"))
        character = catalogue["character"]
        if character["id"] != persona["id"]:
            raise RuntimeError("%s: catalogue id %r != personas.json id %r" % (short, character["id"], persona["id"]))
        if persona["sex"] not in ("F", "M") or persona["sex"][0].upper() != short[0].upper():
            raise RuntimeError("%s: sex %r disagrees with the key" % (short, persona["sex"]))
        psych = character["psychology"]
        for key in ("archetype", "neuroticism", "defence", "freud", "mantra", "shadow_wound"):
            if not str(psych.get(key, "")).strip():
                raise RuntimeError("%s: psychology.%s missing" % (short, key))
        if not str(character.get("background", "")).strip():
            raise RuntimeError("%s: character.background missing" % short)
        if spec["archetype"] not in ARCHETYPES:
            raise RuntimeError("%s: archetype %r is not an EMAPersonaArchetype" % (short, spec["archetype"]))
        if spec["defence"] not in DEFENCES:
            raise RuntimeError("%s: defence %r is not an EMAPersonaDefence" % (short, spec["defence"]))
        unknown = [t for t in spec["traits"] if t not in TRAIT_IDS]
        if unknown or not spec["traits"]:
            raise RuntimeError("%s: suggested traits %s outside the P109 table" % (short, unknown or spec["traits"]))
        weights = spec["freud"]
        if len(weights) != 3 or any(not 0.0 <= w <= 1.0 for w in weights) or abs(sum(weights) - 1.0) > 1e-6:
            raise RuntimeError("%s: freud weights %s do not sum to 1" % (short, weights))
        rows.append(dict(
            short=short, persona_id=short, voice_bank_id=character["id"], label=persona["label"],
            sex="Female" if persona["sex"] == "F" else "Male", age_band=age_band(persona["instruct"], short),
            former_job=spec["job"], home_district=spec["district"], implied_skills=spec["skills"],
            what_they_lost=spec["lost"], background_text=character["background"],
            archetype=spec["archetype"], archetype_text=psych["archetype"],
            neuroticism=neuroticism_value(psych["neuroticism"], short), neuroticism_text=psych["neuroticism"],
            defence=spec["defence"], defence_text=psych["defence"],
            id_weight=weights[0], ego_weight=weights[1], superego_weight=weights[2], freud_text=psych["freud"],
            mantra=psych["mantra"], shadow_wound=psych["shadow_wound"], suggested_traits=spec["traits"],
        ))
    if {r["short"] for r in rows} != set(BACKGROUNDS):
        raise RuntimeError("BACKGROUNDS keys and the catalogues differ: %s" % (set(BACKGROUNDS) ^ {r["short"] for r in rows},))
    return rows


def check():
    rows = build_rows()
    for r in rows:
        print("%-4s %-38s %-9s %-20s %-18s neuroticism %.2f mantra %r" % (
            r["short"], r["label"], r["sex"], r["archetype"], r["defence"], r["neuroticism"], r["mantra"]))
    print("PERSONAS check: %d rows, every catalogue joined, traits subset of the P109 table, freud weights sum to 1" % len(rows))
    return 0


def main():
    import unreal  # editor only; --check above stays runnable in plain python

    assets = unreal.EditorAssetLibrary
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    rows = build_rows()

    def py_names(cpp):
        out = []
        bare = cpp[1:] if re.match(r"^b[A-Z]", cpp) else None
        for base in ([bare] if bare else []) + [cpp]:
            out.append(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", base).lower())
            step = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", base)
            out.append(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", step).lower())
        return list(dict.fromkeys(out))

    def setp(obj, cpp, value):
        last = None
        for name in py_names(cpp):
            try:
                obj.set_editor_property(name, value)
                return name
            except Exception as err:  # wrong name, or a value of the wrong type: try the next spelling
                last = err
        raise RuntimeError("cannot set %s on %s: %s" % (cpp, obj.get_name(), last))

    def getp(obj, cpp):
        last = None
        for name in py_names(cpp):
            try:
                return obj.get_editor_property(name)
            except Exception as err:
                last = err
        raise RuntimeError("cannot read %s: %s" % (cpp, last))

    def enum(name, member):
        snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", member).upper()
        for cls_name in (name, "E" + name):
            cls = getattr(unreal, cls_name, None)
            if cls is None:
                continue
            for cand in (snake, member.upper()):
                if hasattr(cls, cand):
                    return getattr(cls, cand)
        raise RuntimeError("no enum unreal.%s member %s" % (name, member))

    def get_or_create(asset_name):
        full_path = "%s/%s" % (DATA, asset_name)
        if assets.does_asset_exist(full_path):
            asset = assets.load_asset(full_path)
        else:
            factory = unreal.DataAssetFactory()
            factory.set_editor_property("data_asset_class", unreal.MASurvivorPersonaData)
            asset = tools.create_asset(asset_name, DATA, unreal.MASurvivorPersonaData, factory)
        assert asset is not None and isinstance(asset, unreal.MASurvivorPersonaData), "%s: no MASurvivorPersonaData" % full_path
        return asset

    assets.make_directory(DATA)
    paths = []
    for r in rows:
        name = "DA_Persona_" + r["short"].upper()
        a = get_or_create(name)
        setp(a, "PersonaId", r["persona_id"])
        setp(a, "Label", r["label"])
        setp(a, "Sex", enum("MASurvivorSex", r["sex"]))
        setp(a, "AgeBand", enum("MAPersonaAgeBand", r["age_band"]))
        setp(a, "FormerJob", r["former_job"])
        setp(a, "HomeDistrict", r["home_district"])
        setp(a, "ImpliedSkills", list(r["implied_skills"]))
        setp(a, "WhatTheyLost", r["what_they_lost"])
        setp(a, "BackgroundText", r["background_text"])
        setp(a, "Archetype", enum("MAPersonaArchetype", r["archetype"]))
        setp(a, "ArchetypeText", r["archetype_text"])
        setp(a, "Neuroticism", float(r["neuroticism"]))
        setp(a, "NeuroticismText", r["neuroticism_text"])
        setp(a, "DefenceMechanism", enum("MAPersonaDefence", r["defence"]))
        setp(a, "DefenceText", r["defence_text"])
        setp(a, "IdWeight", float(r["id_weight"]))
        setp(a, "EgoWeight", float(r["ego_weight"]))
        setp(a, "SuperegoWeight", float(r["superego_weight"]))
        setp(a, "FreudText", r["freud_text"])
        setp(a, "Mantra", r["mantra"])
        setp(a, "ShadowWound", r["shadow_wound"])
        setp(a, "VoiceBankId", r["voice_bank_id"])
        setp(a, "SuggestedTraitIds", list(r["suggested_traits"]))
        if not assets.save_loaded_asset(a):
            raise RuntimeError("could not save %s" % name)
        paths.append((name, r))
        unreal.log("PERSONA %-4s %-9s archetype=%s defence=%s neuroticism=%.2f mantra=%r" % (
            r["short"], r["sex"], r["archetype"], r["defence"], r["neuroticism"], r["mantra"]))

    if len(paths) != 20:
        raise RuntimeError("expected 20 assets, built %d" % len(paths))
    for name, r in paths:  # reload from disk's point of view and check the key fields kept
        back = assets.load_asset("%s/%s" % (DATA, name))
        if back is None or not isinstance(back, unreal.MASurvivorPersonaData):
            raise RuntimeError("%s did not reload as MASurvivorPersonaData" % name)
        ok = (str(getp(back, "PersonaId")) == r["persona_id"] and str(getp(back, "VoiceBankId")) == r["voice_bank_id"]
              and abs(float(getp(back, "Neuroticism")) - r["neuroticism"]) < 1e-4
              and abs(float(getp(back, "IdWeight")) + float(getp(back, "EgoWeight"))
                      + float(getp(back, "SuperegoWeight")) - 1.0) < 1e-4
              and len(list(getp(back, "SuggestedTraitIds"))) == len(r["suggested_traits"])
              and len(list(getp(back, "ImpliedSkills"))) == len(r["implied_skills"]))
        if not ok:
            raise RuntimeError("%s reloaded with key fields missing" % name)
    unreal.log("PERSONAS seeded: 20 in %s" % DATA)


if __name__ == "__main__":
    if "--check" in sys.argv:
        raise SystemExit(check())
    main()
