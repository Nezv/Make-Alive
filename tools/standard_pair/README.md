# The approved standard bodies (S029): how they were built

Copied as they were from `.worktrees/_scratch_female` (S062). They built `library/gated/S029/standard_pair/*.glb`.
Not re-run or rewired since: each reads and writes `.npz` files in the current folder, so run it from
`models/standard_pair/` (kept on this PC, not in git).

- Female: `dump.py` (base.npz) -> `shape.py` (shaped.npz) -> `std.py` (shaped_std.npz, male_std.npz) ->
  `cut_std.py` (std0..2.npz) -> `export_pair.py` (the two .glb).
- Male: starts from `male_dense.npz`, made by `tools/standard_body.ps1`. `std.py` and `pair.py` read it at
  `../s029-standard/models/standard_body/male_dense.npz`: change that to `male_dense.npz`.
- Base mesh (CC0): `models/base/human_base_meshes/human_base_meshes_bundle.blend`.
