"""P035 (S045): seeds the six UMAZombieArchetypeData assets into /Game/Authored/Data/Zombies in the open editor.
Safe to run again: it fills what is there.

    python tools/unreal/live.py run tools/P035_ZombieLook_WaveOne/zombies/seed_zombie_data.py

or headless, without an editor (P063; through the Unreal slot):

    python tools\\night\\turn.py --ue -- "<UE>\\Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe" "<repo>\\unreal\\MakeAlive.uproject"
        -run=pythonscript "-script=<repo>/tools/P035_ZombieLook_WaveOne/zombies/seed_zombie_data.py" -unattended -nosplash -nopause -NoSound

Proof: "ZOMBIE DATA 6 archetypes in /Game/Authored/Data/Zombies"; the next game start logs "DATA loaded: ... 6 zombie
archetypes". The folder must stay /Game/Authored/Data/Zombies: MADataRegistry and DefaultGame.ini scan that path.
Never calls quit_editor (it runs through live.py, which keeps the editor open). Speeds are cm/s, damage is the survivor's
100-point health scale.
GauntMorphWeight and HunchPitchDegrees follow library/references/ref_body_zombie.jpg (the Screamer is closest to it). Limb thresholds are in the order Head, L arm, R arm, L leg, R leg.
"""
import re

import unreal

FOLDER = "/Game/Authored/Data/Zombies"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

HELMET, VEST = 1, 2


def py_names(cpp):
    bare = cpp[1:] if re.match(r"^b[A-Z]", cpp) else None
    out = []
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
            return
        except Exception as err:
            last = err
    raise RuntimeError("cannot set %s: %s" % (cpp, last))


def pool(civilian=0.0, office=0.0, work=0.0, security=0.0, medical=0.0):
    p = unreal.MAZombieOccupationPool()
    for k, v in (("Civilian", civilian), ("Office", office), ("Work", work), ("Security", security), ("Medical", medical)):
        setp(p, k, float(v))
    return p


# name: (class member, fields)
ARCHETYPES = {
    "DA_Zombie_Shambler": ("SHAMBLER", dict(
        MaxHealth=100, HeadshotMultiplier=3.0, LimbSeverDamageThresholds=[40, 45, 45, 55, 55], PoiseStaggerThreshold=25,
        WalkSpeed=90, ChaseSpeed=150, HearingSensitivity=1.0, AngerGainScale=1.0, AngerHalfLifeSeconds=14,
        GauntMorphWeight=0.7, HunchPitchDegrees=25,
        BiteDamage=15, ClawDamage=10, InfectionPerBite=10, ArmorSlotMask=0,
        OccupationPool=pool(civilian=5, office=2, work=2, security=1, medical=1), PreSeveredSpawnChance=0.08)),
    "DA_Zombie_FreshRunner": ("FRESH_RUNNER", dict(
        MaxHealth=70, HeadshotMultiplier=3.0, LimbSeverDamageThresholds=[30, 35, 35, 40, 40], PoiseStaggerThreshold=18,
        WalkSpeed=130, ChaseSpeed=480, HearingSensitivity=1.4, AngerGainScale=1.5, AngerHalfLifeSeconds=8,
        GauntMorphWeight=0.25, HunchPitchDegrees=12,
        BiteDamage=18, ClawDamage=12, InfectionPerBite=12, ArmorSlotMask=0,
        OccupationPool=pool(civilian=5, office=2, work=2, security=1, medical=1), PreSeveredSpawnChance=0.0)),
    "DA_Zombie_Crawler": ("CRAWLER", dict(
        MaxHealth=60, HeadshotMultiplier=2.5, LimbSeverDamageThresholds=[30, 30, 30, 20, 20], PoiseStaggerThreshold=15,
        WalkSpeed=45, ChaseSpeed=110, HearingSensitivity=0.8, AngerGainScale=0.8, AngerHalfLifeSeconds=16,
        GauntMorphWeight=0.8, HunchPitchDegrees=0,
        BiteDamage=12, ClawDamage=8, InfectionPerBite=10, ArmorSlotMask=0,
        OccupationPool=pool(civilian=6, office=2, work=2, security=0.5, medical=1), PreSeveredSpawnChance=0.85)),
    "DA_Zombie_HeavyBloated": ("HEAVY_BLOATED", dict(
        MaxHealth=300, HeadshotMultiplier=2.0, LimbSeverDamageThresholds=[120, 100, 100, 130, 130], PoiseStaggerThreshold=80,
        WalkSpeed=70, ChaseSpeed=140, HearingSensitivity=0.9, AngerGainScale=0.7, AngerHalfLifeSeconds=18,
        GauntMorphWeight=0.0, HunchPitchDegrees=15,
        BiteDamage=30, ClawDamage=22, InfectionPerBite=18, ArmorSlotMask=0,
        OccupationPool=pool(civilian=6, work=3, medical=1), PreSeveredSpawnChance=0.02)),
    "DA_Zombie_ArmoredSecurity": ("ARMORED_SECURITY", dict(
        MaxHealth=180, HeadshotMultiplier=1.5, LimbSeverDamageThresholds=[90, 80, 80, 90, 90], PoiseStaggerThreshold=60,
        WalkSpeed=85, ChaseSpeed=220, HearingSensitivity=1.1, AngerGainScale=1.0, AngerHalfLifeSeconds=12,
        GauntMorphWeight=0.3, HunchPitchDegrees=10,
        BiteDamage=20, ClawDamage=14, InfectionPerBite=12, ArmorSlotMask=HELMET | VEST,
        OccupationPool=pool(security=1), PreSeveredSpawnChance=0.03)),
    "DA_Zombie_Screamer": ("SCREAMER", dict(
        MaxHealth=65, HeadshotMultiplier=3.0, LimbSeverDamageThresholds=[30, 30, 30, 35, 35], PoiseStaggerThreshold=15,
        WalkSpeed=100, ChaseSpeed=200, HearingSensitivity=2.0, AngerGainScale=1.8, AngerHalfLifeSeconds=10,
        GauntMorphWeight=1.0, HunchPitchDegrees=35,
        BiteDamage=8, ClawDamage=6, InfectionPerBite=8, ArmorSlotMask=0,
        OccupationPool=pool(civilian=4, office=3, work=1, medical=2), PreSeveredSpawnChance=0.05)),
}


def get_or_create(name):
    cls = unreal.MAZombieArchetypeData
    path = "%s/%s" % (FOLDER, name)
    if assets.does_asset_exist(path):
        asset = assets.load_asset(path)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", cls)
        asset = tools.create_asset(name, FOLDER, cls, factory)
    assert asset is not None, "no asset " + path
    return asset


def main():
    if not assets.does_directory_exist(FOLDER):
        assets.make_directory(FOLDER)
    for name, (member, fields) in ARCHETYPES.items():
        asset = get_or_create(name)
        setp(asset, "ZombieClass", getattr(unreal.MAZombieClass, member))
        for key, value in fields.items():
            setp(asset, key, value)
        assets.save_asset("%s/%s" % (FOLDER, name))
        unreal.log("ZOMBIE DATA %s seeded" % name)
    unreal.log("ZOMBIE DATA %d archetypes in %s" % (len(ARCHETYPES), FOLDER))


main()
