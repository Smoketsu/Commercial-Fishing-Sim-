"""Original relay, pump warning, intake turbulence and coast-down, 24 kHz mono."""
import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter,sosfilt
from pathlib import Path
root=Path('Assets/Minnow/Resources/Engineering')
rand=np.random.default_rng(671)
for name,seconds in [('Contactor',.32),('BoardBuzz',.85),('Coast',1.36),('Choked',3),('Flush',1.08)]:
 t=np.arange(round(24000*seconds))/24000
 def tone(f):return np.sin(2*np.pi*f*t)
 def band(a,b):return sosfilt(butter(2,[a,b],fs=24000,btype='bandpass',output='sos'),rand.normal(size=len(t)))
 if name=='Contactor':
  s=sum((np.exp(-np.maximum(0,t-d)*k)*(t>=d))*(.5*tone(f)+band(520,5600)) for d,k,f in [(0,155,1230),(.039,67,414),(.055,28,174),(.058,25,1819),(.088,100,820)])
 if name=='BoardBuzz':s=((tone(119)+.55*tone(239)+.3*tone(482)+.25*tone(950))*.36+band(350,1650))*(.65+.35*tone(59))
 if name=='Coast':s=(tone(365-125*t)+.35*tone(721-243*t)+3*band(220,390))*(1-t/seconds)**1.3
 if name=='Choked':s=(band(61,250)+.43*band(380,820)+.13*tone(78))*(.58+.27*tone(11)+.14*tone(6))
 if name=='Flush':s=(band(190,1150)+.42*band(1000,5600))*np.exp(-2*t)
 s*=np.minimum(1,np.minimum(t,seconds-t)/(.002 if name=='Contactor' else .03))
 write(root/(name+'.wav'),24000,(s/np.max(abs(s))*27300).astype('<i2'))
