#!/bin/bash
# M gets fewer shell quads so LOD0 stays under 10k tris
cd "C:/Users/Nez/Desktop/GitHub/Make Alive"
R=tools/P258_Clothes_WaveThree/characters/authored_garments/flannel/run_stage.sh
QUADS=${QUADS_M:-3950} $R f1_shell M
$R f2_trim M
$R f3_build F M
$R f4_prep F M
