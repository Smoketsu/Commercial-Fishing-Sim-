set -eu
printf "file 'p0.mp4'\nfile 'p13.mp4'\n" > film.txt
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i film.txt -i pilot.wav \
  -vf "drawtext=text='GULL INLET    /    HELM PREVIEW    ·    OFFLINE RENDER':font='DM Sans':x=w-tw-32:y=24:fontsize=15:fontcolor=white:box=1:boxcolor=0x10222c@0.72:boxborderw=7,fade=t=out:st=25.55:d=0.45" \
  -c:v libx264 -pix_fmt yuv420p -crf 17 -preset fast -threads 5 \
  -c:a aac -b:a 160k -movflags +faststart Gull-Inlet-Helm.mp4
ffprobe -v error -show_entries stream=width,height,nb_frames,duration,codec_name Gull-Inlet-Helm.mp4
