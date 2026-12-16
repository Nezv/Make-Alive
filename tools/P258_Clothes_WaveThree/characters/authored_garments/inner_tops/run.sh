#!/bin/bash
# run.sh <tee|henley> <F|M> <stage...>  e.g. run.sh tee F i2_trim i3_build iview
ROOT="C:/Users/Nez/Desktop/GitHub/Make Alive"
BL="C:/Users/Nez/AppData/Local/Programs/blender-5.3.0-windows-x64/blender.exe"
cd "$ROOT"
G=$1; S=$2; shift 2
for st in "$@"; do
  echo "== $G $S $st"
  GARMENT=$G SEX=$S python tools/night/turn.py -- "$BL" -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/inner_tops/$st.py 2>&1 | grep -vE "^$|Blender (quit|5)|Read blend|^Info: (Saved|Remesh|Quad)"
done
