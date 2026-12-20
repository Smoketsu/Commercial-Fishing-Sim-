#!/bin/bash
set -eo pipefail
ffmpeg -nostdin -y -v error -i silent.mp4 -i deck.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 160k -ar 48000 -movflags +faststart ../../Docs/NetFishing/Minnow-1.1-Brail.mp4
