import wave,numpy as np
from pathlib import Path
sr=24000
T=np.arange(24*sr)/sr
out=np.zeros((len(T),2))
def gate(u,a,b,w=.12):
 return np.minimum(np.clip((u-a)/w,0,1),np.clip((b-u)/w,0,1))
def read(cue):
 with wave.open('Sound/'+cue+'.wav') as f:
  assert f.getframerate()==sr and f.getnchannels()==1
  return np.frombuffer(f.readframes(f.getnframes()),'<i2')/32768
def bed(cue,level,pan,offset=0):
 raw=read(cue)
 x=np.take(raw,np.arange(len(T))+round(sr*offset),mode='wrap')*level
 out[:,0]+=x*np.sqrt(1-pan);out[:,1]+=x*np.sqrt(1+pan)
def cue(name,time,gain,pan=0,dur=None):
 raw=read(name)
 if dur:raw=raw[:int(dur*sr)]
 k=round(time*sr)
 raw=raw[:len(T)-k]
 x=raw*gain*gate(np.arange(len(raw))/sr,0,len(raw)/sr,.009)
 out[k:k+len(x),0]+=x*np.sqrt(1-pan)
 out[k:k+len(x),1]+=x*np.sqrt(1+pan)
def wind(start,end,gain,pan):
 # Overlap the recorded winch loop through each powered run.
 n=int((end-start)*sr);raw=read('Winch')
 y=np.zeros(n);span=int(sr*1.53)
 for i in range(0,n,span):
  clip=raw[:min(n-i,len(raw))]
  x=np.arange(len(clip))/sr
  y[i:i+len(clip)]+=clip*gate(x,0,1.88,.15)
 t=np.arange(n)/sr+start
 y*=gain*gate(t,start,end,.19)
 k=int(sr*start)
 out[k:k+n,0]+=y*np.sqrt(1-pan);out[k:k+n,1]+=y*np.sqrt(1+pan)
over=gate(T,1.8,14.4,.21)
bed('Water',.19+.16*over,.41)
bed('Water',.116+.1*over,-.67,3.2)
bed('Exhaust',.17-.035*over,-.22)
bed('Block',.107,.22,3.2)
bed('Rigging',.082,.33)
bed('Spray',.06+.1*gate(T,2,11.35,1),-.61)
wind(0,1.74,.65,-.31)
cue('Shift',1.59,.47,-.16)
for t,g in [(2.15,.19),(2.41,.24),(2.7,.28),(2.92,.17),(3.24,.18),(3.54,.2),(3.83,.23),(4.09,.26),(4.43,.37)]:
 cue('Latch',t,g,-.35,.19)
cue('Shift',4.52,.38,-.45)
wind(5.55,8.82,.34,-.33)
cue('Slap0',7.73,.37,.12)
cue('Fish1',8.72,.27,.08)
cue('Slap0',10.56,.2,.28)
wind(11.4,14.95,.5,-.25)
cue('Slap0',12.23,.39,.09)
cue('Fish2',12.57,.25,.16)
cue('Shift',14.82,.34,-.22)
wind(15,17.9,.25,-.55)
cue('Fender',16.92,.18,.16)
cue('Latch',17.92,.21,-.31,.3)
cue('Fish1',18.85,.16,.04)
cue('Latch',20.68,.55,-.21,.42)
cue('Shift',21.02,.21,.15)
for j in range(4):
 cue('Fish'+str(j%3),21.5+j*.129,.58 if j==0 else .42,(j-1)*.17)
cue('Fish2',22.66,.26,.35)
cue('Fish1',23.17,.18,-.13)
out*=gate(T,0,24,.29)[:,None]
out=.91*np.tanh(1.46*out)
with wave.open('deck.wav','wb') as f:
 f.setparams((2,2,sr,0,'NONE','none'));f.writeframes((out*32767).astype('<i2').tobytes())
print('dBFS',20*np.log10(np.std(out)),20*np.log10(abs(out).max()))
