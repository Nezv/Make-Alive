# Zombie from a MetaHuman preset (P318)

Run in this order; everything lands in `work/gated/zombie_mh/`. `<blender>` is Blender 5.

    python tools/night/turn.py --ue -- powershell -NoProfile -File tools/P035_ZombieLook_WaveThree/unreal_run.ps1 -Script mh_export.py -Proof "ZMH done"
    python -I tools/P035_ZombieLook_WaveThree/anatomy_parts.py
    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P035_ZombieLook_WaveThree/anatomy.py
    python tools/P035_ZombieLook_WaveThree/scream.py
    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P035_ZombieLook_WaveThree/transfer.py
    python tools/night/turn.py --ue -- powershell -NoProfile -File tools/P035_ZombieLook_WaveThree/stage.ps1

- `anatomy_parts.py` needs `isa_BP3D_4.0_obj_99.zip` and `isa_element_parts.txt` in `work/gated/zombie_mh/anatomy/download/`
  ([BodyParts3D downloads](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html); credit: `CREDITS.md`).
- `anatomy.py`: muscle keeps its size; how far the skin lies off each part is `OFFSETS`. The data set has no latissimus
  dorsi, so `latissimus()` draws one. It doubles the body's triangles and keeps the rig's weights in
  `<name>_lean.blend`.
- `scream.py` needs HeroMale's face (`tools\unreal.ps1 -Hero`). The stage is temporary content, so nothing here changes what
  the game spawns.
