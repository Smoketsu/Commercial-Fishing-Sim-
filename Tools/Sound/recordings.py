"""Edit CC0 recordings at 24 kHz for Tin Minnow. See the manifest for URLs.
Run with the numbered MP3 files in the working directory, plus FFmpeg, NumPy and SciPy.
"""
import json, subprocess as sp, hashlib
from pathlib import Path
from functools import lru_cache
import numpy as np
from scipy import signal
from scipy.io import wavfile
R=24000
bank=Path('bank')
bank.mkdir(exist_ok=True)
references={}
rows={}
inputs=[]
@lru_cache(maxsize=4)
def read(n):
    file=Path(str(n)+'.mp3')
    meta=json.load(open(str(n)+'.json')) if Path(str(n)+'.json').exists() else json.load(open('recordings.json'))['sources'][str(n)]
    assert 'publicdomain/zero/1.0/' in meta['license'] and hashlib.sha256(file.read_bytes()).hexdigest()==meta['hash']
    references[str(n)]=meta
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(file),'-ac','1','-ar',str(R),'-f','f32le','-']),'<f4').astype(float)
def cut(n,start,length,lo=48,hi=9400,duration=None):
    inputs.append([n,start,length])
    x=read(n)[round(start*R):round((start+length)*R)]
    assert len(x)>=length*R-5,(n,len(x))
    x=signal.sosfiltfilt(signal.butter(3,[lo,hi],fs=R,btype='band',output='sos'),x)
    if duration is not None:x=signal.resample(x,round(duration*R))
    return x/x.std()
def layer(x,y,t,v):
    j=round(t*R)
    k=min(len(x)-j,len(y))
    x[j:j+k]+=v*fade(y[:k],.003,min(.1,k/R/4))
    return x
def fade(x,a,b):
    idx=np.arange(len(x))
    return x*(.5-.5*np.cos(np.pi*np.minimum(1,np.minimum(idx/(a*R),idx[::-1]/(b*R)))))
def save(name,x,rms=.125,loop=0,attack=.005,release=.085,drive=.22):
    x=x-x.mean()
    if loop:
        # Overlap the tail into the head, compensating for correlated engine cycles.
        n=len(x)-round(loop*R)
        assert n>0
        start=x[:n];end=x[-n:]
        u=np.linspace(0,np.pi/2,n)
        a,b=np.sin(u),np.cos(u)
        x=np.r_[(a*start+b*end)/np.sqrt(1+2*a*b*max(-.35,np.corrcoef(start,end)[0,1])),x[n:-n]]
    else:x=fade(x,attack,release)
    x=np.tanh(drive*x/x.std())
    if loop:x-=x.mean()
    x*=min(.82/abs(x).max(),rms/x.std())
    if loop:
        # Place the file boundary at a natural low-slope crossing.
        k=1+np.argmin(abs(x[1:2001])+.8*abs(np.diff(x[:2001])))
        x=np.roll(x,-k)
        assert abs(x[0]-x[-1])<.10
    else: assert max(abs(x[0]),abs(x[-1]))<.00001
    pcm=np.rint(x*32767).astype('<i2')
    wavfile.write(bank/(name+'.wav'),R,pcm)
    rows[name]=dict(inputs=list(inputs),loop=bool(loop),samples=len(x),sha256=hashlib.sha256((bank/(name+'.wav')).read_bytes()).hexdigest())
    inputs.clear()
    print(name,round(len(x)/R,3),round(float(x.std()),3),round(float(abs(x).max()),3))
def loop(name,n,a,d,v,lo,hi,cross=.47):
    save(name,cut(n,a,d+cross,lo,hi),v,loop=d)
def hit(name,n,a,d,v,lo=56,hi=9200,attack=.004,release=.085,duration=None):
    save(name,cut(n,a,d,lo,hi,duration),v,attack=attack,release=release,drive=.135)
# Keep the original shared six-second DSP clock. Add body from the same engine take.
x=cut(325301,14.1,6.61,29,3550)
x+=1.68*cut(325301,14.1,6.61,28,61)
save('Block',x,.159,6)
loop('Exhaust',35499,7.4,6,.145,59,2600)
loop('TowDiesel',328615,2.48,6.75,.118,38,3200)
loop('Bilge',533078,.11,1.91,.144,67,4300,.31)
save('Winch',layer(cut(669695,1.96,1.94,95,7400),cut(479417,5.71,1.6,85,1900),.08,.55),.092,attack=.028,release=.24)
loop('Air',659004,24.4,9.37,.134,61,4800)
loop('Rigging',181935,1.5,13.39,.142,87,4500)
loop('Gale',714286,17.1,10.14,.107,40,4600)
loop('RoofRain',435513,51.9,8.51,.145,95,7800)
loop('PaneRain',344463,41.5,7.61,.141,377,10300)
# A full reversal every 740 ms. Separate contact and wet wipe recordings.
for name,t,p in [('BladeOut',7.698,6.30),('BladeBack',8.185,7.12)]:
    x=cut(541288,p,.83,90,5100,.718)
    save(name,layer(x,cut(50768,t,.48,126,4700,.65),.006,.71),.137,attack=.012,release=.052)
loop('Water',360631,15.8,8.95,.146,48,4100)
loop('Spray',360631,52.7,7.41,.134,475,10200)
for i,start in enumerate([.49,7.19,8.27]):
    hit('Slap'+str(i),480838,start,1.16,.154,56,8100,.037,.27)
for i,(a,b) in enumerate([(26.12,4.49),(41.01,10.04)]):
    x=cut(376794,a,1.84,39,8800)
    save('Bow'+str(i),layer(x,cut(480838,b,1.05,38,2600),.014,.92),.146,attack=.017,release=.45)
hit('WaveStrike',376794,45.58,1.89,.111,48,9100,.03,.45)
hit('Fender',191497,27.83,1.41,.118,88,5500,.04,.19)
loop('Strain',191497,26.85,5.42,.079,55,1200)
loop('Leak',421519,5.6,4.17,.106,400,9800)
hit('Ice',199432,1.11,1.12,.111)
hit('Latch',397595,6.59,.95,.066)
hit('Shift',556630,.076,.48,.069,85,6700)
hit('Patch',724416,2.34,.67,.065,63,4100)
for i,a in enumerate([5.29,13.19,17.29]):
    hit('Fish'+str(i),846428,a,.79,.085,62,6200)
# Two real takes per contact family, selected by the existing gait and stroke events.
for i in range(2):
    def step(name,n,a,b,d,v,lo=58,hi=8300):
        hit('Foot'+name+str(i),n,[a,b][i],d,v,lo,hi)
    step('Plate',749711,4.625,5.185,.43,.10)
    step('Grate',749712,10.475,13.808,.45,.103)
    step('Cabin',485421,.838,4.87,.43,.093)
    step('Rung',767343,1.592,2.346,.44,.099,110,6600)
    step('Breath',163383,1.11,2.797,.75,.093,156,7200)
    step('Drip',569390,3.116,7.015,.39,.062,340,8200)
    hit('FootPaddle'+str(i),[316576,316585][i],.01,.736,.101,52,8300,.012,.18)
    hit('FootSplash'+str(i),[280219,434978][i],0,1.63,.147,42,8900,.005,.32)
    save('FootLanding'+str(i),layer(cut(749711,[8.54,15.34][i],.54,43,7300),cut(749712,[12.32,12.945][i],.36,36,440),.028,.58),.128)
# Physical cues. Deck hits already cycle Fish0..2.
hit('HitMetal',406556,0,.37,.091,50,8800,.001)
hit('HitIce',406073,0,.65,.11,56,9100,.0015)
hit('HitSea',316585,.014,.72,.134,48,9100,.009,.15)
hit('HitGloves',846428,3.067,.38,.086,87,3300)
hit('HitRim',426434,0,.39,.08,80,6400,.001)
hit('HitLid',724416,.956,.44,.079,52,4700)
hit('ReelDrag',507096,4.43,.34,.089,780,10300,.006,.031)
hit('ReelClick',507089,2.148,.044,.056,740,10600,.001,.009)
hit('Bell',353233,.094,1.86,.064,183,8700,.002,.37)
hit('TugHorn',252866,.77,1.75,.126,87,3600,.075,.24)
hit('Alarm',438250,1.52,1.02,.138,110,5300,.011,.051)
x=np.zeros(round(R*.66))
for delay in [0,.24]:layer(x,cut(406556,0,.197,57,5200),delay,1)
save('Knock',x,.087,attack=.001)
hit('InletShutter',524695,2.186,1.31,.135,59,8800,.013,.15)
hit('InletHalyard',360632,11.68,1.37,.144,500,9400,.045,.16)
# Above-water surface cues. These are acoustic stand-ins, not wildlife archive calls.
for name,a,b,d,v in [('InletBreath',.81,.04,.49,.116),('InletBlow',1.49,.17,1.52,.162)]:
    x=cut(360631,7.28,d,50,5200)
    spray=cut(411811,a,.34,190,6500,d*.74)
    save(name,layer(x,spray,b,1.82),v,attack=.034,release=d*.55)
# Sound pass: storms, crew, gear and the big boats. Levels follow the older cues of the same kind.
hit('Thunder0',399656,.15,11.2,.10,34,5200,.02,3)
hit('Thunder1',244053,5.9,9.6,.095,34,3600,.35,2.6)
loop('WinchRun',683806,3,6,.10,60,5200)
save('Clunk',layer(cut(170633,.03,.9,60,5200),cut(96137,0,.55,45,4200),0,1.2),.085,attack=.001,release=.25)
hit('Groan',496836,3.7,4.3,.075,55,3400,.12,.7)
hit('Scrape',166118,1.5,3.1,.12,40,2300,.06,.8)
hit('Splash',442773,0,2.15,.135,45,9000,.008,.5)
hit('Cast',464697,.13,1.02,.07,90,9400,.002,.03)
save('Snap',layer(cut(164472,.12,.45,150,9400),cut(72191,0,.36,70,6000),0,.5),.075,attack=.001,release=.12)
hit('Shove0',344402,.23,.55,.10,55,5200,.003,.2)
hit('Shove1',276600,.19,.45,.10,55,5200,.002,.12)
hit('Thud',346694,.44,.55,.12,42,4200,.004,.18)
hit('Whoosh',60013,0,.42,.08,60,6500,.03,.16)
# Break time and the anchor.
hit('Dice',629982,.09,.98,.07,120,9400,.002,.12)
hit('Can',61392,.19,.68,.075,120,9400,.002,.08)
hit('Lighter',423777,.09,.16,.05,200,9400,.002,.05)
hit('Smack0',539163,.13,.32,.11,80,9400,.001,.1)
hit('Smack1',564230,.44,.42,.11,80,9400,.001,.14)
hit('AnchorChain',477129,.55,4.2,.11,60,7600,.03,.9)
# Tuning the engine: a fishing boat's diesel, revved.
loop('Rev',451456,20.2,3,.15,45,5200)
# The rubber duck of the sea junk, squeezed by whoever rides it.
hit('Squeak',403507,.335,.4,.14,300,9200,.004,.06)
# The disco ball's music: eight bars at exactly 120 beats a minute, so a beat falls on every half second of the loop.
loop('Disco',595384,32,16,.13,40,9400,.05)
# A mug or plate breaks on the floor.
hit('Smash',565642,0,1.05,.12,120,9400,.001,.2)
assert len(rows)==87
Path('recordings.json').write_text(json.dumps(dict(sources=references,cues=rows),indent=2,sort_keys=True,ensure_ascii=False)+'\n')
