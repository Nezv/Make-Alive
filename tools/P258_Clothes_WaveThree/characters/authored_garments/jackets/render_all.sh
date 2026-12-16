#!/bin/bash
# render_all.sh <work|leather> <F|M>: the three render passes for the gate sheet
J=$1; S=$2
ROOT="C:/Users/Nez/Desktop/GitHub/Make Alive"
BL="C:/Users/Nez/AppData/Local/Programs/blender-5.3.0-windows-x64/blender.exe"
cd "$ROOT"
TOP=tee; [ "$S" = "M" ] && TOP=henley
L=work/gated/S127/jackets_work
run() { JACKET=$J SEX=$S INNER=$1 TAG=$2 VIEWS=$3 POSE=$4 WIRE=$5 python tools/night/turn.py -- "$BL" -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/jackets/j6_render.py >> $L/j6_${J}_$S.log 2>&1; }
: > $L/j6_${J}_$S.log
run $TOP _$TOP front,pocket,cuff,back 0 0
run flannel _flannel q34,front 0 0
run "" "" collar_b,collar_q,hip,side 1 1
echo "rendered $J $S"
