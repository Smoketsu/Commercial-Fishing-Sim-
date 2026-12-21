#!/usr/bin/env bash
set -eu
out="$1"
python3 Tools/BellBank/track.py "$out"
python3 Tools/BellBank/helm_mix.py "$out"
ffmpeg -hide_banner -loglevel error -y -framerate 25 -i "$out/frames/%04d.jpg" \
    -i "$out/helm.wav" -i "$out/Bell-Bank-Offshore.srt" \
    -map 0:v -map 1:a -map 2:s -c:v libx264 -preset fast -threads 7 -crf 17 -pix_fmt yuv420p \
    -c:a aac -ar 48000 -b:a 160k -c:s mov_text -disposition:s:0 0 \
    -metadata:s:s:0 language=eng -metadata:s:s:0 handler_name="Navigator" \
    -metadata title="Tin Minnow • Bell Bank via Outer Rib" -movflags +faststart "$out/Bell-Bank-Offshore.mp4"
