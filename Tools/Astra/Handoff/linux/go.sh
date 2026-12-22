#!/bin/bash
# go.sh NAME TRIS SIZE [--change]: one Astra build on the ChatGPT plan, with timing and peak memory.
unset OPENAI_API_KEY CODEX_API_KEY
here="$(cd "$(dirname "$0")" && pwd)"; n=$1; t=$2; z=$3; c=$4
codex login status 2>&1 | grep ChatGPT || exit 1
cd ~/Astra-Models
if [ -n "$c" ]; then b=~/astra-backup-20261221/$n-$(date +%H%M%S); mkdir -p "$b"; cp -r Assets/Minnow/Art/Astra/$n Tools/Astra/Models/$n.* "$b"/; fi
( while sleep 3; do awk '/MemAvailable/{a=$2}/MemTotal/{t=$2}END{printf "%d\n",(t-a)/1024}' /proc/meminfo; done > "$here/mem-$n.txt" ) & m=$!
s=$(date +%s)
opts=(); [ -f "$here/$n.args" ] && read -ra opts < "$here/$n.args"; [ "$t" != - ] && opts+=(--tris "$t")
~/astra-venv/bin/python -u Tools/Astra/astra.py "$n" $c "$(cat "$here/$n.txt")" "${opts[@]}" --size "$z" --rounds 4 --effort high 2>&1 | while IFS= read -r l; do echo "$(date +%T) $l"; done
r=${PIPESTATUS[0]}; kill $m
echo "EXIT $r after $(( $(date +%s)-s )) s, peak used MB $(sort -n "$here/mem-$n.txt" | tail -1)"
