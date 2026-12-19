"""Render stereo mix fixtures offline with NumPy, SciPy and FFmpeg.
python Tools/Sound/perspectives.py OUT [BASELINE_WAV_DIRECTORY]
The optional original DeckAudio directory at bf25e47 enables a matched A/B.
Positions, sea state and events are scripted. Panning approximates Unity.
"""
from pathlib import Path
import sys, subprocess, re
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

rate=24000
length=36*rate
t=np.arange(length)/rate
current=Path(__file__).resolve().parents[2]/'Assets/Minnow/Resources/DeckAudio'
out=Path(sys.argv[1])
out.mkdir(exist_ok=True,parents=True)
def curve(*points):
    return np.interp(t,*zip(*points))
drive=curve((0,0),(5,0),(7,.28),(9,.33),(13,.70),(25,.70),(27,.30),(28.8,0))
speed=curve((0,0),(5,0),(8,.20),(14,.66),(17,.74),(25,.74),(29,.54),(33,.18),(36,.07))
load=np.clip(1.25*drive-.5*speed,0,1)
pitch=.76+.86*drive
wind=.19+.44*speed+.031*np.sin(t*.55)
wash=speed*(.91+.06*np.cos(1.65*t))
def filter_at(x,hz):
    return sosfilt(butter(2,hz,fs=rate,output='sos'),x)

def legacy_bow():
    # Former runtime wave equation with substitute random noise.
    x=np.random.default_rng(153).uniform(-1,1,12000)
    u=np.arange(len(x))/rate
    from scipy.signal import lfilter
    return np.exp(-11*u)*(1.4*lfilter([.037],[1,-.963],x)+.39*np.sin(536*u)
            +.18*np.sin(1164*u)+.22*lfilter([.21],[1,-.79],x))*np.minimum(1,u*160)

def render(folder,cabin,old):
    bank={p.stem:wavfile.read(p)[1].astype(float)/32768 for p in folder.glob('*.wav')}
    y=np.zeros((length,2))
    ear=2.57 if cabin else -2.30
    outside=.36 if cabin else 1
    through=outside if old else .55 if cabin else 1
    def sound(name,level,x,z,blend=1,cut=2400,step=None,when=0,pan=None,water=False):
        sample=bank[name]
        if step is not None:
            index=(np.cumsum(step) if np.ndim(step) else rate*t*step)%len(sample)
            a=index.astype(int)
            sample=sample[a]+(index-a)*(sample[(a+1)%len(sample)]-sample[a])
        if cabin and cut<rate/2:sample=filter_at(sample,cut)
        dist=np.sqrt((z-ear)**2+x*x+1.9**2)
        lo,hi=(3,34) if water else (2,32 if step is not None else 16)
        if pan is None:pan=.93*blend*x/dist
        start=int(when*rate)
        s=sample[:length-start]*level*(1-blend*np.clip((dist-lo)/(hi-lo),0,1))
        y[start:start+len(s),0]+=s*np.sqrt(1-pan)
        y[start:start+len(s),1]+=s*np.sqrt(1+pan)
    sound('Block',(.23+.12*drive+.065*cabin if old else .28+.15*drive+.135*cabin),
          0,-3.33,.52,2400 if old else 1150,pitch)
    sound('Exhaust',.025+.31*load if old else (.046+.32*load)*(1-.29*cabin),
          .2,-5.15,.74,2400 if old else 690,pitch)
    engine=y.copy()
    sound('Air',(.055+.27*wind)*outside,0,0,0,step=.76+.36*wind,pan=-.18+.16*np.sin(t*.2))
    sound('Water',.32*outside*wash,0,-5.5,.84,step=.8+.35*wash,water=True)
    sound('Water',(.068+.038*np.sin(t*1.39))*outside,0,0,.38,step=.87,water=True)
    sound('Spray',.32*speed*outside,0,6.18,.84,step=1,water=True)
    for a in [3.2,21.9]:
        sound('Fender',.072*outside,-2,-3,when=a)
    base=y.copy()
    for j,(a,x,z) in enumerate([(1.03,-2.1,-3),(4.1,2.1,1),(6.66,-2.1,-2),
                (8.86,2.1,-2),(11.5,-2.1,2),(13.24,2.1,-3),(17.35,-2.1,-4),
                (19.25,2.1,1),(21.0,-2.1,1),(24.4,2.1,-2),(26.19,-2.1,-3),
                (28.52,2.1,2),(31.63,-2.1,1),(34.65,2.1,-3)]):
        v=[.95,1.05,.91,1.1,1.0][j%5]
        sound('Slap'+str(j%3),(.17 if old else .207*v)*through,x,z,1,18000 if old else 1250,when=a)
    if old:bank['old']=legacy_bow()
    for j,(a,side,hit) in enumerate([(10,1,.38),(15.37,-1,.62),(18.25,1,.49),(23,-1,.75),(27.54,1,.46)]):
        sound('old' if old else 'Bow'+str(j%2),.32*hit*through*(1 if old else 1.28),
              2.3*side,3.83,.84,2400 if old else 1250,when=a,water=True)
    db=lambda v:20*np.log10(np.sqrt(np.mean(v*v)))
    low=filter_at(engine[:,0],85)
    print('helm' if cabin else 'deck','old' if old else 'new',
          'cruise engine <85Hz %.2f, impact RMS %.2f, mono delta %.2f dB' %
          (db(low[14*rate:25*rate]),db(y-base),db(y.mean(axis=1))-db(y)))
    return y*.86

def fade(a):
    edge=np.minimum(np.arange(len(a)),np.arange(len(a))[::-1])
    return a*np.clip(edge[:,None]/(.24*rate),0,1)
def level(a):
    p=subprocess.run(['ffmpeg','-hide_banner','-f','f32le','-ar',str(rate),'-ac','2','-i','-',
                      '-af','ebur128=peak=true','-f','null','-'],input=a.astype('<f4').tobytes(),
                     stderr=subprocess.PIPE,check=True)
    return float(re.findall(r'I:\s+([-\d.]+) LUFS',p.stderr.decode())[-1])
def save(title,a):
    print(title,level(a),'LUFS, peak',round(20*np.log10(abs(a).max()),2))
    assert np.max(abs(a))<.95
    wavfile.write(out/(title+'.wav'),rate,np.rint(a*32767).astype('<i2'))

deck,helm=[fade(render(current,k,False)) for k in [False,True]]
gain=10**((-21-level(deck))/20)
save('Deck',deck*gain)
save('Wheelhouse',helm*gain)
if len(sys.argv)>2:
    pieces=[]
    for k,new in enumerate([deck,helm]):
        for v in [render(Path(sys.argv[2]),k,True),new]:
            a=fade(v[12*rate:24*rate])
            a*=10**((-21-level(a))/20)
            print('A/B',level(a),'LUFS')
            pieces.append(a)
    save('Comparison',np.concatenate(pieces))
