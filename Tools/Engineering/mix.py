"""Stereo post mix and review captions for the offline contact sheet film."""
import sys
from pathlib import Path
from scipy.io import wavfile
from scipy.signal import resample_poly
import numpy as np
here=Path(sys.argv[1]);res=Path('Assets/Minnow/Resources');sr=48000
mix=np.zeros((sr*40,2))
def sound(name,start,end,level,pan=0,fade=.06):
 path=next((res/d/(name+'.wav') for d in ('Engineering','DeckAudio','FieldAudio') if (res/d/(name+'.wav')).exists()))
 rate,clip=wavfile.read(path);clip=clip.astype(float)
 if clip.ndim>1:clip=clip.mean(1)
 clip=resample_poly(clip,sr,rate);clip/=np.sqrt(np.mean(clip**2))
 n=round((end-start)*sr) if end else len(clip)
 t=np.arange(n)/sr;env=np.minimum(1,np.minimum(t,n/sr-t)/fade)
 a=round(sr*start);out=mix[a:a+n]
 out+=level*np.sqrt([1-pan,1+pan])*(np.resize(clip,n)*env)[:len(out),None]
sound('Block',0,40,.048,0,.22);sound('Exhaust',0,40,.021,-.28,.22)
sound('Air',0,40,.015,.42,.33)
for start,end in [(3.2,7.5),(15,40)]:sound('Winch',start,end,.021,-.55,.27)
for start,end in [(5,7.5),(19.5,30.8)]:
 sound('Shift',start,None,.053,.48,.006);sound('Bilge',start,end,.062,.46)
 sound('Coast',start,None,.054,-.54,.012)
for t in [.6,1.96,3.2,4.98,16.5,19.5,21.7,30.8,32,33.7,34.8]:sound('Contactor',t,None,.054,.14,.001)
for start,end,pan in [(5,7.5,.41),(16.5,26,-.8),(16.66,29.2,.82)]:sound('Leak',start,end,.042,pan,.11)
sound('Choked',7.54,14.59,.059,-.1,.28);sound('Flush',14.55,None,.064)
sound('BoardBuzz',16.53,None,.063,.64,.018)
for t in [23.25,24.58,25.98,26.44,27.82,29.18]:sound('Patch',t,None,.055,-.71 if t<26 else .73)
wavfile.write(here/'mix.wav',sr,(np.tanh(mix*1.8)*31000).astype('<i2'))
ass="""[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Main,DejaVu Sans,30,&H00F7F8F6,&H0,&H251C1610,&H60110D06,-1,0,0,0,100,100,0,0,3,9,0,2,15,15,29,1
Style: Note,DejaVu Sans,19,&H00AADEFF,&H0,&H0E21170C,&H80000000,-1,0,0,0,100,100,1,0,3,7,0,7,20,25,21,1
Style: Log,DejaVu Sans,19,&H00EAECDA,&H0,&H1821170C,&H80000000,-1,0,0,0,100,100,0,0,3,7,0,9,20,20,21,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
def say(start,end,style,text):
 global ass
 def clock(t):return f'0:00:{t:05.2f}'
 ass+=f'Dialogue: 0,{clock(start)},{clock(end)},{style},,0,0,0,,{text}\n'
say(0,40,'Log','1.3   /   OFFLINE REPLAY')
for a,b,n in [(0,7.5,'01    PREPARED HAUL'),(7.5,15,'02    TIN MINNOW'),(15,20.8,'03    UNPREPARED HAUL'),(20.8,23,'04    PROCESSING'),(23,26.2,'05    PORT SEAM'),(26.2,29.8,'06    STARBOARD SEAM'),(29.8,33,'07    AFTER DRAINING'),(33,40,'08    PROCESSING')]:say(a,b,'Note',n)
rows=[(0,'Preview the lift. The line draws 4. The winch needs 2.'),(1.9,'Give the pump priority before the haul.'),(3.2,'The operator starts the drum. All 6 units are in use.'),(4.98,'The pump starts. The cutter pauses without a trip.'),(7.5,'Full throttle. Listen for strain as the needle climbs.'),(9.6,'Throttle down. The engine cools, but the weed stays.'),(12.4,'Work the strainer clear. Watch for flow.'),(15,'Same haul, no priority. The cutter is halfway through.'),(16.5,'8 requested, 6 available. The pump is waiting.'),(19.5,'Cutter tripped. The pump starts, but water still rises.'),(20.8,'Divert four to the hand table. The batch stays put.'),(23,'Brace and seal port. Two leaks outrun the pump.'),(26.2,'Water is falling. Seal the last seam.'),(29.8,'Bilge dry. Stop the pump to free two units.'),(31.92,'Reset the breaker. The cutter stays stopped.'),(33,'Check the guard at the machine.'),(34.8,'Resume the original batch with one second left.'),(36.18,'One batch finished. The next tray moves in.'),(40,'')]
for (a,n),(b,_) in zip(rows,rows[1:]):say(a,b,'Main',n)
(here/'titles.ass').write_text(ass)
