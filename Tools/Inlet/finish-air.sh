set -eu
printf "file 'p0.mp4'\nfile 'p12.mp4'\nfile 'p24.mp4'\n" > air.txt
style="font='DM Sans':x=32:y=h-th-28:fontsize=19:fontcolor=white:box=1:boxcolor=0x10222c@0.72:boxborderw=8"
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i air.txt -i air.wav \
  -vf "drawtext=text='GULL INLET    /    OFFLINE RENDER':font='DM Sans':x=w-tw-30:y=24:fontsize=15:fontcolor=white:box=1:boxcolor=0x10222c@0.65:boxborderw=7,drawtext=text='01    /    Morning passage':$style:enable='between(t,0,3.4)',drawtext=text='02    /    Mist in the cove':$style:enable='between(t,9,12)',drawtext=text='03    /    Wind in the canopy':$style:enable='between(t,16,19.4)',drawtext=text='04    /    Evening at anchor':$style:enable='between(t,26,29.4)',fade=t=out:st=35.34:d=0.66" \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -preset fast -threads 5 \
  -c:a aac -b:a 160k -movflags +faststart Gull-Inlet-Wind-and-Mist.mp4
ffprobe -v error -show_entries stream=width,height,nb_frames,duration,codec_name Gull-Inlet-Wind-and-Mist.mp4
