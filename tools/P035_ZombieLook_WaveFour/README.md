# Wave Four: the Tripo zombie in torn shorts, barefoot (P318)

Input: `library/references/zombie.glb`. Output: `work/gated/zombie_w4/zombie_game.glb` and its textures. Not rigged.
The rigged variant with boots and long trousers is in `boots/` (the one in the game today).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P035_ZombieLook_WaveFour/prep.py
    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P035_ZombieLook_WaveFour/legs.py
    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P035_ZombieLook_WaveFour/game.py

- `prep.py`: human size, display disc removed.
- `legs.py`: torn shorts above the knee (`HEM`), then bare legs and feet from WaveThree's `Lorenzo_lean.blend`. Those are shaped on
  BodyParts3D, so this variant needs the credit in `../P035_ZombieLook_WaveThree/CREDITS.md`.
- `game.py`: triangle budget per part (`BUDGET`), unwrap, bake from the 5M original.
