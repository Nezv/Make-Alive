#!/bin/sh
# show.sh <views> <tone> <name ...>: draft grooms (DRAFT= for the full count, LOOK=1 for the files as they are, MAKE=1 for no preview), side by side, then one preview of each
cd "$(dirname "$0")" && R=$(cygpath -m "$PWD/../../..") && W="$R/work/gated/P374/styles"
V=$1; T=$2; shift 2; JOBS=""
for n in "$@"; do JOBS="$JOBS $n"; [ -z "$LOOK" ] || continue
  S=$(echo "$n" | cut -c1); H="$R/work/gated/P374/heads/head_$S.npz"; [ -f "$H" ] || H="$W/dev_head.npz"
  python make.py "$n" ${DRAFT---draft} &
done
wait; [ -z "$MAKE" ] || exit 0
set --
for n in $JOBS; do
  S=$(echo "$n" | cut -c1); H="$R/work/gated/P374/heads/head_$S.npz"; [ -f "$H" ] || H="$W/dev_head.npz"
  set -- "$@" "$H" "$W/$n.npz" "$W/$n.jpg"
done
python "$R/tools/night/turn.py" -- "$LOCALAPPDATA/Programs/blender-5.3.0-windows-x64/blender.exe" -b --factory-startup \
  --python "$R/tools/P374_Hair_WaveOne/styles/preview.py" -- "$V" "$T" "$@" 2>&1 | grep -E "Error|error|line |PICTURE"
