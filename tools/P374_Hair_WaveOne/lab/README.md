# Hair lab (P374, part A)

A small Unreal 5.9 project with the game's two heads, a sun, a sky and a camera. It makes groom assets out of thread B's files, takes pictures and
times the card. It never opens the game's project. Everything it makes is in `work\gated\P374` (not in git).

| File | What |
|---|---|
| `project\` | The lab's own files: settings (the game's renderer settings) and one C++ class that plays a plan. Copied to `work\gated\P374\HairLab` with the game's heads |
| `ue.py` | Runs the lab headless in the one Unreal slot: `build`, `editor <script>`, `play <plan>`, or several in one turn with `chain "..." "..."` |
| `heads.sh` | Once: the heads and bodies as .blend for thread B, the stock grooms' numbers, the stock styles bound to our heads |
| `groom_abc.py` | A style's .npz into Alembic. With two numbers more (strands, points) the light version of it, wider so that it covers as much |
| `ue_groom.py` + `lods.json` | An Alembic file into the finished groom asset and its binding, with the profile's settings: `raw`, `play`, `crowd` |
| `cards.py` | Cards baked from the same groom. Works, not used: strands hold at every distance and cards look like cards |
| `plans.py` | Writes the plans: heads, cameras, settings, how many frames to time |
| `times.py` | The timings by pass, all put on one card clock (the laptop's quiet mode halves it at random), against the same shot without hair |
| `sheet.py` | Pictures side by side |

A style from file to asset (all the styles in one go are fine):

```
python tools/P374_Hair_WaveOne/lab/groom_abc.py work/gated/P374/styles/F_loose.npz work/gated/P374/abc/F_loose.abc
python tools/P374_Hair_WaveOne/lab/groom_abc.py work/gated/P374/styles/F_loose.npz work/gated/P374/abc/play/F_loose.abc 20000 12
python tools/P374_Hair_WaveOne/lab/ue.py editor tools/P374_Hair_WaveOne/lab/ue_groom.py STYLES=F_loose PROFILE=play "SRC=<full path>/abc/play" DEST=/Game/Play
```

`ue_groom.py` runs the same in the game's own editor: it needs only `STYLES`, `PROFILE`, `SRC`, `DEST` and the game's face meshes.

A plan is a JSON file: `heads` (face mesh, groom, binding, materials, place, tone, `set`), `shots` (name, set, count, camera, console settings, frames to
settle, frames to time, picture or not), `res`, `sun` (pitch, yaw, lux), `sky`, `lamp` (candela). The class says the rest: `HairLabMode.cpp`.

`python styles.py all` does all of it for every style: three versions of each (`full`, `play`, `crowd`), thinned by the style's length and curl. All 20 styles
and both beards convert (under a minute); the four pilots have been through Unreal.

## The set-up to put in the game

**Three groom assets a style, all strands, no cards.** Unreal thins the strands continuously with distance (LOD mode Auto) and widens the rest, so nothing changes
kind and nothing jumps.

| Version | Who wears it | Strands | Points a strand | Shadow inside the hair (voxels) |
|---|---|---|---|---|
| `full` | the new-game screen, close views | the file's own, 20,000 to 50,000 | 4 to 50 | yes |
| `play` | the survivors in play | 14,000 (curls) to 20,000 (long), about 2.3 times as wide | 8 to 30 | yes |
| `crowd` | everybody else; not nearer than about 4 m, where its strands show as strings | 5,000 to 6,000, about 7 times as wide | 5 to 18 | no |

The asset settings are in `lods.json` (`profiles`): one level, strands, bound `rigid`, simulation and global interpolation off, `auto_lod_bias` -0.05
(`full`: 0). The console settings are there too (`settings`): `always` for the whole game, `close` on top of it on the new-game screen.

- `r.HairStrands.Visibility.MSAA.MeanSamplePerPixel 1` belongs to `SamplePerPixel 2`. At the engine's 0.75 the buffer holds one sample a pixel: hair that fills
  the screen breaks into yellow sparks and is cut off.
- `r.HairStrands.Voxelization.Virtual.Adaptive 0`: with it on, a head can be without its hair's shadow until the voxel size has settled.

## What it costs

RTX 3050 laptop, 1920 x 1080, card time over the same heads without hair, two rounds of 120 frames. **The laptop was in Quiet mode** (`powercfg`: Balanced): the
clock jumped between 825 and 1762 MHz. `times.py` puts every frame on the 1762 MHz clock by passes that have nothing to do with hair, so the differences hold, but
**none of this is a frame rate, and it must be timed again in the game in Performance mode.**

| Heads | Start look | Best look | Start look at night, one flashlight | Start look, DLSS 67% |
|---|---|---|---|---|
| 3 (`play`) | 1.24 ms | 1.48 ms | 1.54 ms | 1.21 ms |
| 11 (3 `play`, 8 `crowd`) | 1.26 ms | 1.61 ms | **1.98 ms** | 1.56 ms |
| 24 (3 `play`, 21 `crowd`) | 1.52 ms | 2.15 ms | | |

(DLSS was timed with 8 samples a pixel.) Budget: 1.5 and 2.5 ms. Today's mesh hair costs 0 to 0.25 ms. Every light that reaches the hair adds a pass: about 0.3 ms
on 3 heads and 0.7 ms on 11. Video memory in play: 130 to 210 MB.

| One head | Start look | Best look |
|---|---|---|
| Face fills the screen, `full` | 9.1 ms | 9.8 ms |
| Camera 45 cm behind the head: `full` / `play` / `crowd` | 10.0 / 4.9 / 2.6 ms | 7.6 / 4.5 / 1.9 ms |

A close-up takes about 545 MB of video memory, most of it the finer shadow voxels of `close`.

What each part costs, three heads in the start look:

| Part | Cost | Without it |
|---|---|---|
| Drawing the strands (visibility) | 0.6 ms; 4.5 ms for the full grooms without thinning | no hair |
| Hair shadows by voxels | 0.4 ms | no shadow of the hair on the face, the hairline looks bald |
| Sky occlusion of the hair on everything round it (`SkyAO`) | 0.3 ms; 1 ms with 11 heads, 1.9 ms with 24 | nothing one can see: **off** |
| Deep shadow maps on the sun | about 0, but 136 MB more | the voxels do the same, and the hairline looked thinner with them: **off** |
| Simulation | 3.2 ms (Epic's grooms, which simulate by default) | hair does not sway: **off** |
| Compute rasteriser (experimental) | about 2 ms less on the full grooms, 256 MB more, a rougher edge | **off** |
| 8 samples a pixel instead of 2 | nothing at 3 m, up to twice the cost close up | no visible difference |

## What is new for hair in 5.9 (compared with 5.8's source)

- **The curve clustering is not in use yet.** `CurveClustering.h` builds the hierarchy (centre line, radius, volume and a primary curve for each cluster), but only a
  debug view (`r.CurveClustering.Debug`) calls it, on random curves. No groom build, level of detail or renderer reads it. It is the idea of Huang et al. 2025
  (one thick hair for a cluster); a later engine may use it.
- The rest is repairs: voxel pages, bindings, streaming, Nanite grooms (still only for hair that does not move), hair light from Lumen's irradiance field.
- What does the work here has been in since 5.x: automatic thinning with a widening table measured from each groom, rigid attachment to a bone, voxel shadows.
- Not used: `HairStrandsMutable` (experimental, only swaps whole grooms), `HairCardGenerator` (needs PyTorch; `cards.py` does it with numpy, but its cards look like cards).

## What must change in the game (the third thread)

1. **Assets.** `python styles.py all --files`, then `ue_groom.py` in the game's editor with `PROFILE=full,play,crowd`, `SRC=<...>/work/gated/P374/abc`, `DEST=/Game/<folder>`.
   They are ours, so they may go into git where they stay under 50 MB.
2. **`Dice.cpp`**: in place of the `HairMesh` component a `UGroomComponent` under `Face`, with `AttachmentName = "head"` set **before** `RegisterComponent`. The component
   hangs itself on the bone, with the bone's rest pose taken off (what the code does by hand for `HairMesh` today).
   No binding asset is needed; checked with none, on turning heads. Not checked: a head bone moved by an animation.
   `bCloseUp`: `full`; survivors in play: `play`; strays: `crowd`. Do not force a level of detail: it switches the thinning off.
3. **Material**: `MI_WI_Hair_M_SideSweptFringe_Hair` / `MI_WI_Hair_S_SlickBack_Hair` on the strands. `hairMelanin`, `hairRedness`, `WhiteAmount` work as they are.
4. **`Speed.cpp`** would hide it: `StreetHair` and `MA.Fast` call `SetUseCards(true)`, and these grooms have no cards. Leave the new hair out of both; brows, lashes and
   beards can stay as they are. Put the `always` settings where `r.HairStrands.Simulation 0` is, and `close` on the new-game screen only.
5. **`MASurvivorData`**: a list each for full, play and crowd in place of `HairMeshes` and `HairMeshMaterials`; `seed_authored_data.py` fills them.
6. **Mutable** has no part in it: the groom hangs on the MetaHuman face, not on Mutable's mesh. **Hood or helmet**: `SetVisibility(false)`; hidden hair costs 0.02 ms.
   A cap that shows hair under it needs a cut style. `HideOwnHead` in `MASurvivorCharacter.cpp` already covers every `UGroomComponent`.
7. **Never start with `r.HairStrands.Strands 0`.** In the lab (uncooked) that does not crash, but everyone is bald, as there are no cards. The crash of the **packaged** game was
   not tried again. To switch hair off at run time use visibility.
8. **Zombies**: `crowd`, or none beyond about 15 m. Nothing was made for them apart.

## Not good enough yet

- In the start look the side away from the sun is almost black: no light bounces there. The best look is better.
- At 2 to 3 m the hair's shadow on the skin is a little grainy, and `M_curtains` shows some scalp at the parting in the `play` version. A painted scalp (follicle texture) would help both; it is not made.
- With one flashlight and 11 heads the start look is 0.5 ms over budget. First thing to try: `crowd` for two of the three survivors when they are 6 m away or more.
