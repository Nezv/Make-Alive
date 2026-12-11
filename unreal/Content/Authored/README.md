# /Game/Authored

Assets made by hand in the editor. No script remakes them, so they are in git, through Git LFS, and
`tools\unreal.ps1 -Build` (with or without `-CleanAll`) never deletes them. Everything else in `unreal\Content` is
generated or local, and is not in git.

## What goes here

- DataAssets
- Animation Blueprints
- UMG widgets
- Materials made by hand
- PCG graphs
- Mutable assets

If a script creates it, it does not go here: change the script instead.

## What does not: the script-generated folders

| Folder in `unreal\Content` | Made by | `-Build` | `-Build -CleanAll` |
|---|---|---|---|
| `Authored` | you, in the editor | kept | kept |
| `Street` | `tools\unreal\build_street.py` (`-Build`) | deleted, remade | deleted, remade |
| `Maps` | `build_street.py` (`-Build`); `-Night` adds the lighting | deleted, remade | deleted, remade |
| `Survivors` | `-Survivors` (also part of `-Build`) | deleted, remade | deleted, remade |
| `Props` | `tools\unreal\rooms.py` (`-Night`, also part of `-Build`) | deleted, remade | deleted, remade |
| `Characters` | `Mannequins`: `-Survivors`, copied from the engine. `Hero`: `-Hero` (needs the Epic sign-in) | kept | deleted; only `Mannequins` comes back, then run `-Hero` |
| `Dice` | `-Dice` (after `-Hero`) | kept | deleted; run `-Dice` |

`Developers` and `Collections` (the editor's own) are also kept by `-Build` and deleted by `-CleanAll`.

## Git LFS

`.gitattributes` sends every `.uasset` and `.umap` under this folder to LFS. Once per PC, before adding or pulling
one: `git lfs install`.
