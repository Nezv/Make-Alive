#!/bin/bash
# P156: live.py run, retried while other threads' non-live Unreal runs keep killing the queued editor holder
cd "C:/Users/Nez/Desktop/GitHub/Make Alive"
for i in $(seq 1 60); do
  python tools/unreal/live.py run "$@" && exit 0
  echo "retry $i $(date +%T)"; sleep 45
done
exit 1
