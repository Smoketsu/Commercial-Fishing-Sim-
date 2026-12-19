"""Original mono Foley and cyclic machinery. Python 3, NumPy and SciPy.
Run anywhere. The small PCM masters are also the Unity assets."""
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io.wavfile import write

root = Path(__file__).resolve().parents[2]/'Assets/Minnow/Resources/DeckAudio'
root.mkdir(parents=True,exist_ok=True)
rng = np.random.default_rng(918)
rate = 24000
tau = 2*np.pi

def start(seconds):
    global t
    t=np.arange(round(seconds*rate))/rate

def sin(hz):
    return np.sin(tau*hz*t)

def band(lo,hi):
    # Prime the filter with the tail for a circular noise field.
    n=rng.normal(size=len(t))
    s=sosfilt(butter(2,[lo,hi],btype='bandpass',fs=rate,output='sos'),np.r_[n[-6000:],n])[-len(t):]
    return s/np.std(s)

def hit(delay,decay,attack=.002):
    u=np.maximum(t-delay,0)
    return (1-np.exp(-u/attack))*np.exp(-u/decay)

def save(label,x,loop=False):
    x=x-x.mean()
    if not loop:
        x*=np.minimum(1,(len(t)/rate-t)*60)
        x*=np.minimum(1,t*2000)
    x*=min(.86/np.max(abs(x)),.146/np.std(x))
    if loop: assert abs(x[0]-x[-1])<.14
    write(root/(label+'.wav'),rate,np.rint(x*32767).astype('<i2'))
    print(label,len(t),round(float(np.std(x)),3),round(x[0]-x[-1],3))

# Four cylinder, four stroke at 960 rpm. Uneven fires, block resonance,
# induction, valve lash and separate higher-pressure exhaust under load.
start(3)
phase=32*t+.023*sin(1)+.036*sin(2/3)+.008*sin(8)
cycle=phase%1
pulse=np.exp(-cycle*6)*(1+.16*np.sin(phase*tau/4)+.1*sin(16))
def mode(freq,loss):
    return np.sin(freq*tau*cycle)*np.exp(-loss*cycle)
block=mode(2.32,3)+.46*mode(4.3,4)+.24*mode(7.55,6)
save('Block',block*(1+.21*sin(8))+.18*sin(32)+.105*band(43,138)+pulse*(.32*band(180,705)+.16*band(1100,3800)),True)
save('Exhaust',mode(1.7,3.2)+.67*mode(3.15,3.8)+.16*band(50,240)+pulse*(.8*band(120,670)+.14*band(590,1900)),True)
start(3.5)
stroke=.52+.35*sin(4)+.105*sin(8)
save('Bilge',(.32*band(190,530)+.18*band(900,2700))*stroke+.32*sin(116)+.25*sin(232)*stroke+.22*band(42,147),True)
start(4)
save('Air',(.75*band(67,284)+.34*band(290,1100)+.15*band(1300,6400))*(.66+.19*sin(.25)+.11*sin(1.5)+.04*sin(4.25)),True)
start(3.75)
foam=band(320,1500)*.38+band(1300,5200)*.19+band(65,390)
save('Water',foam*(.71+.2*sin(4/3.75)+.14*sin(9/3.75)+.08*sin(20/3.75)),True)
start(2.5)
save('Spray',(band(410,2200)+band(2000,7600)*.78)*(.74+.1*sin(4)+.13*sin(9.6)),True)

for i in range(3):
    start(1.38)
    x=hit(.01,.26,.013)*band(59,350)
    x+=hit(.073,.32,.037)*(.52*band(315,1250)+.16*band(1100,5350))
    for _ in range(74):
        u=t-rng.uniform(.035,.73)
        f=rng.uniform(330,2510)
        x+=.33*np.sin(tau*f*u*(1+2*u))*hit(t[0]-u[0],.014)
    save('Slap'+str(i),x)
    start(.86)
    f=75+3*i
    x=hit(.01,.055)*(.7*band(49,470)+.4*band(503,2100)+sin(f))+.54*hit(.065,.041)*band(110,650)
    save('Fish'+str(i),x)
start(.95)
for name,rootHz,gap in [('Latch',273,.083),('Shift',94,.126),('Patch',152,.16)]:
    x=0
    for a,g in [(0,.64),(gap,1)]:
        x+=g*(hit(a,.014)*band(760,5700)+hit(a,.051)*(.8*sin(rootHz)+.53*sin(rootHz*2.7)+.33*band(200,680))+.23*hit(a,.16)*sin(127))
    save(name,x)
start(1.1)
x=hit(.01,.2,.023)*band(840,4500)
for _ in range(46):
    f=rng.uniform(900,4900)
    x+=hit(rng.uniform(.03,.58),rng.uniform(.004,.028))*(1.5*sin(f)+band(2100,6500))
save('Ice',x)
start(1.6)
bend=np.cumsum(149+35*sin(.8)+5*sin(9)+.75*band(25,200))/rate*tau
save('Fender',(np.sin(bend)+.41*np.sin(bend*2)+.08*band(590,1800))*(hit(.04,.12,.06)+.8*hit(.34,.19,.08))*(.61+.22*sin(22)))
start(1.85)
save('Winch',hit(.04,.53,.056)*(.37*band(110,680)+.25*sin(135)+.23*sin(418)+.45*band(700,2400)*np.maximum(0,sin(9))**4))
