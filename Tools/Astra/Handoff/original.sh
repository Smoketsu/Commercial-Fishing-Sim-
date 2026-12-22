#!/bin/bash
# original.sh [NAME...]: copy finished models (default: all) at full size from Linux to E:\MinnowAstra\Originals\NAME and compare checksums.
export MSYS_NO_PATHCONV=1
O="E:/MinnowAstra/Originals"; T=$(mktemp); mkdir -p "$O"
{ echo "names='$*'"; cat <<'L'
cd ~/Astra-Models; d=~/crabpot-run/orig
[ -n "$names" ] || names=$(ls Assets/Minnow/Art/Astra)
rm -rf "$d"; mkdir -p "$d"
for n in $names; do
  mkdir "$d/$n"; cp -p Assets/Minnow/Art/Astra/$n/* Tools/Astra/Models/$n.* "$d/$n/"
  [ -d ~/crabpot-run/close/$n ] && cp -rp ~/crabpot-run/close/$n "$d/$n/close"
done
cd "$d"; find . -type f -exec md5sum {} + | sort -k2 > ../orig.md5; mv ../orig.md5 sums.md5; tar -cf - *; cd ..; rm -r orig
L
} | wsl -d Astra -- bash -ls | tar -C "$O" -xf -
cd "$O"; mv sums.md5 "$T"; md5sum -c "$T" 2>&1 | grep -v ": OK$"; echo "$(wc -l < "$T") files checked"
echo "$(ls -d */ | wc -l) models, $(find . -type f | wc -l) files, $(du -sm . | cut -f1) MB"
