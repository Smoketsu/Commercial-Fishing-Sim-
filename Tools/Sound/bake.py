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

# A four-cylinder, four-stroke at 960 rpm before the throttle resampler.
# Both stems share a firing schedule. Each individual impulse rings past the
# next ignition rather than retriggering a periodic waveform from its head.
def diesel():
    start(6)
    fires=192
    gen=np.random.default_rng(3411)
    # Combustion imbalance, correlated governor wander and timing scatter.
    spacing=1+np.tile([.008,-.016,.013,-.005],fires//4)
    spacing+=np.convolve(gen.normal(0,.046,fires),np.ones(7)/7,'same')
    spacing+=gen.normal(0,.008,fires)
    at=np.cumsum(spacing)*len(t)/sum(spacing)
    block=np.zeros_like(t)
    pipe=np.zeros_like(t)
    knock=np.zeros_like(t)
    gas=np.zeros_like(t)
    u=np.arange(int(.22*rate))/rate
    def ring(freq,decay,attack):
        return (1-np.exp(-u/attack))*np.exp(-u/decay)*np.sin(tau*freq*u)
    for k,pos in enumerate(at):
        i=(int(round(pos))+np.arange(len(u)))%len(t)
        strength=[1.12,.95,1.04,.87][k%4]*gen.uniform(.86,1.14)
        detune=gen.normal(1,.031)
        block[i]+=strength*(ring(52*detune,.018,.002)+.55*ring(118*detune,.008,.001)
                   +.23*ring(227*detune,.004,.00042)+.13*ring(446*detune,.003,.0003))
        knock[i]+=strength*(np.exp(-u/.004)+.43*np.exp(-abs(u-.017)/.0015))
        # Longer, less regular gas pulse from the wet exhaust at the transom.
        j=(i+int(rate*gen.uniform(.023,.027)))%len(t)
        pipe[j]+=strength*(ring(37*detune,.024,.002)+.3*ring(79*detune,.013,.0013))
        gas[j]+=strength*np.exp(-u/.009)
    b=block+.242*band(36,78)+.096*band(85,162)
    b+=knock*(.42*band(178,690)+.137*band(730,2130)+.092*band(2500,5700))
    p=pipe+.31*band(32,74)+gas*(.51*band(88,490)+.07*band(490,1800))
    for name,x in [('Block',b),('Exhaust',p)]:
        x=np.tanh(x*1.37)
        hp=butter(2,27,btype='highpass',fs=rate,output='sos')
        x=sosfilt(hp,np.r_[x[-rate:],x])[-len(t):]
        save(name,np.roll(x,-rate//2),True)

def hull(name,seed,bow):
    gen=np.random.default_rng(seed)
    start(1.58 if bow else 1.38)
    # Short leading sheet, flex of the plating, second fold and an uneven
    # aerated return. The low transient survives the cabin low-pass filter.
    k=gen.uniform(.88,1.12)
    d=gen.uniform(.06,.145)
    onset=hit(.008,.087*k,.0035)
    fold=hit(d,.141*k,.019)
    body=hit(.008,.062*k,.002)
    x=(1.0 if bow else .65)*body*(sin(93*k)+.57*sin(188*k))
    x+=(.95*onset+.53*fold)*band(58,325)
    x+=(.42*onset+.37*fold)*band(330,1540)
    x+=(.48*onset+(.28 if bow else .21)*fold)*band(1300,6600)
    x+=hit(.038,.32*k,.034)*(.28*band(120,780)+.17*band(730,4000))
    for _ in range(156 if bow else 98):
        start_time=.025+gen.exponential(.21)
        u=np.maximum(0,t-start_time)
        hz=gen.uniform(420,3800)
        x+=gen.uniform(.10,.29)*np.sin(tau*hz*u*(1+2.8*u))*hit(start_time,gen.uniform(.004,.018),.0007)
    save(name,np.tanh(x*1.18))

# Preserve the other original bakes byte-for-byte, including the fish and gear.
original=rng
rng=np.random.default_rng(9182)
diesel()
for i in range(3):hull('Slap'+str(i),811+i,False)
for i in range(2):hull('Bow'+str(i),520+i,True)
rng=original
rng.standard_normal(6*3*rate)  # original engine's six noise bands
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
    rng.standard_normal(3*round(1.38*rate))  # original slap's three noise bands
    rng.random(2*74)  # original bubbles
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

# Squall 0.9.8. Separate resonant surfaces and an exposed rigging howl.
# Wind swells push the centres of *noise bands*, with no steady oscillator.
from scipy.signal import fftconvolve
rng=np.random.default_rng(8461)

def unit(x):
    return x/np.std(x)

def weather_loop(label,x):
    # Wrap a half-second of extra material across the joint at equal power.
    n=rate//2
    u=np.linspace(0,np.pi/2,n)
    y=x[:-n].copy()
    y[:n]=x[-n:]*np.cos(u)+x[:n]*np.sin(u)
    save(label, .63*np.tanh(y/4),True)

def moan(hz,width):
    p=tau*np.cumsum(hz)/rate
    def slow():
        return sosfilt(butter(2,width,fs=rate,output='sos'),rng.normal(size=len(t)))
    return unit(np.sin(p)*slow()+np.cos(p)*slow())

start(11.83)
gust=np.interp(t,[0,1.2,2.4,3.7,4.6,5.3,6.6,7.6,9.1,10.3,11.83],
                  [.58,.89,.23,.71,.53,.93,.44,.21,.99,.79,.51])
wander=sosfilt(butter(2,2.8,fs=rate,output='sos'),rng.normal(size=len(t)))
gust+=.043*unit(wander)
windbody=.51*band(53,235)+.37*band(250,936)+.13*band(950,3800)
wire=moan(240+190*gust,17)+.44*moan(535+242*gust,33)
windbody+=.57*gust*wire+.44*moan(119+94*gust,12)
weather_loop("Rigging",windbody*(.32+1.11*gust))

# Different impact populations excite the wet pane and the bays of the roof.
# Dozens of small drops in between the large, spatially distinct knocks.
def rain(glass):
    start(7.61 if glass else 6.93)
    out=np.zeros_like(t)
    shower=1+.12*sin(.39)+.08*sin(1.13)+.07*sin(2.31)
    for i in range(14):
        n=int(t[-1]*(31 if glass else 53))
        hits=np.zeros_like(t)
        loc=rng.integers(len(t),size=n)
        np.add.at(hits,loc,(.12+.96*rng.random(n)**3)*shower[loc])
        u=t[:int(.125*rate)]
        impulse=np.zeros_like(u)
        for freq,life,gain in ([(725,.008,.7),(1430,.005,.55),(2900,.003,.46)] if glass else
                                [(207,.021,.53),(437,.016,.69),(836,.010,.4),(1660,.005,.26)]):
            impulse+=gain*np.exp(-u/(life*rng.uniform(.6,1.27)))*np.sin(tau*freq*rng.uniform(.72,1.32)*u)
        impulse+=rng.normal(size=len(u))*np.exp(-u/(.0019 if glass else .001))*.69
        out+=fftconvolve(hits,impulse)[:len(t)]
    wash=.39*band(1150,5900)+.32*band(330,1270) if glass else .26*band(480,3380)+.16*band(135,735)
    weather_loop("PaneRain" if glass else "RoofRain",unit(out)+wash*shower)
rain(False)
rain(True)

# One synchronized half-travel. Gear take-up, wet contact under load, then
# rubber rolling over and linkage settling. The return has its own timbre.
for back in (False,True):
    start(.718)
    v=np.sin(np.pi*t/.718)**.84
    motor=moan(112+48*v,5)+.36*moan(238+87*v,9)
    ripple=unit(sosfilt(butter(2,24,fs=rate,output='sos'),rng.normal(size=len(t))))
    blade=(.57*band(280,950)+.34*band(790,2560)+.12*band(2100,6250))*(1+.13*ripple)
    skim=moan((628 if back else 526)-201*v+6*ripple,22)
    flex=hit(.012,.046)+.78*hit(.639,.027)
    joint=hit(.008,.027)+.62*hit(.665,.014)
    x=(.43*motor+blade)*v+(.12*v+.64*flex)*skim+joint*(1.43*sin(167)+.75*band(170,1300))
    save('BladeBack' if back else 'BladeOut',x)
