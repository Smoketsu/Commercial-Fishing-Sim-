#!/usr/bin/env bash
# Run inside a scratch directory containing the reference crew.jsonl.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
test -s crew.jsonl
export WIDTH=1152 LP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
python "$here/trip.py" 0 780
python "$here/sound.py"
ffmpeg -v error -y -i part0.mp4 -i sound.wav -c:v copy -c:a aac -b:a 144k -movflags +faststart Blue-Heron-B31-Six-Crew.mp4
