"""S123: seeds /Game/Authored/Data (26 UPrimaryDataAssets) in the open editor. Safe to run again: it fills what is there.

    python tools/unreal/live.py run tools/unreal/seed_authored_data.py

2 survivor presets, 9 weapons, 10 fabrics, 5 loot tables. The numbers are the ones the game carried in code before S123:
Dice.cpp (skin, hair and wave 1 cloth tones, stat odds), GunRules.cpp Defs[] (the guns), Fabric.cpp (the dyes, as of 5fd36a9),
the loot defaults. Never calls quit_editor (it runs through live.py, which keeps the editor open).
"""
import re

import unreal

DATA = "/Game/Authored/Data"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


# ---- helpers -------------------------------------------------------------------------------------------------------------------
def py_names(cpp):
    """The Python spellings Unreal may give a C++ property: snake_case, a bool's leading b dropped."""
    out = []
    bare = cpp[1:] if re.match(r"^b[A-Z]", cpp) else None
    for base in ([bare] if bare else []) + [cpp]:
        out.append(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", base).lower())
        step = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", base)
        out.append(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", step).lower())
    seen = []
    for n in out:
        if n not in seen:
            seen.append(n)
    return seen


def setp(obj, cpp, value):
    """set_editor_property under whichever Python name the property has; returns the name used."""
    last = None
    for name in py_names(cpp):
        try:
            obj.set_editor_property(name, value)
            return name
        except Exception as err:  # wrong name, or a value of the wrong type: try the next spelling
            last = err
    raise RuntimeError("cannot set %s on %s: %s" % (cpp, obj.get_name() if hasattr(obj, "get_name") else obj, last))


def getp(obj, cpp):
    last = None
    for name in py_names(cpp):
        try:
            return obj.get_editor_property(name)
        except Exception as err:
            last = err
    raise RuntimeError("cannot read %s: %s" % (cpp, last))


def enum(name, member):
    for n in (name, "E" + name):
        e = getattr(unreal, n, None)
        if e is not None:
            return getattr(e, member.upper())
    raise RuntimeError("no enum unreal.%s" % name)


def get_or_create_data_asset(pkg_path, asset_name, asset_class):
    full_path = "%s/%s" % (pkg_path, asset_name)
    if assets.does_asset_exist(full_path):
        asset = assets.load_asset(full_path)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", asset_class)
        asset = tools.create_asset(asset_name, pkg_path, asset_class, factory)
    assert asset is not None and isinstance(asset, asset_class), "%s: no %s" % (full_path, asset_class.__name__)
    return asset


def pkg_of(object_path):
    return object_path.split(".")[0]


def exists(object_path):
    return assets.does_asset_exist(pkg_of(object_path))


def soft_text(v):
    """The path a soft pointer holds, "" if it is empty."""
    if v is None:
        return ""
    if hasattr(v, "is_null"):
        try:
            if v.is_null():
                return ""
        except Exception:
            pass
    if hasattr(v, "get_path_name"):
        try:
            return v.get_path_name()
        except Exception:
            pass
    s = str(v)
    if s in ("", "None") or 'asset_path_name: "None"' in s:
        return ""
    return s


WARNINGS = []


def warn(msg):
    WARNINGS.append(msg)
    unreal.log_warning("AUTHORED DATA " + msg)


def soft_object_candidates(path):
    """What a TSoftObjectPtr property may be given for a path: the loaded asset first, then the plain path."""
    out = []
    if exists(path):
        loaded = assets.load_asset(pkg_of(path))
        if loaded is not None:
            out.append(loaded)
    out.append(unreal.SoftObjectPath(path))
    return out


def set_soft_object(obj, cpp, path):
    if not exists(path):
        warn("%s.%s: %s is not in this project (run -Hero / -Dice); the path is kept anyway" % (obj.get_name(), cpp, path))
    last = None
    for cand in soft_object_candidates(path):
        try:
            setp(obj, cpp, cand)
        except Exception as err:
            last = err
            continue
        if soft_text(getp(obj, cpp)):
            return
    if exists(path):
        raise RuntimeError("%s.%s stayed empty for %s (%s)" % (obj.get_name(), cpp, path, last))
    warn("%s.%s: %s could not be stored" % (obj.get_name(), cpp, path))


def set_soft_object_array(obj, cpp, paths):
    if not paths:
        setp(obj, cpp, [])
        return
    for p in paths:
        if not exists(p):
            warn("%s.%s: %s is not in this project (run -Hero / -Dice); the path is kept anyway" % (obj.get_name(), cpp, p))
    attempts = [
        [soft_object_candidates(p)[0] for p in paths],  # loaded assets, the plain path where one is missing
        [unreal.SoftObjectPath(p) for p in paths],
    ]
    last = None
    for items in attempts:
        try:
            setp(obj, cpp, items)
        except Exception as err:
            last = err
            continue
        back = list(getp(obj, cpp))
        if len(back) == len(paths) and all(soft_text(b) for b in back):
            return
    missing = [p for p in paths if not exists(p)]
    if missing:
        warn("%s.%s: stored %d of %d (missing: %s)" % (obj.get_name(), cpp, len(list(getp(obj, cpp))), len(paths), missing[:2]))
        return
    raise RuntimeError("%s.%s did not keep its %d entries (%s)" % (obj.get_name(), cpp, len(paths), last))


def set_soft_class(obj, cpp, class_path):
    if not exists(class_path.rsplit("_C", 1)[0] if class_path.endswith("_C") else class_path):
        warn("%s.%s: %s is not in this project (run -Hero); the path is kept anyway" % (obj.get_name(), cpp, class_path))
    cands = []
    try:
        cls = unreal.load_class(None, class_path)
        if cls is not None:
            cands.append(cls)
    except Exception:
        pass
    for maker in ("SoftClassPath", "SoftObjectPath"):
        ctor = getattr(unreal, maker, None)
        if ctor is not None:
            cands.append(ctor(class_path))
    last = None
    for cand in cands:
        try:
            setp(obj, cpp, cand)
        except Exception as err:
            last = err
            continue
        if soft_text(getp(obj, cpp)):
            return
    if cands and exists(class_path.rsplit("_C", 1)[0]):
        raise RuntimeError("%s.%s stayed empty for %s (%s)" % (obj.get_name(), cpp, class_path, last))
    warn("%s.%s: %s could not be stored" % (obj.get_name(), cpp, class_path))


def lin(r, g, b):
    return unreal.LinearColor(r, g, b, 1.0)


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(text):
    r, g, b = (int(text[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return lin(srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b))


def scaled(c, by, plus=0.0):
    return unreal.LinearColor(c.r * by + plus, c.g * by + plus, c.b * by + plus, 1.0)


def check_close(label, got, want, tol=1e-4):
    if abs(float(got) - float(want)) > tol:
        raise RuntimeError("%s: read back %s, wanted %s" % (label, got, want))


def save(asset):
    if not assets.save_loaded_asset(asset):
        raise RuntimeError("could not save %s" % asset.get_name())


# ---- 1. survivors ----------------------------------------------------------------------------------------------------------------
SKILL_STAR_WEIGHTS = [3, 6, 5, 3, 2, 1]  # Dice.cpp Of20: {0,0,0, 1 x6, 2 x5, 3 x3, 4 x2, 5}
SKIN_TONES = [(1.12, 1.10, 1.09), (1.0, 1.0, 1.0), (0.84, 0.74, 0.66), (0.64, 0.50, 0.41), (0.52, 0.38, 0.30), (0.39, 0.28, 0.22)]  # 12-14: the two darkest lifted (they read as silhouettes on the wave-2 body under the night light)
HAIR_TONES = [  # name, melanin, redness, white, weight (HairOf14: {0,0,0, 1,1,1, 2,2, 3, 4, 5,5, 6, 7})
    ("Black", 1.00, 0.00, 0.00, 3), ("Dark brown", 0.75, 0.25, 0.00, 3), ("Brown", 0.52, 0.35, 0.00, 2),
    ("Auburn", 0.55, 0.90, 0.00, 1), ("Ginger", 0.40, 1.00, 0.00, 1), ("Dark blonde", 0.28, 0.25, 0.00, 2),
    ("Blonde", 0.16, 0.18, 0.00, 1), ("Grey", 0.55, 0.05, 0.85, 1)]
WAVE1_CLOTH = [(0.035, 0.035, 0.042), (0.070, 0.088, 0.034), (0.030, 0.065, 0.150), (0.200, 0.055, 0.024), (0.310, 0.240, 0.140),
               (0.520, 0.500, 0.460), (0.095, 0.012, 0.022), (0.150, 0.150, 0.160), (0.015, 0.085, 0.095), (0.008, 0.008, 0.009)]
WAVE1_BOTTOM_IDX = [2, 0, 4, 7, 1, 9]
WAVE1_BOOTS = [(0.060, 0.028, 0.012), (0.007, 0.007, 0.008), (0.190, 0.115, 0.050)]

# P109: the 24 rolled traits, the same table as MASurvivorData.cpp's DefaultTraitTable (seeded into both presets).
# id, display, kind, conflicts, cardio, wits, fighting, shooting, max_health, max_stamina,
# stamina_cost, search_speed, crouch_noise, melee_power, recoil, reload_time, scope_sway (1 = no change).
TRAITS = [
    ("steady_hands", "Steady Hands", "Positive", ["tremor", "hot_temper"], 0, 0, 0, 1, 0, 0, 1.0, 1.0, 1.0, 1.0, 0.9, 1.0, 0.9),
    ("quiet_step", "Quiet Step", "Positive", ["clumsy", "hot_temper"], 0, 1, 0, 0, 0, 0, 1.0, 1.0, 0.8, 1.0, 1.0, 1.0, 1.0),
    ("pack_mule", "Pack Mule", "Positive", ["bad_knee", "asthma", "frail"], 1, 0, 0, 0, 0, 15, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("former_medic", "Former Medic", "Positive", [], 0, 1, 0, 0, 10, 0, 1.0, 1.15, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("track_sprinter", "Track Sprinter", "Positive", ["bad_knee", "asthma", "frail"], 1, 0, 0, 0, 0, 10, 0.9, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("warehouse_lifter", "Warehouse Lifter", "Positive", ["bad_knee", "frail"], 0, 0, 1, 0, 0, 10, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("scrapper", "Scrapper", "Positive", ["clumsy"], 0, 0, 1, 0, 0, 0, 1.0, 1.0, 1.0, 1.1, 1.0, 1.0, 1.0),
    ("eagle_eyes", "Eagle Eyes", "Positive", ["poor_eyesight"], 0, 0, 0, 1, 0, 0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.8),
    ("night_owl", "Night Owl", "Neutral", ["light_sleeper"], 0, 0, 0, 0, 0, 0, 1.1, 1.15, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("tinkerer", "Tinkerer", "Neutral", ["tremor"], 0, 0, 0, 0, 0, 0, 1.0, 1.05, 1.0, 0.95, 1.0, 0.85, 1.0),
    ("people_reader", "People Reader", "Neutral", [], 0, 1, -1, 0, 0, 0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("early_riser", "Early Riser", "Neutral", ["light_sleeper"], 0, 0, 0, 0, 0, 0, 0.9, 0.95, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("stubborn", "Stubborn", "Neutral", ["cautious"], 0, 0, 0, 0, 10, 0, 1.1, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("cautious", "Cautious", "Neutral", ["stubborn", "hot_temper"], 0, 0, 0, 0, 0, 0, 1.0, 1.0, 0.85, 0.9, 1.0, 1.0, 1.0),
    ("restless", "Restless", "Neutral", ["bad_knee", "light_sleeper"], 1, 0, 0, 0, 0, -10, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("meticulous", "Meticulous", "Neutral", ["hot_temper"], 0, 0, 0, 0, 0, 0, 1.0, 1.1, 1.0, 1.0, 1.0, 1.1, 1.0),
    ("bad_knee", "Bad Knee", "Flaw", ["pack_mule", "warehouse_lifter", "track_sprinter"], -1, 0, 0, 0, 0, -10, 1.15, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("poor_eyesight", "Poor Eyesight", "Flaw", ["eagle_eyes"], 0, 0, 0, -1, 0, 0, 1.0, 1.0, 1.0, 1.0, 1.1, 1.0, 1.3),
    ("clumsy", "Clumsy", "Flaw", ["quiet_step", "scrapper"], 0, 0, -1, 0, 0, 0, 1.0, 1.0, 1.2, 0.9, 1.0, 1.0, 1.0),
    ("asthma", "Asthma", "Flaw", ["track_sprinter", "pack_mule"], -1, 0, 0, 0, 0, -15, 1.2, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("light_sleeper", "Light Sleeper", "Flaw", ["night_owl", "early_riser", "restless"], 0, 1, 0, 0, 0, -10, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    ("tremor", "Tremor", "Flaw", ["steady_hands", "tinkerer"], 0, 0, 0, -1, 0, 0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.15, 1.25),
    ("hot_temper", "Hot Temper", "Flaw", ["steady_hands", "quiet_step", "cautious"], 0, 0, 1, 0, 0, 0, 1.0, 1.0, 1.2, 1.0, 1.15, 1.0, 1.0),
    ("frail", "Frail", "Flaw", ["pack_mule", "warehouse_lifter", "track_sprinter"], 0, 0, -1, 0, -15, 0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
]

GROOMS = "/MetaHumanCharacter/Optional/Grooms/GroomAssets"
HERO = "/Game/Characters/Hero/MetaHumans"


def groom_path(folder, style):
    return "%s/%s/%s/%s.%s" % (GROOMS, folder, style, style, style)


def binding_path(root, style):
    return "%s/%s_Binding.%s_Binding" % (root, style, style)


FEMALE_HAIR = ["Hair_M_SideSweptFringe", "Hair_L_Straight", "Hair_L_StraightBangs", "Hair_M_BobStraight", "Hair_M_Layered",
               "Hair_M_BobCurly", "Hair_S_Pixie", "Hair_S_LowPonytail", "Hair_S_UpdoBuns", "Hair_S_Cornrows"]
MALE_HAIR = ["Hair_S_SlickBack", "Hair_S_Casual", "Hair_S_BuzzCut", "Hair_S_CurlyFade", "Hair_S_AfroFade", "Hair_S_Messy",
             "Hair_S_RecedeMessy", "Hair_S_CoilBuzzCut", "Hair_S_360Waves", "Hair_M_SideSweptFringe"]
def _hair_roster(sex):
    """HS01: Astra's roll order for one sex from assets/hair/hair_roster.json: (skeletal meshes, material instances) as /Game paths."""
    import json
    import os
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data = json.load(open(os.path.join(root, "assets", "hair", "hair_roster.json"), encoding="utf-8"))
    names = data["dice_roll_female" if sex == "F" else "dice_roll_male"]
    by_name = {st["asset_name"]: st for st in data["styles"]}
    base = "/Game/Authored/Characters/Hair"
    meshes = ["%s/Roster/%s/%s.%s" % (base, sex, n, n) for n in names]
    mats = ["%s/Instances/%s/%s.%s" % (base, sex, by_name[n]["material_instance"], by_name[n]["material_instance"]) for n in names]
    return meshes, mats


W2 = "/Game/Authored/Characters/BodyWave2"
MALE_BEARDS = [("Beards", "Beard_S_Stubble"), ("Beards", "Goatee_S_ChinStrap"), ("Beards", "Beard_S_Full"),
               ("Beards", "Beard_S_Uneven"), ("Mustaches", "Mustache_S_Full"), ("Beards", "Goatee_S_SoulpatchStrip")]

SURVIVORS = [
    dict(asset="DA_Survivor_Female", id="Female", male=False, min_h=158.0, max_h=182.0, built=169.8, beard=0.0, skirt=0.2,
         cls=HERO + "/MHC_HeroFemale/BP_MHC_HeroFemale.BP_MHC_HeroFemale_C",
         body=HERO + "/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh.SKM_MHC_HeroFemale_BodyMesh",
         hair_mat=HERO + "/MHC_HeroFemale/Grooms/MI_WI_Hair_M_SideSweptFringe_Hair.MI_WI_Hair_M_SideSweptFringe_Hair",
         hair_grooms=[groom_path("Hair", s) for s in FEMALE_HAIR],
         hair_bindings=[binding_path("/Game/Dice/Hair", s) for s in FEMALE_HAIR],
         beard_grooms=[], beard_bindings=[],
         hair_meshes=_hair_roster("F"),
         w2_body=W2 + "/SKM_W2_Female.SKM_W2_Female", w2_skins=[W2 + "/MI_W2_Female.MI_W2_Female", W2 + "/MI_W2_Female_Black.MI_W2_Female_Black"]),
    dict(asset="DA_Survivor_Male", id="Male", male=True, min_h=168.0, max_h=192.0, built=178.9, beard=0.55, skirt=0.0,
         cls=HERO + "/MHC_HeroMale/BP_MHC_HeroMale.BP_MHC_HeroMale_C",
         body=HERO + "/MHC_HeroMale/Body/SKM_MHC_HeroMale_BodyMesh.SKM_MHC_HeroMale_BodyMesh",
         hair_mat=HERO + "/MHC_HeroMale/Grooms/MI_WI_Hair_S_SlickBack_Hair.MI_WI_Hair_S_SlickBack_Hair",
         hair_grooms=[groom_path("Hair", s) for s in MALE_HAIR],
         hair_bindings=[binding_path("/Game/Dice/Male/Hair", s) for s in MALE_HAIR],
         beard_grooms=[groom_path(f, b) for f, b in MALE_BEARDS],
         beard_bindings=[binding_path("/Game/Dice/Male/Beard", b) for _, b in MALE_BEARDS],
         hair_meshes=_hair_roster("M"),
         w2_body=W2 + "/SKM_W2_Male.SKM_W2_Male", w2_skins=[W2 + "/MI_W2_Male.MI_W2_Male", W2 + "/MI_W2_Male_Black.MI_W2_Male_Black"]),
]


def make_trait(t):
    (tid, display, kind, conflicts, cardio, wits, fighting, shooting, max_health, max_stamina,
     stamina_cost, search_speed, crouch_noise, melee_power, recoil, reload_time, scope_sway) = t
    e = unreal.MASurvivorTrait()
    setp(e, "Id", tid)
    setp(e, "DisplayText", display)
    setp(e, "Kind", enum("MASurvivorTraitKind", kind))
    setp(e, "ConflictsWith", list(conflicts))
    setp(e, "CardioModifier", cardio)
    setp(e, "WitsModifier", wits)
    setp(e, "FightingModifier", fighting)
    setp(e, "ShootingModifier", shooting)
    setp(e, "MaxHealthModifier", float(max_health))
    setp(e, "MaxStaminaModifier", float(max_stamina))
    setp(e, "StaminaCostMultiplier", float(stamina_cost))
    setp(e, "SearchSpeedMultiplier", float(search_speed))
    setp(e, "CrouchNoiseMultiplier", float(crouch_noise))
    setp(e, "MeleePowerMultiplier", float(melee_power))
    setp(e, "RecoilMultiplier", float(recoil))
    setp(e, "ReloadTimeMultiplier", float(reload_time))
    setp(e, "ScopeSwayMultiplier", float(scope_sway))
    return e


def seed_survivor(spec):
    a = get_or_create_data_asset(DATA + "/Survivors", spec["asset"], unreal.MASurvivorPresetData)
    setp(a, "PresetId", spec["id"])
    setp(a, "bMale", spec["male"])
    setp(a, "MinHeightCm", spec["min_h"])
    setp(a, "MaxHeightCm", spec["max_h"])
    setp(a, "BuiltHeightCm", spec["built"])
    setp(a, "MinAge", 18)
    setp(a, "MaxAge", 45)
    setp(a, "BaseMaxHealth", 100.0)
    setp(a, "BaseMaxStamina", 100.0)
    setp(a, "BeardChance", spec["beard"])
    setp(a, "SkirtChance", spec["skirt"])
    for stat in ("Cardio", "Wits", "Fighting", "Shooting"):
        setp(a, "Min" + stat, 0)
        setp(a, "Max" + stat, 5)
    setp(a, "SkillStarWeights", list(SKILL_STAR_WEIGHTS))
    setp(a, "SkinTones", [lin(*c) for c in SKIN_TONES])
    tones = []
    for name, melanin, redness, white, weight in HAIR_TONES:
        t = unreal.MASurvivorHairTone()
        setp(t, "Name", name)
        setp(t, "Melanin", melanin)
        setp(t, "Redness", redness)
        setp(t, "White", white)
        setp(t, "Weight", weight)
        tones.append(t)
    setp(a, "HairTones", tones)
    setp(a, "Wave1ClothTones", [lin(*c) for c in WAVE1_CLOTH])
    setp(a, "Wave1BottomToneIndices", list(WAVE1_BOTTOM_IDX))
    setp(a, "Wave1BootTones", [lin(*c) for c in WAVE1_BOOTS])
    setp(a, "Traits", [make_trait(t) for t in TRAITS])  # P109: the same 24 as the built-in table
    set_soft_class(a, "CharacterClass", spec["cls"])
    set_soft_object(a, "BodyMesh", spec["body"])
    set_soft_object(a, "HairMaterial", spec["hair_mat"])
    set_soft_object_array(a, "HairGrooms", spec["hair_grooms"])
    set_soft_object_array(a, "HairBindings", spec["hair_bindings"])
    set_soft_object_array(a, "HairMeshes", spec["hair_meshes"][0])  # HS01
    set_soft_object_array(a, "HairMeshMaterials", spec["hair_meshes"][1])
    set_soft_object(a, "Wave2Body", spec["w2_body"])
    set_soft_object_array(a, "Wave2BodySkins", spec["w2_skins"])
    setp(a, "Wave2BlackFromSkin", 3)
    set_soft_object_array(a, "BeardGrooms", spec["beard_grooms"])
    set_soft_object_array(a, "BeardBindings", spec["beard_bindings"])
    check_close(spec["asset"] + " BuiltHeightCm", getp(a, "BuiltHeightCm"), spec["built"])
    save(a)
    return a


# ---- 2. weapons (GunRules.cpp Defs[0..8]) ----------------------------------------------------------------------------------------
CALIBRES = ["9x19", "57x28", "58x42", "762x39", "9x39", "12ga", "338", "762x54r"]
# id, name, interval, mag, reload, shells, cycle, pellets, pellet spread, spread, ads spread, recoil, side, ads fov, scoped,
# carry high, range, push, draw, raise, lower, flash, casing, modes, calibre, damage
GUNS = [
    ("p19", "P19", 0.14, 15, 1.4, False, "Blowback", 1, 0.0, 0.012, 0.003, 0.012, 0.5, 62, False, True, 80, 0.55, 0.25, 0.16, 0.11, "Round", "Pistol", ["Semi"], 0, 28),
    ("p90", "P90", 0.067, 50, 2.2, False, "Blowback", 1, 0.0, 0.022, 0.008, 0.006, 0.8, 60, False, True, 90, 0.45, 0.3, 0.19, 0.12, "Round", "Pistol", ["Auto", "Semi"], 1, 24),
    ("type95", "Type 95", 0.092, 30, 2.4, False, "Blowback", 1, 0.0, 0.016, 0.004, 0.009, 0.5, 55, False, True, 120, 0.7, 0.35, 0.22, 0.14, "Forked", "Rifle", ["Auto", "Semi", "Burst"], 2, 35),
    ("ak47", "AK47", 0.1, 30, 2.5, False, "Blowback", 1, 0.0, 0.02, 0.005, 0.013, 0.7, 55, False, False, 120, 0.85, 0.35, 0.24, 0.15, "Forked", "Rifle", ["Auto", "Semi"], 3, 42),
    ("asval", "AS Val", 0.067, 20, 2.2, False, "Blowback", 1, 0.0, 0.014, 0.003, 0.007, 0.4, 55, False, True, 90, 0.65, 0.33, 0.21, 0.13, "None", "Rifle", ["Auto", "Semi"], 4, 34),
    ("usas12", "USAS-12", 0.24, 10, 3.0, False, "Blowback", 7, 0.07, 0.01, 0.005, 0.03, 0.6, 62, False, False, 40, 0.5, 0.48, 0.3, 0.18, "Ball", "Shell", ["Auto", "Semi"], 5, 18),
    ("spas12", "SPAS-12", 0.75, 8, 0.5, True, "Pump", 8, 0.055, 0.01, 0.005, 0.045, 0.4, 62, False, False, 40, 0.55, 0.45, 0.3, 0.18, "Ball", "Shell", ["Semi"], 5, 20),
    ("t5000", "Orsis T-5000", 1.3, 5, 3.2, False, "Bolt", 1, 0.0, 0.03, 0.0, 0.06, 0.3, 18, True, False, 250, 3.2, 0.55, 0.36, 0.2, "Jets", "Sniper", ["Semi"], 6, 95),
    ("dragunov", "Dragunov", 0.38, 10, 2.8, False, "Blowback", 1, 0.0, 0.025, 0.0005, 0.035, 0.4, 22, True, False, 250, 2.2, 0.5, 0.32, 0.19, "Jets", "Sniper", ["Semi"], 7, 75),
]


def seed_weapon(g):
    (wid, name, interval, mag, reload_s, shells, cycle, pellets, pspread, spread, ads_spread, recoil, side, fov, scoped, high,
     rng, push, draw, raise_s, lower_s, flash, casing, modes, calibre, damage) = g
    a = get_or_create_data_asset(DATA + "/Weapons", "DA_Weapon_" + wid, unreal.MAWeaponData)
    setp(a, "WeaponId", wid)
    setp(a, "DisplayName", name)
    setp(a, "MagazineSize", mag)
    setp(a, "AmmoType", CALIBRES[calibre])
    setp(a, "BaseDamage", float(damage))
    setp(a, "FireRateRpm", round(60.0 / interval, 2))
    setp(a, "AdsRaiseSeconds", raise_s)
    setp(a, "AdsLowerSeconds", lower_s)
    setp(a, "ScopeMagnification", 6.0 if wid == "t5000" else (4.0 if wid == "dragunov" else 1.0))
    setp(a, "bCanSuppress", wid != "asval")
    setp(a, "ReloadSeconds", reload_s)
    setp(a, "bReloadSingleShell", shells)
    setp(a, "AmmoCalibreIndex", calibre)
    setp(a, "CycleType", enum("MAWeaponCycle", cycle))
    setp(a, "Pellets", pellets)
    setp(a, "PelletSpread", pspread)
    setp(a, "HipSpread", spread)
    setp(a, "AdsSpread", ads_spread)
    setp(a, "RecoilPitch", recoil)
    setp(a, "RecoilSide", side)
    setp(a, "RangeMeters", float(rng))
    setp(a, "ImpulsePush", push)
    setp(a, "FlashType", enum("MAWeaponFlash", flash))
    setp(a, "CasingType", enum("MAWeaponCasing", casing))
    setp(a, "FireModes", [enum("MAWeaponFireMode", m) for m in modes])
    setp(a, "AdsFov", float(fov))
    setp(a, "bScoped", scoped)
    setp(a, "bCarryHigh", high)
    setp(a, "DrawSeconds", draw)
    # WeaponMesh stays empty: the guns are drawn from assets/guns/*.glb by NightGuns, not from a skeletal mesh.
    check_close(wid + " FireRateRpm", getp(a, "FireRateRpm"), round(60.0 / interval, 2), 1e-2)
    save(a)
    return a


# ---- 3. fabrics (the dyes of Fabric.cpp at 5fd36a9, sRGB hex, as the game turned them to linear) ------------------------------------
# word, A, B (None: tonal), C (None: tonal / halfway), weight
DENIM = [("black", "232326", "4C4C50", None, 38), ("washed black", "3A3A3D", "6E6E72", None, 28), ("charcoal", "4A4B4F", "7A7A7E", None, 18),
         ("grey", "6A6B6E", "9C9C9E", None, 8), ("stone", "8E8A80", "B8B4AA", None, 4)]
TWILL = [("khaki", "8C8470", None, None, 26), ("stone", "77746C", None, None, 22), ("charcoal", "38393C", None, None, 20),
         ("dark brown", "3A2F27", None, None, 16), ("black", "232325", None, None, 16)]
CANVAS = [("brown", "5E4A38", None, None, 26), ("sand", "85795F", None, None, 20), ("charcoal", "3C3D40", None, None, 20),
          ("black", "222224", None, None, 16), ("stone grey", "6F6E69", None, None, 18)]
JERSEY = [("heather grey", "8E8E8E", None, None, 22), ("off-white", "D6D0C2", None, None, 20), ("faded black", "2E2E31", None, None, 18),
          ("charcoal", "424346", None, None, 14), ("oatmeal", "B4A88F", None, None, 12), ("taupe", "6F655B", None, None, 8),
          ("dark brown", "3A2F28", None, None, 6)]
HENLEY = [("oatmeal", "B4A88F", None, None, 26), ("grey", "7D7D7D", None, None, 22), ("charcoal", "3B3C3F", None, None, 22),
          ("black", "252527", None, None, 16), ("taupe", "70665C", None, None, 14)]
FLANNEL = [("charcoal plaid", "45464A", "161618", "9A9A9C", 24), ("black and grey plaid", "85858A", "19191B", "C8C8C6", 22),
           ("off-white plaid", "CFC8B8", "4A4540", "1E1C1A", 18), ("dark brown plaid", "4A3A2E", "1E1813", "A08A6C", 20),
           ("tan plaid", "9A8566", "4C3D2E", "E0D6C2", 16)]
POLO = [("grey", "A2A3A5", None, None, 24), ("black", "232325", None, None, 22), ("charcoal", "3E3F43", None, None, 20),
        ("off-white", "D3CDBF", None, None, 14), ("taupe", "6F655B", None, None, 12), ("dark brown", "3A2F28", None, None, 8)]
FLEECE = [("heather grey", "8A8A8C", None, None, 24), ("charcoal", "3A3B3E", None, None, 22), ("black", "202022", None, None, 18),
          ("dark brown", "3A2F29", None, None, 14), ("oatmeal", "B3A894", None, None, 14), ("taupe", "6C645B", None, None, 8)]
LEATHER_JACKET = [("black", "1B1B1C", None, None, 40), ("dark brown", "3C2B21", None, None, 32), ("tan", "6E5440", None, None, 18),
                  ("espresso", "261D18", None, None, 10)]
BOOTS = [("dark brown", "3C2B21", None, None, 45), ("black", "1C1C1C", None, None, 35), ("wheat nubuck", "86705A", None, None, 20)]

# asset suffix, fabric id, base material, dyes, thread follows cloth, tiles per metre, tonal B rule
FABRICS = [
    ("Denim", "denim", "denim", DENIM, False, 1.0, "default"),
    ("Twill", "twill", "twill", TWILL, False, 1.0, "weft"),
    ("Canvas", "canvas", "canvas", CANVAS, False, 1.0, "weft"),
    ("Jersey", "jersey", "jersey", JERSEY, True, 1.0, "default"),
    ("Rib", "rib", "rib", HENLEY, True, 1.0, "default"),
    ("Flannel", "flannel", "flannel", FLANNEL, True, 1.0, "default"),
    ("Fleece", "fleece", "fleece", FLEECE, False, 1.0, "default"),
    ("Leather", "leather", "leather", LEATHER_JACKET, False, 1.0, "leather"),
    ("LeatherBoots", "leather_boots", "leather", BOOTS, False, 0.3, "leather"),
    ("Pique", "pique", "pique", POLO, True, 1.0, "default"),
]


def make_dye(fabric_id, rule, dye):
    word, a_hex, b_hex, c_hex, weight = dye
    A = hex_lin(a_hex)
    if b_hex:
        B = hex_lin(b_hex)
    elif rule == "leather":
        B = scaled(A, 1.8, 0.01)
    elif rule == "weft":
        B = scaled(A, 1.12)
    else:
        B = scaled(A, 1.3, 0.01)
    if c_hex:
        C = hex_lin(c_hex)
    elif fabric_id == "flannel":  # all five state theirs; the game's halfway-by-HSV stand-in is not needed
        raise RuntimeError("flannel %s: no C" % word)
    else:
        C = scaled(A, 0.7)
    e = unreal.MAFabricDyeEntry()
    setp(e, "Word", word)
    setp(e, "ColorA", A)
    setp(e, "ColorB", B)
    setp(e, "ColorC", C)
    setp(e, "Weight", float(weight))
    return e


def seed_fabric(spec):
    suffix, fabric_id, material, dyes, thread, tiles, rule = spec
    a = get_or_create_data_asset(DATA + "/Fabrics", "DA_Fabric_" + suffix, unreal.MAFabricData)
    setp(a, "FabricId", fabric_id)
    set_soft_object(a, "BaseMaterial", "/Game/Dice/Fabric/MI_G_%s.MI_G_%s" % (material, material))
    setp(a, "Palette", [make_dye(fabric_id, rule, d) for d in dyes])
    setp(a, "bMatchThreadToCloth", thread)
    setp(a, "TilesPerMScale", tiles)
    if len(getp(a, "Palette")) != len(dyes):
        raise RuntimeError("DA_Fabric_%s: palette not kept" % suffix)
    check_close("DA_Fabric_%s tiles" % suffix, getp(a, "TilesPerMScale"), tiles)
    save(a)
    return a


# ---- 4. loot tables ---------------------------------------------------------------------------------------------------------------
ITEM_NAMES = {"Bandage": "Bandage", "Ammo_9mm": "9mm Ammo", "Ammo_762": "7.62 Ammo", "CannedFood": "Canned Food",
              "WaterBottle": "Water Bottle", "KitchenKnife": "Kitchen Knife", "Painkillers": "Painkillers", "ClothRag": "Cloth Rag",
              "Battery": "Battery", "Flashlight": "Flashlight"}
LOOT = [  # asset suffix, TableId, min rolls, max rolls, (item, min qty, max qty, weight)
    ("Default", "Default", 1, 2, [("Bandage", 1, 2, 3), ("Ammo_9mm", 6, 15, 3), ("CannedFood", 1, 2, 3), ("WaterBottle", 1, 1, 2)]),
    ("Kitchen", "Kitchen", 1, 3, [("CannedFood", 1, 2, 5), ("WaterBottle", 1, 2, 4), ("Bandage", 1, 1, 1), ("KitchenKnife", 1, 1, 1)]),
    ("Bedroom", "Bedroom", 1, 2, [("Bandage", 1, 2, 4), ("Painkillers", 1, 2, 3), ("Ammo_9mm", 4, 10, 2), ("ClothRag", 1, 3, 3)]),
    ("Living", "Living", 1, 2, [("Bandage", 1, 2, 3), ("Ammo_9mm", 5, 12, 3), ("Battery", 1, 2, 3), ("CannedFood", 1, 1, 2)]),
    ("Office", "Office", 1, 2, [("Battery", 1, 3, 4), ("Bandage", 1, 2, 3), ("Ammo_762", 5, 15, 2), ("Flashlight", 1, 1, 1)]),
]


def seed_loot(spec):
    suffix, table_id, min_rolls, max_rolls, items = spec
    a = get_or_create_data_asset(DATA + "/Loot", "DA_Loot_" + suffix, unreal.MALootTableData)
    setp(a, "TableId", table_id)
    setp(a, "MinRolls", min_rolls)
    setp(a, "MaxRolls", max_rolls)
    entries = []
    for item, lo, hi, weight in items:
        e = unreal.MALootEntry()
        setp(e, "ItemId", item)
        setp(e, "DisplayName", ITEM_NAMES[item])
        setp(e, "MinQty", lo)
        setp(e, "MaxQty", hi)
        setp(e, "Weight", float(weight))
        entries.append(e)
    setp(a, "Entries", entries)
    if len(getp(a, "Entries")) != len(items):
        raise RuntimeError("DA_Loot_%s: entries not kept" % suffix)
    save(a)
    return a


# ---- run ---------------------------------------------------------------------------------------------------------------------------
def main():
    for folder in ("Survivors", "Weapons", "Fabrics", "Loot"):
        assets.make_directory("%s/%s" % (DATA, folder))
    paths = []
    for s in SURVIVORS:
        seed_survivor(s)
        paths.append(("%s/Survivors/%s" % (DATA, s["asset"]), unreal.MASurvivorPresetData))
    for g in GUNS:
        seed_weapon(g)
        paths.append(("%s/Weapons/DA_Weapon_%s" % (DATA, g[0]), unreal.MAWeaponData))
    for f in FABRICS:
        seed_fabric(f)
        paths.append(("%s/Fabrics/DA_Fabric_%s" % (DATA, f[0]), unreal.MAFabricData))
    for l in LOOT:
        seed_loot(l)
        paths.append(("%s/Loot/DA_Loot_%s" % (DATA, l[0]), unreal.MALootTableData))

    # reload everything from disk's point of view and check the key fields
    if len(paths) != 26:
        raise RuntimeError("expected 26 assets, built %d" % len(paths))
    for path, cls in paths:
        back = assets.load_asset(path)
        if back is None or not isinstance(back, cls):
            raise RuntimeError("%s did not reload as %s" % (path, cls.__name__))
        if cls is unreal.MASurvivorPresetData:
            ok = str(getp(back, "PresetId")) in ("Female", "Male") and len(getp(back, "HairGrooms")) == 10 and len(getp(back, "HairTones")) == 8 and len(getp(back, "Traits")) == 24
        elif cls is unreal.MAWeaponData:
            ok = str(getp(back, "WeaponId")) != "None" and getp(back, "MagazineSize") > 0 and len(getp(back, "FireModes")) >= 1
        elif cls is unreal.MAFabricData:
            ok = str(getp(back, "FabricId")) != "None" and len(getp(back, "Palette")) >= 3
        else:
            ok = str(getp(back, "TableId")) != "None" and len(getp(back, "Entries")) == 4
        if not ok:
            raise RuntimeError("%s reloaded with key fields missing" % path)
    if WARNINGS:
        unreal.log_warning("AUTHORED DATA: %d warnings (missing source assets or soft paths kept unresolved); see above" % len(WARNINGS))
    unreal.log("AUTHORED DATA seeded: 2 survivors, 9 weapons, 10 fabrics, 5 loot tables")


main()
