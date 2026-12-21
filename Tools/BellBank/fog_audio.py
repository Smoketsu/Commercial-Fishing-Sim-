"""Offline dialogue, effects and subtitle tracks, mixed over the shared engine and sea beds."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,resample_poly
from fog_calls import lines

def mix_fog(out,mix,load,add,sr):
    rng=np.random.default_rng(83)
    for t,key,gain,pan in [
        (.08,'GullColony',.012,-.4),(3.05,'GullQuay',.018,-.65),
        (5.22,'BellBank/Low',.071,.49),(14.5,'FieldAudio/WaveStrike',.013,-.22),
        (17.47,'DeckAudio/Shift',.021,.65),(20.21,'FieldAudio/WaveStrike',.021,-.56),
        (26.2,'FieldAudio/WaveStrike',.04,-.23),(30.6,'FieldAudio/WaveStrike',.042,-.1),
        (32.15,'BellBank/Pair',.073,.47),(38.13,'GullPassing',.019,-.47),
        (40.23,'DeckAudio/Shift',.02,.47),(44.25,'GullShort',.023,-.22),
        (48.13,'GullChatter',.017,.21),(53.2,'GullLong',.025,.28),
        (59.9,'GullQuay',.032,.18),(62.5,'GullPair',.022,.46)]:
        add(t,load(key),gain,pan)
    for j,t in enumerate([.35,3.4,6.43,8.77,12.2,16.7,21.7,25.31,28.34,35.8,38.95,43.6,48.4,52.84,59.1,63.1]):
        add(t,load('DeckAudio/Slap'+str(j%3)),.019,-.53 if j%2 else .53)
    finish(out,mix,add,sr,lines)

def finish(out,mix,add,sr,lines,name='Bell-Bank-Fog',duration=65):
    n=len(mix)
    env=np.clip(np.minimum(np.arange(n)/(.33*sr),np.arange(n)[::-1]/(1.58*sr)),0,1)
    bed=sosfilt(butter(2,[38,7800],btype='bandpass',fs=sr,output='sos'),mix,axis=0)
    wavfile.write(out/'sea.wav',sr,(.94*np.tanh(1.38*bed)*env[:,None]*32767).astype('int16'))
    mix[:]=0
    def stamp(t):
        sec=int(round(t*1000))
        return f'00:{sec//60000:02}:{sec//1000%60:02},{sec%1000:03}'
    with open(out/(name+'.srt'),'w') as subs:
        for i,(t,role,words,*caption) in enumerate(lines):
            rate,data=wavfile.read(out/'lines'/f'{i:02}.wav')
            a=resample_poly(data.astype(float),160,147)
            seconds=len(a)/sr
            end=lines[i+1][0] if i+1<len(lines) else duration
            assert rate==22050 and t+seconds<end
            # A short wooden cabin response, with more direct sound at the captain's ear.
            captain=role=='Captain'
            a=sosfilt(butter(2,[112 if captain else 170,5700 if captain else 4900],fs=sr,btype='bandpass',output='sos'),a)
            a=a/np.std(a)
            a=2.65*np.tanh(a/2.65)
            for delay,gain in [(0,1),(.011,.096),(.019,.073),(.029,.056),(.051,.034)]:
                add(t+delay,a,gain*(.173 if captain else .19),.06 if captain else -.29)
            line=caption[0] if caption else words
            subs.write(f'{i+1}\n{stamp(t-.06)} --> {stamp(min(t+max(seconds+.3,1.54),end-.08))}\n{role} — {line}\n\n')
    envelope=sosfilt(butter(1,4,fs=sr,output='sos'),abs(mix).mean(1))
    duck=1-.33*np.clip(envelope/.08,0,1)
    full=.94*np.tanh(1.32*(mix+bed*duck[:,None]))*env[:,None]
    wavfile.write(out/'watch.wav',sr,(full*32767).astype('int16'))
    print('Full mix RMS dB',20*np.log10(np.std(full)), 'peak',abs(full).max())
