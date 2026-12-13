#!/bin/bash
# P156: one editor run of a script through the Unreal slot (windowed, normal UnrealEditor.exe), as a plain turn-queued job.
# usage: run_ue.sh <script.py> [KEY=value ...]   (the script quits the editor itself when LIVE is not in its globals)
cd "C:/Users/Nez/Desktop/GitHub/Make Alive"
S="$1"; shift
for kv in "$@"; do export "$kv"; done
SP="C:/Users/Nez/Desktop/GitHub/Make Alive/$S"
exec python tools/night/turn.py --ue -- "C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor.exe" \
  "C:/Users/Nez/Desktop/GitHub/Make Alive/unreal/MakeAlive.uproject" "-ExecCmds=py '$SP'" -nosplash -NoSound -NoMetaHumanAccountPortalLoginFallback
