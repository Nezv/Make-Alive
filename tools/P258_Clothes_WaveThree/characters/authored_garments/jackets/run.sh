#!/bin/bash
# run.sh <work|leather> <F|M> <stage...>  e.g. run.sh work F j1_shell j2_trim
ROOT="C:/Users/Nez/Desktop/GitHub/Make Alive"
BL="C:/Users/Nez/AppData/Local/Programs/blender-5.3.0-windows-x64/blender.exe"
cd "$ROOT"
G=$1; S=$2; shift 2
for st in "$@"; do
  echo "== $G $S $st"
  JACKET=$G SEX=$S python tools/night/turn.py -- "$BL" -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/jackets/$st.py > work/gated/S127/jackets_work/${st}_${G}_$S.log 2>&1
  grep -vE "^$|Blender (quit|5)|Read blend|^Info: (Saved|Remesh|Quad)" work/gated/S127/jackets_work/${st}_${G}_$S.log | tail -${TAILN:-25}
done
