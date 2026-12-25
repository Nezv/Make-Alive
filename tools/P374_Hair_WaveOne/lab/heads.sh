#!/bin/sh
# Once: the game's two heads and bodies out of HairLab, and into head_F.blend / head_M.blend for thread B.
cd "$(dirname "$0")/../../.."; L=tools/P374_Hair_WaveOne/lab; H="$(pwd -W)/work/gated/P374/heads"
python $L/ue.py editor $L/ue_heads.py "OUT=$H" "BIND=F:Hair_L_Straight,F:Hair_M_BobCurly,F:Hair_M_Layered,M:Hair_S_SideSweptFringe,M:Hair_S_Casual"
grep -h "GROOM\|LODS" work/gated/P374/log/ue_heads.log | sed 's/^.*LogPython: //' > work/gated/P374/stock_grooms.txt
B="$(powershell -NoProfile -File tools/blender.ps1 | tail -1 | tr -d '\r')"
for s in F M; do python tools/night/turn.py -- "$B" -b --factory-startup -P $L/bl_heads.py -- "$H" $s 2>&1 | grep "MESH\|NOSE\|Error\|Saved" & done; wait
ls -la work/gated/P374/heads
