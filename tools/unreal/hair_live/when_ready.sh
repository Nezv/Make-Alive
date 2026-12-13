#!/bin/bash
# P156: wait until the game module's editor DLL exists (another thread's -Compile may be running or broken), then run the script in the editor.
cd "C:/Users/Nez/Desktop/GitHub/Make Alive"
until [ -f unreal/Binaries/Win64/UnrealEditor-MakeAlive.dll ]; do sleep 20; done
sleep 30
exec bash tools/unreal/hair_live/run_ue.sh "$@"
