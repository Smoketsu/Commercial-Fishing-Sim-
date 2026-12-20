#!/bin/bash
set -eo pipefail
export LP_NUM_THREADS=5 OPENBLAS_NUM_THREADS=1
python3 film.py 0 816 | ffmpeg -nostdin -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1280x720 -r 24 -i - -vf vflip -c:v libx264 -preset veryfast -crf 15 -threads 3 -pix_fmt yuv420p -movflags +faststart Minnow-1.1-Underwater.mp4
