"""Original inharmonic bell studies. 24 kHz mono, no external sample dependencies."""
import math, wave, array
for name,root,start in [('Low',214,[0]),('Pair',396,[0,.54])]:
    with wave.open('Assets/Minnow/Resources/BellBank/'+name+'.wav','wb') as w:
        w.setparams((1,2,24000,0,'NONE',''))
        data=array.array('h')
        for j in range(96000):
            s=0
            for at in start:
                t=j/24000-at
                if t<0: continue
                for i,(r,a) in enumerate([(1,1),(2,.51),(2.004,.26),(2.39,.35),(3,.34),(4.14,.32),(5.28,.18),(7.13,.13),(9.32,.09)]):
                    s+=a*math.sin(2*math.pi*root*r*t)*math.exp(-t*(1.1+i*.52))*min(1,t*500)
            data.append(round(26000*math.tanh(s*.53)*min(1,(96000-j)/4800)))
        w.writeframes(data.tobytes())
