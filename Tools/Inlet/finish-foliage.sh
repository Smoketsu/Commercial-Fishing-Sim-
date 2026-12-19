set -eu
printf "file 'p0.mp4'\nfile 'p13.mp4'\nfile 'p26.mp4'\n" > film.txt
style="font='DM Sans':x=w-tw-32:y=24:fontsize=16:fontcolor=white:box=1:boxcolor=0x10222c@0.72:boxborderw=8"
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i film.txt -i pilot.wav \
  -vf "drawtext=text='GULL INLET    /    HELM    ·    OFFLINE RENDER':$style:enable='lt(t,26)',drawtext=text='AFTERNOON TO DUSK    /    45×    ·    OFFLINE RENDER':$style:enable='gte(t,26)',fade=t=out:st=25.6:d=0.39:enable='lt(t,26)',fade=t=in:st=26:d=0.4:enable='gte(t,26)',fade=t=out:st=35.55:d=0.45" \
  -c:v libx264 -pix_fmt yuv420p -crf 16 -preset fast -threads 5 \
  -c:a aac -b:a 160k -movflags +faststart Gull-Inlet-Foliage.mp4
ffprobe -v error -show_entries stream=width,height,nb_frames,duration,codec_name Gull-Inlet-Foliage.mp4
