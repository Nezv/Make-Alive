"""P023 proof: the street's buildings now collide through P022's convex hulls (tools/unreal/build_street.py).

Run in the live editor with the street map loaded and built (hulls in):
    python tools/unreal/live.py run tools/P015_Physics_WaveOne/physics/building_convex_proof.py [MA_STREET=<models/city>]
Then, plain Python (PIL), the 3x2 sheet:
    python tools/P015_Physics_WaveOne/physics/building_convex_proof.py --sheet

Traces (all must pass; written to work/gated/physics/building_convex_report.md):
  wall / slab   a Bullet-channel trace across the middle of a wall hull and down onto a slab hull meets the building's mesh,
                and the hit's physical material is PM_Concrete (steps: PM_Asphalt)
  fire escape   a Bullet trace down onto a platform hull and across a railing hull meets `<id>_fire_escape` (PM_Metal); a ragdoll
                bone (the MA_HitboxMesh profile) lands on the platform; the MA_SurvivorCapsule profile passes through the
                platform and the railing (nothing to snag on), yet the same capsule is stopped by a wall (positive control)
  complex       a complex-flag trace meets the hulls too (CTF_USE_SIMPLE_AS_COMPLEX), not the drawn triangles
The pictures are scene captures with the editor's collision show flags (CollisionPawn = Player Collision; CollisionVisibility).
"""
import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "work/gated/physics"
PARTS = OUT / "parts"
SHEET = OUT / "building_convex_3x2.png"
REPORT = OUT / "building_convex_report.md"
SHOTS = [  # file, caption head
    "overview_player", "escape_player", "escape_visibility", "big_player", "aerial_player", "steps_player"]


def compose_sheet():
    from PIL import Image, ImageDraw, ImageFont
    w = 640
    tiles = []
    for name in SHOTS:
        im = Image.open(PARTS / f"P023_{name}.png").convert("RGB")
        im = im.resize((w, round(im.height * w / im.width)))
        d = ImageDraw.Draw(im)
        try:
            font = ImageFont.truetype("arial.ttf", 19)
        except OSError:
            font = ImageFont.load_default()
        d.rectangle([0, 0, w, 30], fill=(0, 0, 0))
        d.text((8, 4), (PARTS / f"P023_{name}.txt").read_text(encoding="utf-8"), fill=(235, 235, 235), font=font)
        tiles.append(im)
    h = max(t.height for t in tiles)
    sheet = Image.new("RGB", (w * 3, h * 2), (16, 16, 18))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 3) * w, (i // 3) * h))
    sheet.save(SHEET)
    print("wrote", SHEET, sheet.size)


if "--sheet" in sys.argv:
    compose_sheet()
    sys.exit(0)

import unreal  # noqa: E402

STREET_DIR = Path(os.environ.get("MA_STREET") or ROOT / "models/city")
STREET = json.loads((STREET_DIR / ("city.json" if (STREET_DIR / "city.json").exists() else "street.json")).read_text(encoding="utf-8"))
MODELS = ROOT / "unreal/Source_models"
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.EditorLevelLibrary.get_editor_world()
lib = unreal.SystemLibrary
# The binding offers only Visibility and Camera as trace types, so geometry is traced on Visibility (no profile of ours ignores it)
# and the game channels are read from each component's responses: responses() below.
BULLET = unreal.TraceTypeQuery.ECC_VISIBILITY
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    unreal.log(f"P023 {'PASS' if ok else 'FAIL'} {name} {detail}")


def world_of(b):
    at = b["placed"]
    yaw = math.radians(-at["rot_y"])
    o = (at["origin"][0] * 100.0, at["origin"][2] * 100.0, at["origin"][1] * 100.0)

    def to_world(p):
        return unreal.Vector(o[0] + p[0] * math.cos(yaw) - p[1] * math.sin(yaw),
                             o[1] + p[0] * math.sin(yaw) + p[1] * math.cos(yaw), o[2] + p[2])

    def dir_world(d):
        return unreal.Vector(d[0] * math.cos(yaw) - d[1] * math.sin(yaw), d[0] * math.sin(yaw) + d[1] * math.cos(yaw), d[2])

    return to_world, dir_world


def centre(verts):
    return [sum(v[i] for v in verts) / len(verts) for i in range(3)]


def extent(verts):
    return [max(v[i] for v in verts) - min(v[i] for v in verts) for i in range(3)]


def responses(label):
    """The text of the actor's collision responses (only those that differ from the channel's default) and its profile."""
    comp = next(a for a in actors.get_all_level_actors() if a.get_actor_label() == label).static_mesh_component
    body = comp.get_editor_property("body_instance")
    return body.get_editor_property("collision_responses").export_text(), str(comp.get_collision_profile_name())


_LABELS = {}


def unpack(res):
    """(hit?, actor label, physical material name) of a trace result: None for a miss, else a HitResult (read from its text:
    this binding has no accessors for the actor or the material)."""
    if res is None:
        return False, None, None
    if not _LABELS:
        _LABELS.update({a.get_name(): a.get_actor_label() for a in actors.get_all_level_actors()})
    text = res.export_text()
    mat = re.search(r"PhysMaterial=\"[^\"]*?'[^']*\.(\w+)'", text)
    who = re.search(r"PersistentLevel\.(\w+)\.", text)
    return True, _LABELS.get(who.group(1), who.group(1)) if who else "?", mat.group(1) if mat else None


def line(a, b, kind=BULLET, complex_=False):
    return unpack(lib.line_trace_single(world, a, b, kind, complex_, [], unreal.DrawDebugTrace.NONE, True))


def by_profile(a, b, profile):
    out = lib.line_trace_single_by_profile(world, a, b, profile, False, [], unreal.DrawDebugTrace.NONE, True)
    return unpack(out)


def capsule_by_profile(a, b, profile="MA_SurvivorCapsule"):
    out = lib.capsule_trace_single_by_profile(world, a, b, 34.0, 88.0, profile, False, [], unreal.DrawDebugTrace.NONE, True)
    return unpack(out)


def data(key):
    return json.loads((MODELS / f"{key}_collision.json").read_text(encoding="utf-8"))


def main():
    unreal.log("P023 proof start")
    lots = STREET["buildings"]
    walls_done = slabs_done = 0
    for b in lots:
        key = b.get("archetype", b["id"])
        if walls_done >= 12 and slabs_done >= 12:
            break
        d = data(key)
        to_world, dir_world = world_of(b)
        for h in d["hulls"]:
            ext, c = extent(h["verts"]), centre(h["verts"])
            if h["group"] == "walls" and h["level"] == 0 and min(ext) > 10 and max(ext) > 250 and walls_done < 12:
                axis = ext.index(min(ext))
                if axis == 2:
                    continue
                vec = [0.0, 0.0, 0.0]
                vec[axis] = 1.0
                p0 = to_world([c[i] + vec[i] * 60 for i in range(3)])
                p1 = to_world([c[i] - vec[i] * 60 for i in range(3)])
                ok, label, mat = line(p0, p1)
                check(f"wall {b['id']} {h['kind']}", ok and label == b["id"] and mat == "PM_Concrete", f"-> {label} {mat}")
                ok2, label2, _ = line(p0, p1, complex_=True)
                check(f"wall (complex flag) {b['id']}", ok2 and label2 == b["id"], f"-> {label2}")
                walls_done += 1
            elif h["group"] == "slabs" and max(ext[0], ext[1]) > 200 and ext[2] < 60 and slabs_done < 12:
                top = max(v[2] for v in h["verts"])
                p0 = to_world([c[0], c[1], top + 80])
                p1 = to_world([c[0], c[1], top - 40])
                ok, label, mat = line(p0, p1)
                check(f"slab {b['id']} {h['kind']}", ok and label == b["id"] and mat == "PM_Concrete", f"-> {label} {mat}")
                slabs_done += 1
    for b in lots:
        key = b.get("archetype", b["id"])
        d = data(key)
        steps = [h for h in d["hulls"] if h["group"] == "steps"]
        if steps:
            h = steps[0]
            to_world, _ = world_of(b)
            c = centre(h["verts"])
            top = max(v[2] for v in h["verts"])
            ok, label, mat = line(to_world([c[0], c[1], top + 80]), to_world([c[0], c[1], top - 30]))
            check(f"door step {b['id']}", ok and label == f"{b['id']}_ground" and mat == "PM_Asphalt", f"-> {label} {mat}")
            break
    fires = 0
    for b in lots:
        key = b.get("archetype", b["id"])
        d = data(key)
        if not d["fire_escape"] or fires >= 3:
            continue
        fires += 1
        to_world, dir_world = world_of(b)
        platform = next(h for h in d["fire_escape"] if h["kind"] == "platform" and h["level"] == 1)
        rail = next(h for h in d["fire_escape"] if h["kind"] == "rail" and h["level"] == 1 and extent(h["verts"])[2] > 90)
        c, top = centre(platform["verts"]), max(v[2] for v in platform["verts"])
        down0, down1 = to_world([c[0], c[1], top + 120]), to_world([c[0], c[1], top - 30])
        ok, label, mat = line(down0, down1)
        check(f"escape platform bullet {b['id']}", ok and label == f"{b['id']}_fire_escape" and mat == "PM_Metal", f"-> {label} {mat}")
        ok, label, _ = by_profile(down0, down1, "MA_HitboxMesh")
        check(f"escape platform ragdoll bone {b['id']}", ok and label == f"{b['id']}_fire_escape", f"-> {label}")
        rc0 = centre(rail["verts"])   # the outer edge of the platform: clear of the wall, so only the fire escape can stop a capsule
        ok, label, _ = capsule_by_profile(to_world([rc0[0], rc0[1], top + 130]), to_world([rc0[0], rc0[1], top + 30]))
        check(f"escape platform capsule passes {b['id']}", not ok, f"-> {label}")
        text, profile = responses(f"{b['id']}_fire_escape")
        check(f"escape responses {b['id']}", all(f'Channel="{c}",Response=ECR_Ignore' in text for c in ("Pawn", "Survivor", "Zombie", "Camera"))
              and 'Channel="Bullet",Response=ECR_Ignore' not in text and 'Channel="Hitbox",Response=ECR_Ignore' not in text,
              f"{profile} {text}")
        text, profile = responses(b["id"])
        check(f"building responses {b['id']}", profile == "MA_SimpleWorld" and "Response=ECR_Ignore" not in text, f"{profile} {text}")
        rc = centre(rail["verts"])
        rext = extent(rail["verts"])
        axis = 0 if rext[0] < rext[1] else 1                 # across the thin side
        v = [0.0, 0.0, 0.0]
        v[axis] = 1.0
        mid = [rc[0], rc[1], rc[2]]
        a = to_world([mid[0] + v[0] * 80, mid[1] + v[1] * 80, mid[2]])
        z = to_world([mid[0] - v[0] * 80, mid[1] - v[1] * 80, mid[2]])
        ok, label, _ = line(a, z)
        check(f"escape railing bullet {b['id']}", ok and label == f"{b['id']}_fire_escape", f"-> {label}")
        ok, label, _ = capsule_by_profile(a, z)
        check(f"escape railing capsule passes {b['id']}", not ok or label == b["id"], f"-> {label}")
    # positive control: the capsule is stopped by a wall of the building
    for b in lots:
        key = b.get("archetype", b["id"])
        d = data(key)
        for h in d["hulls"]:
            ext, c = extent(h["verts"]), centre(h["verts"])
            if h["group"] == "walls" and h["level"] == 0 and min(ext) > 10 and max(ext) > 250 and ext.index(min(ext)) != 2:
                axis = ext.index(min(ext))
                vec = [0.0, 0.0, 0.0]
                vec[axis] = 1.0
                to_world, _ = world_of(b)
                z0 = min(v[2] for v in h["verts"])
                a = to_world([c[0] + vec[0] * 120, c[1] + vec[1] * 120, z0 + 120])
                z = to_world([c[0] - vec[0] * 120, c[1] - vec[1] * 120, z0 + 120])
                ok, label, _ = capsule_by_profile(a, z)
                check(f"wall stops the capsule {b['id']}", ok and label == b["id"], f"-> {label}")
                break
        else:
            continue
        break
    fails = [r for r in results if not r[1]]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("# P023 building convex collision: trace proof\n\n" + f"{len(results) - len(fails)} of {len(results)} pass.\n\n"
                      + "\n".join(f"- {'PASS' if ok else 'FAIL'} {n} {d}" for n, ok, d in results) + "\n", encoding="utf-8")
    unreal.log(f"P023 proof: {len(results) - len(fails)} of {len(results)} pass")


def lot_of(archetype):
    return next(b for b in STREET["buildings"] if b.get("archetype", b["id"]) == archetype and b["placed"])


def capture(name, eye, target, flag, caption, fov=55.0, size=(960, 720), hide=()):
    """One scene capture of the street with the editor's collision show flag `flag`, PNG + caption to parts/."""
    rt = unreal.RenderingLibrary.create_render_target2d(world, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8)
    cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, eye)
    cap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target), False)
    cc = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    cc.set_editor_property("fov_angle", fov)
    f = unreal.EngineShowFlagsSetting()   # CollisionPawn / CollisionVisibility alone: the editor's solid collision views
    f.set_editor_property("show_flag_name", flag)
    f.set_editor_property("enabled", True)
    cc.set_editor_property("show_flag_settings", [f])
    if hide:
        for a in hide:
            cc.hide_component(a.static_mesh_component)
    cc.capture_scene()
    PARTS.mkdir(parents=True, exist_ok=True)
    unreal.RenderingLibrary.export_render_target(world, rt, str(PARTS), f"P023_{name}.png")
    (PARTS / f"P023_{name}.txt").write_text(caption, encoding="utf-8")
    cap.destroy_actor()
    unreal.log(f"P023 shot {name}: {caption}")


def shots():
    """Six pictures in the editor's collision views. The hidden companion meshes (fire escapes, steps) are shown for the length
    of the captures: the collision view draws only what is visible."""
    by_label = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    companions = [a for k, a in by_label.items() if k.endswith(("_fire_escape", "_ground"))]
    for a in companions:
        a.static_mesh_component.set_editor_property("visible", True)

    def hulls(key):
        d = data(key)
        return len(d["hulls"]), len(d["fire_escape"])

    def centre_of(label):
        return by_label[label].get_actor_bounds(False)

    def horizontal(v, w):
        d = unreal.Vector(v.x - w.x, v.y - w.y, 0)
        n = math.hypot(d.x, d.y) or 1.0
        return unreal.Vector(d.x / n, d.y / n, 0)

    def others(*ids):
        """Every drawn building and companion except those of `ids`, hidden from one capture so a neighbour never stands in the view."""
        keep = {i for i in ids} | {f"{i}_fire_escape" for i in ids} | {f"{i}_ground" for i in ids}
        return [a for k, a in by_label.items() if isinstance(a, unreal.StaticMeshActor) and (k.startswith("c2611_") or k.endswith(("_fire_escape", "_ground"))) and k not in keep]

    fe_lot = next(b for b in STREET["buildings"] if data(b.get("archetype", b["id"]))["fire_escape"])
    key = fe_lot.get("archetype", fe_lot["id"])
    to_world, _ = world_of(fe_lot)
    esc = next(h for h in data(key)["fire_escape"] if h["kind"] == "platform" and h["level"] == 1)
    fc = to_world(centre(esc["verts"]))
    bc, be = centre_of(fe_lot["id"])
    out = horizontal(fc, bc)
    nh, nf = hulls(key)
    unreal.log(f"P023 shot target {fe_lot['id']} escape at {fc} building {bc} half {be} out {out}")
    head = f"{fe_lot['id']} ({key}): {nh} hulls, {nf} fire-escape hulls"
    capture("overview_player", unreal.Vector(bc.x + out.x * 2600, bc.y + out.y * 2600, 3200),
            unreal.Vector(bc.x, bc.y, 900), "CollisionPawn", f"{head} · Player Collision", fov=70, hide=others(fe_lot["id"]))
    side = float(os.environ.get("MA_SIDE", "-1"))   # fire escapes stand in the gap between two lots: look along the gap
    eye = unreal.Vector(fc.x + out.x * 900, fc.y + out.y * 900, fc.z + 350)
    solo = others(fe_lot["id"])
    capture("escape_player", eye, unreal.Vector(fc.x, fc.y, fc.z + 100), "CollisionPawn",
            "fire escape close: no capsule collision (nobody snags) · Player Collision", fov=75, hide=solo)
    capture("escape_visibility", eye, unreal.Vector(fc.x, fc.y, fc.z + 100), "CollisionVisibility",
            "same view, Visibility collision: platforms, rails, stairs (bullets, ragdolls)", fov=75, hide=solo)
    big = lot_of("c2611_a05")
    c5, e5 = centre_of(big["id"])
    capture("big_player", unreal.Vector(c5.x + 4200, c5.y - 4200, 3600), unreal.Vector(c5.x, c5.y, e5.z * 0.8), "CollisionPawn",
            f"{big['id']} (c2611_a05): {hulls('c2611_a05')[0]} hulls · Player Collision", fov=70)
    aer = lot_of("c2611_a02")
    c2, e2 = centre_of(aer["id"])
    capture("aerial_player", unreal.Vector(c2.x + e2.x * 1.2, c2.y - e2.y * 1.8, c2.z + e2.z * 2.6), unreal.Vector(c2.x, c2.y, c2.z),
            "CollisionPawn", f"{aer['id']} (c2611_a02): {hulls('c2611_a02')[0]} hulls, roof and walls · Player Collision", fov=65)
    st = next(b for b in STREET["buildings"] if any(h["group"] == "steps" for h in data(b.get("archetype", b["id"]))["hulls"]))
    tw, _ = world_of(st)
    step = next(h for h in data(st.get("archetype", st["id"]))["hulls"] if h["group"] == "steps")
    sc = tw(centre(step["verts"]))
    sb, _ = centre_of(st["id"])
    so = horizontal(sc, sb)
    capture("steps_player", unreal.Vector(sc.x + so.x * 550, sc.y + so.y * 550, sc.z + 260), unreal.Vector(sc.x, sc.y, sc.z + 60),
            "CollisionPawn", f"{st['id']}: door and steps against wall hulls · Player Collision", fov=80,
            hide=others(st["id"]))
    for a in companions:
        a.static_mesh_component.set_editor_property("visible", False)


if "LIVE" in globals():
    main()
    if os.environ.get("MA_SHOTS"):
        shots()
else:
    unreal.SystemLibrary.quit_editor()
