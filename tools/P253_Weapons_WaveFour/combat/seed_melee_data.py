"""P099: seeds the eight melee weapons as /Game/Authored/Data/Weapons/DA_Weapon_<id> (UMAWeaponData with bIsMelee) from assets/melee/melee.json.

    python tools/unreal/live.py run tools/P253_Weapons_WaveFour/combat/seed_melee_data.py

The sockets of melee.json give the blade's reach along the handle; the rest are the design numbers below. Safe to run again. Never calls quit_editor.
"""
import json
import re
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
DATA = "/Game/Authored/Data/Weapons"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

# id: (edge, damage, stamina, cleave, dismember, poise, durability, swing s, window start, window end, sweep radius cm)
#   damage is on a 100 hp Shambler; poise: the Shambler staggers at 30 and goes down at 75 (damage adds its own poise on top).
DESIGN = {
    "knife":     ("Bladed", 26.0, 4.0, 1, 0.25, 0.0,  80.0, 0.40, 0.20, 0.60, 4.0),
    "machete":   ("Bladed", 44.0, 7.0, 2, 0.60, 6.0, 110.0, 0.55, 0.25, 0.62, 6.0),
    "tire_iron": ("Blunt",  38.0, 8.0, 1, 0.00, 28.0, 220.0, 0.55, 0.25, 0.62, 5.0),
    "crowbar":   ("Blunt",  42.0, 9.0, 1, 0.00, 32.0, 260.0, 0.60, 0.28, 0.64, 5.0),
    "katana":    ("Bladed", 62.0, 10.0, 3, 0.90, 8.0,  90.0, 0.50, 0.22, 0.60, 5.0),
    "fire_axe":  ("Bladed", 78.0, 16.0, 2, 1.00, 22.0, 160.0, 0.80, 0.35, 0.70, 7.0),
    "shovel":    ("Blunt",  40.0, 12.0, 3, 0.00, 42.0, 150.0, 0.70, 0.30, 0.66, 9.0),
    "bat":       ("Blunt",  40.0, 12.0, 2, 0.00, 55.0, 100.0, 0.65, 0.28, 0.64, 7.0),
}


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
        except Exception as err:
            last = err
    raise RuntimeError("cannot set %s: %s" % (cpp, last))


def getp(obj, cpp):
    last = None
    for name in py_names(cpp):
        try:
            return obj.get_editor_property(name)
        except Exception as err:
            last = err
    raise RuntimeError("cannot read %s: %s" % (cpp, last))


def enum(cls_name, member):
    cls = getattr(unreal, cls_name)
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", member).upper()
    return getattr(cls, snake)


def get_or_create(name):
    path = "%s/%s" % (DATA, name)
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    factory = unreal.DataAssetFactory()
    factory.set_editor_property("data_asset_class", unreal.MAWeaponData)
    return tools.create_asset(name, DATA, unreal.MAWeaponData, factory)


def main():
    melee = json.loads((ROOT / "assets/melee/melee.json").read_text(encoding="utf-8"))
    assets.make_directory(DATA)
    for wid, spec in melee.items():
        edge, dmg, stamina, cleave, dismember, poise, dur, swing, w0, w1, radius = DESIGN[wid]
        s = spec["sockets"]
        grip = s["GripSocket"]

        def reach(p):  # cm from the grip, along the handle and across it
            return 100.0 * ((p[0] - grip[0]) ** 2 + (p[1] - grip[1]) ** 2) ** 0.5

        base, tip = reach(s["BladeBase"]), reach(s["BladeTip"])
        if tip - base < 10.0:  # an axe head's edge is across the handle: sweep a 16 cm piece of head round its middle
            mid = 0.5 * (base + tip)
            base, tip = mid - 8.0, mid + 8.0
        a = get_or_create("DA_Weapon_" + wid)
        setp(a, "WeaponId", wid)
        setp(a, "DisplayName", spec["name"])
        setp(a, "BaseDamage", dmg)
        setp(a, "bIsMelee", True)
        setp(a, "MeleeStance", enum("MAMeleeStance", "OneHanded" if spec["hands"] == "1H" else "TwoHanded"))
        setp(a, "MeleeEdge", enum("MAMeleeEdge", edge))
        setp(a, "StaminaCost", stamina)
        setp(a, "MaxCleaveTargets", cleave)
        setp(a, "DismemberBonus", dismember)
        setp(a, "PoiseStaggerDamage", poise)
        setp(a, "MaxDurability", dur)
        setp(a, "SwingSeconds", swing)
        setp(a, "HitWindowStart", w0)
        setp(a, "HitWindowEnd", w1)
        setp(a, "BladeBaseCm", round(base, 1))
        setp(a, "BladeTipCm", round(tip, 1))
        setp(a, "SweepRadiusCm", radius)
        setp(a, "MagazineSize", 0)
        setp(a, "FireRateRpm", 0.0)
        if not assets.save_loaded_asset(a):
            raise RuntimeError("could not save " + wid)
        back = assets.load_asset("%s/DA_Weapon_%s" % (DATA, wid))
        assert getp(back, "bIsMelee") and abs(getp(back, "BaseDamage") - dmg) < 1e-3, wid
        unreal.log("MELEE %-9s %s %s dmg %.0f cleave %d dismember %.2f poise %.0f dur %.0f blade %.1f..%.1f cm" % (
            wid, spec["hands"], edge, dmg, cleave, dismember, poise, dur, base, tip))
    unreal.log("MELEE DATA seeded: %d weapons" % len(melee))


main()
