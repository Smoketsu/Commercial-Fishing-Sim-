"""Render the actual buyer and hold state at frame boundaries as an ASS track."""
import sys,csv
from pathlib import Path
from night_film import cuts
out=Path(sys.argv[1])
with (out/'buyer.csv').open() as fp: samples=list(csv.DictReader(fp))
frames=[samples[25*t+j] for t,d,*_ in cuts for j in range(25*d)]
header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1152
PlayResY: 648
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Card,Lato,20,&H00FFFDF2,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
teal='C8E36E';white='FEFBF3';amber='65C7FF';coral='7792FF'
def stamp(i):return f'0:00:{i//25:02}.{i%25*4:02}'
def rect(x,y,w,h,color,alpha='00'):
    return rf'{{\an7\pos({x},{y})\1c&H{color}&\alpha&H{alpha}&\p1}}m 0 0 l {w} 0 {w} {h} 0 {h}{{\p0}}'
def title(x,y,size,color,s,spacing=0):
    return rf'{{\an4\pos({x},{y})\fs{size}\fsp{spacing}\1c&H{color}&}}{s}'
def badges(row):
    sec=(int(row['left'])+49)//50
    color=[teal,amber,coral][int(row['warning'])]
    done=int(row['done']);hold=int(row['hold'])
    if done:color=teal
    label='SOLD' if done else 'BUYER'
    value='$'+row['sold'] if done else f'{sec//60:02}:{sec%60:02}'
    cue=f"{row['boxes']} BOXES   /   {row['fish']} HERRING"
    if float(row['east'])<=233 and abs(float(row['north'])-300)<=12:cue='INSIDE LAMPS'
    if int(row['lines']):cue='LINES FAST'
    if hold:cue='RINGING BELL'
    if done:cue='SALE ACCEPTED'
    parts=[rect(25,21,168,43,'190F07','27'),rect(25,21,3,43,color),
           title(42,42,17,white,label,1.45),title(116,42,26,color,value),
           rect(909,21,218,43,'190F07','27'),
           title(1018,42,17,teal if done else white,cue,1.15).replace('an4','an5')]
    if hold and not done:parts.append(rect(909,61,round(218*hold/43),3,amber))
    return parts
with open(out/'clock.ass','w') as stream:
    stream.write(header)
    prev=None
    for i,row in enumerate(frames+[None]):
        state=badges(row) if row else None
        if prev!=state:
            if prev:
                for layer,text in enumerate(prev):
                    stream.write(f'Dialogue: {layer},{stamp(start)},{stamp(i)},Card,,0,0,0,,{text}\n')
            start=i;prev=state
