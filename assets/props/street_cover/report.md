# P030 · Street & outskirts cover wrecks (wave 1, grey)

Built by `tools/props/street_cover.py` (Blender 5.3, background). Sheet: `library/gated/physics/street_cover_3x2.png`; hull overlay: `assets/props/street_cover/hulls_3x2.png`.

| model | size m (x,y,z) | LOD0 / LOD1 / LOD2 tris | UCX hulls | standable tops (centre z) | grounded | pass |
|---|---|---|---|---|---|---|
| sedan_wreck | 1.94 x 4.8 x 1.42 | 660 / 564 / 240 | 2 (convex: True) | hood 0.87, roof 1.42, trunk 0.90 | min z 0.0 | True |
| pickup_wreck | 2.174 x 5.62 x 1.86 | 688 / 624 / 300 | 3 (convex: True) | hood 1.03, cab_roof 1.86, bed_rim 1.10 | min z 0.0 | True |
| jersey_barrier | 0.61 x 3.07 x 0.84 | 80 / 64 / 44 | 1 (convex: True) | top 0.81 | min z 0.0 | True |
| dumpster_closed | 1.98 x 1.25 x 1.195 | 484 / 266 / 120 | 1 (convex: True) | lid 1.20 | min z 0.0 | True |
| dumpster_open | 1.98 x 1.562 x 2.321 | 484 / 266 / 120 | 2 (convex: True) | rim 1.11 | min z 0.0 | True |
| shipping_container | 2.64 x 6.26 x 2.59 | 1176 / 768 / 268 | 1 (convex: True) | roof 2.59 | min z 0.0 | True |
| sandbag_wall | 2.994 x 0.689 x 1.011 | 2112 / 1056 / 528 | 1 (convex: True) | top 0.99 | min z 0.0031 | True |

Gate: LOD0 <= 3,500 tris (max 2,112), 1-3 convex hulls each (<= 5), `UCX_<id>_NN` meshes in `<id>.glb`, origin on the ground, UVs in metres.

## Notes for the Unreal import

- Axes: Blender x right, y front, z up; the .glb is Y up (like the trees). Origin on the ground at the middle of the footprint.
- Material slots: `metal`, `concrete`, `fabric`, `plastic` map to `/Game/Props/Materials/MP2_<slot>`. **`MP2_concrete` does not exist yet**: `tools/unreal/prop_materials.py` only makes wood, fabric, paper, metal, plastic, enamel (outside this claim). Only the jersey barrier uses `concrete`.
- Collision: `UCX_<id>_NN` convex meshes in the LOD0 file (hull verts are split by flat shading in the .glb: Unreal welds them). Not yet imported in the editor; whether the glTF importer reads the UCX_ prefix is untested here (fall back: set the hulls via `AggGeom` from `street_cover.json`).
- Empties in the LOD0 file: `front`, `interact`, `walk_<name>` (middle of each standable top, the end of a climb/vault), `hinge_lid` on the dumpsters. `street_cover.json` lists them with heights.
- Dumpster pair: `dumpster_closed` / `dumpster_open` share the body; lootable, `pair` links them. The open one's hulls: body box (rim 1.11 m) + one slab for the raised lids.
- Climb heights: hood 0.87-1.03, trunk 0.90, dumpster lid 1.20, sandbag crown 1.0, barrier 0.81, pickup bed rim 1.10, car roof 1.42, cab roof 1.86; the container roof (2.59) needs a boost from another prop.
- LOD1 for the sedan and pickup is only ~10% lighter (tyres and body stations); LOD2 is ~35-45%. Dumpsters, barrier and sandbags use Blender's decimate on the ratios in the script.
- Not done: no Unreal import, no `-Check`, no wear textures (the wrecks' rust is the texture wave's job).
