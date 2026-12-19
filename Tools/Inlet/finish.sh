set -e
printf "file 'p0.mp4'\nfile 'p38.mp4'\n" > film.txt
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i film.txt -i gull.wav -vf "ass=titles.ass,fade=t=out:st=75.4:d=0.6" -c:v libx264 -pix_fmt yuv420p -crf 19 -preset fast -threads 5 -c:a aac -b:a 160k -movflags +faststart Gull-Inlet-0.9.7.mp4
ffprobe -v error -show_entries stream=width,height,nb_frames,duration,codec_name Gull-Inlet-0.9.7.mp4
