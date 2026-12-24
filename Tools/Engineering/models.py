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
 global atlas,tiles,mesh,group,centers,pictures
 pictures=0 # Dial faces painted so far in this pack. They fill the bottom quarter of the atlas.
 atlas=Image.new('RGB',(2048,2048));tiles={};mesh=defaultdict(list);centers={};part(name)
def part(name,p=(0,0,0)):
 global group
 group=name;centers[name]=np.array(p)
def tile(c,word='',fg=white):
 k=c,word,fg
 if k not in tiles:
  idx=len(tiles);assert idx<96 # The rows below hold the dial faces.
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
def picture(img):
 """Put a 512 pixel picture in the bottom row of the atlas. Returns its corners in the order face() uses."""
 global pictures
 x=pictures*512;pictures+=1
 assert x<2048
 atlas.paste(img,(x,1536))
 return np.array([(x+2,2046),(x+510,2046),(x+510,1538),(x+2,1538)])/2048
def dialface(cap,unit,scale,green,red_from):
 """Paint one instrument face, 512 pixels wide, drawn four times larger and shrunk.
 cap: its name. unit: the small word above the name. scale: numbers on the main marks, left to right.
 green: start and end of the good range, or None. red_from: start of the bad range, or None. Both from 0 to 1."""
 # n: working width. m: middle. im, d: picture and brush. age: this face's own scatter, so the packs' paint keeps its order.
 n=2048;m=n/2;im=Image.new('RGB',(n,n),(17,18,18));d=ImageDraw.Draw(im);age=np.random.default_rng(len(cap)*31+len(scale))
 pale=(221,216,196)                                    # Aged white of the print.
 write=lambda size:ImageFont.truetype(font.path,size)   # The lettering at a height in working pixels.
 def spot(t,r):a=radians(210-240*t);return m+r*m*cos(a),m-r*m*sin(a) # Place at t along the scale, r of the radius out.
 for part_of,colour in ((green,(62,122,70)),((red_from,1) if red_from is not None else None,(176,48,32))):
  if part_of:d.arc((m*.10,m*.10,n-m*.10,n-m*.10),150+240*part_of[0],150+240*part_of[1],colour,int(m*.045))
 steps=(len(scale)-1)*(10 if len(scale)<6 else 5 if len(scale)<7 else 4)      # Small marks on the whole scale.
 for j in range(steps+1):
  main=j%(steps//(len(scale)-1))==0;half=not main and j%5==0
  d.line([spot(j/steps,.845),spot(j/steps,.70 if main else .76 if half else .79)],pale,int(m*(.030 if main else .012)))
 for j,word in enumerate(scale):d.text(spot(j/(len(scale)-1),.545),word,pale,write(int(m*.215)),anchor='mm')
 d.text((m,m*1.36),unit,pale,write(int(m*.13)),anchor='mm')
 d.text((m,m*1.60),cap,pale,write(int(m*.20)),anchor='mm')
 im=np.asarray(im.resize((512,512),Image.Resampling.LANCZOS)).astype(float)
 # far: distance from the middle, 1 at the rim. dust: how much lies there, mostly at the lower edge where the damp dries.
 y,x=np.mgrid[-1:1:512j,-1:1:512j];far=np.hypot(x,y)
 cloud=gaussian_filter(age.normal(size=(512,512)),9)*16
 dust=np.clip((far-.80)*2.1+(y*.10)+cloud*.10,0,.42)*(far>.55)+np.clip(cloud*.025,0,.05)
 im=im*(1-dust[:,:,None])+np.array([112,101,80])*dust[:,:,None]
 im*=np.clip((1.0-far)*9,.12,1)[:,:,None]               # The rim's shade on the face.
 return Image.fromarray(np.uint8(im.clip(0,255)))
def lathe(x,y,profile,uv,n=56):
 """Turn a profile about an axis along z, with smooth shading. profile: (radius,z) from the outside in. uv: one atlas point per ring."""
 q=np.array(profile,dtype=float);slope=np.gradient(q,axis=0)
 for i in range(n):
  a,b=2*pi*i/n,2*pi*(i+1)/n
  for j in range(len(q)-1):
   def at(k,t):
    nr,nz=-slope[k][1],slope[k][0];l=-np.hypot(nr,nz) # Outward normal of the profile, for rings listed from outside in.
    return (*(np.array([x+q[k][0]*cos(t),y+q[k][0]*sin(t),q[k][1]])-centers[group]),nr/l*cos(t),nr/l*sin(t),nz/l,*uv[k])
   for k,t in ((j,a),(j,b),(j+1,b),(j,a),(j+1,b),(j+1,a)):mesh[group].append(at(k,t))
def gauge(x,y,r,cap,scale,unit='',green=None,red_from=None):
 """A round instrument like those on small workboats. x, y: its middle on the panel. r: radius of the rim, m.
 The face lies .008 m behind the rim, which has a dark ring inside. The needle is the part named cap and turns in Unity.
 All faces of a pack go in the part "glass" and all rims in "rim", which EngineeringKit gives their own shine."""
 base=group;deep=.010                                   # deep: height of the face above the panel, m.
 middle=lambda c:tile(c).mean(axis=0)                   # One plain point of a colour, away from its worn edges.
 dull,bright,black=middle('5d605b'),middle('a9aca4'),middle('0b0c0c')
 disc(x,y,.004,r*1.07,.006,rubber,40)                    # Gasket on the panel.
 if 'rim' not in centers:centers['rim']=centers['glass']=np.zeros(3)
 part_name=lambda name:globals().__setitem__('group',name)
 part_name('rim')
 lathe(x,y,[(r,.002),(r,deep+.003),(r*.985,deep+.0065),(r*.96,deep+.008),(r*.93,deep+.0075),(r*.915,deep+.006)],[dull,dull,bright,bright,bright,dull])
 part_name(base)
 lathe(x,y,[(r*.915,deep+.006),(r*.905,deep+.003),(r*.89,deep)],[black]*3)
 part_name('glass')
 uv=picture(dialface(cap,unit or cap,scale,green,red_from));w=r*.90;n=48
 for i in range(n):                                     # The face: a round of the square picture.
  for q in ((0,0),(cos(2*pi*i/n),sin(2*pi*i/n)),(cos(2*pi*(i+1)/n),sin(2*pi*(i+1)/n))):
   mesh['glass'].append((x+q[0]*w,y+q[1]*w,deep,0,0,1,*(uv[0]+(uv[2]-uv[0])*(np.array(q)+1)/2)))
 # The needle points up at rest. Its pale blade narrows to an orange-red tip, with a short tail and a black cap.
 part(cap,(x,y,deep+.003));z=deep+.003
 pale,tip=middle('ddd6c0'),middle('d9481f')
 def blade(rings,at):                                   # rings: (half width, distance out). at: atlas point of its colour.
  for (a,u),(b,v) in zip(rings,rings[1:]):
   q=[(x-a,y+u,z),(x+a,y+u,z),(x+b,y+v,z),(x-b,y+v,z)]
   for i in (0,1,2,0,2,3):mesh[group].append((*(np.array(q[i])-centers[group]),0,0,1,*at))
 blade([(r*.034,-r*.20),(r*.030,0),(r*.017,r*.52)],pale);blade([(r*.017,r*.52),(r*.004,r*.75)],tip)
 lathe(x,y,[(r*.085,z-.002),(r*.085,z+.002),(r*.06,z+.0035),(0,z+.004)],[black]*4,20)
 part(base)
def lamp(x,y,name,col=mint,r=.023):
 b=group;disc(x,y,.013,r*1.32,.014,ink);disc(x,y,.02,r,.009,rubber)
 part(name,(x,y,.021));disc(x,y,.027,r,.007,col,16);disc(x-.25*r,y+.27*r,.028,.29*r,.002,white,10);part(b)
def control(x,y,text,col=gold,r=.033):
 disc(x,y,.017,r*1.4,.016,metal,16);disc(x,y,.031,r*1.22,.015,dark)
 disc(x,y,.06,r,.032,col);disc(x,y,.062,r*.85,.003,col)
 label(x,y-.071,.004,min(.177,.023*len(text)+.024),.036,text)
def end(file):
 # PACKS: names to write, such as Board,Service. Empty writes all. The others keep their committed scuffs.
 if os.environ.get('PACKS') and file not in os.environ['PACKS'].split(','):return
 with (root/(file+'.bytes')).open('wb') as f:
  mem=io.BytesIO();atlas.save(mem,'PNG');raw=mem.getvalue()
  f.write(struct.pack('<ii',len(raw),len(mesh)));f.write(raw)
  for name,m in mesh.items():
   f.write(name.encode().ljust(24,b'\0'));f.write(struct.pack('<3fi',*centers[name],len(m)));f.write(np.asarray(m,'<f4').tobytes())
 print(file,len(mesh),sum(map(len,mesh.values()))//3)
begin('Board');case(1.32,1.08,green)
box(0,.455,.005,1.19,.105,.014,ink);label(-.182,.457,.015,.755,.073,'BLUE HERON   /   AUXILIARY');label(.419,.457,.015,.308,.069,'MSB  06',gold,ink)
gauge(-.394,.193,.150,'DEMAND','02468','UNITS');gauge(0,.193,.150,'BUS LOAD','0123456','UNITS',red_from=5/6);gauge(.394,.193,.150,'BILGE',['0','25','50','75','100'],'%',red_from=.75)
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
def perforated(tint=None):
 """Paint the strainer's basket, 512 pixels: rows of round holes in steel. tint: (red, green, blue, share) of the glass in front, or None."""
 # n: working width. im, d: picture and brush. g: row and column of a hole. a: the picture as numbers.
 n=1024;im=Image.new('RGB',(n,n),(142,148,146));d=ImageDraw.Draw(im)
 for i in range(17):
  for j in range(33):
   x=(j+.5*(i%2))*n/32;y=(i+.5)*n/17;d.ellipse((x-10,y-19,x+10,y+19),fill=(22,27,27))
 a=np.asarray(im.resize((512,512),Image.Resampling.LANCZOS)).astype(float)
 if tint:
  a=a*(1-tint[3])+np.array(tint[:3])*tint[3]
  for u,w in ((90,16),(345,9)):a+=70*np.exp(-((np.arange(512)-u)/w)**2)[None,:,None] # Two streaks of light down the glass.
 return Image.fromarray(np.uint8(a.clip(0,255)))
def sleeve(r,low,high,uv,turns,out=1,n=40):
 """A tube wall about the strainer's axis with a picture round it. r: (radius at low, at high). turns: copies of the picture. out: 1 seen from outside, -1 from inside."""
 for i in range(n):
  a,b=2*pi*i/n,2*pi*(i+1)/n;u=(i*turns/n)%1;v=u+turns/n # Angles of this strip, and its place across the picture.
  q=[(a,low,r[0],u,0),(b,low,r[0],v,0),(b,high,r[1],v,1),(a,high,r[1],u,1)]
  for k in ((0,1,2,0,2,3) if out>0 else (0,2,1,0,3,2)):
   t,z,R,U,W=q[k];point=np.array([R*cos(t),.026+R*sin(t),z])-centers[group]
   mesh[group].append((*point,out*cos(t),out*sin(t),0,*(uv[0]+(uv[2]-uv[0])*np.array([U,W]))))
def hose(points,r,c,n=14):
 """A smooth hose through points, with a steel clamp near each end. r: radius. c: colour."""
 q=np.array([2*np.array(points[0])-points[1],*points,2*np.array(points[-1])-points[-2]],dtype=float);line=[]
 for i in range(1,len(q)-2):                             # Catmull-Rom curve, eight steps between points.
  for t in np.arange(8)/8:line.append(.5*(2*q[i]+(q[i+1]-q[i-1])*t+(2*q[i-1]-5*q[i]+4*q[i+1]-q[i+2])*t*t+(3*q[i]-q[i-1]-3*q[i+1]+q[i+2])*t**3))
 line=np.array(line+[q[-2]]);way=np.gradient(line,axis=0);way/=np.linalg.norm(way,axis=1)[:,None]
 side=np.cross(way[0],[.31,.17,.93]);at=tile(c).mean(axis=0);rings=[] # side: a direction across the hose, carried along it.
 for p,w in zip(line,way):
  side=side-w*np.dot(side,w);side/=np.linalg.norm(side);up=np.cross(w,side)
  rings.append([(p+r*m,m) for m in (cos(2*pi*k/n)*side+sin(2*pi*k/n)*up for k in range(n+1))])
 for A,B in zip(rings,rings[1:]):
  for k in range(n):
   for p,m in (A[k],A[k+1],B[k+1],A[k],B[k+1],B[k]):mesh[group].append((*(p-centers[group]),*m,*at))
 for i in (1,-2):pipe(line[i]-way[i]*.006,line[i]+way[i]*.006,r*1.12,metal,n)
def seacock(x,y,z):
 """The valve on the hull that lets sea water in. x, y, z: middle of its foot on the floor. The hose joins it .11 m up."""
 pipe((x,y,z-.01),(x,y,z+.012),.046,bronze,20);pipe((x,y,z+.012),(x,y,z+.075),.028,bronze,16);pipe((x,y,z+.075),(x,y,z+.11),.017,bronze,12)
 pipe((x,y,z+.044),(x+.036,y,z+.044),.010,metal,8)    # Spindle of the lever.
def lever(name,x,y,z):
 """The seacock's lever as its own part, turning on its spindle. In line with the pipe is open. x, y, z: as in seacock."""
 part(name,(x+.040,y,z+.044));box(x+.040,y,z+.062,.010,.018,.06,red)
begin('Service')
# The raw water strainer, after the bronze and glass ones on real workboats: a bronze head with the hoses in it, a glass bowl with
# a steel basket inside, and a lid that opens to clear the weed. Axis at x 0, y .026. z is up, 0 at the top of the closed lid.
# It has no gauges: HEAT and WATER are at the helm.
bronze='7d6438'
cast,edge,dark_=(tile(c).mean(axis=0) for c in (bronze,'a88d58','14191a')) # Atlas points of the casting, its worn edges and shadow.
through,steel=picture(perforated((38,74,60,.45))),picture(perforated())    # The basket seen through the glass, and bare.
lathe(0,.026,[(.060,-.075),(.066,-.072),(.079,-.062),(.081,-.056),(.081,-.030),(.079,-.026),(.070,-.026),(.067,-.028),(.066,-.036)],
 [cast,cast,cast,cast,cast,edge,edge,dark_,dark_],40)     # Head.
lathe(0,.026,[(.066,-.036),(.060,-.036)],[steel.mean(axis=0)]*2,40) # Rim of the basket.
sleeve((.052,.060),-.19,-.036,steel,2,-1)                # Basket from inside.
disc(0,.026,-.189,.053,.002,'3a4342',32)                # Its bottom.
lathe(0,.026,[(.030,-.240),(.062,-.238),(.067,-.232),(.067,-.206),(.064,-.202),(.055,-.202)],[cast,cast,cast,edge,edge,cast],40) # Foot of the bowl.
pipe((0,.026,-.262),(0,.026,-.236),.012,bronze,6)        # Drain plug.
centers['glass']=np.zeros(3);group='glass';sleeve((.060,.060),-.206,-.070,through,2) # Bowl.
# The lid lifts off and lies beside the strainer while someone clears it.
part('lid',(0,.026,0))
lathe(0,.026,[(.074,-.026),(.081,-.024),(.081,-.012),(.077,-.007),(.060,-.004),(.030,0),(0,0)],[dark_,cast,edge,cast,cast,cast,cast],40)
disc(0,.026,-.0245,.074,.001,ink,32)                     # Its rubber seal, seen when it stands open.
for a in (0,180):                                   # Two wing nuts hold it down.
 X,Y=.066*cos(radians(a)),.026+.066*sin(radians(a))
 pipe((X,Y,-.008),(X,Y,.012),.008,metal,8);box(X,Y,.012,.040,.006,.012,metal,a+90)
label(0,.026,.0008,.075,.018,'SEA STRAINER',bronze,'e6d6a8')
# Tin Minnow: from a seacock on the bottom of the well, aft of the strainer, and across the after end of the engine into its side.
part('under')
pipe((0,-.040,-.047),(0,-.062,-.047),.024,bronze,12);seacock(0,-.069,-.515)
hose([(0,-.055,-.047),(0,-.067,-.060),(0,-.069,-.110),(0,-.069,-.260),(0,-.069,-.420)],.018,rubber)
pipe((-.066,.026,-.047),(-.092,.026,-.047),.024,bronze,12)
hose([(-.085,.026,-.047),(-.150,-.010,-.050),(-.290,-.054,-.065),(-.390,-.059,-.115),(-.470,-.054,-.190),(-.490,-.020,-.213),(-.490,.012,-.215)],.018,rubber)
box(.084,.026,-.047,.022,.05,.03,frame)                  # Bracket to the side of the well.
# Blue Heron and Northbound: on a post on the floor, .42 m under the lid. In from a seacock to starboard, out into the engine's bed.
part('floor')
pipe((0,.026,-.42),(0,.026,-.238),.022,frame,16);box(0,.026,-.414,.13,.13,.012,frame)
for i in (-1,1):
 for j in (-1,1):pipe((i*.048,.026+j*.048,-.408),(i*.048,.026+j*.048,-.400),.008,metal,6)
pipe((.066,.026,-.047),(.096,.026,-.047),.024,bronze,12);seacock(.165,.026,-.42)
hose([(.088,.026,-.047),(.135,.026,-.052),(.163,.026,-.090),(.165,.026,-.180),(.165,.026,-.320)],.018,rubber)
pipe((0,-.040,-.047),(0,-.062,-.047),.024,bronze,12)
hose([(0,-.055,-.047),(0,-.082,-.060),(0,-.092,-.110),(0,-.094,-.180),(0,-.104,-.225),(0,-.135,-.235)],.018,rubber)
pipe((0,-.126,-.235),(0,-.114,-.235),.036,bronze,16)     # Where it enters the engine's bed.
lever('valve0',0,-.069,-.515);lever('valve1',.165,.026,-.42)
# Water in the basket. It rises when the valve opens again, and swirls. leaf: the scatter of its foam.
part('water',(0,.026,0));disc(0,.026,0,.052,.002,'4a9db0',28);leaf=np.random.default_rng(3)
for i in range(26):
 a=leaf.uniform(0,2*pi);l=.045*leaf.uniform(.1,1)**.5;disc(l*cos(a),.026+l*sin(a),.0012,leaf.uniform(.002,.006),.001,'cfe3df',7)
# Tin Minnow: the piece of deck grating over the strainer. It turns over to starboard and lies on the deck. The gap is in Loft.Deck.cs.
part('gate',(.093,0,.08));bar='5b6a72'
for y in (-.093,.169):box(-.061,y,.045,.300,.010,.030,bar)
for x in (-.211,-.140,-.050,.040,.088):box(x,.038,.0455,.012,.262,.027,bar)
box(-.061,.038,.039,.300,.012,.018,bar)
pipe((-.175,.020,.0605),(-.175,.056,.0605),.004,red,8)   # Finger pull.
# Three strands of weed in the mouth of the basket, each its own part so it can be pulled out alone. leaf: the generator of their
# stalks, apart from rng, so the paint of the packs made after this one stays the same.
leaf=np.random.default_rng(7)
for i in range(39):
 a=leaf.uniform(0,2*pi);l=leaf.uniform(.006,.040);k=i%3
 part('weed'+str(k),(0,.026,-.04))
 box(l*cos(a),.026+l*sin(a),-.046+.0004*i,.038,.010,.003,['657124','8e6f22','c39936','425328'][i%4],i*23)
for k in range(3):
 # turn: the way this strand lies over the basket. side: how far it lies from the middle. x runs along it.
 part('weed'+str(k),(0,.026,-.04));turn=pi*(k/3+.12);side=(k-1)*.018
 for n in range(4):
  phase=leaf.uniform(0,6);c=['657124','425328','8e6f22','657124'][n];last=None
  for x in np.linspace(-.050,.050,11):
   y=side+(n-1.5)*.008+.008*sin(70*x+phase);z=-.047+.0025*n+.005*k+.004*cos(55*x+phase)
   q=(x*cos(turn)-y*sin(turn),.026+x*sin(turn)+y*cos(turn),z)
   if last:pipe(last,q,.0042-.0005*n,c,6)
   last=q
# The hook turns about the middle of the strainer and points up at rest.
part('hook',(0,.026,-.02))
pipe((0,.026,-.02),(0,.070,-.02),.0045,metal,10);pipe((0,.070,-.02),(0,.074,-.036),.0045,metal,10)
pipe((0,.026,-.024),(0,.026,.15),.006,metal,10);pipe((-.045,.026,.15),(.045,.026,.15),.011,red,12)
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
