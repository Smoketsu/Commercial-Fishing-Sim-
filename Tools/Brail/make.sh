#!/bin/bash
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=5
python3 render.py 0 576 | ffmpeg -nostdin -loglevel error -y -f rawvideo -pix_fmt rgb24 -s 1280x720 -r 24 -i - -vf vflip -c:v libx264 -threads 3 -crf 18 -preset veryfast -pix_fmt yuv420p silent.mp4
