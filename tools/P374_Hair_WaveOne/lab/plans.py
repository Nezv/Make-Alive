"""Makes a plan for the lab: heads, cameras, settings. python plans.py <name> prints its path; ue.py play runs it.

Space: cm; a head's own space is the face mesh's (the feet at 0, the face looks to +Y, the head's middle about 160 up)."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
WORK = ROOT / "work/gated/P374"
HERO = "/Game/Characters/Hero/MetaHumans/"
WHO = {"F": ("MHC_HeroFemale", "Eyebrows_M_Natural", "Eyelashes_L_ThickCurl", "Hair_M_SideSweptFringe"),
       "M": ("MHC_HeroMale", "Eyebrows_M_Dense", "Eyelashes_L_SlightCurl", "Hair_S_SlickBack")}
TONES = {"black": (0.95, 0.05, 0), "dark": (0.75, 0.2, 0), "auburn": (0.5, 0.65, 0), "blonde": (0.2, 0.3, 0), "grey": (0.5, 0.1, 0.6)}
MID = 160.0   # the middle of the head; set from the export (heads.json) when it exists

START = {"r.AntiAliasingMethod": "2", "r.Shadow.CSM.MaxCascades": "2", "r.Shadow.DistanceScale": "0.5"}   # the game's start look (Speed.cpp)
BEST = {"r.AntiAliasingMethod": "4", "r.Shadow.Virtual.Enable": "1", "r.DynamicGlobalIlluminationMethod": "1",
        "r.ReflectionMethod": "1", "sg.GlobalIlluminationQuality": "1", "r.Shadow.DistanceScale": "1"}       # its Lighting option (Options.cpp)


def mid(sex):
    f = WORK / "heads/heads.json"
    return json.loads(f.read_text())[sex] if f.exists() else MID


def part(sex, name, mat):
    who = WHO[sex][0]
    g = f"{HERO}{who}/Grooms/"
    return {"groom": f"{g}{name}", "binding": f"{g}{name}_Binding", "material": f"{g}{mat}"}


def head(sex, hair="stock", at=(0, 0, 0), yaw=0, tone="dark", lod=-1, brows=True):
    """hair: 'stock' (Epic's), 'none', 'mesh:<style>' (today's), 'epic:<style>' (a stock style bound by ue_heads.py), or the name of a groom ue_groom.py made (/Game/Lab/<name>)."""
    who, brow, lash, stock = WHO[sex]
    out = {"face": f"{HERO}{who}/Face/SKM_{who}_FaceMesh", "at": list(at), "yaw": yaw, "tone": list(TONES[tone]), "lod": lod}
    if brows:
        out["brows"] = [part(sex, brow, f"MI_WI_{brow}_Hair"), part(sex, lash, f"MI_WI_{lash}_Hair")]
    if hair == "stock":
        out.update(part(sex, stock, f"MI_WI_{stock}_Hair"))
        out["cards_material"] = f"{HERO}{who}/Grooms/MI_WI_{stock}_Hair_Cards"
    elif hair.startswith("mesh:"):
        style = hair[5:]
        out["mesh"] = f"/Game/Authored/Characters/Hair/Roster/{sex}/SKM_Hair_{style}_{sex}"
        out["material"] = f"/Game/Authored/Characters/Hair/Instances/{sex}/MI_MAHair_{style}_{sex}"
    elif hair.startswith("epic:"):
        style = hair[5:]
        out.update(groom=f"/Game/Epic/{style}", binding=f"/Game/Epic/{style}_{sex}_Binding", material=f"{HERO}{who}/Grooms/MI_WI_{stock}_Hair")
    elif hair.startswith(("play:", "cards:", "crowd:", "full:")):         # /Game/Play or /Game/Cards: hung on the head bone
        root, style = hair.split(":")
        out.update(groom=f"/Game/{root.title()}/{style}/{style}", binding=f"/Game/{root.title()}/{style}/{style}_Binding", attach="head",
                   material=f"{HERO}{who}/Grooms/MI_WI_{stock}_Hair", cards_material=f"{HERO}{who}/Grooms/MI_WI_{stock}_Hair_Cards")
    elif hair != "none":
        out.update(groom=f"/Game/Lab/{hair}/{hair}", binding=f"/Game/Lab/{hair}/{hair}_Binding",
                   material=f"{HERO}{who}/Grooms/MI_WI_{stock}_Hair", cards_material=f"{HERO}{who}/Grooms/MI_WI_{stock}_Hair_Cards")
    return out


def views(z, x=0, tag="", dist=60, fov=32, **more):
    """Front, three-quarter, side and back at 0.6 m, and 3 m as in play."""
    out = []
    for name, dx, dy in (("front", 0, 1), ("quarter", 0.707, 0.707), ("side", 1, 0), ("back", 0, -1)):
        out.append({"name": f"{tag}{name}", "cam": [x + dx * dist, dy * dist, z + 3], "look": [x, 0, z], "fov": fov, **more})
    out.append({"name": f"{tag}play", "cam": [x + 212, 212, z + 25], "look": [x, 0, z], "fov": 70, **more})
    return out


def write(name, heads, shots, **more):
    plan = {"out": str(WORK / "runs" / name).replace("\\", "/"), "heads": heads, "shots": shots, **more}
    p = WORK / "plans" / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(plan, indent=1))
    print(p)
    return p


def crowd(n, hair, set="", **more):
    """n heads as in play: three survivors about 3 m from the camera, the others 5 to 11 m behind them. hair: one name for both, or {sex: name}."""
    out = []
    for i in range(n):
        sex = "FM"[i % 2]
        if i < 3:
            at = ((i - 1) * 90, -abs(i - 1) * 30, 0)
        else:
            k = i - 3
            at = ((k % 4 - 1.5) * 130, -230 - 240 * (k // 4), 0)
        name = hair if isinstance(hair, str) else hair[sex] if isinstance(hair[sex], str) else hair[sex][i % len(hair[sex])]
        out.append({**head(sex, name, at, yaw=(i * 37) % 60 - 30, tone=list(TONES)[i % 5], **more), "set": set,
                    "brow_cards": 1})          # as the game's street does (Speed.cpp): brows are cards, lashes are not drawn
    return out


PLAY = {"cam": [0, 300, 195], "look": [0, 0, 160], "fov": 80}          # a survivor 3 m off, over the shoulder
CLOSE = {"cam": [0, 62, 162], "look": [0, 0, 158], "fov": 40}          # a face fills the screen (the middle head of the crowd, or the only one)
ONE = {"cam": [-90, 32, 162], "look": [-90, -30, 158], "fov": 40}


def timing(name, sets, variants, counts=(3,), looks=("start",), rounds=2, measure=120, settle=70, cams=("play",), res=(1920, 1080), pictures=False, **more_plan):
    """Each variant (settings) of each set of heads, in turn, `rounds` times over; 'none' heads are the baseline of every count."""
    heads, shots = [], []
    for s, hair in {"none": "none", **sets}.items():
        more = dict(hair) if isinstance(hair, dict) and "hair" in hair else {"hair": hair}
        heads += crowd(max(counts), more.pop("hair"), s, brows=more.pop("brows", True)) if not more else [
            {**h, **more} for h in crowd(max(counts), more.pop("hair"), s)]
    for r in range(rounds):
        for look in looks:
            for c in cams:
                for n in counts:
                    for s in ("none", *sets):
                        for v, vars in ({"": {}} if s == "none" else variants).items():
                            shots.append({"name": f"{look}_{c}{n}_{s}{'_' + v if v else ''}_r{r}", "set": s, "count": n,
                                          **{"play": PLAY, "close": ONE}[c], "cvars": {**(START if look == "start" else BEST), **vars},
                                          "settle": settle, "measure": measure, "picture": int(pictures and r == 0)})
    return write(name, heads, shots, **{"res": list(res), "wall": 0, **more_plan})


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "first":      # does everything draw?
        z = mid("F")
        write(which, [head("F")], views(z, settle=90)[1:2] + views(z, settle=30)[4:], res=[1280, 720])
    if which == "cost1":      # what each part of the strand renderer costs, on three heads in play
        ours = {"F": ["F_loose", "F_spirals"], "M": ["M_side_sweep", "M_curtains"]}
        epic = {"F": "epic:Hair_L_Straight", "M": "epic:Hair_S_SideSweptFringe"}
        timing(which, {"ours": ours, "epic": epic, "today": {"F": "mesh:loose", "M": "mesh:side_sweep"}}, {
            "full": {},
            "auto": {"r.HairStrands.AutoLOD.Force": "1"},
        }, rounds=2, pictures=True)
    if which == "parts":      # the same heads, one part at a time taken away
        timing(which, {"ours": {"F": ["F_loose", "F_spirals"], "M": ["M_side_sweep", "M_curtains"]}}, {
            "full": {},
            "auto": {"r.HairStrands.AutoLOD.Force": "1"},
            "nodeep": {"r.HairStrands.Voxelization.ForceTransmittanceAndShadow": "1"},
            "novoxel": {"r.HairStrands.Voxelization": "0"},
            "msaa4": {"r.HairStrands.Visibility.MSAA.SamplePerPixel": "4"},
            "msaa2": {"r.HairStrands.Visibility.MSAA.SamplePerPixel": "2"},
            "msaa1": {"r.HairStrands.Visibility.MSAA.SamplePerPixel": "1"},
            "compute": {"r.HairStrands.Visibility.ComputeRaster": "1"},
            "noskyao": {"r.HairStrands.SkyAO": "0"},
            "skyfast": {"r.HairStrands.SkyLighting.IntegrationType": "2"},
        }, rounds=1, pictures=True)
    pilots = lambda root: {"F": [f"{root}F_loose", f"{root}F_spirals"], "M": [f"{root}M_side_sweep", f"{root}M_curtains"]}
    bias = lambda b: {"r.HairStrands.AutoLOD.Bias": str(b)}
    if which == "play1":      # the play version: what still costs
        timing(which, {"play": pilots("play:")}, {
            "b10": {},
            "b00": bias(0),
            "b00_vox2": {**bias(0), "r.HairStrands.Voxelization.Virtual.VoxelWorldSize": "0.8"},
            "b00_novox": {**bias(0), "r.HairStrands.Voxelization": "0"},
            "b00_msaa4": {**bias(0), "r.HairStrands.Visibility.MSAA.SamplePerPixel": "4"},
            "b00_msaa2": {**bias(0), "r.HairStrands.Visibility.MSAA.SamplePerPixel": "2"},
            "b00_tight": {**bias(0), "r.HairStrands.MaterialCompaction.DepthThreshold": "4", "r.HairStrands.MaterialCompaction.TangentThreshold": "30"},
        }, rounds=1, pictures=True)
        timing("cards1", {"cards": pilots("cards:")}, {"full": {}}, rounds=1, pictures=True, counts=(3, 11))
    if which == "look1":      # full, play and cards side by side, near and at 3 m
        heads, shots = [], []
        for sex, style in (("F", "F_loose"), ("F", "F_spirals"), ("M", "M_side_sweep"), ("M", "M_curtains")):
            z = mid(sex)
            for v, name in (("full", style), ("play", f"play:{style}"), ("cards", f"cards:{style}")):
                heads.append({**head(sex, name), "set": f"{style}_{v}"})
                shots += [{**x, "set": f"{style}_{v}", "cvars": START} for x in views(z, tag=f"{style}_{v}_", settle=45)[1::3]]
        write(which, heads, shots, res=[1280, 720], wall=0)
    if which == "play2":      # strands at every distance: 1, 3, 11 and 24 heads, and cheaper shadows inside the hair
        vox = lambda size, step: {**bias(0), "r.HairStrands.Voxelization.Virtual.VoxelWorldSize": str(size), "r.HairStrands.Voxelization.Raymarching.SteppingScale": str(step)}
        timing(which, {"play": pilots("play:")}, {
            "b00": bias(0),
            "b-05": bias(-0.05),
            "v8": vox(0.8, 2),
            "v12": vox(1.2, 2),
            "v12p16": {**vox(1.2, 2), "r.HairStrands.Voxelization.Virtual.VoxelPageResolution": "16"},
            "novox": {**bias(0), "r.HairStrands.Voxelization": "0"},
        }, counts=(1, 3, 11, 24), rounds=1, pictures=True)
        timing("best2", {"play": pilots("play:")}, {"b00": bias(0), "v12": vox(1.2, 2), "novox": {**bias(0), "r.HairStrands.Voxelization": "0"}},
               counts=(3, 11), looks=("best",), rounds=2, pictures=True, settle=120)
        timing("close2", {"full": pilots(""), "play": pilots("play:"), "today": {"F": "mesh:loose", "M": "mesh:side_sweep"}}, {"": {}},
               counts=(1,), cams=("close",), looks=("start", "best"), rounds=2, pictures=True, settle=120)
    vox = lambda size, page, step=2: {"r.HairStrands.Voxelization.Virtual.VoxelWorldSize": str(size), "r.HairStrands.Voxelization.Raymarching.SteppingScale": str(step),
                                      "r.HairStrands.Voxelization.Virtual.VoxelPageResolution": str(page)}
    if which in ("play3", "grow"):      # three survivors with shadows inside their hair, everybody else without: the crowd version
        play, crowd_ = pilots("play:"), pilots("crowd:")
        mixed = {s: [play[s][0], play[s][0] if s == "M" else play[s][1], *[crowd_[s][k % 2] for k in range(10)]] for s in "FM"}
        # crowd() takes entry i: 0 F, 1 M, 2 F are the survivors
    if which == "grow":       # what grows with every head in the start look; and the same at night with one flashlight
        base = vox(0.8, 16)
        timing(which, {"mixed": mixed}, {"v8": base, "noao": {**base, "r.HairStrands.SkyAO": "0"}, "nosky": {**base, "r.HairStrands.SkyLighting": "0"},
                                         "notrace": {**base, "r.HairStrands.SkyLighting.ScreenTraceOcclusion": "0"}, "noao_b05": {**base, **bias(0.05), "r.HairStrands.SkyAO": "0"}},
               counts=(3, 11, 24), rounds=1, pictures=True)
        for look in ("start", "best"):
            timing(f"night_{look}", {"mixed": mixed}, {"noao": {**base, "r.HairStrands.SkyAO": "0"}}, counts=(3, 11), looks=(look,), rounds=2, pictures=True,
                   settle=70 if look == "start" else 110, sun=[-8, 215, 0.02], sky=0.05, lamp=3000)
        near = {**vox(0.6, 32, 1.5), "r.HairStrands.SkyAO": "0"}
        two = {"r.HairStrands.Visibility.MSAA.SamplePerPixel": "2"}
        timing("close4", {"full": pilots(""), "play": pilots("play:")}, {"near": near, "near2": {**near, **two}, "near2s67": {**near, **two, "r.ScreenPercentage": "67"}},
               counts=(1,), cams=("close",), looks=("start", "best"), rounds=1, pictures=True, settle=120)
    if which == "play3":
        for look, name in (("start", "play3"), ("best", "best3")):
            timing(name, {"mixed": mixed}, {"v8": vox(0.8, 16), "v12": vox(1.2, 16), "v8b05": {**vox(0.8, 16), **bias(0.05)}, "novox": {"r.HairStrands.Voxelization": "0"}},
                   counts=(1, 3, 11, 24), looks=(look,), rounds=2, pictures=True, settle=70 if look == "start" else 110)
        less = {"8": {}, "msaa4": {"r.HairStrands.Visibility.MSAA.SamplePerPixel": "4"}, "msaa2": {"r.HairStrands.Visibility.MSAA.SamplePerPixel": "2"},
                "v6": vox(0.6, 32), "scale67": {"r.ScreenPercentage": "67"}, "scale67msaa4": {"r.ScreenPercentage": "67", "r.HairStrands.Visibility.MSAA.SamplePerPixel": "4"}}
        timing("close3", {"full": pilots("")}, less, counts=(1,), cams=("close",), looks=("start", "best"), rounds=1, pictures=True, settle=120)
    if which == "far":        # does anything jump as they walk away? the same head at eight distances, the camera as in play
        heads, shots = [], []
        for style in ("F_loose", "M_curtains"):
            z = mid(style[0])
            for v in ("", "play:", "crowd:"):
                s_ = f"{style}_{v[:-1] or 'full'}"
                heads.append({**head(style[0], v + style), "set": s_, "brow_cards": 1})
                for d in (1.0, 1.5, 2.0, 3.0, 4.5, 7.0, 11.0, 17.0):
                    shots.append({"name": f"{s_}_{d:g}m", "set": s_, "cam": [d * 60, d * 80, z + 12 * min(d, 3)], "look": [0, 0, z], "fov": 80, "settle": 45,
                                  "cvars": {**START, **vox(0.8, 16), "r.HairStrands.SkyAO": "0"}})
        write(which, heads, shots, wall=0)
    if which == "beside":     # for the person: today's hair, ours, Epic's own, the same light and views
        rows = {"today_loose": ("F", "mesh:loose"), "ours_loose": ("F", "F_loose"), "epic_straight": ("F", "epic:Hair_L_Straight"),
                "today_spirals": ("F", "mesh:spirals"), "ours_spirals": ("F", "F_spirals"), "epic_curly": ("F", "epic:Hair_M_BobCurly"),
                "today_sweep": ("M", "mesh:side_sweep"), "ours_sweep": ("M", "M_side_sweep"), "epic_sweep": ("M", "epic:Hair_S_SideSweptFringe"),
                "today_curtains": ("M", "mesh:curtains"), "ours_curtains": ("M", "M_curtains"), "epic_slick": ("M", "stock")}
        heads, shots = [], []
        for n, (sex, hair) in rows.items():
            heads.append({**head(sex, hair, tone="auburn" if "s" == n.split("_")[1][0] and sex == "F" else "dark", brows=not hair.startswith("none")), "set": n})
            near = {**vox(0.6, 32, 1.5), "r.HairStrands.SkyAO": "0"}
            shots += [{**x, "set": n, "settle": 70, "cvars": {**START, **near}} for x in views(mid(sex), tag=n + "_", dist=72, fov=36)]
        write(which, heads, shots, res=[1280, 1280], wall=0)
    SET = json.loads((pathlib.Path(__file__).resolve().parent / "lods.json").read_text())["settings"]
    if which == "last":       # the last questions, one short plan each
        play, crowd_ = pilots("play:"), pilots("crowd:")
        mixed = {s: [play[s][0], play[s][0] if s == "M" else play[s][1], *[crowd_[s][k % 2] for k in range(10)]] for s in "FM"}
        three = crowd(3, play, "x")
        shot = {"set": "x", **PLAY, "settle": 90, "measure": 120, "cvars": {**START, **SET["always"]}}
        # no binding asset at all, and the heads turning; then hidden, as under a hood
        write("nobind", [{**h, "binding": ""} for h in three], [{**shot, "name": "start_play3_nobind", "turn": 3}, {**shot, "name": "start_play3_hidden", "hide": 1},
                                                                {**shot, "name": "start_play3_back"}], wall=0)
        # strands switched off before the engine starts: the packaged game crashed on it once
        write("strands0", three, [{**shot, "name": "start_play3_off"}], wall=0, args=["-dpcvars=r.HairStrands.Strands=0"])
        for look, vars in (("start", START), ("best", BEST)):
            write(f"dark_{look}", crowd(3, mixed, "x"), [{**shot, "name": f"{look}_play3_dark", "cvars": {**vars, **SET["always"]}, "settle": 150, "measure": 0}], wall=0,
                  sun=[-8, 215, 0.02], sky=0.05, lamp=60)
        timing("final", {"hair": mixed, "today": {"F": ["mesh:loose", "mesh:spirals"], "M": ["mesh:side_sweep", "mesh:curtains"]}}, {"": SET["always"]},
               counts=(1, 3, 11), looks=("start", "best"), rounds=3, pictures=True, settle=100)
        timing("finalclose", {"full": pilots("full:"), "today": {"F": "mesh:loose", "M": "mesh:side_sweep"}}, {"": {**SET["always"], **SET["close"]}, "s67": {**SET["always"], **SET["close"], "r.ScreenPercentage": "67"}},
               counts=(1,), cams=("close",), looks=("start", "best"), rounds=3, pictures=True, settle=120)
    if which == "grain":      # the hair's shadow: always there from the first frame, and without grain at 2 m
        a = {**SET["always"], "r.HairStrands.Voxelization.Virtual.Adaptive": "0"}
        step = "r.HairStrands.Voxelization.Raymarching.SteppingScale"
        page, size = "r.HairStrands.Voxelization.Virtual.VoxelPageResolution", "r.HairStrands.Voxelization.Virtual.VoxelWorldSize"
        tries = {"fixed": {}, "fixed_sh1": {step + ".Shadow": "1"}, "fixed_sh05": {step + ".Shadow": "0.5"}, "fixed_step1": {step: "1"}, "fixed_v6sh1": {size: "0.6", step + ".Shadow": "1"},
                 "fixed_v5sh1": {size: "0.5", step + ".Shadow": "1"}}
        heads = [{**head("F", "play:F_loose"), "brow_cards": 1}, {**head("M", "play:M_curtains", at=(60, 0, 0)), "brow_cards": 1}, {**head("F", "play:F_spirals", at=(-60, 0, 0)), "brow_cards": 1}]
        write("grainlook", heads, [{"name": k, "cam": [120, 200, 172], "look": [10, 0, 158], "fov": 50, "settle": 60, "cvars": {**START, **a, **v}} for k, v in tries.items()], wall=0)
        timing(which, {"play": pilots("play:")}, {k: {**a, **v} for k, v in tries.items()}, counts=(3,), rounds=3, settle=100)
        crowd_, play = pilots("crowd:"), pilots("play:")
        mixed = {s: [play[s][0], play[s][0] if s == "M" else play[s][1], *[crowd_[s][k % 2] for k in range(10)]] for s in "FM"}
        for look in ("start", "best"):
            timing(f"last_{look}", {"hair": mixed}, {"": a, "sh1": {**a, step + ".Shadow": "1"}}, counts=(1, 3, 11, 24), looks=(look,), rounds=3, settle=100)
    if which == "done":       # the finished set-up: the pictures for the person, deep shadows on the sun, NVIDIA's DLSS
        play, crowd_ = pilots("play:"), pilots("crowd:")
        mixed = {s: [play[s][0], play[s][0] if s == "M" else play[s][1], *[crowd_[s][k % 2] for k in range(10)]] for s in "FM"}
        a, near = SET["always"], {**SET["always"], **SET["close"]}
        for deep in (0, 1):
            timing(f"deep{deep}", {"hair": mixed}, {"": a}, counts=(3,), rounds=2, settle=100, pictures=True, deep=deep)
        p = json.loads(timing("dlss", {"hair": mixed}, {"": {**a, "r.AntiAliasingMethod": "4", "r.NGX.DLSS.Enable": "1", "r.ScreenPercentage": "67"}},
                              counts=(3, 11), rounds=2, settle=120, pictures=True, dlss=1).read_text())
        for shot in p["shots"]:
            shot["name"] = shot["name"].replace("start_", "dlss_")
            shot["cvars"].update({"r.AntiAliasingMethod": "4", "r.NGX.DLSS.Enable": "1", "r.ScreenPercentage": "67"})
        (WORK / "plans/dlss.json").write_text(json.dumps(p, indent=1))
        rows = {"today_loose": ("F", "mesh:loose"), "ours_loose": ("F", "full:F_loose"), "epic_straight": ("F", "epic:Hair_L_Straight"),
                "today_spirals": ("F", "mesh:spirals"), "ours_spirals": ("F", "full:F_spirals"), "epic_curly": ("F", "epic:Hair_M_BobCurly"),
                "today_sweep": ("M", "mesh:side_sweep"), "ours_sweep": ("M", "full:M_side_sweep"), "epic_sweep": ("M", "epic:Hair_S_SideSweptFringe"),
                "today_curtains": ("M", "mesh:curtains"), "ours_curtains": ("M", "full:M_curtains"), "epic_slick": ("M", "stock")}
        light = {n.replace("ours", "play"): (s, h.replace("full:", "play:")) for n, (s, h) in rows.items() if n.startswith("ours")}
        heads, shots = [], []
        for n, (sex, hair) in {**rows, **light}.items():
            heads.append({**head(sex, hair, tone="dark"), "set": n})
            shots += [{**x, "set": n, "settle": 60, "cvars": {**START, **(a if x["name"].endswith("_play") else near)}} for x in views(mid(sex) + (2 if sex == "M" else 0), tag=n + "_", dist=72, fov=36)
                      if not (n.startswith("play") and not x["name"].endswith("_play"))]
        write("beside", heads, shots, res=[1280, 1280], wall=0)
    if which == "fill":       # hair that fills the picture: 2 samples a pixel ran out of room and broke into sparks. What does it need?
        near = {**SET["always"], **SET["close"]}
        msaa, mean = "r.HairStrands.Visibility.MSAA.SamplePerPixel", "r.HairStrands.Visibility.MSAA.MeanSamplePerPixel"
        tries = {"s2": {msaa: "2", mean: "0.75"}, "s2full": {msaa: "2", mean: "1"}, "s4": {msaa: "4", mean: "0.75"}, "s4full": {msaa: "4", mean: "1"}, "s8": {msaa: "8", mean: "0.75"}}
        heads, shots = [{**head("F", "none"), "set": "none"}], []
        for n, hair in {"loose": "full:F_loose", "spirals": "full:F_spirals", "epic": "epic:Hair_M_BobCurly"}.items():
            heads.append({**head("F", hair), "set": n})
        for look, vars in (("start", START), ("best", BEST)):
            for n in ("none", "loose", "spirals", "epic"):
                for k, v in ({"": {}} if n == "none" else tries).items():
                    shots.append({"name": f"{look}_close1_{n}{'_' + k if k else ''}_r0", "set": n, "cam": [0, -45, mid("F") + 3], "look": [0, 0, mid("F")], "fov": 40,
                                  "settle": 60, "measure": 60, "cvars": {**vars, **near, **v}})
        write(which, heads, shots, wall=0)
    if which == "final2":     # the set-up as it is handed over: in play, close up, and the worst case (the camera at the back of a head)
        play, crowd_ = pilots("play:"), pilots("crowd:")
        mixed = {s: [play[s][0], play[s][0] if s == "M" else play[s][1], *[crowd_[s][k % 2] for k in range(10)]] for s in "FM"}
        a, near = SET["always"], {**SET["always"], **SET["close"]}
        for look in ("start", "best"):
            timing(f"end_{look}", {"hair": mixed}, {"": a}, counts=(3, 11, 24), looks=(look,), rounds=2, settle=80, pictures=True)
        timing("end_night", {"hair": mixed}, {"": a}, counts=(3, 11), rounds=2, settle=80, pictures=True, sun=[-8, 215, 0.02], sky=0.05, lamp=60)
        timing("end_close", {"full": pilots("full:")}, {"": near}, counts=(1,), cams=("close",), looks=("start", "best"), rounds=2, pictures=True, settle=80)
        heads, shots = [{**head("F", "none"), "set": "none"}], []
        for n, hair in {"full": "full:F_loose", "play": "play:F_loose", "crowd": "crowd:F_loose"}.items():
            heads.append({**head("F", hair), "set": n})
        for look, vars in (("start", START), ("best", BEST)):
            for n in ("none", "full", "play", "crowd"):
                shots.append({"name": f"{look}_close1_{n}_r0", "set": n, "cam": [0, -45, mid("F") + 3], "look": [0, 0, mid("F")], "fov": 80, "settle": 80, "measure": 80, "cvars": {**vars, **a}})
        write("end_back", heads, shots, wall=0)
