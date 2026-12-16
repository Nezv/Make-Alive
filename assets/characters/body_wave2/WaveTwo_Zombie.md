# Wave Two zombie handoff

Use SKM_W2_ZombieGrey.fbx for the neutral rig. The project asset is /Game/Authored/Characters/BodyWave2/Grey/SKM_W2_ZombieGrey. Keep the original SKM_W2_Zombie distinct.

- One face, 89,979 LOD0 triangles, 341 bones, up to eight influences, one material slot. Height 183.41 cm.
- Existing metahuman_base_skel. CloseJaw 0 is screaming and 1 is closed.
- UV0 MetaHuman, UV1 Wave2. T_W2_Zombie.png uses UV1. The Unreal review asset uses grey clay. The posed ZombieGrey_LOD0_Deceased.blend packs the skin and Blender oral shading. FBX alone does not reproduce that shader.
- ZombieGrey.blend is the editable master. ZombieGrey_LOD0.blend is the neutral reduced mesh. ZombieGrey_fit.npz maps the master only.
- Anatomy and Posture sheets compare both jaw endpoints. The Deceased sheets use the textured review shader.
- FBX round trip and Unreal import passed. Earlier Unreal imports reported a time-zero bind-pose fallback. Verify animation playback before gameplay promotion. Lower LODs and gameplay integration remain outside this handoff.
- The 90k crowd benchmark predates the last anatomy revision. It measured static rendering only.

Keep Wave Two as the baseline for future Wave Three work.
