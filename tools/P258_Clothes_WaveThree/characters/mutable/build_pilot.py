"""S127: builds CO_Survivor_Pilot_F / _M (UE 5.8 Mutable) on the MetaHuman bodies, in the live editor.

  python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/build_pilot.py [SEX=F|M|FM] [SUFFIX=]

The graph (per sex):
  base object  -> Component "Body" (reference mesh = the MetaHuman body) -> mesh "BodyMesh" (body, LOD0..3, its section tagged "Skin",
                  the smooth skin material MI_SurvivorSkin_Smooth_<F|M>)
  5 object groups (ONE_OR_NONE; the parameters InnerTop, OuterLayer, Bottoms, Footwear, Headwear: 0 = None, 1.. = the options), each option a
  child object with: a Skeletal Mesh Merge modifier (the garment joins "BodyMesh") and, for skin hiding, a Clip With Mesh modifier
  (a volume, a scaled engine cube, aimed at the section tagged "Skin": body faces inside it are not drawn while the garment is on)
  cut groups (ONE_OR_NONE with the one option "On"): Cut_Head, Cut_ArmL, Cut_ArmR, Cut_LegL, Cut_LegR (Clip Morph at the joint, aimed at
  every section tagged "Cuttable": the body and the garments, so a sleeve goes with its arm)
  float parameters: DirtAmount, BloodAmount, TearMaskStrength; BodySlim, BodyHeavy, BodyBroad (P258: each drives the morph target of its name on
  the body and on every garment, so one garment follows the body it is on); colour parameter FabricTint.
P005: the garments are the Wave 3 hero set (import_wave3.py: SKM_<g>_<S> with LOD0..3, MI_W3_<g>_<S>, SM_hide_<g>_<S>); the skin under a garment goes
with a Clip With Mesh of the garment's closed hide volume (bl_hide_proxy.py); the Cut_* switches remove a limb (and the garment's sleeve or leg) with
engine-cube volumes oriented on the bones.
P258: OuterLayer also offers Jacket, Sweatshirt and Zippered (Wave Four, /Game/Authored/Characters/Mutable/Wave4/); their hide volumes also clip the
polo (its section is tagged Under) and the jeans under them.
To add a garment: add a row to garments() (mesh, material, hide volume) and run again."""
import os
from pathlib import Path

import unreal

G = unreal.MutableGraphLib
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
DIR = "/Game/Authored/Characters/Mutable"
HERO = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/"
SHAPED = "/Game/Characters/Hero/Shaped/SKM_Body_%s.SKM_Body_%s"  # the body with the shapes as morph targets: garment/import_shapes.py makes it
SHAPES = ("BodySlim", "BodyHeavy", "BodyBroad")
CUBE = "/Engine/BasicShapes/Cube.Cube"

# slot -> options: (option name, skeletal mesh, material, hide volume static mesh)
W3 = DIR + "/Wave3_M1/"
# P258: Wave Four's garments, from the Tripo references (tools/P258_Clothes_WaveFour/garment: fit.py, export.py, import_skm.py).
# Their hide volume fills everything between the skin and the garment, so it takes the polo and the jeans' waist under
# them away too (the sections tagged Under and Jeans), not only the skin.
W4 = DIR + "/Wave4/"
W4_OPTIONS = ("Jacket", "Sweatshirt", "Zippered")
UNDER_TAGS = ("Skin", "Under", "Jeans")


def garments(sex):
    t = "F" if sex == "Female" else "M"
    def g(n):
        return (W3 + "SKM_%s_%s.SKM_%s_%s" % (n, t, n, t), W3 + "MI_W3_%s_%s.MI_W3_%s_%s" % (n, t, n, t), W3 + "SM_hide_%s_%s.SM_hide_%s_%s" % (n, t, n, t))
    def w4(n):
        return (W4 + "SKM_%s_%s.SKM_%s_%s" % (n, t, n, t), W4 + "MI_W4_%s.MI_W4_%s" % (n, n), W4 + "SM_hide_%s_%s.SM_hide_%s_%s" % (n, t, n, t))
    return {
        "InnerTop": [("Polo", *g("polo"))],
        "OuterLayer": [("Overcoat", *g("overcoat"))] + [(n, *w4(n)) for n in W4_OPTIONS],
        "Bottoms": [("Jeans", *g("jeans"))],
        "Footwear": [("Boots", *g("boots"))],
        "Headwear": [],  # no Wave 3 headwear mesh yet: the slot is wired and empty until the beanie lands
    }


# MetaHuman body bones in component cm (UE: x to the character's left, y forward, z up), from p005_bones.py
BONES = {
    "Female": {"neck_01": (0.0, -1.8, 143.1), "upperarm_l": (15.2, -2.3, 135.2), "lowerarm_l": (31.8, -1.5, 113.5), "hand_l": (44.9, 14.5, 97.9), "thigh_l": (9.0, 2.2, 90.6)},
    "Male": {"neck_01": (0.0, -1.1, 151.1), "upperarm_l": (18.0, -1.9, 142.6), "lowerarm_l": (35.4, -1.1, 119.8), "hand_l": (49.3, 15.9, 103.1), "thigh_l": (9.1, 2.7, 93.0)},
}


def seg_box(p0, p1, half_w, extend=0.0):
    """A cut volume along p0 -> p1 (the engine cube scaled): (transform string for the Clip With Mesh node)."""
    a, b = unreal.Vector(*p0), unreal.Vector(*p1)
    d = (b - a); length = d.length(); d = d / length
    b = b + d * extend; length += extend
    rot = unreal.MathLibrary.find_look_at_rotation(a, b).quaternion()
    c = (a + b) * 0.5
    return ("(Rotation=(X=%f,Y=%f,Z=%f,W=%f),Translation=(X=%f,Y=%f,Z=%f),Scale3D=(X=%f,Y=%f,Z=%f))"
            % (rot.x, rot.y, rot.z, rot.w, c.x, c.y, c.z, length / 100.0, 2 * half_w / 100.0, 2 * half_w / 100.0))


def cut_volumes(sex):
    """parameter -> transforms of the cube volumes that make it. Each limb goes from the joint outwards; a leg from 9 cm under the hip joint."""
    bn = BONES[sex]
    def mirror(p):
        return (-p[0], p[1], p[2])
    def arm(m):
        f = (lambda p: p) if not m else mirror
        sh, el, ha = f(bn["upperarm_l"]), f(bn["lowerarm_l"]), f(bn["hand_l"])
        d = unreal.Vector(*el) - unreal.Vector(*sh); d = d / d.length()
        start = unreal.Vector(*sh) + d * 2.0
        return [seg_box((start.x, start.y, start.z), el, 11.0, extend=4.0), seg_box(el, ha, 14.5, extend=34.0)]
    def leg(m):
        sgn = -1.0 if m else 1.0
        z = bn["thigh_l"][2] - 9.0
        # an upright box: x from 0.8 cm off the midline outwards, down through the floor
        cx = sgn * (0.8 + 24.0)
        return ["(Rotation=(X=0,Y=0,Z=0,W=1),Translation=(X=%f,Y=0,Z=%f),Scale3D=(X=0.48,Y=0.9,Z=%f))" % (cx, (z - 20.0) / 2.0, (z + 20.0) / 100.0)]
    nz = bn["neck_01"][2]
    head = ["(Rotation=(X=0,Y=0,Z=0,W=1),Translation=(X=0,Y=0,Z=%f),Scale3D=(X=1.2,Y=1.2,Z=0.8))" % (nz + 40.0)]
    return {"Cut_Head": head, "Cut_ArmL": arm(False), "Cut_ArmR": arm(True), "Cut_LegL": leg(False), "Cut_LegR": leg(True)}


LODS = 4
POLO_HEM = {"Female": 92.7, "Male": 93.3}  # cm, the polo's lowest vertex (Blender read of the exported FBX)
SLOTS = ["InnerTop", "OuterLayer", "Bottoms", "Footwear", "Headwear"]


class Builder:
    def __init__(self, co):
        self.co, self.n, self.errors, self.pinlog, self.skin_secs, self.cloth_secs, self.tex_nodes, self.slot, self.sec_slot, self.morphs = co, 0, [], False, [], [], {}, None, {}, []

    def err(self, e):
        if e:
            self.errors.append(e); unreal.log_warning("PILOT " + e)

    def node(self, cls, x=0, y=0, **props):
        n = G.add_node(self.co, cls, x, y)
        for k, v in props.items():
            self.err(G.set_property(n, k, str(v)))
        return n

    def string(self, v, x=0, y=0):
        return self.node("CustomizableObjectNodeStaticString", x, y, Value=v)

    def link(self, a, out, b, inp):
        self.err(G.connect(a, out, b, inp))

    def part(self, mesh, mat, lods, x, y, tags=None):
        """A skeletal mesh + one section (on the LOD 0 pin, for every LOD) -> Make_V2, which keeps a pin per LOD so the object can have them. Returns the make node."""
        mk = self.node("CONodeSkeletalMeshMake_V2", x + 600, y)
        for _ in range(lods - 1):
            G.add_pin_from_ui(mk)
        sm = self.node("CustomizableObjectNodeSkeletalMesh", x, y, SkeletalMesh=mesh)
        G.reconstruct(sm)
        # Mutable builds LOD k from every surface on the LOD pins 0..k, reading the source mesh's LOD k each time: ONE section on the LOD 0 pin
        # serves all LODs (a section per LOD pin made LOD k carry k+1 copies of the mesh).
        for i in range(1):
            sec = self.node("CONodeSkeletalMeshSection", x + 300, y + 200 * i, Material=mat)
            (self.skin_secs if tags and "Skin" in tags else self.cloth_secs).append(sec)
            self.sec_slot[sec] = self.slot
            if tags:
                self.err(G.set_property(sec, "Tags", "(" + ",".join('"%s"' % t for t in tags) + ")"))
            G.reconstruct(sec)
            self.textures(sec, mat, x + 150, y + 200 * i)
            self.link(sm, "LOD %d - Section 0 - Mesh" % i, sec, "Mesh_Input_Pin")
            self.link(sec, "Mesh Section_Output_Pin", mk, "LOD %d" % i)
            # the default layout cuts the UVs into grid blocks (Resizable + Rectangles); pass-through textures need the UVs left as they are
            for owner in (sm, sec):
                unreal.log("PV layout %s" % G.set_layout_property(owner, "PackingStrategy", "Overlay"))
        return mk

    def shaped(self, mk, x, y):
        """The part `mk` made, through one morph node per body shape. Returns the last node; build() links their factors."""
        for i, shape in enumerate(SHAPES):
            m = self.node("CONodeSkeletalMeshMorph", x + 200 * i, y)
            self.err(G.set_property(m, "MorphTargetName", shape))
            self.link(mk, "Skeletal Mesh", m, "Skeletal Mesh")
            self.morphs.append((shape, m))
            mk = m
        return mk

    def textures(self, sec, mat, x, y):
        """Mutable leaves a material's texture parameters at a placeholder unless an image node feeds them: the material instance's own
        textures go in as pass-through images (kept as the asset, no compositing)."""
        mi = unreal.load_asset(mat)
        for line in G.list_pins(sec):
            if not line.startswith("In : passThroughImage : "):
                continue
            name = line.split(" : ", 2)[2].replace(" (orphan)", "")
            tex = unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mi, name)
            if not tex:
                continue
            tp = tex.get_path_name()
            node = self.tex_nodes.get(tp)
            if node is None:
                node = self.node("CustomizableObjectNodeTexture", x, y, Texture=tp)
                G.reconstruct(node)
                self.tex_nodes[tp] = node
            self.link(node, "Passthrough Texture", sec, name)
            # the pass-through textures are not packed into Mutable's layout, so the mesh UVs must not be either
            unreal.log("PV ignore-layout %s %s" % (name, G.set_pin_data_property(sec, name, "UVLayoutMode", "Ignore")))

    def group(self, name, y, kind="COGT_ONE_OR_NONE"):
        grp = self.node("CustomizableObjectNodeObjectGroup", 1500, y, GroupType=kind)
        self.link(self.string(name, 1200, y), "Value", grp, "Name")
        self.link(grp, "Group", self.base, "Children")
        return grp

    def child(self, grp, name, y):
        ch = self.node("CustomizableObjectNodeObject", 1800, y, bIsBase="False")
        G.reconstruct(ch)
        self.link(self.string(name, 1500, y), "Value", ch, "Name")
        self.link(ch, "Object", grp, "Objects")
        return ch

    def tags(self, mod, tag, y):
        self.link(self.string(tag, 1500, y), "Value", mod, "Target Tags")


def build(sex, suffix=""):
    s = "F" if sex == "Female" else "M"
    name = "CO_Survivor_Pilot_%s%s" % (s, suffix)
    path = DIR + "/" + name
    if unreal.EditorAssetLibrary.does_asset_exist(path):  # rebuilt in place: every node but the base object goes
        co = unreal.load_asset(path)
        nodes = G.get_nodes(co)
        base = [n for n in nodes if n.get_class().get_name() == "CustomizableObjectNodeObject" and G.get_property(n, "bIsBase").lower() == "true"][0]
        for n in nodes:
            if n != base:
                G.remove_node(co, n)
    else:
        p = unreal.NewCustomizableObjectParameters(); p.package_path = DIR; p.asset_name = name
        co = unreal.CustomizableObjectEditorFunctionLibrary.new_customizable_object(p)
        base = G.get_nodes(co)[0]
    b = Builder(co)
    b.base = base
    body = HERO % sex + "SKM_MHC_Hero%s_BodyMesh.SKM_MHC_Hero%s_BodyMesh" % (sex, sex)
    skin = DIR + "/MI_SurvivorSkin_Smooth_%s.MI_SurvivorSkin_Smooth_%s" % (s, s)
    comp = b.node("CONodeComponentSkeletalMesh", 1200, 0, ReferenceSkeletalMesh=body)
    b.link(comp, "Component", b.base, "Components")
    b.link(b.string("Body"), "Value", comp, "Name")
    make = b.node("CONodeSkeletalMeshObjectMake", 1200, 200, NumLODs=LODS)  # one LOD per LOD of the body and the garments
    b.link(make, "Passthrough", comp, "Passthrough")
    b.link(b.string("BodyMesh"), "Value", make, "Name")
    shaped = SHAPED % (s, s)
    if not unreal.EditorAssetLibrary.does_asset_exist(shaped):
        raise RuntimeError(shaped + ": missing, run tools/P258_Clothes_WaveFour/garment/import_shapes.py first")
    b.link(b.shaped(b.part(shaped, skin, 4, 0, 400, tags=["Skin", "Cuttable"]), 700, 600), "Skeletal Mesh", make, "Skeletal Mesh")
    y = 1000
    for slot in SLOTS:
        grp = b.group(slot, y)
        for opt, mesh, mat, hide in garments(sex).get(slot, []):
            ch = b.child(grp, opt, y)
            merge = b.node("CONodeModifierMutableSkeletalMeshMerge", 2100, y)
            b.link(b.string("BodyMesh"), "Value", merge, "Skeletal Mesh Name")
            b.link(merge, "Modifier", ch, "Modifiers")
            b.slot = slot
            tags = ["Cuttable", "Jeans"] if slot == "Bottoms" else ["Cuttable", "Under"] if slot == "InnerTop" else ["Cuttable"]
            b.link(b.shaped(b.part(mesh, mat, LODS, 2400, y, tags=tags), 3100, y), "Skeletal Mesh", merge, "Added")
            # skin hiding: the garment's closed hide volume clips the section tagged Skin (the body faces whose vertices lie inside it go);
            # a Wave Four garment's volume also takes the polo (Under) and the jeans (Jeans) under it
            # (one clip per tag: a single clip given the three tags made each update several times slower, P258)
            for k, tag in enumerate(UNDER_TAGS if opt in W4_OPTIONS else ("Skin",)):
                clip = b.node("CustomizableObjectNodeModifierClipWithMesh", 2100, y + 60 + 30 * k)
                sm = b.node("CustomizableObjectNodeStaticMesh", 1800, y + 60 + 30 * k, StaticMesh=hide)
                G.reconstruct(sm)
                pin = [l.split(" : ")[-1] for l in G.list_pins(sm) if l.startswith("Out")]
                if not b.pinlog:
                    b.pinlog = True; unreal.log("PILOT staticmesh pins " + " | ".join(G.list_pins(sm)))
                b.link(sm, pin[0], clip, "Clip Mesh")
                b.link(clip, "Modifier", ch, "Modifiers")
                b.tags(clip, tag, y + 30 * k)
            if slot == "InnerTop":  # the jeans' waistband and belt poke through a polo worn over them: the polo's option removes the jeans' faces above its hem
                zb = POLO_HEM[sex] + 0.5
                tr = "(Rotation=(X=0,Y=0,Z=0,W=1),Translation=(X=0,Y=0,Z=%f),Scale3D=(X=1.2,Y=0.9,Z=%f))" % ((zb + 135.0) / 2.0, (135.0 - zb) / 100.0)
                wc = b.node("CustomizableObjectNodeModifierClipWithMesh", 2100, y + 120, Transform=tr)
                cube = b.node("CustomizableObjectNodeStaticMesh", 1800, y + 120, StaticMesh=CUBE)
                G.reconstruct(cube)
                b.link(cube, [l.split(" : ")[-1] for l in G.list_pins(cube) if l.startswith("Out")][0], wc, "Clip Mesh")
                b.link(wc, "Modifier", ch, "Modifiers")
                b.tags(wc, "Jeans", y + 120)
            y += 300
        y += 200
    for par, volumes in cut_volumes(sex).items():  # a cut removes the limb from the body and from every garment on it (all sections tagged Cuttable)
        grp = b.group(par, y)
        ch = b.child(grp, "On", y)
        for tr in volumes:
            clip = b.node("CustomizableObjectNodeModifierClipWithMesh", 2100, y, Transform=tr, FaceCullStrategy="OneVertexCulled")
            cube = b.node("CustomizableObjectNodeStaticMesh", 1800, y, StaticMesh=CUBE)
            G.reconstruct(cube)
            b.link(cube, [l.split(" : ")[-1] for l in G.list_pins(cube) if l.startswith("Out")][0], clip, "Clip Mesh")
            b.link(clip, "Modifier", ch, "Modifiers")
            b.tags(clip, "Cuttable", y)
            y += 100
        y += 200
    floats = {}
    for par in ("DirtAmount", "BloodAmount", "TearMaskStrength") + SHAPES:
        fp = b.node("CustomizableObjectNodeFloatParameter", 900, y, DefaultValue="0.0")
        b.link(b.string(par, 600, y), "Value", fp, "Name")
        floats[par] = fp
        if not b.pinlog:
            b.pinlog = True; unreal.log("PILOT float pins " + " | ".join(G.list_pins(fp)))
        y += 200
    tints = {"InnerTop": ("FabricTint", "(R=0.30,G=0.28,B=0.25,A=1.0)"), "OuterLayer": ("TintOuterLayer", "(R=0.62,G=0.60,B=0.56,A=1.0)"),
             "Bottoms": ("TintBottoms", "(R=0.06,G=0.06,B=0.065,A=1.0)"), "Footwear": ("TintFootwear", "(R=0.045,G=0.036,B=0.03,A=1.0)")}
    cps = {}
    for slot, (pname, default) in tints.items():
        cp = b.node("CustomizableObjectNodeColorParameter", 900, y, DefaultValue=default)
        b.link(b.string(pname, 600, y), "Value", cp, "Name")
        cps[slot] = cp
        y += 150
    out = lambda n: [l.split(" : ")[-1] for l in G.list_pins(n) if l.startswith("Out")][0]
    for sec in b.skin_secs + b.cloth_secs:
        b.link(floats["DirtAmount"], out(floats["DirtAmount"]), sec, "Dirt")
        b.link(floats["BloodAmount"], out(floats["BloodAmount"]), sec, "Blood")
    for sec in b.cloth_secs:
        b.link(floats["TearMaskStrength"], out(floats["TearMaskStrength"]), sec, "TearMask")
        cp = cps.get(b.sec_slot.get(sec))
        if cp is not None:
            b.link(cp, out(cp), sec, "Colour")
    for shape, m in b.morphs:
        b.link(floats[shape], out(floats[shape]), m, "Factor")
    unreal.EditorAssetLibrary.save_loaded_asset(co)
    return co, b


if "LIVE" in globals():
    out = []
    for sex in {"F": ["Female"], "M": ["Male"]}.get(os.environ.get("SEX", "F"), ["Female", "Male"]):
        co, b = build(sex, os.environ.get("SUFFIX", ""))
        out.append("%s errors=%s" % (co.get_name(), b.errors))
        out += ["  param " + l for l in G.list_parameters(co)]
    unreal.log("PILOT " + " | ".join(out))
    (ROOT / "work/gated/characters/M1_mutable_foundation/build_pilot.txt").write_text("\n".join(out), encoding="utf-8")
