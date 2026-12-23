"""Three-minute stereo audition of the dry deck palette. No Unity or speech required.
python Tools/Sound/underway.py /tmp/Underway.wav
The speed, headings, pulse times and panning are fixtures. The WAVs are production assets.
"""
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile

root = Path(__file__).resolve().parents[2]/'Assets/Minnow/Resources/DeckAudio'
rate = 24000
bank = {}
for path in sorted(root.glob('*.wav')):
    hz, pcm = wavfile.read(path)
    assert hz == rate and pcm.ndim == 1 and pcm.dtype == np.int16
    x = bank[path.stem] = pcm.astype(np.float32)/32768
    assert np.abs(x).max() < .87 and abs(float(x.mean())) < .002
    if path.stem in ('Block','Exhaust','Water','Air','Spray','Bilge','Rigging','RoofRain','PaneRain'):
        seam = abs(x[0]-x[-1])
        print(f'{path.stem:10} boundary {seam:.4f}   p99.99 step {np.quantile(np.abs(np.diff(x)),.9999):.4f}')
        assert seam < .14
assert len(bank) == 38 and all(k in bank for k in ('Bow0','Bow1','BladeOut','BladeBack','Rigging','RoofRain','PaneRain'))
assert len(bank['Block'])==len(bank['Exhaust'])==6*rate
rng = np.random.default_rng(908)
length = rate*180
mix = np.zeros((length,2),np.float32)
t = np.arange(length)/rate

def knots(*points):
    return np.interp(t,*zip(*points)).astype(np.float32)

def play(name, gain, pan, pitch=None, at=0):
    a = bank[name]
    if pitch is not None:
        idx = t*(rate*pitch) if np.ndim(pitch)==0 else np.cumsum(pitch,dtype=np.float64)
        idx %= len(a)
        base = idx.astype(np.int32)
        a = a[base]+(idx-base)*(a[(base+1)%len(a)]-a[base])
    i = int(rate*at)
    z = a[:length-i]*gain
    mix[i:i+len(z),0] += z*np.sqrt(1-pan)
    mix[i:i+len(z),1] += z*np.sqrt(1+pan)

drive = knots((0,0),(12,0),(18,.35),(25,.35),(34,.70),(108,.70),(121,.38),(140,.38),(148,0))
speed = knots((0,0),(13,0),(25,.34),(41,.78),(109,.78),(132,.47),(143,.47),(159,.1),(174,0))
breeze = (.19+.54*speed+.055*np.sin(.33*t)+.038*np.sin(.81*t)).astype(np.float32)
wash = speed*(.92+.08*np.cos(1.23*t))
play('Block',.28+.15*drive,-.04,.76+.86*drive)
play('Exhaust',.046+.32*np.clip(1.25*drive-.5*speed,0,1),.14,.76+.86*drive)
play('Air',.055+.27*breeze,.29*np.sin(t*.11),.76+.36*breeze)
play('Water',.2*wash,.32,.8+.35*wash)
play('Water',.063+.032*np.cos(.79*t),-.49,.87)
play('Spray',.105*wash,-.12,1)
at = 1
hits = 0
clip=-1
while at<179:
    v = speed[int(at*rate)]
    clip=(clip+rng.integers(1,3))%3
    play('Slap'+str(clip),.207*rng.uniform(.88,1.12),rng.choice([-1,1])*rng.uniform(.28,.82),at=at)
    hits+=1
    at+=max(1.38,rng.uniform(1.3,4.6)/(1+v))
at=3
while at<178:
    play('Fender',.072,-.68,at=at)
    at+=rng.integers(9,24)
mix*=.86*np.clip(np.minimum(t,180-t),0,1)[:,None]
rms=lambda a:np.sqrt(np.mean(a*a))
db=lambda x:20*np.log10(x)
peak=np.abs(mix).max()
assert peak<1 and np.isfinite(mix).all()
blocks=mix.reshape(180,-1)
assert len(set(row.tobytes() for row in blocks))==180
print(f'{hits} hull slaps, 180 different seconds, peak {db(peak):.2f} dBFS, mono loss {db(rms(mix.mean(axis=1))/rms(mix)):.2f} dB')
if len(sys.argv)>1:
    wavfile.write(sys.argv[1],rate,np.rint(mix*32767).astype('<i2'))
