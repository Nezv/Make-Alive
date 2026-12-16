#!/bin/bash
# usage: drape.sh <F|M> <cargo4|leggings4> [h]   -> models/s127/<S>_<name>_{in,res}.npz
cd "C:/Users/Nez/Desktop/GitHub/Make Alive"
s=$1; n=$2; h=${3:-0.016}
tools/P258_Clothes_WaveThree/characters/authored_garments/bottoms_shoes/bl.sh trousers_build.py $s $n models/s127/${s}_${n}_in.npz $h 300 700 2 | grep -E "wrote|rror|Trace"
python tools/P258_Clothes_WaveThree/characters/garments/xpbd.py models/s127/${s}_${n}_in.npz models/s127/${s}_${n}_res.npz 2>&1 | tail -4
echo DRAPE_DONE $s $n
