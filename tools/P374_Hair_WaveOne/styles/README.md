# Hairstyles made of strands (P374, part B)

A style is a small file of numbers, `assets/hair/strands/<sex>_<style>.json`. The generator grows it on the game's own
MetaHuman head and writes `work/gated/P374/styles/<name>.npz`, in the format of `work/gated/P374/CONTRACT.md`;
`../lab/groom_abc.py` turns that into Alembic for Unreal. Nothing here is copied from another groom.

| File | What |
|---|---|
| `make.py F_loose M_curtains` | Makes styles (`--draft`: 40% of the strands, for a look) |
| `show.sh front,quarter,side .7 F_loose` | Makes drafts and previews them in Blender (our own check; pictures for people come from Unreal) |
| `head_npz.py` | A head out of a `.blend` as plain arrays (Epic's mesh: stays git-ignored) |
| `headspace.py` | The head as a distance field, and angles on the scalp that mean the same on every head |
| `groom.py` | The generator |

**How it grows.** Every strand is grown by itself through one smooth field: the comb (away from the parting, bent by
`strokes`), gravity, and the head, over which hair lies in layers. Then hair pushes hair apart (`packing`), is cut
(`cuts`), and falls into locks (`clumps`, from wide to narrow, each with a bend, a curl, or a rope for locs). `ties` draw
hair to one place and on as a tail, a braid or a knot. `region` grows a beard instead.

**Numbers over the scalp** (`length`, `lift`, `volume`, `hold`, `rise`) are `[az, el, value]`, blended between; they count for
both sides. az 0 = the face, 90 = the ear, 180 = the back; el 90 = the top, 46 = the front hairline, -42 = the nape.
Centimetres and degrees. A strand's `rise` is the hair it takes to reach its `volume` off the skin.
