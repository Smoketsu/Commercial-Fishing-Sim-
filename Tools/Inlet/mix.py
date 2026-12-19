from scipy import signal
from scipy.io import wavfile
import numpy as np
import os
village=bool(os.getenv('VILLAGE'))
coast=os.getenv('VILLAGE')=='coast'
R=44100
rng=np.random.default_rng(72)
sound=np.zeros((76*R,2))
def add(start,x,pan=0):
 k=int(start*R);n=min(len(x),len(sound)-k)
 sound[k:k+n]+=x[:n,None]*np.sqrt(np.array([1-pan,1+pan]))
def noise(n,lo,hi):
 a=signal.sosfilt(signal.butter(3,[lo,hi],'bandpass',fs=R,output='sos'),rng.normal(size=n))
 return a/a.std()
def clock(d):return np.arange(int(d*R))/R
def phase(f):return np.cumsum(f)*np.pi*2/R
t=clock(76)
for s in (-1,1):
 wave=np.interp(t,[0,6,12,15,22,30,31,38,43,54,60,61,69,71,76],[.5,.5,.5,.36,.46,.44,.9,.8,.45,.7,.56,.44,.44,.61,.6])
 wind=.6+.18*np.sin(1.49*t+s)+.1*np.cos(4.6*t+s)
 add(0,(.043*noise(len(t),90,454)+.028*wind*noise(len(t),520,2600)+.009*noise(len(t),3200,8100))*wave,s*.95)
f=np.interp(t,[0,12,13,18,29,30,31,59,60,61,68,70,76],[16,16,20,27,39,22,17,19,25,34,29,17,16])
if village:f=17+.82*np.sin(.5*t)
if coast:f=np.interp(t,[0,14.6,15.1,22.7,23.2,28],[17,17,30,26,17,17])
ph=phase(f+.065*np.sin(t*4.5)+.11*np.cos(t*21))
power=np.interp(t,[0,6,12.8,13,22,29.8,30,59.8,60,69,70,76],[.31,.23,.21,.76,.91,.89,.05,.04,.88,.63,.29,.25])
if village:power=np.interp(t,[0,8,13,26,32,36,38,44,50],[.08,.16,.06,.11,.34,.37,.12,.34,.31])
if coast:power=np.interp(t,[0,8,10,14.6,15,22.8,23.2,28],[.06,.12,.31,.28,.94,.82,.29,.23])
add(0,power*(.076*np.sin(ph*2)+.059*np.cos(ph*3)+.046*np.sin(ph*4)+.03*np.sin(ph*7)+.024*noise(len(t),95,260)*(1+.57*np.cos(ph*3))))
for k in [1.8,4.9,9.76,11.5,15.5,38.5,39.2,41.5,71.3,74.7]:
 u=clock(.79)
 pitch=rng.uniform(700,920)*(1+.21*np.sin(4.1*u)-.41*u+.035*np.sin(48*u))
 a=phase(pitch)
 add(k,.048*np.sin(np.pi*u/.79)**1.7*(np.sin(a)+.39*np.sin(2*a)+.16*np.sin(3*a))*rng.uniform(.43,1),rng.uniform(-.91,.88))
for k in [] if village else [2.2,6.8,8.2,8.38,10.2,12.45,72.1,73.8]:
 u=clock(.28);add(k,(.11*noise(len(u),135,510)+.14*np.sin(u*832)+.064*np.cos(u*2514))*np.exp(-22*u),-.53)
for k,d,m in [] if village else [(33.4,1.5,.05),(34.4,.91,.043),(45.46,.56,.071),(46.72,.55,.049),(51.08,.57,.066),(52.34,.5,.064),(55.03,2.5,.11)]:
 u=clock(d);add(k,noise(len(u),320,2760)*np.minimum(1,u*15)*(1-u/d)**1.44*m,rng.uniform(-.57,.6))
if coast:
 for k in (10.4,12.1,14.2,23.1,24.7,26.2):
  u=clock(1.4)
  add(k,.026*noise(len(u),120,1810)*np.sin(np.pi*u/1.4)**2,rng.uniform(-.84,.84))
 sound=sound[:28*R];t=t[:28*R]
elif village:
 # Primary and secondary impacts. A rolling sound at the receiving end and rope across the bitt.
 for k in (15.11,18.09,18.155,21.94,24.5,24.59):
  u=clock(.39)
  gain=.063 if k in (18.09,24.5) else .023
  add(k,gain*(noise(len(u),115,1010)+1.25*np.sin(u*851)+.62*np.sin(u*2164))*np.exp(-18*u),-.23 if k<16 or k>24 else .31)
 for k in (15.13,24.38):
  u=clock(.54)
  add(k,.042*noise(len(u),180,680)*np.sin(np.pi*u/.54)**2*(.7+.3*np.sin(82*u)),-.3)
 for k in (26.28,28.19,30.14):
  u=clock(1.22)
  add(k,.042*(noise(len(u),520,2340)+.68*noise(len(u),189,274))*np.sin(np.pi*u/1.22)**2*(.6+.35*np.sin(109*u)),-.19)
 for k in [2.1,5.8,10.72,32.5,36.31,42.3,47.17]:
  u=clock(1.6)
  add(k,.034*noise(len(u),185,2780)*np.sin(np.pi*u/1.6)**2,rng.uniform(-.92,.92))
 sound=sound[:50*R]
 t=t[:50*R]
sound*=np.minimum(1,np.minimum(t*2,(len(t)/R-t)*1.28))[:,None]
wavfile.write('gull.wav',R,(np.tanh(sound*2.1)*32200).astype('int16'))
