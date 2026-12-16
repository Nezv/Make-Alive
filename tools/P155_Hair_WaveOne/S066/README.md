# Female hair (S066, wave one): long middle-parted, ponytail, short bob

| File | Holds |
|---|---|
| `hair.py` | The three variants as tables (cap, hairline, parting, locks as curves) and the one builder; `Obstacle` lays hanging locks over the body and clothes |
| `scene.py` | The standard body with the head's position on it |
| `build.py` | -> `models/wardrobe/S066/` (not in git): `female_hair_<name>.glb`, `hair.blend` |
| `check.py` | Budget, clean mesh, head and body not cut, scalp covered, face open, on 12 heads and bodies with no edits |
| `render.py`, `sheet.py` | The pictures into `work/gated/S066/` |

```
blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/S066/build.py
blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/S066/check.py [-- long ponytail bob]
python tools/P155_Hair_WaveOne/S066/sheet.py
```

- Placement and size come only from the head standard (`../head/README.md`): built on the standard head, placed with
  `head.put`.
- **Long hair also needs the body** (and a jacket, if worn): `Obstacle(...).drape(piece, points)` after placing, per body
  and outfit. It moves only what would cut. The ponytail and bob do not reach the body.
- A new variant is a new table in `hair.py`; metres in it are the standard head's.
