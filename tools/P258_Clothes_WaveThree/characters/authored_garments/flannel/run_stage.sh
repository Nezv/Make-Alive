#!/bin/bash
# run_stage.sh <script> [F M]: runs one stage for each sex, logs to work/gated/S127/flannel_work/<script>_<sex>.log
cd "C:/Users/Nez/Desktop/GitHub/Make Alive"
export OUT=work/gated/S127/flannel_work
S=$1; shift
for s in ${@:-F M}; do
  SEX=$s bash tools/P258_Clothes_WaveThree/characters/authored_garments/flannel/bl.sh - tools/P258_Clothes_WaveThree/characters/authored_garments/flannel/$S.py > $OUT/${S}_$s.log 2>&1
  echo "done $S $s" >> $OUT/stages.log
done
