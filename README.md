# Make Alive backup, 1 Dec 2026 (copy only, nothing deleted from the original)

- `scripts/`   tools (model generators, dashboard, verify page, director, renderers) + the game code that loads props
- `artifacts/` Director, Dashboard, VERIFY pages and their .md sources, plus the evidence pictures (reviews, shots, 3d renders)
- `models/`    individual props only (glb, textures, .json, .import), their design cards and reference notes
- `references/` your raw pictures + sound licences (CREDITS)
- `git/`       `make-alive-all-branches.bundle` = EVERYTHING committed on every branch (zombies, guns, HUD, city, POIs included);
               restore with `git clone make-alive-all-branches.bundle <folder>`.
               `uncommitted_worktrees/` = unsaved files found in the streets/loot worktrees (not in the bundle).
Left out on purpose: zombie_* models, game scripts (HUD, guns, city...), .godot cache, _transfer tars, generated sounds.
