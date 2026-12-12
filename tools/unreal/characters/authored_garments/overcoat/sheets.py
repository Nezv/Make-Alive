"""Final sheets and report.md for the overcoat. `python sheets.py` (plain Python + PIL, after finish.py ran for F and M)."""
import json
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
LIB = os.path.join(ROOT, "library", "gated", "characters", "M1_overcoat")
WORK = os.path.join(LIB, "work")
REF = os.path.join(ROOT, "library", "gated", "S118", "refs", "coat", "ref_coat_1.jpg")
W, H = 600, 800


def cell(path, label, crop=None):
    im = Image.open(path).convert("RGB")
    if crop:
        im = im.crop(crop)
    s = min(W / im.width, H / im.height)
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    c = Image.new("RGB", (W, H), (60, 62, 68))
    c.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    ImageDraw.Draw(c).text((10, 8), label, fill=(255, 255, 255))
    return c


def lod_cell(sex):
    a = Image.open(os.path.join(WORK, f"f_{sex}_lod0.png")).convert("RGB").crop((110, 120, 490, 800))
    b = Image.open(os.path.join(WORK, f"f_{sex}_lod2.png")).convert("RGB").crop((110, 120, 490, 800))
    im = Image.new("RGB", (760, 680))
    im.paste(a, (0, 0))
    im.paste(b, (380, 0))
    d = ImageDraw.Draw(im)
    d.text((8, 6), "LOD0 13.5k", fill=(255, 255, 255))
    d.text((388, 6), "LOD2 3.0k", fill=(255, 255, 255))
    c = Image.new("RGB", (W, H), (60, 62, 68))
    im = im.resize((W, int(680 * W / 760)))
    c.paste(im, (0, (H - im.height) // 2))
    ImageDraw.Draw(c).text((10, 8), f"{sex}: LOD0 vs LOD2", fill=(255, 255, 255))
    return c


def grid(cells, cols, path):
    rows = (len(cells) + cols - 1) // cols
    s = Image.new("RGB", (W * cols, H * rows), (30, 30, 30))
    for i, c in enumerate(cells):
        s.paste(c, ((i % cols) * W, (i // cols) * H))
    s.save(path)


def p(n):
    return os.path.join(WORK, n)


grid([cell(REF, "ref_coat_1.jpg"), cell(p("f_F_front.png"), "F front"), cell(p("f_F_q.png"), "F 3/4"), cell(p("f_F_neck.png"), "F neck / lapel"),
      cell(p("f_M_front.png"), "M front"), cell(p("f_M_q.png"), "M 3/4"), cell(p("f_M_side.png"), "M side"), cell(p("f_M_neck.png"), "M neck / lapel")],
     4, os.path.join(LIB, "overcoat_vs_ref_4x2.png"))
grid([cell(p("f_F_back.png"), "F back"), cell(p("f_M_back.png"), "M back"), cell(p("f_F_wire.png"), "F wireframe LOD0"), cell(p("f_M_wire.png"), "M wireframe LOD0"),
      lod_cell("F"), lod_cell("M"), cell(p("f_F_stride.png"), "F stride deformation"), cell(p("f_M_stride.png"), "M stride deformation")],
     4, os.path.join(LIB, "overcoat_angles_4x2.png"))
grid([cell(p("f_F_arms_down.png"), "F arms down"), cell(p("f_F_arms_up.png"), "F arms up +45"), cell(p("f_F_pocket.png"), "F pocket / buttons"),
      cell(p("f_M_arms_down.png"), "M arms down"), cell(p("f_M_arms_up.png"), "M arms up +45"), cell(p("f_M_pocket.png"), "M pocket / buttons")],
     3, os.path.join(LIB, "overcoat_poses_3x2.png"))

S = {s: json.load(open(p(f"stats_{s}.json"))) for s in "FM"}
lines = ["# S127 M1 · Wave 3 White Wool Overcoat (Female + Male, Blender only)", "",
         "Parametric build (`authored_garments/overcoat/geo.py`, `build.py`, `finish.py`, `sheets.py`) fitted to `her_rig.blend` / `his_rig.blend`; "
         "metres in the masters, centimetres in the FBX. Nothing committed.", "",
         "## Files (`assets/garments/wave3/overcoat/`)", "",
         "`overcoat_F_master.blend`, `overcoat_M_master.blend`, `SKM_overcoat_{F,M}_LOD0..3.fbx`, `T_overcoat_{F,M}_{N,AO,Wear}.png` (2048², UV1).", "",
         "## Triangles, per LOD", "", "| | LOD0 | LOD1 | LOD2 | LOD3 |", "|---|---|---|---|---|"]
for s in "FM":
    lines.append(f"| {s} | " + " | ".join(str(S[s][f'LOD{i}']['tris']) for i in range(4)) + " |")
lines += ["", "Targets: 12-16k / ~6k / ~3k / ~1.2k. LOD0 is built once (res 1.12, two-layer 4.6 mm shell); LOD1-3 are Decimate (collapse) copies of it with weights, "
          "ClothPin/TearZone and UV1 carried over, so all four share the same 2K maps.", "",
          "## Mesh checks (LOD0 / LOD1 / LOD2 / LOD3)", "", "| | non-manifold edges (>2 faces) | boundary edges | zero-area faces | loose verts | coincident vertex pairs (1e-5 m) | bones with weights |", "|---|---|---|---|---|---|---|"]
for s in "FM":
    for i in range(4):
        r = S[s][f"LOD{i}"]
        lines.append(f"| {s} LOD{i} | {r['nonmanifold_edges']} | {r['boundary_edges']} | {r['zero_area_faces']} | {r['loose_verts']} | {r['coincident_pairs']} | {r['bones_used']} |")
r = S["F"]["LOD0"]
lines += ["", "Vertices were welded at 1e-5 m before UV1 (pairs found before welding: "
          f"F {S['F']['precoincident_pairs']}, M {S['M']['precoincident_pairs']}). The boundary edges are the single-sided parts "
          "(button discs, pocket welts and mouths, buttonhole slits) and the sleeve/hem open ends of the lining, not holes in the wool shell.", "",
          "## UV, vertex colours, materials", "",
          f"- UV layers: {', '.join(r['uv_layers'])}. UV0 = metres / 0.10 (a 10 cm wool tile); UV1 = non-overlapping 0..1 pack "
          f"(F LOD0 range {r['uv1_min'][0]:.3f}..{r['uv1_max'][0]:.3f} x {r['uv1_min'][1]:.3f}..{r['uv1_max'][1]:.3f}), 8 px margin at 2K.",
          "- Vertex colour (both exported in every FBX, verified by name in the binary): `ClothPin` (grey 1.0 over shoulders, chest, lapels, collar and the upper "
          "sleeves; falls to 0 below the waist on the skirt and toward the cuffs), `TearZone` RGBA: R left sleeve, G right sleeve, B torso/skirt/lapels/pockets, A hem and cuff edge wear.",
          "- Materials (4 slots): `M_overcoat_wool`, `M_overcoat_lining`, `M_overcoat_button`, `M_overcoat_pocket`.",
          "- Bakes (Cycles, 2K, from an 867k-triangle copy = LOD0 simple-subdivided x3 and displaced 1.1 mm with a wool noise): tangent Normal, AO (coat + body as occluder), Wear (sharp edges + hem/cuff + convexity x noise).",
          "- Weights: Data Transfer from the body skin (nearest surface), then: arm weights faded out on the trunk below the armpit, trunk weights faded out along the sleeves, "
          "skirt below the hip blended up to 50% pelvis, limit 4, normalise.", "",
          "## Pose checks (`overcoat_angles_4x2.png`, `overcoat_poses_3x2.png`)", "",
          "Arms down (35 deg in), arms up (+45 deg from the A-pose) and a walking stride (thigh/calf/arm swing) on LOD0 with the MetaHuman skeleton, both sexes. "
          "After fixing the weights (the first pass let the torso sides follow the upper arm, which dragged big wings out under the raised arms) the raised-arm pose has only a small armpit gusset.", "",
          "## Honest critique against `ref_coat_1.jpg`", "",
          "- Reads as an open, knee-length, straight-hanging overcoat with notched lapels, welt pockets, two buttons, vent and cuffs; it is not a bell or a lab coat. White, heavy, hem hangs plumb to just above the knee.",
          "- Lapels were widened for this revision (reach about 11 cm off the front edge, slanted top edge forming the gorge notch, roll line ending at the first button). They are still a fairly stiff flap compared with the reference's sculpted roll; the notch is shallow.",
          "- Folds are shallow: the analytic pleats show only on the skirt and sleeves, the 4.6 mm solid edge and the wool normal map carry most of the heaviness. No cloth simulation was run for the skirt (analytic pleats instead); Chaos Cloth readiness is the manifold shell, `ClothPin` and the weights.",
          "- Shoulders are structured but a little squared. Neck fix: the collar stand now clears the neck by 8 mm (was 16 mm) and the undercollar is wool, not dark lining; shots are rendered on the body with head and neck, so no dark wedge shows between collar and neck. A thin dark rim remains on the collar edge walls from AO. The bare chest shows through the open front (the body's own shape).",
          "- LOD3 (1.2k) collapses the two shell layers and the lapel into a rough silhouette; fine for 15 m+, not for close-ups. Buttons, welts and buttonholes are single-sided and lose detail from LOD1.",
          "- Gate 1 (Female, before male/LOD/bakes): `gate1_F_overcoat.png` beside the reference passed on silhouette, lapel, hem and collar; the solid-edge version was applied after.",
          "- Not run: any Unreal import (Blender only, as briefed)."]
open(os.path.join(LIB, "report.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("sheets + report written")
