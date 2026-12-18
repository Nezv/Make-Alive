# Tripo garments to game meshes (P258, Wave Four)

From a Tripo garment in `library/references/` to `/Game/Authored/Clothes/<Item>/SM_<Item>`, five LODs. `items.py`
lists the garments and what differs between them; `P258_ITEM` picks one (default `jacket`).

| Item | Source | Inside that goes |
|---|---|---|
| `jacket` | `ref_3D_woman_jacket.glb` (4.86 M triangles) | a dress form fused to it (`segment='form'`) |
| `sweatshirt` | `ref_3D_sweatshirt.glb` (2.45 M triangles; Tripo's second take, at +x, cut out of the file) | the inner wall of a double-walled shell, and the cuff cups (`segment='shell'`) |
| `zippered` | `ref_3D_zippered.glb` (4.99 M triangles, facing -x: `turn=90`) | the lining of a double-walled shell (`segment='shell'`) |

Run in this order from the repository root (`B` = Blender 5.3, each through `tools/night/turn.py --`; set `P258_ITEM`
for every step, `P258_ITEM=sweatshirt` on the `live.py` line):

| Step | Command | Writes (`work/gated/P258_<item>/`) |
|---|---|---|
| 1 | `B -b --factory-startup --python prep.py` | `cache/source.blend`, `cache/mesh.npz` |
| 1b | `B ... --python sides.py` (shells only) | `cache/sides.npz`: how open each side of 200k faces is |
| 2 | `python segment.py` (numpy, scipy) | `cache/keep.npy`: the faces that stay |
| 3 | `B ... --python shell.py` | `cache/shell.blend`: `closed` (all of it, a `keep` face attribute) and `high`, in metres |
| 4 | `B ... --python retopo.py` | `cache/retopo.blend`: QuadriFlow quads over the closed surface |
| 5 | `B ... --python cut.py` | `cache/cut.blend`: `lod0`, what goes cut away, holes closed, rims relaxed |
| 6 | `B ... --python bake.py` | `textures/<item>_{basecolor,normal,orm}.png` (2048 px), `cache/bake.blend` |
| 7 | `B ... --python lods.py` | `<item>_LOD0-4.glb`, `<item>_lods.txt`, `cache/gltf/` |
| 8 | `python tools/unreal/live.py run .../import_ue.py` | `SM_<Item>` with its LODs, `MI_<Item>`, three textures |
| 9 | `python tools/unreal/live.py run .../shots_ue.py` | `shots/lod<n>_<angle>[_wire].png` |
| 10 | `python sheet.py` | `<item>_lods_<angle>.jpg` |

`live.py` keeps the editor open headless (`-RenderOffScreen -unattended`, no window); the shots still draw, through
SceneCapture in Simulate. `--show` gives a window.

Then `python tools/publish.py P258` (into `library/outputs/P258_Clothes/WaveFour`).

Why this way:

- What goes is found, not guessed. Faces joined across creases under 4 degrees make smooth regions.
  - Jacket: the region most of the sternum's frontmost faces fall on is the form; the flat downward discs closing the
    cuffs go too.
  - Sweatshirt: there is no form. The body and hood are cloth with two walls about 1 cm apart (at its size), the sleeves
    solid. For two faces back to back, the one more rays get away from is the outside (`sides.py`); regions add up
    these votes, undecided ones take the side of the nearest decided one across the fewest creases. Insides nothing sees
    into (the kangaroo pocket's tunnels) stay, so its mouths are not holes to patch.
  - Zippered jacket: a shell like the sweatshirt. Its zip is a channel narrower than the cloth is thick, so the guide
    is first remeshed in 3 mm voxels (`voxel`): the channel closes, the two walls stay apart, and `keep` comes back
    from the nearest source face facing the same way. Without it the quads stitched across the channel.
- QuadriFlow runs on the closed surface. On the open shell it folded the zipper lips and closed the cuffs; the closed
  one is a plain two-manifold, and the cut afterwards leaves clean quad rims. The item names its openings (the jacket:
  its three longest rims; the sweatshirt: the rims nearest four points, hem, hood and cuffs); any other hole is closed,
  a round one with rings of quads, a slit with one strip.
- The bake reads the closed source, so rays at the rims never miss. The UV charts are the six axis directions,
  smoothed, so they follow the garment's panels; a chart that is not a disc, or that flattens folded over or out of
  scale, is halved until each flattens cleanly.
- LOD1-LOD4 halve LOD0 each by edge collapse and keep its UVs: one material for all five. Unreal wants the LODs without
  a gap, so LOD2 exists too.
- The sweatshirt's roughness is moved to 0.72-0.95 (Tripo's map, median 0.32, is satin, not cotton). Its colour keeps
  the highlights Tripo painted into it. The zippered jacket's metallic is capped at 0 (`metallic`): Tripo spread
  0.07-0.4 over the whole cloth.
- No garment is fitted to a body or rigged yet: each keeps the shape Tripo gave it.
