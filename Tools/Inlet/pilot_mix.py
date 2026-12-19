"""Helm review mix with optional final solar shot. Read 0.9.8 clips from the supplied integration checkout."""
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt

assets=Path(sys.argv[1])/'Assets/Minnow'
rate=24000
duration=36 if '--sun' in sys.argv else 26
t=np.arange(duration*rate)/rate
stereo=np.zeros((len(t),2))
def layer(name,gain,pan,cut,*,start=0,pitch=None):
    folder='Audio/Gulls' if name.startswith('Gull') else 'Resources/DeckAudio'
    hz,x=wavfile.read(assets/folder/(name+'.wav'))
    assert hz==rate and x.ndim==1
    x=x.astype(float)/32768
    if pitch is not None:
        frame=(t*rate*pitch)%len(x)
        idx=frame.astype(int)
        x=x[idx]+(x[(idx+1)%len(x)]-x[idx])*(frame-idx)
    x=sosfilt(butter(2,cut,fs=rate,output='sos'),x)
    i=int(start*rate)
    sound=(x*gain)[:len(t)-i]
    stereo[i:i+len(sound)]+=sound[:,None]*np.sqrt([1-pan,1+pan])

# Steady 72% throttle. The cabin filters follow the 0.9.8 wheelhouse fixture.
layer('Block',.411,-.04,1150,pitch=.76+.86*.72)
layer('Exhaust',.117,.05,690,pitch=.76+.86*.72)
layer('Water',.165+.022*np.cos(1.98*t),.22,1900,pitch=.87)
layer('Spray',.068,-.33,2360,pitch=1)
layer('Air',.062,.17,2900,pitch=.97)
layer('Rigging',.022,-.27,2600,pitch=.95)
for j,a in enumerate([1.4,3.62,6.7,9.14,10.74,14.35,18.81,21.36,24.5]):
    layer('Slap'+str(j%3),.093,.51*(-1)**j,1250,start=a)
for j,a in enumerate([2.14,8.43,15.01,21.29]):
    layer('Bow'+str(j%2),.092,-.12,1250,start=a)
for name,a,pan,gain in [('Passing',3,.6,.13),('Reply',5.1,.48,.088),
                        ('Short',15.35,-.24,.10),('Colony',20.34,-.19,.046),('Pair',22.90,.37,.128)]:
    layer('Gull'+name,gain,pan,3610,start=a)
if duration>26:
    stereo*=np.clip((26-t)/.65,0,1)[:,None]
    layer('Water',.13*np.clip((t-26)/.65,0,1),-.12,3400,pitch=.78)
    layer('Air',.083*np.clip((t-26)/.65,0,1),.22,4600,pitch=.94)
    layer('GullPassing',.081,-.44,3600,start=28.5)
    layer('GullPair',.074,.37,3600,start=32.1)
stereo*=np.clip(np.minimum(t,duration-t)/.42,0,1)[:,None]
stereo*=min(.83/np.max(np.abs(stereo)),.112/np.sqrt(np.mean(stereo**2)))
wavfile.write('pilot.wav',rate,(32767*stereo).astype('int16'))
