"""Draw optional review telemetry from the exported host run. Requires FFmpeg with libass."""
import json, pathlib, subprocess, sys, tempfile
source, prefix, output=sys.argv[1:4]
frames=json.load(open(source))['frames']
header="""[Script Info]
ScriptType: v4.00+
PlayResX: 864
PlayResY: 486
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Readout,Lato,17,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def stamp(i):
    # Put subtitle boundaries just before their source frame.
    n=max(0,int(i*100/24))
    return f'0:00:{n//100:02d}.{n%100:02d}'
def draw(i,f):
    def event(x,y,colour,content,style=''):
        tags=rf'{{\pos({x},{y})\c&H{colour}&{style}}}'
        return f'Dialogue: 0,{stamp(i)},{stamp(i+1)},Readout,,0,0,0,,{tags}{content}\n'
    def rect(x,y,w,h,colour,alpha='00'):
        return event(x,y,colour,f'm 0 0 l {w} 0 {w} {h} 0 {h}',rf'\p1\alpha&H{alpha}&')
    phase=f['phase']
    load=f['Tension']
    slack=f['Slack']
    depth=f['Depth']
    if phase=='Dip': title='Float dips'
    elif phase=='Alongside': title='Alongside'
    elif f['Winding']==0: title='Ease the line'
    elif slack>.08: title='Take up slack'
    elif f['Surge']: title='Surge'
    elif depth<0: title='Surface break'
    elif i<19: title='Hook set'
    elif f['Pull']>.22: title='Pulling right'
    elif f['Pull']<-.22: title='Pulling left'
    else: title='Reeling in'
    accent='54C6FF' if f['Surge'] or load>.65 else 'C4E660'
    a=rect(20,389,231,77,'231A0C','18')+rect(20,389,3,77,accent)
    a+=event(35,396,accent,title,r'\fs21')
    a+=event(233,401,'FFFFFF',f'{load:.0%} load',r'\an9\fs15')
    a+=rect(36,424,198,4,'6D5942')
    if load>0:a+=rect(36,424,round(198*load),4,accent)
    value='At surface' if depth<=.005 else f'{depth:.1f} m deep'
    if phase=='Alongside':value='Ready to lift'
    a+=event(35,436,'F6F3E9',value,r'\fs16')
    a+=event(233,436,'F6F3E9',f'{slack:.1f} m slack',r'\an9\fs16')
    return a
with tempfile.TemporaryDirectory() as tmp:
    path=pathlib.Path(tmp)/'readout.ass'
    path.write_text(header+''.join(draw(i,f) for i,f in enumerate(frames)),encoding='utf-8')
    subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i',str(pathlib.Path(prefix+'%03d.png').absolute()),
        '-vf','hqdn3d=5:4:5:4,unsharp=5:5:0.32,ass=readout.ass',
        '-frames:v',str(len(frames)),'-pix_fmt','yuv420p','-c:v','libx264','-crf','16','-movflags','+faststart',
        str(pathlib.Path(output).absolute())],cwd=tmp,check=True)
