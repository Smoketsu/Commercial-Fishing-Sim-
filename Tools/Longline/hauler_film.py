"""Deckside listening test. Run in the project root after --hauler."""
from film import *
from pathlib import Path
data=np.loadtxt('hauler.csv',delimiter=',',skiprows=1)
cuts=[data[data[:,0]==k] for k in range(3)]
starts=[0,5,10];length=19
def row(t):
 k=int(t>=5)+int(t>=10)
 s=t-starts[k]
 n=(s+(.08 if k<2 else 0))*50;i=int(n)
 return k,s,mix(cuts[k][i],cuts[k][i+1],n-i)
def cue(k,s):
 if s<2.6:return "Read the line","Watch the rope, then listen to the drive."
 if k==0:return "Cod","Quick pulls flick the line across the roller."
 if k==1:return "Halibut","The motor drops in pitch under a longer pull."
 if s<4.16:return "Snag   /   Brake set","The wheel stops. The line stays loaded."
 if s<5.74:return "Deck   /   Pay out","Ease the strain while the helm turns."
 if s<8.5:return "Helm   /   Align","Hold the brake and watch the angle drop."
 return "Clear   /   Haul","The wheel is moving again."
def draw(sec):
 for _,_,arr in types.values():arr.clear()
 k,t,r=row(sec);v,feed,load,dial,side,kick,pressure=r[3],r[4],r[6],r[7],r[8],r[9],r[19]
 tm=sec
 obj('water',[0,-1.2,0],[1,1,1],'sea')
 for j in range(46):
  ang=j*.098+.5
  obj('rock',(37*cos(ang),-5,38*sin(ang)),(15,9+4*sin(ang*4)+sin(j*5),11),'95B0BB')
 kit('Hull');kit('Rack');kit('Lead')
 # Reinforced cheeks, hydraulic hoses and drum witness mark.
 center=A([-2.69,1.22,5.22])
 kit('Wheel',center,rz(v*5.208))
 for z in [4.941,5.498]:
  for x in [-2.86,-2.54]:
   for y in [1.06,1.29]:
    rod([x,y,z-.024],[x,y,z+.024],.021,steel)
  rod([-2.69,1.22,z-.035],[-2.69,1.22,z+.035],.094,'253940')
  rod([-2.69,1.22,z-.043],[-2.69,1.22,z+.043],.066,steel)
  a=v*5.208;rod([-2.69,1.22,z-.047],[-2.69+.058*cos(a),1.22+.058*sin(a),z-.047],.01,brass)
 for j in range(2):
  last=None
  for u in np.linspace(0,1,15):
   q=A([-2.48+.53*u,1.11-.65*u,4.925-.09*j+.02*u])
   if last is not None:rod(last,q,.024,dark)
   last=q
 for j in [-1,1]:
  rod([-3.53,1.3,5.22+.175*j],[-3.53,1.46,5.22+.175*j],.021,dark)
 # Rope bearing shifts fore and aft as force reverses.
 G=A([-3.53,1.339,5.22+.117*side])
 T=center+Y*.224
 D=A([-2.21,1.021,4.716])
 box(D-Y*.073,[.34,.132,.34],blue)
 for b in np.arange(18)*pi/9:
  rod(D+X*.123*sin(b)+Z*.123*cos(b),D+X*.123*sin(b+pi/9)+Z*.123*cos(b+pi/9),.019,rope)
 def position(u):
  if u<0:return G+A([u*.14,u*1.8,u*.07])
  if u>1:
   if u<1.34:
    a=(u-1)*pi/.68
    return center+.221*(sin(a)*X+cos(a)*Y)
   return mix(center+X*.221,D,(u-1.34)/.66)-Y*.052*sin((u-1.34)*pi/.66)
  return mix(G,T,u)-Y*(4*u*(1-u)*r[13])+Z*(.038*sin(u*pi)*side)
 for j in range(-19,36):
  p=position(j/18);q=position((j+1)/18)
  rod(p,q,.022,'FFCF67')
 for j in range(13):
  u=((v/.84+j*.245)%3.185)-1.18
  if u<1.95:
   rod(position(u),position(u+.043),.0235,'693820')
   rod(position(u+.044),position(u+.055),.0238,'F0DDAC')
 # Local instrument, raised bezel and glass. Normal points to deckhand.
 face=A([-1.86,1.265,5.67])
 forward=unit(A([.54,.44,-1]));hor=unit(np.cross(Y,forward));up=np.cross(forward,hor)
 def pos(x,y,z):return face+x*hor+y*up+z*forward
 rod(face-Y*.35-forward*.085,face-forward*.085,.032,steel)
 rod(pos(0,0,-.09),pos(0,0,-.026),.055,dark)
 for radius,z,c in [(.151,-.015,dark),(.14,.001,steel),(.129,.007,'0C262B'),(.119,.009,'E2E3C3')]:
  rod(pos(0,0,z-.021),pos(0,0,z),radius,c)
 for j in range(27):
  u=(j/26-.5)*4.24
  def point(d):return pos(sin(u)*d,cos(u)*d,.011)
  rod(point(.084 if j%2==0 else .099),point(.112),.0037 if j%2==0 else .0025,'AF3B1D' if j>20 else dark)
 angle=(dial-.5)*4.24
 rod(pos(0,0,.018),pos(sin(angle)*.103,cos(angle)*.103,.018),.006,'C53716')
 rod(pos(0,0,.012),pos(0,0,.031),.018,dark)
 for j in range(4):
  u=j*pi/2+.78;rod(pos(.136*cos(u),.136*sin(u),0),pos(.136*cos(u),.136*sin(u),.011),.006,'DAD2BE')
 for j in range(6):
  pt=[-1.69,.96,4.51+j*.108];kit('Hook',pt)
 handle=A([-1.585,1.312+.02*pressure,4.69+.086*np.sign(feed)+.013*kick])
 rod([-1.58,1.05,4.69],handle,.022,steel);ball(handle,[.083,.082,.083],grip)
 glove([-.83,1.08,4.34],handle+X*.043-Y*.032,-X+.18*Z,.93)
 eye=A([-1.246,1.817+.017*sin(tm*2.17),4.035+.024*cos(tm*1.6)])
 target=A([-2.38,1.24,5.18])
 im=render(sec,eye,target,(.62,.77,.8),3.9,49)
 d=ImageDraw.Draw(im,'RGBA')
 def txt(x,y,txt,sz=17,bold=False,c='#FAF4E4',anchor='lm'):
  d.text((x,y),txt,font=font(sz,bold),fill=c,anchor=anchor,stroke_width=1,stroke_fill='#0B2430')
 for y in range(90):
  d.line((0,y,W,y),fill=(5,19,26,int(200*(1-y/90)**1.5)))
 for y in range(162):
  d.line((0,H-1-y,W,H-1-y),fill=(5,19,26,int(233*(1-y/162)**.68)))
 amber='#FFC074';cyan='#8CE4D4'
 txt(32,32,'NEEDLE SOUND    /    HAULER    1.6',16,True,amber)
 txt(W-32,32,'OFFLINE  3D  PREVIEW',15,True,anchor='rm')
 title,sub=cue(k,t)
 txt(34,520,'PULL   0'+str(k+1)+'    /    DECKHAND',15,True,amber)
 txt(32,557,title,32,True)
 txt(34,603,sub,20)
 # A moving, measured pressure history. Never reconstruct species from a label.
 x0=794;end=1115;y0=589
 d.rounded_rectangle((x0-14,505,end+14,622),radius=12,fill=(5,24,31,200))
 txt(x0,525,'LINE LOAD',15,True,cyan)
 txt(end,525,f'{load*.001:.2f} kN',18,True,anchor='rm')
 for q in range(3):
  y=y0-q*22
  d.line((x0,y,end,y),fill=(117,172,175,93))
 idx=round((t+(.08 if k<2 else 0))*50)
 values=cuts[k][max(0,idx-149):idx+1,7]
 pts=[(end-(len(values)-j-1)*2.14,y0-m*49) for j,m in enumerate(values)]
 if len(pts)>1:d.line(pts,fill=amber,width=3)
 txt(x0,605,'FEED   '+f'{feed:+.2f} m/s',14,True)
 txt(end,605,('SIDE   '+f'{r[15]:.0%}') if k==2 else 'S1',14,True,anchor='rm')
 return im
@lru_cache(None)
def font(sz,bold):
 return ImageFont.truetype('/usr/share/fonts/truetype/artifacts/inter/Inter_'+('700Bold' if bold else '400Regular')+'.ttf',sz)
if __name__=='__main__' and 'test' in sys.argv:
 for j,t in enumerate([1.4,4,7.8,13,17]):draw(t).save('deck%d.jpg'%j,quality=95)
def bed():
 rate=24000
 sound=np.zeros((length*rate,2))
 path=Path('Assets/Minnow/Resources/DeckAudio')
 def voice(label,left,right,amp,hz,pan=0,fade=.065):
  sr,y=wavfile.read(path/(label+'.wav'));y=y.astype(float)/32768
  if y.ndim>1:y=np.mean(y,1)
  y=y/(np.std(y)+1e-7)
  n=round(left*rate);m=round(right*rate);idx=np.arange(m-n)
  z=np.interp((np.cumsum(np.broadcast_to(hz,idx.shape))*sr/rate)%len(y),np.arange(len(y)),y)
  z*=amp*np.clip(np.minimum(idx,m-n-idx)/(rate*fade),0,1)
  sound[n:m]+=z[:,None]*np.sqrt([1-pan,1+pan])
 voice('Water',0,length,.037,1,.46,.35)
 voice('Exhaust',0,length,.027,.79,-.39,.35)
 for k,start in enumerate(starts):
  stop=[5,10,19][k];a=np.arange((stop-start)*rate)*50/rate+(4 if k<2 else 0)
  def channel(n):return np.interp(a,np.arange(len(cuts[k])),cuts[k][:,n])
  voice('Winch',start,stop,channel(10)*.33,channel(11),.17)
  voice('Rigging',start,stop,channel(12)*.24,.72+channel(19)*.22,-.08)
  if k<2:
   for j in range(8,215):
    kicks=cuts[k][:,9]
    if kicks[j]>.38 and kicks[j-1]<=.38:voice('Shift',start+j*.02, start+j*.02+.24,.037,.92,.24,.028)
 voice('Block',10.42,11.23,.113,.87,.2,.022)
 for t in [14.16,15.74,18.5]:voice('Latch',t,t+.4,.073,1,.26,.022)
 wavfile.write('rail.wav',rate,(np.tanh(sound*1.39)*31000).astype('int16'))
if __name__=='__main__' and 'test' not in sys.argv:
 bed()
 out=sp.Popen(f'ffmpeg -loglevel error -y -f rawvideo -s {W}x{H} -pix_fmt rgb24 -r 25 -i - -i rail.wav -c:v libx264 -preset veryfast -crf 17 -threads 3 -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart Needle-Sound-Hauler.mp4'.split(),stdin=sp.PIPE)
 for i in range(25*length):
  out.stdin.write(draw(i/25).tobytes())
  if not i%50:print(i,flush=True)
 out.stdin.close();assert out.wait()==0
