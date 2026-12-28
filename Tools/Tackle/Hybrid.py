"""Caption a 24 Hz first-person Blender take. Uses the exported guide, not a second simulation."""
import json, math, sys, tempfile, subprocess, wave, array
from pathlib import Path

src, prefix, dest = sys.argv[1:]
frames = json.loads(Path(src).read_text())['frames']
assert all(f['hybrid'] for f in frames)
rate = 48000
audio = [0.] * (len(frames)*2000)
events = ["""[Script Info]
ScriptType: v4.00+
PlayResX: 960
PlayResY: 540
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: A,Open Sans,20,&HFFFFFF,&HFFFFFF,&H000000,&H000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""]
ink, gold, mint, coral = '1C1306', '45CCFF', 'D1FF4A', '3D63FF'

def stamp(frame):
    cs=round(frame*100/24)
    return f'0:00:{cs//100:02}.{cs%100:02}'

def draw(shape, color, layer=1, alpha='00'):
    events.append(f'Dialogue: {layer},{begin},{end},A,,0,0,0,,{{\\an7\\pos(0,0)\\p1\\1c&H{color}&\\alpha&H{alpha}&}}{shape}\n')

def rect(x,y,w,h,color=ink,layer=0):
    x,y=round(x-w/2),round(y-h/2)
    draw(f'm {x} {y} l {x+w} {y} {x+w} {y+h} {x} {y+h}',color,layer,'14' if layer==0 else '00')

def label(x,y,text,size=19,color='FFFFFF',align=5):
    events.append(f'Dialogue: 3,{begin},{end},A,,0,0,0,,{{\\an{align}\\pos({x},{y})\\fs{size}\\1c&H{color}&}}{text}\n')

def tooth(start, pitch, volume):
    for j in range(int(1200/pitch)):
        if start+j>=len(audio): break
        u=j*pitch
        audio[start+j]+=volume*.19*math.exp(-u*.005)*(math.sin(u*.43)+.58*math.sin(u*.73))

last=''
next_sound=0
for i,f in enumerate(frames):
    begin,end=stamp(i),stamp(i+1)
    phase=f['phase']
    stage='Watch the float'
    if phase=='Dip':
        stage='Bite'
        if last!=phase:
            for n in range(10): tooth(2000*i+900*n+85*n*n,1,1.6-.08*n)
        if f['mark']:
            rect(480,220,36,48)
            rect(480,214,8,23,gold,2)
            rect(480,233,8,8,gold,2)
    if phase=='Alongside': stage='Lift'
    if phase=='Fighting':
        load=f['Tension']
        loose='slack' in f['label']
        hot=load>=.72
        stage='Slack recovery' if loose else 'Run' if f['Surge'] else 'Pump and reel'
        accent=coral if hot else gold if loose or f['warning'] else mint
        state='HIGH' if hot else 'SLACK' if loose else 'RUN SOON' if f['warning'] else 'RUN' if f['Surge'] else ''
        if state:
            w=76 if f['warning'] else 54
            x,y=map(round,f['badge'])
            rect(x-w//2,y,w,19)
            label(x-w//2,y,state,14,accent)
        drag=f['drag']>.12 or f['warning']
        if i*2000>=next_sound and (f['Winding'] or drag or hot or f['loose']>.25):
            slack=f['loose']>.25
            tug=f['tug'] # How hard the fish pulls, 0 to 1. The same mix as ReelSound in the game.
            tooth(i*2000,1.55 if hot else .54 if slack else 1.18 if drag else .8+.36*load,1 if hot else .55 if slack else .8+.2*tug)
            next_sound=i*2000+rate*(.045 if hot else .29 if slack else .1-.06*tug if drag else .15)
    last=phase
    rect(140,46,244,58)
    rect(20,46,4,58,mint,1)
    label(34,33,'MINNOW    /    0.9.2    /    SIMULATION',13,mint,4)
    label(34,55,stage,22,'FFFFFF',4)
    action={'Alongside':'LMB   Swing fish aboard','Waiting':'Wait for a full dip','Dip':'LMB   Strike now'}.get(phase,f['label'])
    rect(480,511,206,30)
    label(480,511,action,16)
with tempfile.TemporaryDirectory() as work:
    folder=Path(work)
    (folder/'fight.ass').write_text(''.join(events),encoding='utf-8')
    with wave.open(str(folder/'sound.wav'),'wb') as out:
        out.setparams((1,2,rate,0,'NONE','NONE'))
        out.writeframes(array.array('h',(round(v*30000) for v in audio)).tobytes())
    subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','24','-i',str(Path(prefix).resolve())+'%03d.png',
                    '-f','rawvideo','-pixel_format','rgba','-video_size','960x540','-framerate','24',
                    '-i',str(Path(src+'.rgba').resolve()),'-i','sound.wav',
                    '-filter_complex','[0:v]format=yuv444p,median=radius=1:planes=7,hqdn3d=5:4:5:4,bilateral=sigmaS=1.7:sigmaR=0.14:planes=7,unsharp=5:5:0.42,scale=960:540[base];[base][1:v]overlay=shortest=1,ass=fight.ass','-c:v','libx264','-crf','17',
                    '-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(Path(dest).resolve())],cwd=work,check=True)
