#!/usr/bin/env bash
set -euo pipefail
out="$1"
python3 Tools/BellBank/helm_mix.py "$out" --screen
opts=(-threads 5 -c:v libx264 -crf 16 -preset veryfast -pix_fmt yuv420p -c:a aac -ar 48000 -b:a 192k -movflags +faststart -t 12)
ffmpeg -v error -y -framerate 25 -i "$out/revised/%04d.jpg" -i "$out/screen.wav" \
    "${opts[@]}" -metadata title="Bell Point • Night approach" "$out/Bell-Point-Helm.mp4"
if [[ -e "$out/original/0299.jpg" ]]; then
    filter="[0:v]crop=1152:420:0:24,drawbox=x=18:y=15:w=137:h=34:color=0x07131e@0.92:t=fill,drawtext=font='Lato Bold':text='ORIGINAL':x=37:y=22:fontsize=20:fontcolor=0xffdab0[a];"
    filter+="[1:v]crop=1152:420:0:24,drawbox=x=18:y=15:w=137:h=34:color=0x07131e@0.92:t=fill,drawtext=font='Lato Bold':text='REVISED':x=40:y=22:fontsize=20:fontcolor=0x87f4da[b];"
    filter+="[a][b]vstack=inputs=2,drawbox=x=0:y=419:w=iw:h=2:color=0x75959c:t=fill[v]"
    ffmpeg -v error -y -framerate 25 -i "$out/original/%04d.jpg" -framerate 25 -i "$out/revised/%04d.jpg" -i "$out/screen.wav" \
        -filter_complex "$filter" -map '[v]' -map 2:a "${opts[@]}" -metadata title="Bell Point • Shoreline comparison" "$out/Bell-Point-Comparison.mp4"
fi
