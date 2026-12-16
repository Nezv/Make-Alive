"""P005 (from S127 verify_pilot.py): pictures and numbers of the Mutable pilot with the Wave 3 hero outfit, on the MetaHuman Creator heroes (BP_MHC_HeroFemale / Male), in the editor kept open.

  python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/verify_wave3.py [SEXES=FM] [WARM_S=150] --timeout 25

For each sex: the stock MetaHuman body (close-up), then the Mutable body (CO_Survivor_Pilot_<F|M>) bare, dressed and worn (dirt, blood, tear mask, a cut arm).
Frames go to work/gated/characters/M1_mutable_foundation/frames/, the numbers to metrics.json; compose.py makes the sheets and report.md."""
import json
import os
import time
import traceback
from pathlib import Path

import unreal

G = unreal.MutableGraphLib
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/characters/M1_pilot"
FRAMES = OUT / "frames"
FRAMES.mkdir(parents=True, exist_ok=True)
WARM_S = float(os.environ.get("WARM_S", "90"))  # the hair builds in wall-clock time
SEXES = os.environ.get("SEXES", "FM")
SETTLE = 40
FULL = {"eye_z": 92, "dist": 420, "fov": 20.0, "size": (800, 1250)}
CLOSE = {"eye_z": 120, "dist": 170, "fov": 28.0, "size": (900, 900)}
LIGHT = {"KEY": (9.0, unreal.Rotator(0, -30, -110)), "FILL": (4.0, unreal.Rotator(0, -10, -50)), "RIM": (4.5, unreal.Rotator(0, -25, 60))}
NAMES = {"F": "Female", "M": "Male"}
TORSO = {"eye_z": 122, "dist": 160, "fov": 28.0, "size": (900, 900)}
LEGS = {"eye_z": 48, "dist": 330, "fov": 24.0, "size": (900, 900)}
FEET = {"eye_z": 14, "dist": 150, "fov": 28.0, "size": (900, 900)}
TINT = unreal.LinearColor(0.30, 0.28, 0.25, 1.0)
LOOKS = {
    "bare": {},
    "dressed": {"inner_top": "Polo", "bottoms": "Jeans", "footwear": "Boots", "fabric_tint": TINT},
    "worn": {"inner_top": "Polo", "outer_layer": "Overcoat", "bottoms": "Jeans", "footwear": "Boots", "dirt": 0.22, "blood": 0.12, "tear_mask_strength": 0.03, "fabric_tint": TINT},
}
DIAG = {
    "d_coat": {"outer_layer": "Overcoat", "cut_arm_l": True},
    "d_polo": {"inner_top": "Polo", "cut_arm_l": True},
    "d_bare": {"cut_arm_l": True},
    "d_coat_nocut": {"outer_layer": "Overcoat"},
} if os.environ.get("DIAG") == "1" else ({
    "c_polo": {"inner_top": "Polo"}, "c_jeans": {"bottoms": "Jeans"}, "c_boots": {"footwear": "Boots"}, "c_coat": {"outer_layer": "Overcoat"},
} if os.environ.get("DIAG") == "2" else None)
if DIAG:
    LOOKS = DIAG
CUTS = {"cut_head": "CutHead", "cut_arm_l": "CutArmL", "cut_arm_r": "CutArmR", "cut_leg_l": "CutLegL", "cut_leg_r": "CutLegR"}
KEPT = globals().get("LIVE")
M = {}


def log(*a):
    unreal.log("PV " + " ".join(str(x) for x in a))


def look(**kw):
    l = unreal.MutableWardrobeLook()
    for k, v in kw.items():
        l.set_editor_property(k, v)
    return l


class Stage:
    def __init__(self):
        unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.suns = {}
        for name, (lux, rot) in LIGHT.items():
            a = self.eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 300))
            a.set_actor_rotation(rot, False)
            a.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", lux)
            self.suns[name] = a
        self.sky = self.eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300))
        self.cap = self.eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector())
        self.comp = self.cap.get_component_by_class(unreal.SceneCaptureComponent2D)
        for k, v in (("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", False), ("capture_on_movement", False),
                     ("always_persist_rendering_state", True)):
            self.comp.set_editor_property(k, v)
        pp = self.comp.get_editor_property("post_process_settings")
        for prop, value in (("auto_exposure_min_brightness", 1.0), ("auto_exposure_max_brightness", 1.0), ("auto_exposure_bias", 0.0)):
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, value)
        self.comp.set_editor_property("post_process_settings", pp)
        self.target = None
        self.size = None

    def frame(self, spec, x):
        size = spec["size"]
        if self.size != size:
            self.size = size
            self.target = unreal.RenderingLibrary.create_render_target2d(self.world, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8)
            self.comp.set_editor_property("texture_target", self.target)
        self.comp.set_editor_property("fov_angle", spec["fov"])
        eye, look_at = unreal.Vector(x, spec["dist"], spec["eye_z"]), unreal.Vector(x, 0, spec["eye_z"])
        self.cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, look_at), False, False)
        unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(eye, unreal.MathLibrary.find_look_at_rotation(eye, look_at))

    def shoot(self, name):
        self.comp.capture_scene()
        unreal.RenderingLibrary.export_render_target(self.world, self.target, str(FRAMES), name + ".png")


def counts(mesh):
    """Sections and vertices/triangles per LOD of what Mutable built."""
    out = {}
    try:
        out["sections"] = len(mesh.get_editor_property("materials"))
        out["slots"] = [str(m.material_slot_name) for m in mesh.get_editor_property("materials")]
        out["lods"] = unreal.EditorSkeletalMeshLibrary.get_lod_count(mesh)
        out["verts"] = [unreal.EditorSkeletalMeshLibrary.get_num_verts(mesh, i) for i in range(out["lods"])]
    except Exception as e:
        out["error"] = str(e)
    if hasattr(G, "triangle_counts"):
        out["tris"] = list(G.triangle_counts(mesh))
    return out


def sequence():
    st = Stage()
    for cmd in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.Streaming.PoolSize 4000"):  # a picture must not show a texture's lowest mip
        unreal.SystemLibrary.execute_console_command(st.world, cmd)
    heroes = {}
    for i, s in enumerate(SEXES):
        bp = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/BP_MHC_Hero%s" % (NAMES[s], NAMES[s])
        a = st.eas.spawn_actor_from_class(unreal.EditorAssetLibrary.load_blueprint_class(bp), unreal.Vector(i * 600, 0, 0))
        for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
            c.set_forced_lod(1)
        heroes[s] = a
        log(s, "components", [c.get_name() for c in a.get_components_by_class(unreal.SkeletalMeshComponent)])
    born = time.time()
    while time.time() - born < WARM_S:
        st.frame(FULL, 0)
        st.comp.capture_scene()
        yield 1
    for i, s in enumerate(SEXES):
        x = i * 600
        a = heroes[s]
        body = [c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Body"][0]
        m = M.setdefault(s, {})
        st.frame(CLOSE, x)
        for _ in range(SETTLE):
            st.comp.capture_scene(); yield 1
        st.shoot("%s_stock_close" % s)
        co = unreal.load_asset("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_" + s)
        w = unreal.new_object(unreal.MutableWardrobeComponent, a)
        log(s, "built", w.build(co, body))
        def settle(spec, n=SETTLE):
            st.frame(spec, x)
            for _ in range(n):
                st.comp.capture_scene(); yield 1

        for name, kw in LOOKS.items():
            log(s, "begin", name)
            w.apply(look(**kw))
            t0 = time.time()
            while w.is_updating() and time.time() - t0 < 120:
                yield 1
            t2 = time.time()
            while time.time() - t2 < (10.0 if DIAG else 3.0):  # the new materials' textures stream in before the picture
                yield 1
            body.set_forced_lod(1)
            if DIAG and os.environ.get("DIAG") == "2":
                mesh = body.get_editor_property("skeletal_mesh_asset")
                log(s, name, list(G.triangle_counts(mesh)))
                continue
            if DIAG:
                yield from settle(FULL, 20)
                st.shoot("%s_%s" % (s, name))
                continue
            mesh = body.get_editor_property("skeletal_mesh_asset")
            m[name] = dict(counts(mesh), update_ms=round(w.last_update_seconds() * 1000, 1))
            ticks, t1 = 0, time.time()
            for spec, tag in ((CLOSE, "close"), (FULL, "full"), (TORSO, "torso"), (LEGS, "legs"), (FEET, "feet")):
                if tag == "close" and name != "bare":
                    continue
                if tag in ("torso", "legs", "feet") and name == "bare":
                    continue
                yield from settle(spec); ticks += SETTLE
                st.shoot("%s_%s_%s" % (s, name, tag))
            m[name]["frame_ms_editor"] = round((time.time() - t1) / max(ticks, 1) * 1000, 1)
            log(s, name, m[name])
            if name == "dressed":  # LOD0..3 of the dressed look
                for lod in range(4):
                    body.set_forced_lod(lod + 1)
                    yield from settle(FULL, 12)
                    st.shoot("%s_dressed_lod%d" % (s, lod))
                body.set_forced_lod(1)
            if name == "worn":  # one cut at a time on the worn look, then all five
                for key, label in CUTS.items():
                    w.apply(look(**dict(kw, **{key: True})))
                    t0 = time.time()
                    while w.is_updating() and time.time() - t0 < 120:
                        yield 1
                    yield from settle(FULL, 14)
                    st.shoot("%s_%s" % (s, label))
                    m[label] = dict(counts(body.get_editor_property("skeletal_mesh_asset")), update_ms=round(w.last_update_seconds() * 1000, 1))
                    log(s, label, m[label])
        (OUT / ("metrics_diag.json" if DIAG else "metrics.json")).write_text(json.dumps(M, indent=1), encoding="utf-8")


done = KEPT.defer()
gen = sequence()
handle = {}


def tick(_dt):
    try:
        next(gen)
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(handle["h"])
        (OUT / ("metrics_diag.json" if DIAG else "metrics.json")).write_text(json.dumps(M, indent=1), encoding="utf-8")
        log("done"); done()
    except Exception:
        unreal.unregister_slate_post_tick_callback(handle["h"])
        t = traceback.format_exc(); unreal.log_error(t); done(t)


handle["h"] = unreal.register_slate_post_tick_callback(tick)
