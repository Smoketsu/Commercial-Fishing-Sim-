#!/bin/bash
# look.sh NAME TEXSIZE: render close-ups in Linux, measure the texture, copy the pictures here.
export MSYS_NO_PATHCONV=1; S="SCRATCHPAD"
printf 'cd ~/crabpot-run; bash shots.sh %s; ~/astra-venv/bin/python uv.py %s %s | grep UVSTAT\n' $1 $1 $2 | wsl -d Astra -- bash -ls
mkdir -p "$S/shots/$1"; wsl -d Astra -- tar -C /home/astra/crabpot-run/close/$1 -cf - . | tar -C "$S/shots/$1" -xf -
wsl -d Astra -- cat /home/astra/Astra-Models/Tools/Astra/Models/$1.png > "$S/shots/$1/preview.png"
