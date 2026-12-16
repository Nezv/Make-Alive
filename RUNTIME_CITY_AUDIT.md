# New Game and Desktop package audit

The Desktop shortcut opens the Windows Development build in `%LOCALAPPDATA%\Programs\MakeAlive.City\Windows`. The previous installation remains in `MakeAlive\Windows`. The shortcut carries no test arguments. A saved Dev City Seed overrides a random roll.

## Package inventory

The previous Desktop archive contained Menu and Street. RuntimeCity and CityLibrary were absent. The replacement contains Menu and RuntimeCity, 69 staged CityGen files, the library data asset, all 66 building meshes and 66 matching collision meshes, six tree species, seven cover models, 30 vehicle assets and four survivor meshes. Its 24,140 library placements use 179 distinct models and 54 searchable variants. This checks the models referenced by the current plans. It does not certify every proposed prop or every mesh in the wider art library.

## In-game checks

The development probe invokes the menu's ShowDice and Start actions, then travels to the generated city. All tests used isolated profiles and offscreen rendering with sound disabled. The screenshots and logs live under `unreal/Saved/RuntimeAudit`.

| Run | City | Spawn XY in metres | Buildings | Planned items | Searchable |
| --- | --- | --- | ---: | ---: | ---: |
| fixed2611 | Valanstead | −122.5, 25 | 237 | 72,448 | 35,406 |
| fixed730728 | Aliton | 325, 124 | 241 | 73,749 | 35,952 |
| replay679891, rolled 679891 | Dalalhaven | −50, 27.5 | 262 | 82,053 | 39,906 |

All three survivors had ground contact. All building instances loaded their meshes and collision. No fallback trees or missing prop or loot meshes were reported. The two fixed seeds drained their streaming queues, passed door interaction, stairs and vehicle searches, and finished navigation with 6/6 and 7/7 paths to sampled destinations. The 2611 fire escape reached the roof. The 730728 climb stopped partway. The random roll climbed to the roof and searched a vehicle.

An early screenshot exposed misplaced furniture despite correct inventory counts. The game now composes local furniture and fire escape collision transforms before the building transform. Compare `seed2611/1_spawn.png` with `fixed2611/1_spawn.png`. The repeated seed reproduced the street and spawn.

The first random roll ended its test while 65 buildings were still streaming. Its process needed closing after teardown stalled. The final build caps the runtime city screen wait at eight seconds and gives the test up to 360 seconds from control to drain the queue. Replaying 679891 reproduced the spawn and building count, completed all 82,053 placements, and passed 8/8 sampled paths. The screen cleared after 2.1 seconds and control was logged 44.4 seconds after process start. The fixed-seed tests used the same cooked assets and furniture fix before the screen timeout and test changes.

## Limits

The fixed runs logged control at 14.5 and 16.3 seconds from process start. The random roll took 38.4 seconds while other jobs ran and hit the separate 60-second screen readiness timeout. Background streaming continues after control. The test does not measure ordinary interactive frame rate. Interiors can be dark, some materials and characters look unfinished, and the logs contain missing footstep audio and a zombie AI fallback. NPC groups can fail to find a suitable point of interest. The population counts describe buildings and props, not ambient civilian coverage.

## Recheck

Run `python tools/unreal/audit_runtime_city.py` for editor assets. For the tested release, use the UnrealPak inventory and game logs below. The checks compare full streaming totals with the initial placement counts. They do not validate mesh appearance.

```powershell
$audit = 'unreal/Saved/RuntimeAudit'
python tools/unreal/audit_runtime_city.py --container "$audit/final.csv" --play "$audit/fixed2611/run.log" --play "$audit/fixed730728/run.log" --play "$audit/replay679891/run.log"
```

The package was cooked in `artifacts/rc` to isolate it from concurrent Street builds that recreate shared asset folders. A subsequent Windows executable rebuild corrected transforms without changing cooked assets. A future package must include the runtime assets even if a baked Street build runs first.
