"""Mix the project's own deck recordings for the 39 second underwater edit."""
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
rate=48000
buf=np.zeros((rate*39,2))
def layer(label,start,length,pitch,gain,cutoff,pan=0,fade=.28):
 fs,x=wavfile.read(Path('Assets/Minnow/Resources/DeckAudio')/(label+'.wav'))
 x=x.astype('f8')
 if x.ndim==2:x=x.mean(1)
 t=np.arange(round(length*rate))/rate
 u=(t*fs*pitch)%len(x)
 s=np.interp(u,np.arange(len(x)),x)
 s=sosfilt(butter(3,[31,cutoff],fs=rate,btype='bandpass',output='sos'),s)
 s*=np.clip(np.minimum(t,length-t)/fade,0,1)
 i=round(start*rate)
 buf[i:i+len(t)]+=s[:,None]*(gain/(np.std(s)+1e-12))*np.sqrt([[1-pan,1+pan]])
layer('Water',0,39,.57,.032,460,-.47,1)
layer('Water',0,39,.69,.029,310,.48,1)
layer('Spray',0,39,.41,.012,810,0,1)
layer('Rigging',.1,4.36,.58,.016,570,.15)
layer('Block',3.56,1.2,.53,.028,420,-.32)
for t,pan in [(7.33,-.45),(12.74,-.26),(19.39,-.32)]:
 layer('Fish0',t-.14,.67,.81,.035,830,pan,.11)
 layer('Latch',t,.49,.52,.02,1090,pan,.065)
 layer('Slap0',t+.28,1.05,.47,.03,398,.27)
for t,length in [(22.2,7.34),(29.68,9.25)]:
 layer('Winch',t,length,.58,.038,341,-.28,.39)
 layer('Rigging',t,length,.82,.013,480,.46,.52)
 layer('Block',t+.39,length-.53,.69,.022,690,.13,.61)
for j,t in enumerate([23.41,24.67,25.45,26.73,28.15,30.9,32.76,34.37,36.32,37.66]):
 layer('Slap0',t,.67 if j<5 else 1.09,.64 if j<5 else .38,.035,400,(-1)**j*.39,.17)
a=np.tanh(buf*2.25)
wavfile.write('below.wav',rate,(a*.9*32767).astype('int16'))
