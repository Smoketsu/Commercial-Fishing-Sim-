"""Encode the WebGL frames with a staged stereo mix from existing project clips."""
from pathlib import Path
import sys,subprocess
folder=Path(sys.argv[1])
root=Path('Assets/Minnow')
deck=root/'Resources/DeckAudio'
gulls=root/'Audio/Gulls'
args=['ffmpeg','-loglevel','error','-framerate','25/2','-i',str(folder/'frames/%03d.jpg')]
sources=[(deck/'Water',.30,.25,0),(deck/'Air',.17,.20,0),(deck/'Exhaust',.14,.13,0),
         (gulls/'GullColony',.075,.05,970),(gulls/'GullQuay',.29,.12,2470),
         (gulls/'GullReply',.11,.19,4380),(gulls/'GullPassing',.16,.28,6550),
         (deck/'Exhaust',.21,.25,7920),(deck/'Ice',.14,.13,14500),
         (gulls/'GullChatter',.075,.14,15300),(gulls/'GullShort',.21,.12,17700),
         (root/'Resources/BellBank/Low',.18,.13,20600)]
mix=[]
for i,(clip,l,r,delay) in enumerate(sources):
    if i<3:args+=['-stream_loop','-1']
    args+=['-i',str(clip)+'.wav']
    filter=f'[{i+1}:a]atrim=end=24,pan=stereo|c0={l}*c0|c1={r}*c0'
    if i==7:filter+=',afade=in:st=0:d=1,afade=out:st=4:d=1.95'
    mix.append(filter+f',adelay={delay}|{delay}[s{i}]')
mix.append(''.join(f'[s{i}]' for i in range(len(sources)))+
           f'amix=inputs={len(sources)}:normalize=0,atrim=end=24,afade=in:st=0:d=0.6,afade=out:st=22.8:d=1.2,alimiter=limit=0.91:level=false:latency=true[a]')
args+=['-filter_complex',';'.join(mix),'-map','0:v','-map','[a]','-r','25','-c:v','libx264',
       '-threads','5','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-ar','48000',
       '-movflags','+faststart','-metadata','title=Bell Quay | Under the cloud line',
       '-metadata','comment=WebGL study. Gull recordings by Kinoton and mycompasstv, CC0.',
       str(folder/'Bell-Quay-Air.mp4')]
if len(list((folder/'frames').glob('???.jpg')))!=300:raise ValueError('Expected 300 samples')
subprocess.run(args,check=True)
