"""Mix the helm study against the same cut list and export optional navigator captions."""
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
fog='--fog' in sys.argv
night='--night' in sys.argv
screen='--screen' in sys.argv
if screen:cuts=[(346,12)]
elif night:from night_film import cuts
elif fog:from fog_film import cuts
else:from offshore import cuts
out=Path(sys.argv[1])
assets=Path("Assets/Minnow")
sr=24000
source=np.fromfile(out/'voyage.bin','f').reshape(-1,48)
edit=np.vstack([source[t*25:(t+d)*25] for t,d,*_ in cuts])
n=len(edit)*sr//25
mix=np.zeros((n,2))
def load(key):
    path=assets/('Audio/Gulls' if key.startswith('Gull') else 'Resources')
    rate,a=wavfile.read(path/(key+'.wav'))
    assert rate==sr and len(a.shape)==1
    s=a.astype(float)
    return s/max(1,np.sqrt(np.mean(s*s)))
def add(start,s,gain,pan):
    offset=int(sr*start)
    a=s*gain
    a=a[:n-offset]
    a=a*np.clip(np.minimum(np.arange(len(a)),np.arange(len(a))[::-1])/(sr*.018),0,1)
    mix[offset:offset+len(a)]+=a[:,None]*np.sqrt([1-pan,1+pan])
def sample(col):
    return np.interp(np.arange(n)*25/sr,np.arange(len(edit)),edit[:,col])
def smooth(s):return sosfilt(butter(2,1.4,fs=sr,output="sos"),s)
def loop(key,gain,pitch=1.,pan=0,offset=0):
    s=load("DeckAudio/"+key)
    index=np.arange(n)*pitch if np.isscalar(pitch) else np.cumsum(pitch)
    add(0,np.interp((index+offset*sr)%len(s),np.arange(len(s)),s),gain,pan)
rpm=smooth(abs(sample(16)))
speed=smooth(sample(15)/9)
outer=smooth(np.clip((sample(3)-335)/640,0,1))
loop('Exhaust',.049+.056*rpm,.8+.8*rpm,-.05)
for stereo,offset in [(-.78,0),(.78,3.2)]:
    loop('Water',.009+.022*speed+.015*outer,.83+.23*speed,stereo,offset)
    loop('Air',.006+.021*outer,.92,stereo,offset*.6)
    loop('Spray',.012*speed*outer,.95,stereo,offset)
loop('Rigging',.003+.004*outer,.91,.4)
if screen:
    add(.12,load('FieldAudio/InletHalyard'),.011,.6)
    for j,t in enumerate([1.7,5.31,8.34,11.2]):
        add(t,load('DeckAudio/Slap'+str(j%3)),.013,-.53 if j%2 else .53)
    bed=sosfilt(butter(2,[38,7800],btype='bandpass',fs=sr,output='sos'),mix,axis=0)
    env=np.clip(np.minimum(np.arange(n)/(.35*sr),np.arange(n)[::-1]/(.68*sr)),0,1)
    wavfile.write(out/'screen.wav',sr,(.94*np.tanh(1.38*bed)*env[:,None]*32767).astype('int16'))
    sys.exit(0)
if night:
    from night_audio import mix_night
    mix_night(out,mix,load,add,sr)
    sys.exit(0)
if fog:
    from fog_audio import mix_fog
    mix_fog(out,mix,load,add,sr)
    sys.exit(0)
for t,key,gain,p in [
    (0,'GullColony',.022,-.5),(.65,'GullQuay',.034,-.21),(1.3,'DeckAudio/Shift',.031,.48),
    (2.4,'GullReply',.027,-.72),(3.8,'FieldAudio/InletHalyard',.015,-.8),(5.7,'GullPassing',.018,-.65),
    (10.1,'BellBank/Low',.043,.45),(14.6,'DeckAudio/Slap1',.02,.4),
    (23.1,'FieldAudio/WaveStrike',.017,-.47),(28.6,'FieldAudio/WaveStrike',.034,-.32),
    (32.9,'FieldAudio/WaveStrike',.04,.15),(37.27,'FieldAudio/WaveStrike',.027,.3),
    (39,'BellBank/Pair',.046,.26),(46.3,'GullShort',.012,-.58),
    (49.5,'GullPair',.024,-.34),(52,'GullPassing',.034,.38),(53.2,'GullChatter',.027,-.32),
    (55.4,'GullReply',.027,.05),(57.2,'GullLong',.031,.42)]:
    add(t,load(key),gain,p)
for i,t in enumerate([4.8,7.3,11.5,17.3,20.8,25.4,29.2,34.3,36.3,41.9,45.2,47.7,52.7,56.4]):
    add(t,load('DeckAudio/Slap'+str(i%3)),.008+.019*speed[int(sr*t)],-.56 if i%2 else .56)
mix=sosfilt(butter(2,[38,7900],btype='bandpass',fs=sr,output='sos'),mix,axis=0)
mix*=np.clip(np.minimum(np.arange(n)/(.38*sr),np.arange(n)[::-1]/(1.45*sr)),0,1)[:,None]
mix=np.tanh(1.42*mix)*.94
wavfile.write(out/'helm.wav',sr,(mix*32767).astype('int16'))
print('duration',n/sr,'RMS',20*np.log10(np.sqrt(np.mean(mix**2,axis=0))),'peak',abs(mix).max())
calls=[(2,6,"Outer Rib. Steer zero four eight."),(10,13,"Single bell to starboard."),(15,20,"Come right to zero seven five. Keep the Teeth to port."),(23,27,"Hold this line. The reef runs past the rocks."),(31,35,"Both Teeth abeam. Stay outside the white water."),(39,43,"Double bell to starboard. Next leg zero six five."),(45,49,"Birds off the port bow. Ease her down."),(53,58,"Steady there. Let me check the sounder.")]
with open(out/'Bell-Bank-Offshore.srt','w') as stream:
    for i,(a,b,line) in enumerate(calls,1):
        stream.write(f'{i}\n00:00:{a:02},000 --> 00:00:{b:02},000\n{line}\n\n')
