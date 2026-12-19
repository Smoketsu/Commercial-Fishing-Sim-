set -eu
export VILLAGE=1
python3 mix.py
python3 captions.py
printf "file 'p%s.mp4'\n" 0 3 13 32 > film.txt
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i film.txt -i gull.wav \
  -vf "ass=titles.ass,fade=t=out:st=49.35:d=0.65" \
  -c:v libx264 -pix_fmt yuv420p -crf 17 -preset fast -threads 5 \
  -c:a aac -b:a 160k -movflags +faststart Gull-Inlet-Refined.mp4
ffprobe -v error -show_entries stream=width,height,nb_frames,duration,codec_name Gull-Inlet-Refined.mp4
