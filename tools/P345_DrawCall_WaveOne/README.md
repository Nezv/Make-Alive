# P345 · building draw calls + Nanite

## Measured (analyze.py, work/gated/P345/analyze_{before,after}.txt/.json)
| | before | after |
|---|---|---|
| material slots / sections per drawn building | 10 (all 66) | 7 (all 66) |
| total slot instances (66 buildings) | 660 | 462 (-30%) |
| drawn triangles total | 3,954,140 | 3,954,140 (unchanged) |
| rounded collision triangles (unchanged) | 1,260,226 | 1,260,226 |

Before slots: wall, wall_alt, trim, frame, glass, roof, metal, ground, interior_wall, floor.
After slots: wall_alt, metal, wall, trim, roof, ground, glass.

## Generator change (slot aliases only, P340 look kept)
`MACityStreetFurniture.cpp SfRoleOf` maps slot names to 7 facade roles; three slots share a role and material:
`interior_wall`→Wall (`wall`), `frame`→Metal (`metal`), `floor`→Ground (`ground`).
`tools/P242_City_WaveFour/buildings/build.py` (`SLOT_ALIAS` in `sort_into_roles`) merges those three at export.
Geometry, collision, JSON schema and tri counts unchanged. All 66 `models/library/lib_*.glb` regenerated
(old glbs copied to `work/gated/P345/lib_before/`); sidecar JSONs unchanged. Checks: `library.py check` 0 faults,
`tools/quick_check.py` 6/6 ok.

Rebuild command: `tools\buildings.ps1 -Library -Fresh` (or build.py + copy glbs, as done here).

## Nanite path
- `tools/unreal/city_library.py`: drawn meshes import with Interchange `mesh_pipe.bBuildNanite=True`
  (`MA_CITYLIB_NANITE=0` disables); `_col` collision meshes import in a second pass with Nanite forced off
  (raises if a collision mesh ended up Nanite). Logs `nanite=True/False` per mesh.
- `tools/P345_DrawCall_WaveOne/enable_nanite.py`: toggles existing `/Game/CityLib/lib_*/lib_*` drawn meshes
  (`unreal.StaticMeshEditorSubsystem.set_nanite_settings(mesh, settings, True)`, fallback kept at 100% LOD0).
  Run in the editor: `python tools\unreal\live.py run tools\P345_DrawCall_WaveOne\enable_nanite.py`
  (`MA_NANITE_OFF=1` disables).

Unreal steps (orchestrator):
1. `tools\unreal.ps1 -Compile` (unchanged C++)
2. `tools\city.ps1 -Only library` or `tools\unreal.ps1 -CityLib` (reimports the 7-slot glbs with Nanite on);
   alternatively keep existing meshes and run enable_nanite.py in live.py.
3. Check log `CITYLIB ... nanite=True`, `CITYRUNTIME facade slots ... role=...` (wall, wall_alt, trim, roof,
   metal, ground, glass; 3 roles now cover the merged slots) and `CITYRUNTIME facades`; visuals via verify.py.

SM6/DX12: Nanite renders only at SM6 feature level (DX12; `Options.cpp HasSM6`). The game's default Lighting
preset is the SM5 look (Lumen/virtual shadows off), but that is independent of Nanite: an SM6/DX12 GPU draws
Nanite with Lighting=SM5 or SM6. Nanite does not require the High lighting preset/Lumen. On SM5/DX11 machines
the full-LOD0 fallback mesh draws instead (same cost as Nanite off).

Risks: not tested in Unreal here (no editor/import run by this worker); Interchange `bBuildNanite` and
`set_nanite_settings` need confirming in the log; collision/bounds unchanged; raw glb clay colours of merged
parts (frame/metal, floor/ground, interior_wall/wall) now use the merged slot's clay grey in Blender previews only.
