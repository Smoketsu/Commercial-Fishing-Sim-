#!/bin/bash
# save.sh NAME 1024|2048 "commit message": store the full-size model in E:\MinnowAstra\Originals, then push a game-size copy to my branch.
set -e; export MSYS_NO_PATHCONV=1
n=$1; size=$2; S="SCRATCHPAD"; G=/home/astra/crabpot-run/game
case $size in 1024|2048) ;; *) echo "size must be 1024 or 2048"; exit 1;; esac
[ "$(git -C "$S/wt" branch --show-current)" = claude/project-thread-j2lcfj ]
bash "$S/tool/original.sh" $n
echo "set -e; cd $G/Tools/Astra; ~/astra-venv/bin/python shrink.py ~/Astra-Models/Assets/Minnow/Art/Astra $n=$size; mkdir -p Models; cp ~/Astra-Models/Assets/Minnow/Art/Astra/$n/$n.fbx $G/Assets/Minnow/Art/Astra/$n/; cp ~/Astra-Models/Tools/Astra/Models/$n.py ~/Astra-Models/Tools/Astra/Models/$n.json Models/" | wsl -d Astra -- bash -ls
wsl -d Astra -- tar -C $G -cf - Assets/Minnow/Art/Astra/$n Tools/Astra/Models/$n.py Tools/Astra/Models/$n.json | tar -C "$S/wt" -xf -
cd "$S/wt"; git -c core.autocrlf=false add Assets/Minnow/Art/Astra/$n Tools/Astra/Models/$n.py Tools/Astra/Models/$n.json
git commit -q -m "$3" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
git push -q -u origin claude/project-thread-j2lcfj
echo "local $(git rev-parse --short HEAD) remote $(git ls-remote origin claude/project-thread-j2lcfj | cut -c1-7)"; git show --stat --format=%s HEAD | tail -15
