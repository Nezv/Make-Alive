# Runtime city checks

Run from the repository root with the Unreal slot free.

1. Compile with `tools\unreal.ps1 -Compile`.
2. Run `python tools/verify.py --combat --group-seed 7 --city-seed 2611 --views tools/P332_Recovery_WaveOne/street.json`.
3. Add `--package-exe "path/to/Windows/MakeAlive.exe"` to test a staged build, or `--packaged` for the current desktop shortcut.

The combat check is opt-in and disabled in Shipping. In a disposable session, it draws the T5000, positions a 100 HP shambler five metres down the camera axis, and uses the trigger. It requires one round spent, a dead target and an active near-shot audio component. It does not verify speaker output, all weapons, multiplayer or the entire horde. The camera sequence begins after the test resolves. The frame samples exclude the first second after each teleport, but still include streaming, encounters and shader work. Compare the same view and seed, and use a profiler trace to distinguish navigation cost from rendering. The front view usually includes loading work after teleporting across a city block.

## Asphalt

The game loads `/Game/Authored/Environment/Road332/M_Road` on asphalt HISM components and falls back to CityKit when absent. Source maps are from [ambientCG Asphalt 021](https://ambientcg.com/view?id=Asphalt021) under [CC0](https://docs.ambientcg.com/license/). Reimport only when the source or material changes.

```powershell
python tools/unreal/live.py run tools/P332_Recovery_WaveOne/road_ue.py
```

The script reads `Asphalt021_2K-PNG.zip` from `library/sources/textures` or the path supplied as `ASPHALT_ZIP`. It imports color, DirectX normal and roughness maps, with world-space projection across roads.

## Gear

`tools/P332_Recovery_WaveOne/prepare_gear.ps1` processes the three local originals using gltfpack and Blender. Intermediate GLBs, eight fit candidates and previews stay under `work/gated/verify/P332`. The six vests share a texture atlas. All pieces need fitting and skinning or attachment checks on moving survivors before gameplay use. The original files stay untouched.
