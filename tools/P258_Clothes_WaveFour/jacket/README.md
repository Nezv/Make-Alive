# The bomber jacket (P258, Wave Four)

From `library/references/ref_3D_woman_jacket.glb` (Tripo: 4.86 M triangles, the jacket fused to a dress form, 1024 px
colour, roughness/metal and normal textures) to `/Game/Authored/Clothes/Jacket/SM_Jacket`, five LODs.

Run in this order from the repository root (`B` = Blender 5.3, each through `tools/night/turn.py --`):

| Step | Command | Writes (`work/gated/P258_jacket/`) |
|---|---|---|
| 1 | `B -b --factory-startup --python prep.py` | `cache/source.blend`, `cache/mesh.npz` |
| 2 | `python segment.py` (numpy, scipy) | `cache/keep.npy`: the faces that are jacket, not form or cuff caps |
| 3 | `B ... --python shell.py` | `cache/shell.blend`: `closed` (all of it, a `keep` face attribute) and `high`, in metres |
| 4 | `B ... --python retopo.py` | `cache/retopo.blend`: QuadriFlow quads over the closed surface (form included) |
| 5 | `B ... --python cut.py` | `cache/cut.blend`: `lod0`, the form's quads cut away, holes closed, rims relaxed |
| 6 | `B ... --python bake.py` | `textures/jacket_{basecolor,normal,orm}.png` (2048 px), `cache/bake.blend` |
| 7 | `B ... --python lods.py` | `jacket_LOD0-4.glb`, `jacket_lods.txt`, `cache/gltf/` |
| 8 | `python tools/unreal/live.py run .../import_ue.py` | `SM_Jacket` with its LODs, `MI`, three textures |
| 9 | `python tools/unreal/live.py run .../shots_ue.py` | `shots/lod<n>_<angle>[_wire].png` |
| 10 | `python sheet.py` | `jacket_lods_<angle>.jpg` |

Then `python tools/publish.py P258` (into `library/outputs/P258_Clothes/WaveFour`).

Why this way:

- The form is found, not guessed: faces joined across creases under 4 degrees make smooth regions, and the region most
  of the sternum's frontmost faces fall on is the form. The flat downward discs closing the cuffs go too.
- QuadriFlow runs on the closed surface. On the open shell it folded the zipper lips and closed the cuffs; the closed
  one is a plain two-manifold, and the cut afterwards leaves clean quad rims at the hem, neck and cuffs.
- The bake reads the closed source, so rays at the rims never miss; the UV charts are the six axis directions,
  smoothed, so they follow the garment's panels instead of a few thousand smart-project islands.
- LOD1-LOD4 halve LOD0 each by edge collapse and keep its UVs: one material for all five. Unreal wants the LODs without
  a gap, so LOD2 exists too.
- The jacket is not fitted to a body or rigged yet: it keeps the shape it had on the dress form.
