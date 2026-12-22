#!/bin/bash
# Waits until the PC is untouched for 8 minutes, 8 GB and port 7777 are free and no Blender build of mine runs, then starts part11.sh. Gives up after 55 minutes.
S="SCRATCHPAD"
for i in $(seq 110); do
  if [ ! -f $S/hand/new/building ]; then
    r=$(powershell.exe -NoProfile -File "$(cygpath -w $S/unity/ready.ps1)" | tr -d '\r'); case "$r" in READY*) echo "$r"; exec bash $S/unity/part11.sh;; esac
  fi; sleep 30
done; echo "gave up: ${r}"
