"""In the editor: a groom file (.abc) into a finished groom asset with its levels of detail and its binding.

    python ue.py editor ue_groom.py STYLES=F_loose,F_spirals        (one or more; the sex is the first letter)
    NAME=value: SKIP=1 leaves finished ones alone, SRC the folder of the .abc files, DEST the content folder (/Game/Lab), PROFILE a
    profile of lods.json, or several: full,play,crowd then reads SRC/<profile>/ and writes DEST/<Profile>/

It reads the numbers from lods.json beside it, so that the third thread runs the same file in the game's project."""
import json
import os
import pathlib
import time

import unreal

HERE = pathlib.Path(__file__).resolve().parent
SET = json.loads((HERE / "lods.json").read_text())
SRC = pathlib.Path(os.environ.get("SRC") or HERE.parents[2] / "work/gated/P374/abc")
CARDS = pathlib.Path(os.environ.get("CARDS") or HERE.parents[2] / "work/gated/P374/cards")
DEST = os.environ.get("DEST", "/Game/Lab")
PROFILES = os.environ.get("PROFILE", "play").split(",")
HERO = {"F": "MHC_HeroFemale", "M": "MHC_HeroMale"}
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary


def enum(cls, name):
    return getattr(cls, name.upper())


def lod(row):
    one = unreal.HairLODSettings()
    for key, value in row.items():
        if key == "cards":
            continue                       # which baked set: for cards()
        if key == "geometry_type":
            value = enum(unreal.GroomGeometryType, value)
        elif key == "binding_type":
            value = enum(unreal.GroomBindingType, value)
        elif key in ("simulation", "global_interpolation"):
            value = enum(unreal.GroomOverrideType, value)
        one.set_editor_property(key, value)
    return one


def bring(file, at, name, options=None):
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = str(file), at, name
    task.automated, task.replace_existing, task.save = True, True, False
    if options:
        task.options = options
    tools.import_asset_tasks([task])
    return unreal.load_asset(f"{at}/{name}")


def cards(groom, style, at, n, rows):
    """The cards cards.py baked from the same groom, on every level that asks for them. rows: the profile's levels."""
    wanted = [i for i, r in enumerate(rows) if r["geometry_type"] == "cards"]
    if not wanted:
        groom.set_editor_property("hair_groups_cards", [])       # an earlier import's cards would stay loaded with it
        for old in lib.list_assets(at):
            if "_Cards" in old:
                lib.delete_asset(old)
        return
    made, rows_out = [], []
    for i in wanted:
        folder = CARDS / (style + rows[i].get("cards", ""))
        info = json.loads((folder / "cards.json").read_text())
        tag = f"{style}_Cards{rows[i].get('cards', '')}"
        mesh = unreal.load_asset(f"{at}/{tag}") if f"{at}/{tag}" in made else bring(folder / "cards.obj", at, tag)
        if not isinstance(mesh, unreal.StaticMesh):
            raise RuntimeError(f"{style}: the cards did not import as a mesh ({mesh})")
        nanite = mesh.get_editor_property("nanite_settings")      # on by default at import: it woke Nanite's passes and 900 MB for nothing
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        box = mesh.get_bounding_box()
        off = max(abs(a - b) for a, b in zip([*box.min.to_tuple(), *box.max.to_tuple()], info["lo"] + info["hi"]))
        if off > 0.5:
            raise RuntimeError(f"{style}: the cards lie wrong by {off:.1f} cm: {box}")
        textures = []
        for t in ("T0", "T1"):
            tex = unreal.load_asset(f"{at}/{tag}_{t}") if f"{at}/{tag}" in made else bring(folder / f"{t}.png", at, f"{tag}_{t}")
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
            lib.save_loaded_asset(tex, False)
            textures.append(tex)
        lib.save_loaded_asset(mesh, False)
        made.append(f"{at}/{tag}")
        one = unreal.HairGroupsCardsSourceDescription()
        one.set_editor_property("imported_mesh", mesh)
        one.set_editor_property("group_index", 0)
        one.set_editor_property("lod_index", i)
        look = unreal.HairGroupCardsTextures()
        look.set_editor_property("layout", unreal.HairTextureLayout.LAYOUT2)
        look.set_editor_property("textures", [*textures, None])
        one.set_editor_property("textures", look)
        rows_out.append(one)
    groom.set_editor_property("hair_groups_cards", rows_out)


def make(style, profile, src, dest):
    began = time.time()
    if os.environ.get("SKIP") and lib.does_asset_exist(f"{dest}/{style}/{style}_Binding"):
        return print("KEPT", style)
    at, prof = f"{dest}/{style}", SET["profiles"][profile]
    opt = unreal.GroomImportOptions()
    conv = unreal.GroomConversionSettings()          # the file is in Unreal's own axes and centimetres already
    conv.set_editor_property("rotation", unreal.Vector(0, 0, 0))
    conv.set_editor_property("scale", unreal.Vector(1, 1, 1))
    opt.set_editor_property("conversion_settings", conv)
    groom = bring(src / f"{style}.abc", at, style, opt)
    if not groom:
        raise RuntimeError(f"{style}: not imported")
    n = len(groom.get_editor_property("hair_groups_info"))

    draw = groom.get_editor_property("hair_groups_rendering")
    for i in range(n):
        row = draw[i]
        g, s, a = (row.get_editor_property(k) for k in ("geometry_settings", "shadow_settings", "advanced_settings"))
        for to, values in ((g, prof["geometry"]), (s, prof["shadow"]), (a, prof["advanced"])):
            for k, v in values.items():
                to.set_editor_property(k, v)
        row.set_editor_property("geometry_settings", g)
        row.set_editor_property("shadow_settings", s)
        row.set_editor_property("advanced_settings", a)
        draw[i] = row
    groom.set_editor_property("hair_groups_rendering", draw)

    levels = groom.get_editor_property("hair_groups_lod")
    for i in range(n):
        row = levels[i]
        row.set_editor_property("lods", [lod(x) for x in prof["lods"]])
        levels[i] = row
    groom.set_editor_property("hair_groups_lod", levels)
    cards(groom, style, at, n, prof["lods"])
    groom.set_editor_property("lod_mode", enum(unreal.GroomLODMode, prof["lod_mode"]))
    groom.set_editor_property("auto_lod_bias", prof.get("auto_lod_bias", 0.0))
    groom.set_editor_property("enable_global_interpolation", False)
    lib.save_asset(f"{at}/{style}", False)

    who = HERO[style[0]]
    face = unreal.load_asset(f"/Game/Characters/Hero/MetaHumans/{who}/Face/SKM_{who}_FaceMesh")
    if lib.does_asset_exist(f"{at}/{style}_Binding"):
        lib.delete_asset(f"{at}/{style}_Binding")
    bind = unreal.GroomLibrary.create_new_groom_binding_asset_with_path(f"{at}/{style}_Binding", groom, face, 100, None, 0)
    lib.save_loaded_asset(bind, False)
    for i, info in enumerate(groom.get_editor_property("hair_groups_info")):
        print("MADE", at, "group", i, {k: info.get_editor_property(k) for k in ("num_curves", "num_guides", "num_curve_vertices", "max_curve_length")},
              "binding", bind.get_name() if bind else None, f"{time.time() - began:.0f} s")


for one in os.environ["STYLES"].split(","):
    for p in PROFILES:
        make(one.strip(), p, *((SRC / p, f"{DEST}/{p.title()}") if len(PROFILES) > 1 else (SRC, DEST)))
