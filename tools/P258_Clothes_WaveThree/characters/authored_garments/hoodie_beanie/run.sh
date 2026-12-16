#!/bin/bash
# run.sh <hoodie|beanie> <F|M> <stage...>  e.g. run.sh hoodie F h1_shell h2_trim
ROOT="C:/Users/Nez/Desktop/GitHub/Make Alive"
BL="C:/Users/Nez/AppData/Local/Programs/blender-5.3.0-windows-x64/blender.exe"
cd "$ROOT"
G=$1; S=$2; shift 2
for st in "$@"; do
  echo "== $G $S $st"
  GARMENT=$G SEX=$S python tools/night/turn.py -- "$BL" -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/hoodie_beanie/$st.py 2>&1 | grep -vE "^$|Blender (quit|5)|Read blend|^Info: (Saved|Remesh|Quad)"
done
