#!/bin/bash
# shots.sh NAME 'views A' 'views B': two parallel close-up renders, plus the pot-only mesh checks.
cd ~/crabpot-run; . ./views-$1.sh; P=~/astra-venv/bin/python; n=$1; mkdir -p close/$n; rm -f close/$n/*.png
$P closeup.py $n "$A" >a.log 2>&1 &
$P closeup.py $n "$B" >b.log 2>&1 &
if [ "$2" = check ]; then
 $P q.py 2>&1 | grep -E "^0|side" | cut -c1-70 &
 $P q2.py 2>&1 | grep -vi "fbx\|warn" &
fi
wait; grep -hi "error\|BOUNDS" a.log b.log; ls close/$n
