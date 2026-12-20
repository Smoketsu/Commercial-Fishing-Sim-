from pathlib import Path
import numpy as np
from scipy.io import wavfile
sr=24000
s=np.arange(sr*39)/sr
mix=np.zeros((len(s),2))
def window(a,b,d=.09):return np.clip((s-a)/d,0,1)*np.clip((b-s)/d,0,1)
interior=window(0,3.91)+window(34.64,36.5)
hold=window(3.91,6.22)+window(24.03,26.17)+window(28.77,34.64)
def audio(name,start,vol,pan=0,rate=1,end=None):
 a=wavfile.read(Path(__file__).resolve().parents[3]/'Assets/Minnow/Resources/DeckAudio'/(name+'.wav'))[1].astype(float)
 a/=np.max(abs(a))
 fade=min(470,len(a)//12);ramp=np.linspace(0,1,fade);a[:fade]*=ramp;a[-fade:]*=ramp[::-1]
 end=end or (start+len(a)/sr/rate)
 ix=(s>=start)&(s<end)
 b=a[(((s[ix]-start)*sr*rate).astype(int))%len(a)]*(vol if np.isscalar(vol) else vol[ix])
 mix[ix]+=b[:,None]*np.array([1-pan*.55,1+pan*.55])
audio('Water',0,.26*(1-.65*interior-.84*hold),-.16,.84,39)
audio('Block',0,.20+.19*hold+.07*interior,.09,.85,39)
audio('Air',0,.17*(1-.63*interior-.86*hold),.12,1,39)
audio('Rigging',0,.076*(1-.76*hold),-.4,.94,39)
for t,b,r in [(6.22,10.22,.86),(12.02,18.02,1.06)]:
 audio('Winch',t,.31*window(t,b,.3),-.37,r,b);audio('Shift',t,.26,-.34);audio('Fender',b-.16,.22,-.38)
for t in [1.62,33.6]:audio('Shift',t,.16,.5)
for t in [18.04,18.82,19.6,20.38]:audio('Fish0',t,.31,-.43)
for t in [21.16,22.68,24.20,25.72]:audio('Patch',t,.17,-.41)
for t in [22.42,24.36,26.3,28.24]:audio('Ice',t,.32,.52);audio('Winch',t+.06,.105,.49,1.33,t+1.78)
for t in [24.68,25.76,27.08,28.16,30.54,31.62,32.94,34.02]:audio('Latch',t,.29 if t<26 or t>29 else .15,.35)
for t in [25.32,27.72,31.18,33.58]:audio('Ice',t,.27,-.1,.8)
mix*=window(0,39,.36)[:,None];mix=np.tanh(mix*1.6)
print(np.max(abs(mix)),np.sqrt(np.mean(mix**2)))
wavfile.write('sound.wav',sr,np.int16(mix*29000))
