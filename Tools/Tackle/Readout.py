"""Draw optional review telemetry from the exported host run. Requires FFmpeg with libass."""
import json, pathlib, shutil, subprocess, sys, tempfile
source, prefix, output=sys.argv[1:4]
frames=json.load(open(source))['frames']
feeding='school' in frames[0]
landing='feet' in frames[0]
fps=20 if feeding or landing else 24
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
    n=max(0,int(i*100/fps))
    return f'0:00:{n//100:02d}.{n%100:02d}'
def draw(i,f):
    def event(x,y,colour,content,style=''):
        tags=rf'{{\pos({x},{y})\c&H{colour}&{style}}}'
        return f'Dialogue: 0,{stamp(i)},{stamp(i+1)},Readout,,0,0,0,,{tags}{content}\n'
    def rect(x,y,w,h,colour,alpha='00'):
        return event(x,y,colour,f'm 0 0 l {w} 0 {w} {h} 0 {h}',rf'\p1\alpha&H{alpha}&')
    phase=f['phase']
    if landing:
        if phase=='Swing':title,note='Over the rail','The rod parks automatically'
        elif phase=='Loose':title,note='Loose on deck','R    Grab the mackerel'
        elif f['count']:title,note='One fish secured','R    Add ice to the batch'
        elif f['open']:title,note='Chest open','R    Deposit the catch'
        else:title,note='Carry to port','E    Open the ice chest'
        accent='54C6FF' if phase=='Loose' else 'C4E660'
        a=rect(20,397,260,69,'231A0C','17')+rect(20,397,3,69,accent)
        a+=event(35,404,accent,title,r'\fs23')
        return a+event(35,433,'FFFFFF',note,r'\fs17')
    if feeding:
        if i<45:title,note='Feeding signs','Watch the gulls and splashes'
        elif i<89:title,note='Atlantic mackerel','A school feeding near the surface'
        elif i<105:title,note='Strip bait','Watch the float'
        elif phase=='Waiting':title,note='Two light taps','Wait for the full dip'
        elif phase=='Dip':title,note='Full dip','Strike now'
        else:title,note='Fish on','Follow the run'
        accent='54C6FF' if phase=='Dip' else 'C4E660'
        a=rect(20,397,267,69,'231A0C','17')+rect(20,397,3,69,accent)
        a+=event(35,404,accent,title,r'\fs23')
        a+=event(35,433,'FFFFFF',note,r'\fs17')
        if 105<=i<149:
            a+=rect(431,0,2,486,'D1E8E9','36')
            for u,label in [(20,'FLOAT'),(450,'BAIT')]:
                a+=rect(u,19,74,26,'231A0C','18')+event(u+11,23,'FFFFFF',label,r'\fsp2\fs15')
        return a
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
    if feeding:
        # Keep the cameras in lockstep, down to the same recorded simulation tick.
        subprocess.run(['ffmpeg','-v','error','-y','-start_number','105','-i',prefix+'A%03d.png',
            '-start_number','105','-i',prefix+'B%03d.png','-filter_complex','hstack=inputs=2',
            '-start_number','105',str(pathlib.Path(tmp)/'view%03d.png')],check=True)
        for i in range(len(frames)):
            target=pathlib.Path(tmp)/f'view{i:03d}.png'
            if i<105 or i>=149:shutil.copyfile(prefix+f'{i:03d}.png',target)
            if not target.is_file():raise FileNotFoundError(target)
        prefix=str(pathlib.Path(tmp)/'view')
    if landing:
        for i in range(len(frames)):
            if not pathlib.Path(prefix+f'{i:03d}.png').is_file():raise FileNotFoundError(i)
    subprocess.run(['ffmpeg','-v','error','-y','-framerate',str(fps),'-i',str(pathlib.Path(prefix+'%03d.png').absolute()),
        '-vf','hqdn3d=5:4:5:4,unsharp=5:5:0.32,ass=readout.ass',
        '-frames:v',str(len(frames)),'-pix_fmt','yuv420p','-c:v','libx264','-crf','16','-movflags','+faststart',
        str(pathlib.Path(output).absolute())],cwd=tmp,check=True)
