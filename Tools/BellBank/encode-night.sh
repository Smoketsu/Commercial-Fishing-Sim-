#!/usr/bin/env bash
set -eu
out="$1"
python3 Tools/BellBank/helm_mix.py "$out" --night
python3 Tools/BellBank/night_clock.py "$out"
ffmpeg -y -hide_banner -loglevel error -framerate 25 -i "$out/film/%04d.jpg" \
    -i "$out/watch.wav" -i "$out/sea.wav" -i "$out/Bell-Quay-Night.srt" \
    -vf "ass=$out/clock.ass" -map 0:v -map 1:a -map 2:a -map 3:s -c:v libx264 -preset fast -threads 7 -crf 17 -pix_fmt yuv420p \
    -c:a aac -ar 48000 -b:a 160k -c:s mov_text -disposition:s:0 0 \
    -metadata:s:a:0 handler_name="Crew and boat" -metadata:s:a:0 language=eng \
    -metadata:s:a:1 handler_name="Boat only" -metadata:s:a:1 language=zxx \
    -metadata:s:s:0 language=eng -metadata:s:s:0 handler_name="Wheelhouse dialogue" \
    -metadata title="Bell Bank • Last call at Bell Quay" \
    -metadata comment="Synthetic crew voices via Piper en_US-libritts-high, speakers 0 and 43. LibriTTS, Zen et al., https://openslr.org/60/ CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . Edited and mixed for the preview." \
    -movflags +faststart "$out/Bell-Quay-Night.mp4"
