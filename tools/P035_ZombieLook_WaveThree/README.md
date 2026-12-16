# Zombie from a MetaHuman preset (P318), Stage 0

Run in this order; everything lands in `work/gated/zombie_mh/`. `<blender>` is Blender 5.

    python tools/night/turn.py --ue -- powershell -NoProfile -File tools/P035_ZombieLook_WaveThree/unreal_run.ps1 -Script mh_export.py -Proof "ZMH done"
    python tools/P035_ZombieLook_WaveThree/scream.py
    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P035_ZombieLook_WaveThree/transfer.py
    python tools/night/turn.py --ue -- powershell -NoProfile -File tools/P035_ZombieLook_WaveThree/stage.ps1

`scream.py` needs HeroMale's face (`tools\unreal.ps1 -Hero`). The stage is temporary content, so nothing here changes what
the game spawns.
