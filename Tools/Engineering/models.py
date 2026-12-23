"""Build the Unity and preview mesh packs. Metres, right handed, painted face at +Z.
Run from repository root with numpy, Pillow, scipy and Barlow Condensed Bold installed."""
from pathlib import Path
from math import pi,cos,sin,radians
from collections import defaultdict
import struct, io, os
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter
root=Path('Assets/Minnow/Resources/Engineering')
rng=np.random.default_rng(345)
font=ImageFont.truetype(os.environ.get('BARLOW','/usr/share/fonts/truetype/artifacts/barlow-condensed/BarlowCondensed_700Bold.ttf'),68)
ink='142327'; frame='33494a'; green='317775'; grey='96a5a1'; white='f2e9cb'; dark='0e181b'; metal='c0c7bf'; gold='e8aa42'; red='c33928'; blue='518aaa'; rubber='202829'; mint='60f8b5'; alert='ff5435'; amber='ffca50'
def rgb(c):return np.array(list(bytes.fromhex(c)))
def begin(name):
 global atlas,tiles,mesh,group,centers
 atlas=Image.new('RGB',(2048,2048));tiles={};mesh=defaultdict(list);centers={};part(name)
def part(name,p=(0,0,0)):
 global group
 group=name;centers[name]=np.array(p)
def tile(c,word='',fg=white):
 k=c,word,fg
 if k not in tiles:
  idx=len(tiles);assert idx<128
  x=idx%8*256;y=idx//8*128
  noise=rng.normal(size=(128,256)); wear=gaussian_filter(noise,2.5)*8+noise*.51
  col=rgb(c)*(1+noise[:,:,None]*.048+gaussian_filter(noise,6)[:,:,None]*.8)
  if c not in (mint,amber,alert):
   col[wear>2.8]=rgb('85442b');col[wear>3.5]=rgb('d2baa0')
   col[:3]*=.63;col[-4:]*=.69;col[:,0:4]*=.65;col[:,-4:]*=.71
  patch=Image.fromarray(np.uint8(col.clip(0,255)))
  if word:
   glyph=Image.new('L',(1900,112));d=ImageDraw.Draw(glyph);d.text((2,2),word,255,font,anchor='lt')
   glyph=glyph.crop(glyph.getbbox()).resize((224,92),Image.Resampling.LANCZOS)
   patch.paste(tuple(rgb(fg).tolist()),(16,18,240,110),glyph)
  atlas.paste(patch,(x,y));tiles[k]=np.array([(x+4,y+124),(x+252,y+124),(x+252,y+4),(x+4,y+4)])/2048
 return tiles[k]
def face(points,c,label='',fg=white):
 uv=tile(c,label,fg)
 a=np.array(points)-centers[group]
 n=np.cross(a[1]-a[0],a[2]-a[0]);n/=np.linalg.norm(n)
 for i in ([0,1,2] if len(a)==3 else [0,1,2,0,2,3]):mesh[group].append((*a[i],*n,*uv[i]))
def box(x,y,z,w,h,d,c,ang=0):
 a=radians(ang);u=np.array([cos(a),sin(a),0])*w/2;v=np.array([-sin(a),cos(a),0])*h/2;k=np.array([0,0,d/2])
 p=np.array([x,y,z])
 for U,V,W in ((u,v,k),(k,u,v),(v,k,u)):
  for s in (-1,1):
   t=p+s*W; b=U*s;face([t-b-V,t+b-V,t+b+V,t-b+V],c)
def label(x,y,z,w,h,word,c=ink,fg=white):
 face([(x-w/2,y-h/2,z),(x+w/2,y-h/2,z),(x+w/2,y+h/2,z),(x-w/2,y+h/2,z)],c,word,fg)
def pipe(a,b,r,c,n=14):
 a=np.array(a,dtype=float);b=np.array(b,dtype=float);d=b-a;d/=np.linalg.norm(d)
 u=np.cross(d,[0,0,1] if abs(d[2])<.93 else [0,1,0]);u/=np.linalg.norm(u);v=np.cross(d,u)
 def at(i):return r*(cos(2*pi*i/n)*u+sin(2*pi*i/n)*v)
 for i in range(n):
  q=at(i);t=at(i+1)
  face([a+q,a+t,b+t,b+q],c);face([b,b+q,b+t],c);face([a,a+t,a+q],c)
def disc(x,y,z,r,d,c,n=24):pipe((x,y,z-d),(x,y,z),r,c,n)
def bolt(x,y,z,r=.011):
 disc(x,y,z,r*1.25,.006,rubber,10);disc(x,y,z+.005,r,.006,metal,6);box(x,y,z+.006,r*1.38,r*.19,.001,ink,37)
def case(w,h,c):
 box(0,0,-.111,w+.01,h+.01,.18,frame);box(0,0,-.024,w,h,.042,dark);box(0,0,-.008,w-.014,h-.016,.016,c)
 for s in (-1,1):
  for y in np.linspace(-h/2+.025,h/2-.025,5):bolt(s*(w/2-.025),y,.004,.008)
  pipe((s*w*.38,-h/2-.42,-.115),(s*w*.38,h/2-.03,-.115),.033,metal)
  for j in range(3):
   x=s*(.09+j*.078)
   pipe((x,-h/2-.45,-.1),(x,-h/2,-.1),.021,rubber)
   for k in range(3):pipe((x,-h/2-.025*(k+1),-.1),(x,-h/2-.025*k,-.1),.03,[ink,metal,gold][k],8)
def gauge(x,y,r,cap,scale):
 base=group
 for i,(size,color) in enumerate([(1,dark),(.95,metal),(.89,ink),(.82,white)]):disc(x,y,.012+.006*i,r*size,.008,color,48)
 for j in range(31):
  a=120-j*8; ang=radians(a);l=r*(.14 if j%5==0 else .075)
  box(x-r*.70*sin(ang),y+r*.70*cos(ang),.033,r*.021,l,.002,red if j>=24 else ink,a)
 label(x,y-r*.32,.035,r*1.01,.223*r,cap,white,ink)
 for j,s in enumerate(scale):
  a=radians(120-240*j/(len(scale)-1));label(x-r*.51*sin(a),y+r*.51*cos(a),.035,.083*r*len(s)+.048*r,r*.155,s,white,ink)
 part(cap,(x,y,.04));box(x,y+r*.27,.041,r*.039,r*1.01,.004,red);disc(x,y,.049,r*.089,.009,ink,12);part(base)
def lamp(x,y,name,col=mint,r=.023):
 b=group;disc(x,y,.013,r*1.32,.014,ink);disc(x,y,.02,r,.009,rubber)
 part(name,(x,y,.021));disc(x,y,.027,r,.007,col,16);disc(x-.25*r,y+.27*r,.028,.29*r,.002,white,10);part(b)
def control(x,y,text,col=gold,r=.033):
 disc(x,y,.017,r*1.4,.016,metal,16);disc(x,y,.031,r*1.22,.015,dark)
 disc(x,y,.06,r,.032,col);disc(x,y,.062,r*.85,.003,col)
 label(x,y-.071,.004,min(.177,.023*len(text)+.024),.036,text)
def end(file):
 with (root/(file+'.bytes')).open('wb') as f:
  mem=io.BytesIO();atlas.save(mem,'PNG');raw=mem.getvalue()
  f.write(struct.pack('<ii',len(raw),len(mesh)));f.write(raw)
  for name,m in mesh.items():
   f.write(name.encode().ljust(24,b'\0'));f.write(struct.pack('<3fi',*centers[name],len(m)));f.write(np.asarray(m,'<f4').tobytes())
 print(file,len(mesh),sum(map(len,mesh.values()))//3)
begin('Board');case(1.32,1.08,green)
box(0,.455,.005,1.19,.105,.014,ink);label(-.182,.457,.015,.755,.073,'BLUE HERON   /   AUXILIARY');label(.419,.457,.015,.308,.069,'MSB  06',gold,ink)
gauge(-.394,.193,.191,'DEMAND','02468');gauge(0,.193,.191,'BUS LOAD','0123456');gauge(.394,.193,.191,'BILGE',['0','25','50','75','100'])
for i,(title,n) in enumerate(zip(['WINCH','SORT','CUT','ICE','PUMP'],[2,1,2,1,2])):
 x=(i-2)*.23
 box(x,-.16,.014,.213,.236,.028,frame);label(x,-.079,.031,.184,.045,title+'  '+str(n))
 box(x,-.187,.035,.115,.138,.019,dark)
 for s in (-1,1):box(x+s*.058,-.185,.052,.016,.148,.042,metal)
 lamp(x-.083,-.154,'run'+str(i),mint,.014)
 part('lever'+str(i),(x,-.186,.043))
 box(x,-.186,.063,.088,.068,.038,rubber);box(x,-.186,.085,.086,.012,.006,white)
 part('flag'+str(i),(x,-.18,.1));label(x,-.18,.1,.104,.044,'TRIP',red)
 part('Board')
for x,word,c in zip([-.5,-.3,-.1,.1,.3,.5],['PREVIEW','PRIORITY','PUMP','RESET','ISOLATE','STOP'],[grey,gold,blue,white,gold,red]):control(x,-.372,word,c)
lamp(-.5,-.296,'ready',mint,.013);lamp(-.3,-.296,'priority',amber,.013);lamp(-.1,-.296,'request',amber,.013);lamp(.1,-.296,'buzz',alert,.013)
for x in (-.606,.606):
 for y in (-.33,.27):
  pipe((x,y-.062,.012),(x,y+.062,.012),.017,metal)
  pipe((x,y-.02,.012),(x,y+.02,.012),.02,frame)
end('Board')
begin('Service')
box(0,0,-.021,.95,.402,.026,dark);box(0,0,-.007,.93,.39,.014,frame)
for x in [-.445,.445]:
 for y in [-.171,.171]:bolt(x,y,0)
gauge(-.286,.005,.153,'HEAT',['0','25','50','75','100']);gauge(.288,.005,.153,'WATER',['0','25','50','75','100'])
disc(0,.026,.013,.133,.014,metal,32);disc(0,.026,.016,.119,.008,gold,32);disc(0,.026,.02,.11,.006,ink,32)
for j in range(-5,6):
 d=(.104**2-(j*.018)**2)**.5
 box(j*.018,.026,.022,.005,2*d,.003,grey);box(0,.026+j*.018,.022,2*d,.005,.003,grey)
part('flow',(0,.026,.026))
for i in range(3):
 a=2*pi*i/3;box(.052*cos(a),.026+.052*sin(a),.027,.086,.018,.006,blue,i*120)
# Three strands of weed, each its own part so it can be pulled out alone. leaf: the generator of their stalks, apart from
# rng, so the paint of the packs made after this one stays the same.
leaf=np.random.default_rng(7)
for i in range(39):
 a=rng.uniform(0,2*pi);l=rng.uniform(.015,.081);k=i%3
 part('weed'+str(k),(0,.026,.03))
 box(l*cos(a),.026+l*sin(a),.031+.00022*i,.066,.014,.003,['657124','8e6f22','c39936','425328'][i%4],i*23)
for k in range(3):
 # turn: the way this strand lies over the grid. side: how far it lies from the middle. x runs along it.
 part('weed'+str(k));turn=pi*(k/3+.12);side=(k-1)*.034
 for n in range(4):
  phase=leaf.uniform(0,6);c=['657124','425328','8e6f22','657124'][n];last=None
  for x in np.linspace(-.112,.112,13):
   y=side+(n-1.5)*.009+.011*sin(40*x+phase);z=.04+.004*n+.009*k+.006*cos(31*x+phase)
   q=(x*cos(turn)-y*sin(turn),.026+x*sin(turn)+y*cos(turn),z)
   if last:pipe(last,q,.0052-.0007*n,c,6)
   last=q
# The hook turns about the middle of the strainer and points up at rest.
part('hook',(0,.026,.05))
pipe((0,.004,.072),(0,.118,.072),.006,metal,10);pipe((0,.118,.072),(0,.128,.05),.006,metal,10);pipe((0,.128,.05),(0,.108,.04),.0055,metal,10)
pipe((0,.026,.066),(0,.026,.15),.008,metal,10);pipe((-.045,.026,.15),(.045,.026,.15),.012,red,12)
part('Service');label(0,-.141,.005,.222,.042,'SEA STRAINER')
for x,title,key in [(-.315,'TEMP','hot'),(.202,'PORT','port'),(.294,'PUMP','pump'),(.386,'STBD','star')]:
 lamp(x,-.148,key,mint if key=='pump' else amber,.014);label(x,-.18,.005,.072,.019,title)
end('Service')
begin('Line');case(1.31,.89,grey)
label(-.12,.359,.004,.852,.087,'02   /   CUTTING LINE')
lamp(.409,.36,'cutlive',mint,.026);lamp(.524,.36,'stopped',alert,.026)
for j in range(14):
 x=-.548+j*.084
 pipe((x,-.104,.038),(x,.24,.038),.039,metal)
for y in [-.124,.255]:box(0,y,.056,1.18,.04,.083,ink)
for x in [-.47,.47]:bolt(x,.255,.109);bolt(x,-.124,.109)
part('tray',(-.37,.07,.1))
box(-.37,.07,.102,.352,.281,.041,blue)
for y in [-.058,.197]:box(-.37,y,.133,.357,.025,.056,green)
for j in range(4):
 y=-.017+.056*j
 for k in range(12):
  x=-.493+.021*k;d=.008+.017*sin(k*pi/12)
  box(x,y,.138,.023,d*1.7,d*1.6,metal);box(x,y+.6*d,.149,.023,d*.58,d*.68,frame)
 disc(-.279,y,.163,.007,.003,dark,8)
part('Line')
for x in [-.1,.106]:box(x,.064,.16,.037,.381,.04,gold)
part('knife',(0,.08,.178));box(0,.08,.179,.168,.252,.018,metal);box(0,.08,.191,.038,.254,.009,white)
part('Line');box(0,.242,.203,.31,.098,.058,green);label(0,.242,.235,.242,.05,'GUARD',gold,ink)
for j in range(6):pipe((-.093,.21-j*.05,.21),(.1,.21-j*.05,.21),.006,frame,8)
for x,n,c in zip([-.5,-.3,-.1,.1,.3,.5],['DIVERT','HOLD','CLEAR','CHECK','START','STOP'],[gold,white,gold,grey,green,red]):control(x,-.272,n,c)
part('bypass',(-.48,.03,.21));label(-.42,.035,.235,.35,.085,'HAND   /   4',gold,ink)
part('jam',(0,.03,.2));box(0,.055,.22,.195,.036,.016,red,-34)
end('Line')
begin('Drum');case(1,.86,green);label(0,.348,.004,.75,.082,'01   /   HAUL')
for x in [-.35,.35]:
 box(x,.054,.14,.079,.353,.26,frame);bolt(x,.072,.274,.031)
part('spool',(0,.054,.128))
pipe((-.315,.054,.128),(.315,.054,.128),.146,ink,36)
for j in range(27):
 x=-.272+j*.021
 pipe((x,.054,.128),(x+.018,.054,.128),.151,'ac925c',28)
for x in [-.31,.283]:pipe((x,.054,.128),(x+.027,.054,.128),.184,gold,36)
box(0,.054,.28,.566,.031,.008,white)
part('Drum')
for x,n,c in zip([-.33,-.11,.11,.33],['HAUL','BRAKE','REARM','STOP'],[green,gold,white,red]):control(x,-.248,n,c)
lamp(-.4,.254,'braked',amber);lamp(.4,.254,'primed')
end('Drum')
begin('Seal')
# The repair plate. Bolts 0 to 3 are top left, top right, bottom left, bottom right, as in Core/Repairs.cs.
box(0,0,0,.44,.3,.03,ink)
box(0,0,.019,.41,.275,.02,gold)
for y in [-.05,.05]:box(0,y,.034,.24,.014,.012,frame)
label(0,0,.031,.2,.05,'TEMP  SEAL',gold,ink)
for i in range(4):
 x=[-.165,.165][i%2];y=[.1,-.1][i//2]
 part('Seal');disc(x,y,.034,.032,.01,rubber,16)
 part('bolt'+str(i),(x,y,.036))
 pipe((x,y,-.01),(x,y,.036),.011,grey,10);disc(x,y,.056,.022,.02,metal,6);box(x,y,.0565,.03,.004,.002,red)
part('wrench',(0,0,.05))
disc(0,0,.066,.031,.014,frame,12);box(.105,0,.059,.17,.021,.012,metal);box(.19,0,.059,.03,.03,.016,red)
# Water that still gets past the edges. It is hidden once every bolt is tight.
part('jet',(0,0,.01))
for i in range(22):
 a=2*pi*i/22+.1*sin(5*i);c=.215*cos(a);d=.145*sin(a)
 for n in range(4):
  t=n/4;w=.007*(1-.6*t);q=1+.42*t
  box(c*q,d*q-.09*t*t,.02+.05*t,.034,w,w,'98c9d7',np.degrees(a))
end('Seal')
if os.environ.get('OFFLINE'):
 root=Path(os.environ['OFFLINE'])
 begin('Set')
 box(0,.32,-.63,6,4,.25,frame)
 for i in range(-6,7):
  x=.34*i
  box(x,0,-.442,.33,3.3,.095,green if i%3==1 else '416160')
  for j in range(-4,5):bolt(x-.13,j*.28,-.386,.013)
 for i in [-1,1]:
  x=.88*i
  for j,c in enumerate([gold,metal,blue]):
   a=x+i*.122*j
   pipe((a,-1.46,-.25),(a,1.63,-.25),.053,c,18)
   for y in [-.64,-.608,.32,.531,.56]:pipe((a,y,-.25),(a,y+.026,-.25),.072,dark if y==.32 else grey,12)
  for j in range(-3,4):box(x-i*.092,j*.22,-.396,.072,.095,.073,metal)
  box(.721*i,0,-.17,.048,2.75,.166,ink)
 for j in [-1,1]:
  box(0,j*.74,-.221,1.45,.056,.126,metal)
  for k in range(-12,13):box(k*.055,j*.74,-.154,.027,.051,.012,gold if k%2 else ink)
 box(0,-.97,0,4,.12,4,frame)
 for k in range(-15,16):box(k*.099,-.893,0,.033,.025,4,metal)
 end('Set')
 begin('Leak')
 box(0,0,-.15,4,3,.23,'526b71')
 for x in [-.5,.5]:
  box(x,0,-.02,.069,2,.127,frame)
  for j in range(-4,5):bolt(x,.165*j,.049,.018)
 for x in [-.241,.241]:
  box(x,0,-.01,.464,1.65,.026,'647c77')
  for k in range(-7,8):bolt(x*.78,k*.18,.013)
 for j in [-1,1]:
  pipe((-.82,j*.35,.042),(.82,j*.35,.042),.034,metal)
 for j in range(-7,8):box(0,j*.062,.014,.023,.062,.021,ink,(-1)**j*11)
 label(.23,.224,.027,.311,.076,'FRAME   12')
 for j in range(6):
  part('jet'+str(j))
  for i in range(20):
   t=i/21;d=.001+.006*(1-t)
   box((j-2.5)*.088*t,-.48*t*t+.068*sin(j)*t,.02+.44*t,d,.006+.014*t,d*2,'98c9d7',j*20)
 end('Leak')
 begin('Sump')
 box(0,0,-.16,3,2,.15,green)
 for j in range(-9,10):
  x=j*.09;box(x,0,-.055,.018,1.2,.045,metal)
  if j%2:box(0,j*.09,-.046,2,.017,.026,frame)
 for j in [-1,1]:
  box(j*.51,0,0,.038,1.42,.067,gold)
  box(0,j*.46,0,1.42,.04,.056,gold)
  for y in [-.4,.4]:bolt(j*.508,y,.04,.014)
  x=.72*j
  pipe((x,-1,.04),(x,1,.04),.055,ink)
  for y in [-.26,.3,.33]:pipe((x,y,.04),(x,y+.02,.04),.061,grey)
 end('Sump')
