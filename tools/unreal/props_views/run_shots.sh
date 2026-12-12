#!/bin/sh
# run_shots.sh <views stem: rooms|closeups|gallery> [width height]: pictures of the PropsRoom map through the Unreal slot (S133 / P008)
# VIEWS=<folder> (default library/gated/props_textures/work/views), SHOTS=<folder> (default .../shots)
cd "$(dirname "$0")/../../.." || exit 1
export MSYS_NO_PATHCONV=1 MA_MAP=/Game/Maps/PropsRoom MA_SHOTS_LOG=shots_p008.log
OUT=library/gated/props_textures
V=${VIEWS:-$OUT/work/views}
S=${SHOTS:-$OUT/shots}
python tools/night/turn.py --ue --no-watch -- python tools/unreal/shots.py "$V/$1.txt" "$S" "${2:-1920}" "${3:-1080}" > "$OUT/shots_$1_out.txt" 2>&1
echo "EXIT $?" >> "$OUT/shots_$1_out.txt"
