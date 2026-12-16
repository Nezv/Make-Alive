#!/bin/bash
# usage: bl.sh <script.py> [args...]   (runs inside the Blender slot)
cd "C:/Users/Nez/Desktop/GitHub/Make Alive"
s="$1"; shift
python tools/night/turn.py -- powershell -ExecutionPolicy Bypass -Command "& (& tools\\blender.ps1) -b --python-exit-code 1 --python tools/P258_Clothes_WaveThree/characters/authored_garments/bottoms_shoes/$s -- $*" 2>&1
