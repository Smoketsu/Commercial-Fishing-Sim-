"""Helm review mix with optional final solar shot. Read 0.9.8 clips from the supplied integration checkout."""
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt

assets=Path(sys.argv[1])/'Assets/Minnow'
rate=24000
air='--air' in sys.argv
duration=36 if air or '--sun' in sys.argv else 26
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
if air:
    stereo*=np.clip((9.15-t)/.55,0,1)[:,None]
    open_deck=np.clip((t-8.62)/.58,0,1)
    wind=np.clip(np.minimum(t-15.4,26.4-t)/1.1,0,1)
    layer('Air',open_deck*(.07+wind*(.08+.035*np.sin(t*1.38))),.14,4900,pitch=1.07)
    layer('Water',open_deck*(.147+.032*np.sin(1.57*t)),-.17,3700,pitch=.81)
    layer('Rigging',open_deck*.033,.35,3100,pitch=.85)
    layer('GullShort',.066,-.33,3600,start=12.2)
    layer('GullReply',.048,.35,3300,start=20.9)
    layer('GullPassing',.089,-.31,3900,start=28.1)
    layer('GullPair',.066,.37,3800,start=32.3)
elif duration>26:
    stereo*=np.clip((26-t)/.65,0,1)[:,None]
    layer('Water',.13*np.clip((t-26)/.65,0,1),-.12,3400,pitch=.78)
    layer('Air',.083*np.clip((t-26)/.65,0,1),.22,4600,pitch=.94)
    layer('GullPassing',.081,-.44,3600,start=28.5)
    layer('GullPair',.074,.37,3600,start=32.1)
stereo*=np.clip(np.minimum(t,duration-t)/.42,0,1)[:,None]
stereo*=min(.83/np.max(np.abs(stereo)),.112/np.sqrt(np.mean(stereo**2)))
wavfile.write('air.wav' if air else 'pilot.wav',rate,(32767*stereo).astype('int16'))
