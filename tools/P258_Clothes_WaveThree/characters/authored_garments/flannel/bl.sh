#!/bin/bash
# bl.sh <blend-or--> <script.py> : runs Blender -b through the slot manager (tools/night/turn.py)
ROOT="C:/Users/Nez/Desktop/GitHub/Make Alive"
BL="C:/Users/Nez/AppData/Local/Programs/blender-5.3.0-windows-x64/blender.exe"
cd "$ROOT"
if [ "$1" = "-" ]; then
  python tools/night/turn.py -- "$BL" -b --python "$2"
else
  python tools/night/turn.py -- "$BL" -b "$1" --python "$2"
fi
