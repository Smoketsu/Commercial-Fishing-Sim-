#!/usr/bin/env bash
set -euo pipefail
out="$1"
python3 Tools/BellBank/helm_mix.py "$out" --screen
opts=(-threads 5 -c:v libx264 -preset veryfast -pix_fmt yuv420p -c:a aac -ar 48000 -b:a 160k -movflags +faststart -t 12)
ffmpeg -v error -y -framerate 25 -i "$out/continuous/%04d.jpg" -i "$out/screen.wav" \
    "${opts[@]}" -crf 16 -metadata title="Bell Point • Continuous sweep" "$out/Bell-Point-Continuous.mp4"
if [[ -e "$out/original/0299.jpg" && -e "$out/revised/0299.jpg" ]]; then
    # One video guarantees frame-accurate switches even on mobile devices.
    ffmpeg -v error -y -filter_complex_threads 4 -framerate 25 -i "$out/original/%04d.jpg" \
      -framerate 25 -i "$out/revised/%04d.jpg" -framerate 25 -i "$out/continuous/%04d.jpg" -i "$out/screen.wav" \
      -filter_complex '[0:v][1:v][2:v]vstack=inputs=3,scale=896:1512[v]' -map '[v]' -map 3:a \
      "${opts[@]}" -crf 19 -g 12 "$out/atlas.mp4"
    python3 Tools/BellBank/beam_review.py "$out"
fi
