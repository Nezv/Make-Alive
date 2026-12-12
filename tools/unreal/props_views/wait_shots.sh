#!/bin/sh
# wait_shots.sh <stem> [polls]: waits for run_shots.sh's EXIT line. A picture game that logged its end (SHOT DONE and the DLSS
# shutdown line, 20 s ago) but stays half-closed holding the Unreal slot is ended: only the process of this run's log, never another.
OUT="$(dirname "$0")/../../../library/gated/props_textures"
LOG="$(dirname "$0")/../../../unreal/Saved/shots_p008.log"
for i in $(seq 1 ${2:-170}); do
  grep -q "^EXIT" "$OUT/shots_$1_out.txt" 2>/dev/null && break
  if [ -f "$LOG" ] && grep -q "SHOT DONE" "$LOG" && grep -q "ShutdownModule Leave" "$LOG" && [ "$(stat -c %Y "$LOG")" -lt "$(( $(date +%s) - 20 ))" ]; then
    powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"name='UnrealEditor.exe'\" | ? { \$_.CommandLine -match 'shots_p008.log' } | % { Stop-Process -Id \$_.ProcessId -Force }"
  fi
  sleep 3
done
tail -3 "$OUT/shots_$1_out.txt"
