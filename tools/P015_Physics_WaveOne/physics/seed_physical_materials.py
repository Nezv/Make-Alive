"""P016: seeds the nine surface UPhysicalMaterials and DA_SurfaceImpacts into /Game/Authored/Physics in the open editor.
Safe to run again: it fills what is there.

    python tools/P015_Physics_WaveOne/physics/seed_physical_materials.py   (through the editor: python tools/unreal/live.py run <this file>)

Needs the MakeAlive module compiled with Data/MASurfaceImpactData.{h,cpp} (P016). The assets land in Authored (Git LFS, kept by -Build).
Never calls quit_editor (it runs through live.py, which keeps the editor open).

Surfaces: Flesh, HeadBone, Wood, Metal, Concrete, Asphalt, Glass, DirtGrass, Water (PM_<Name>); Default is the engine's own
"no physical material", so it gets an entry in the data asset but no PM. Each PM's surface_type is SURFACE_TYPE1..9 in that
order; naming them (Project Settings > Physics > Physical Surface) is a config line outside this script.
Decals and Niagara systems are not authored yet: the entries pick them up from the conventional paths below when they exist.
"""
import re

import unreal

FOLDER = "/Game/Authored/Physics"
DATA_ASSET = "DA_SurfaceImpacts"
DECAL_FOLDER = FOLDER + "/Decals"  # MI_Decal_<Name>
FX_FOLDER = FOLDER + "/FX"  # NS_Spark_<Name>, NS_Splinter_<Name>, NS_Blood_<Name>

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

# name, friction, restitution, density g/cm3, penetration cm, ricochet deg, spark, splinter, blood, loudness dB, decal cm
# Flesh and HeadBone are listed first: the hit-location code asks for them most.
SURFACES = [
    ("Default",   0.70, 0.30, 1.00,  0.0,  0.0, 0.0, 0.0, 0.0, 60.0,  6.0),
    ("Flesh",     0.80, 0.05, 1.05, 30.0,  0.0, 0.0, 0.0, 1.0, 55.0, 12.0),
    ("HeadBone",  0.60, 0.10, 1.90,  8.0,  0.0, 0.0, 0.0, 1.5, 62.0, 14.0),
    ("Wood",      0.60, 0.25, 0.60,  6.0,  8.0, 0.0, 1.0, 0.0, 65.0,  7.0),
    ("Metal",     0.35, 0.40, 7.80,  0.5, 20.0, 1.5, 0.0, 0.0, 80.0,  5.0),
    ("Concrete",  0.75, 0.20, 2.40,  0.0, 12.0, 0.3, 0.0, 0.0, 72.0,  8.0),
    ("Asphalt",   0.80, 0.15, 2.30,  0.0, 10.0, 0.2, 0.0, 0.0, 70.0,  8.0),
    ("Glass",     0.25, 0.10, 2.50,  0.6,  5.0, 0.0, 0.0, 0.0, 78.0, 10.0),
    ("DirtGrass", 0.90, 0.05, 1.50, 15.0,  0.0, 0.0, 0.0, 0.0, 52.0,  8.0),
    ("Water",     0.05, 0.00, 1.00, 30.0,  3.0, 0.0, 0.0, 0.0, 55.0, 10.0),
]
PM_NAMES = [s[0] for s in SURFACES if s[0] != "Default"]

WARNINGS = []


def warn(msg):
    WARNINGS.append(msg)
    unreal.log_warning("SURFACE SEED " + msg)


def set_any(obj, names, value):
    """set_editor_property under the first of these Python names that works; False if none did."""
    for n in names:
        try:
            obj.set_editor_property(n, value)
            return True
        except Exception:
            continue
    return False


def need(obj, names, value, what):
    if not set_any(obj, names, value):
        raise RuntimeError("cannot set %s on %s" % (what, obj.get_name() if hasattr(obj, "get_name") else obj))


def get_or_create(name, asset_class, factory):
    path = "%s/%s" % (FOLDER, name)
    if assets.does_asset_exist(path):
        asset = assets.load_asset(path)
    else:
        asset = tools.create_asset(name, FOLDER, asset_class, factory)
    if asset is None or not isinstance(asset, asset_class):
        raise RuntimeError("%s: could not make a %s" % (path, asset_class.__name__))
    return asset


def save(asset):
    if not assets.save_loaded_asset(asset):
        raise RuntimeError("could not save %s" % asset.get_name())


def surface_slot(index):
    """EPhysicalSurface member SURFACE_TYPE<index> (1-based)."""
    """The project names SURFACE_TYPE1..9 in DefaultEngine.ini ([/Script/Engine.PhysicsSettings], P019): Python lists them by that name."""
    name = PM_NAMES[index - 1]
    for n in ("SURFACE_TYPE%d" % index, name, name.upper(), re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()):
        if hasattr(unreal.PhysicalSurface, n):
            return getattr(unreal.PhysicalSurface, n)
    raise RuntimeError("unreal.PhysicalSurface has no %s: restart the editor after the PhysicsSettings lines of DefaultEngine.ini (P019)" % name)


def seed_physical_material(index, spec):
    name, friction, restitution, density = spec[0], spec[1], spec[2], spec[3]
    factory = getattr(unreal, "PhysicalMaterialFactoryNew", None)
    pm = get_or_create("PM_" + name, unreal.PhysicalMaterial, factory() if factory else None)
    need(pm, ["friction"], friction, "friction")
    need(pm, ["restitution"], restitution, "restitution")
    need(pm, ["density"], density, "density")
    need(pm, ["surface_type"], surface_slot(index), "surface_type")
    save(pm)
    return pm


def soft_ref(path):
    """What a soft-object property takes for an asset at this path, None if there is no such asset."""
    if not assets.does_asset_exist(path):
        return None
    return assets.load_asset(path)


def gameplay_tag(name):
    """An FGameplayTag for a dotted name, None when the tag is not registered (Config/DefaultGameplayTags.ini, P019)."""
    tag = unreal.GameplayTag()
    try:
        tag.import_text('(TagName="%s")' % name)
        if name in tag.export_text():
            return tag
    except Exception:
        pass
    return None


def make_entry(index_of_pm, spec):
    name, friction, restitution, _density, pen, ricochet, spark, splinter, blood, loud, decal_cm = spec
    entry = unreal.MASurfaceImpactEntry()
    need(entry, ["surface"], getattr(unreal.MASurfaceType, re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()), "surface")
    pm = soft_ref("%s/PM_%s" % (FOLDER, name)) if name != "Default" else None
    if pm is not None:
        need(entry, ["physical_material"], pm, "physical_material")
    need(entry, ["friction"], friction, "friction")
    need(entry, ["restitution"], restitution, "restitution")
    need(entry, ["penetration_thickness_cm"], pen, "penetration_thickness_cm")
    need(entry, ["ricochet_angle_deg"], ricochet, "ricochet_angle_deg")
    need(entry, ["decal_size_cm"], decal_cm, "decal_size_cm")
    need(entry, ["spark_amount"], spark, "spark_amount")
    need(entry, ["splinter_amount"], splinter, "splinter_amount")
    need(entry, ["blood_amount"], blood, "blood_amount")
    need(entry, ["impact_loudness_db"], loud, "impact_loudness_db")

    decal = soft_ref("%s/MI_Decal_%s" % (DECAL_FOLDER, name))
    if decal is not None:
        set_any(entry, ["decal_material"], decal)
    for prop, prefix in (("spark_system", "NS_Spark_"), ("splinter_system", "NS_Splinter_"), ("blood_system", "NS_Blood_")):
        fx = soft_ref("%s/%s%s" % (FX_FOLDER, prefix, name))
        if fx is not None:
            set_any(entry, [prop], fx)

    tag = gameplay_tag("MA.Footstep.%s" % name)
    if tag is None:
        warn("%s: could not build the footstep tag MA.Footstep.%s from Python; set it in the editor" % (name, name))
    else:
        set_any(entry, ["footstep_sound_tag"], tag)
    return entry


def main():
    if not hasattr(unreal, "MASurfaceImpactData"):
        raise RuntimeError("unreal.MASurfaceImpactData is missing: compile the game module first (tools\\unreal.ps1 -Compile)")

    if not assets.does_directory_exist(FOLDER):
        assets.make_directory(FOLDER)

    index = 0
    for spec in SURFACES:
        if spec[0] == "Default":
            continue
        index += 1
        seed_physical_material(index, spec)

    da = get_or_create(DATA_ASSET, unreal.MASurfaceImpactData, unreal.DataAssetFactory())
    set_any(da, ["set_id"], "SurfaceImpacts")
    entries = [make_entry(i, spec) for i, spec in enumerate(SURFACES)]
    need(da, ["entries"], entries, "entries")
    save(da)

    # read everything back from the loaded assets
    for n in PM_NAMES:
        pm = assets.load_asset("%s/PM_%s" % (FOLDER, n))
        if pm is None or not isinstance(pm, unreal.PhysicalMaterial):
            raise RuntimeError("PM_%s did not reload" % n)
    back = assets.load_asset("%s/%s" % (FOLDER, DATA_ASSET))
    got = back.get_editor_property("entries") if back is not None else []
    if len(got) != len(SURFACES):
        raise RuntimeError("%s reloaded with %d entries, expected %d" % (DATA_ASSET, len(got), len(SURFACES)))
    missing_pm = [str(e.get_editor_property("surface")) for e in got
                  if e.get_editor_property("surface") != unreal.MASurfaceType.DEFAULT
                  and e.get_editor_property("physical_material") is None]
    if missing_pm:
        raise RuntimeError("entries without a physical material: %s" % ", ".join(missing_pm))

    if WARNINGS:
        unreal.log_warning("SURFACE SEED: %d warnings, see above" % len(WARNINGS))
    unreal.log("SURFACE SEED done: %d PhysicalMaterials, %s with %d entries" % (len(PM_NAMES), DATA_ASSET, len(got)))


main()
