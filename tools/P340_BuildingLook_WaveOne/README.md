# P340 · building facade look (generator + library)

Owned changes: `tools/P242_City_WaveFour/buildings/{openings.py,exterior.py}` and
`models/library/lib_*` regenerated with `tools\buildings.ps1 -Library -Fresh`.

## What the runtime does with the glb slots
`tools/unreal/city_library.py` replaces every glb slot's material with `M_Building` (or `M_Glass` for names
containing "glass"), keeping the slot names. `MACityStreetFurniture.cpp` (`SfRoleOf` / `LookFor`) maps a slot name to
one of 7 roles and tints it from the building's palette variant:

| slot keyword | role | colour |
|---|---|---|
| `wall_alt` | WallAlt | wall × 1.12 (the only light accent) |
| `wall` / `interior_wall` | Wall | palette wall |
| `trim` | Trim | wall × 0.55 (dark matte) |
| `ground` / `floor` | Ground | #454849 concrete |
| `roof` | Roof | #383b3c slate |
| `metal` / `frame` | Metal | #1b1d1f, metallic 0.6 |
| `glass` | Glass | #0d1216..#151c20 |

So façade "colour" is only changed through which slot a face uses.

## Changes (same 10 slot names, contract untouched)
- openings.py: window frames/sashes/shutters/plain door cases/shopfront joinery/sills/lintels/keystones/voussoirs moved
  from `frame`/`trim` to `wall_alt` (pale painted joinery + stone trim); steel windows (curtain, ribbon, industrial
  grid, pivots) keep `metal` frames; panel/flush leaves use `trim`/`metal`; deeper sills, hoods, lintels, door
  surrounds; openings on `wall_alt` walls (curtain bases, end_edges) use the dark accent instead.
- exterior.py: `ground` plinth + `wall_alt` water-table cap; light string courses/cornices/brackets/copings/quoins/
  pilasters/balcony slabs; heavier profiles; brick/stone/siding blocks and corrugated ribs in `wall_alt` against
  recessed `wall` joints; rendered old-town/centre ground floors rusticated in `wall_alt`; curtain towers get pale
  floor spandrels; hip roofs get pale fascia + ridge/hip caps; roof hatch/canopy/cap trim light; roof deck raised
  4 mm above the top interior slab (it used to z-fight and show the slab's `floor` colour = bland grey roofs).
- Tri count: 3,954,140 drawn (was 3,986,490, -32k; saved by dropping duplicated soldier courses over
  industrial-grid lintels). Collision unchanged 1,260,226. Sidecars regenerated, schema unchanged.

## Limits (not owned)
The hue palette lives in `unreal/Source/MakeAlive/City/Runtime/MACityStreetFurniture.cpp` (`Palettes[]` and
`LookFor`), not in the generator; it is still the dark Pass 2B set. Widening `Palettes` (e.g. red-brown brick,
cream render, pale stone, slate blue) and making Trim/Roof/Roof-fixed colours less uniform would add the remaining
per-building colour variety without touching any glb or UObject graph.

## Preview / tools
- `preview.py --ids ... --tag ...`: renders glbs with the same slot→role→palette rules (before/after sheets in
  `work/gated/P340/`; `compare.py` builds `compare_before_after.png`).
- `build_subset.py --ids ... --out ...`: rebuilds a few library entries with the real build.py.

## Unreal steps (orchestrator)
1. `tools\unreal.ps1 -Compile` (unchanged C++; required before CityLib)
2. `tools\city.ps1 -Only library,buildings` or `tools\unreal.ps1 -CityLib`
3. Check `CITYRUNTIME facade slots ... role=...` and `CITYRUNTIME facades` in the log; visuals via `verify.py`.
