#!/usr/bin/env bash
set -euo pipefail
out="$1"
python3 Tools/BellBank/helm_mix.py "$out" --screen
movie="$out/Bell-Point-Sweep.mp4"
opts=(-threads 5 -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p -movflags +faststart)
ffmpeg -v error -y -framerate 25 -i "$out/smooth/%04d.jpg" -i "$out/screen.wav" \
    "${opts[@]}" -c:a aac -ar 48000 -b:a 160k -t 12 -metadata title="Bell Point • Kiln crossing" "$movie"
if [[ -n "${2:-}" ]]; then
    # Matching source frames 135 through 184. Show each four times at 25 fps.
    filter="[0:v]crop=1152:364:0:46,drawbox=x=18:y=14:w=120:h=33:color=0x07131e@0.95:t=fill,drawtext=font='Lato Bold':text='BEFORE':x=39:y=20:fontsize=20:fontcolor=0xffdab0[a];"
    filter+="[1:v]crop=1152:364:0:46,drawbox=x=18:y=14:w=120:h=33:color=0x07131e@0.95:t=fill,drawtext=font='Lato Bold':text='AFTER':x=43:y=20:fontsize=20:fontcolor=0x87f4da[b];"
    filter+="[a][b]vstack=inputs=2,drawbox=x=0:y=363:w=iw:h=2:color=0x75959c:t=fill,drawtext=font='Lato Bold':text='0.25x':x=w-86:y=20:fontsize=19:fontcolor=white,trim=start_frame=135:end_frame=185,setpts=4*(PTS-STARTPTS),tpad=stop_mode=clone:stop_duration=0.16,fps=25[v]"
    ffmpeg -v error -y -threads 4 -i "$2" -threads 4 -i "$movie" -filter_complex "$filter" -map '[v]' -an \
        "${opts[@]}" -t 8 -metadata title="Bell Point • Kiln crossing at quarter speed" "$out/Bell-Point-Kiln.mp4"
fi
