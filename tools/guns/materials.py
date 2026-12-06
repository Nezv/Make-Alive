"""The guns' Blender materials (S026), one per slot, made to match game/guns/gun_materials.gd: the same numbers
(read from that file's SLOTS), the same wear from the vertex colour's alpha, the same tint, the same surface
textures from the UV's u. Only the pictures use them; the game draws with its own shader."""
import json
import re
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
GD = ROOT / "game" / "guns" / "gun_materials.gd"


def slots():
    text = GD.read_text(encoding="utf-8")
    m = re.search(r"const SLOTS := (\{.*?\n\})", text, re.S)
    return json.loads(m.group(1))


class _T:
    """A little node-tree writer."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def node(self, kind, **inputs):
        n = self.nt.nodes.new(kind)
        n.location = (self.x, 0)
        self.x += 40
        for k, v in inputs.items():
            if hasattr(n, k) and not k[0].isupper():
                setattr(n, k, v)
        return n

    def link(self, out, inp):
        self.nt.links.new(out, inp)

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.link(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=0.0):
        n = self.node("ShaderNodeMath", operation=op)
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        self.set(n.inputs[2], c)
        return n.outputs[0]

    def smooth(self, v, a, b):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.set(n.inputs["Value"], v)
        n.inputs["From Min"].default_value = a
        n.inputs["From Max"].default_value = b
        return n.outputs["Result"]

    def mix(self, a, b, f):
        n = self.node("ShaderNodeMix", data_type="RGBA")
        self.set(n.inputs["Factor"], f)
        self.set(n.inputs[6], a)
        self.set(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, a, b, f):
        n = self.node("ShaderNodeMix", data_type="FLOAT")
        self.set(n.inputs["Factor"], f)
        self.set(n.inputs[2], a)
        self.set(n.inputs[3], b)
        return n.outputs[0]

    def noise(self, vec, scale):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        self.set(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 1.0
        return n.outputs["Fac"]

    def ridge(self, u):
        f = self.math("FRACT", u)
        a = self.math("ABSOLUTE", self.math("SUBTRACT", f, 0.5))
        return self.smooth(a, 0.08, 0.32)


def _opaque(name, s):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    t = _T(mat)
    out = t.node("ShaderNodeOutputMaterial")
    bsdf = t.node("ShaderNodeBsdfPrincipled")
    t.link(bsdf.outputs[0], out.inputs["Surface"])
    col = t.node("ShaderNodeVertexColor", layer_name="Col")
    tc = t.node("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    sep = t.node("ShaderNodeSeparateXYZ")
    t.link(obj, sep.inputs[0])
    gx, gy = sep.outputs[0], sep.outputs[2]
    gz = t.math("MULTIPLY", sep.outputs[1], -1.0)
    uv = t.node("ShaderNodeUVMap", uv_map="UVMap")
    usep = t.node("ShaderNodeSeparateXYZ")
    t.link(uv.outputs[0], usep.inputs[0])
    code = t.math("FLOOR", usep.outputs[0])

    alpha = col.outputs["Alpha"]
    speck = t.math("SUBTRACT", t.noise(obj, 260.0 * 0.5), 0.5)
    worn = t.smooth(t.math("ADD", alpha, t.math("MULTIPLY", speck, 0.12)), 0.64, 0.9)
    grime = t.math("MULTIPLY", t.smooth(alpha, 0.43, 0.2), s["grime"])
    tint = col.outputs["Color"]
    if name == "wood":
        vec = t.node("ShaderNodeCombineXYZ")
        t.set(vec.inputs[0], t.math("MULTIPLY", gx, 90.0))
        t.set(vec.inputs[1], t.math("MULTIPLY", gy, 90.0))
        t.set(vec.inputs[2], t.math("MULTIPLY", gz, 6.0))
        ring = t.math("ADD", t.math("MULTIPLY", t.noise(vec.outputs[0], 1.0), 6.0), t.math("MULTIPLY", gy, 60.0))
        band = t.smooth(t.math("MULTIPLY", t.math("ABSOLUTE", t.math("SUBTRACT", t.math("FRACT", ring), 0.5)), 2.0),
                        0.2, 0.8)
        fac = t.mixf(0.72, 1.12, band)
        mul = t.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mul.inputs["Factor"].default_value = 1.0
        t.link(tint, mul.inputs[6])
        cc = t.node("ShaderNodeCombineColor")
        for i in range(3):
            t.set(cc.inputs[i], fac)
        t.link(cc.outputs[0], mul.inputs[7])
        tint = mul.outputs[2]
    if s["bare"] > 0.5:
        worn_col = tuple(s["edge"]) + (1.0,)
    else:
        g = t.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        g.inputs["Factor"].default_value = 1.0
        t.link(tint, g.inputs[6])
        g.inputs[7].default_value = (s["gain"], s["gain"], s["gain"], 1.0)
        worn_col = g.outputs[2]
    base = t.mix(tint, worn_col, worn)
    dark = t.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    dark.inputs["Factor"].default_value = 1.0
    t.link(base, dark.inputs[6])
    gfac = t.math("SUBTRACT", 1.0, t.math("MULTIPLY", grime, 0.55))
    gc = t.node("ShaderNodeCombineColor")
    for i in range(3):
        t.set(gc.inputs[i], gfac)
    t.link(gc.outputs[0], dark.inputs[7])
    t.link(dark.outputs[2], bsdf.inputs["Base Color"])
    t.set(bsdf.inputs["Metallic"], t.mixf(s["metallic"], s["edge_metallic"], worn))
    rough = t.math("ADD", t.mixf(s["rough"], s["edge_rough"], worn), t.math("MULTIPLY", grime, 0.15))
    t.set(bsdf.inputs["Roughness"], rough)

    # the surface textures, as in the game's height()
    def is_(k):
        return t.math("COMPARE", code, float(k), 0.5)

    h_st = t.noise(obj, 1500.0 * 0.5)
    h_ck = t.math("MINIMUM", t.ridge(t.math("MULTIPLY", t.math("ADD", gz, gy), 520.0)),
                  t.ridge(t.math("MULTIPLY", t.math("SUBTRACT", gz, gy), 520.0)))
    h_lz = t.ridge(t.math("MULTIPLY", t.math("ADD", gy, gx), 450.0))
    h_lx = t.ridge(t.math("MULTIPLY", gz, 420.0))
    xyz = t.math("ADD", t.math("ADD", gx, gy), gz)
    x_y = t.math("ADD", t.math("SUBTRACT", gx, gy), gz)
    h_kn = t.math("MINIMUM", t.ridge(t.math("MULTIPLY", xyz, 700.0)), t.ridge(t.math("MULTIPLY", x_y, 700.0)))
    h = 0.0
    for k, hk in ((1, h_st), (2, h_ck), (3, h_lz), (4, h_lx), (5, h_kn)):
        term = t.math("MULTIPLY", is_(k), hk)
        h = term if h == 0.0 else t.math("ADD", h, term)
    bump = t.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.00028
    t.set(bump.inputs["Height"], h)
    t.link(bump.outputs[0], bsdf.inputs["Normal"])
    return mat


def _glass(s):
    mat = bpy.data.materials.new("glass")
    mat.use_nodes = True
    t = _T(mat)
    out = t.node("ShaderNodeOutputMaterial")
    bsdf = t.node("ShaderNodeBsdfPrincipled")
    t.link(bsdf.outputs[0], out.inputs["Surface"])
    col = t.node("ShaderNodeVertexColor", layer_name="Col")
    t.link(col.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = s["rough"]
    bsdf.inputs["Transmission Weight"].default_value = 1.0 - s["alpha"]
    bsdf.inputs["IOR"].default_value = 1.52
    return mat


def make():
    """The six slot materials, by slot name."""
    sl = slots()
    mats = {}
    for name, s in sl.items():
        if name == "glass":
            mats[name] = _glass(s)
        else:
            mats[name] = _opaque(name, s)
    return mats
