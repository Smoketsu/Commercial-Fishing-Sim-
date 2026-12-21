"""Offline film. Uses the Unity mesh payloads and C# trace files."""
import numpy as np, moderngl as gl, struct, sys, subprocess as sp
from PIL import Image,ImageDraw,ImageFont
from math import pi,sin,cos,sqrt,atan2
from pathlib import Path
W,H=1280,720
art=Path('../../Assets/Minnow/Marine/Art')
names=['Mackerel','Herring','Pollock','Cod','Halibut']
sizes=[.34,.222,.51,.66,1.07]
ctx=gl.create_standalone_context(backend='egl')
fb=ctx.simple_framebuffer((W,H));fb.use();ctx.enable(gl.DEPTH_TEST)
prog=ctx.program(vertex_shader="""#version 330
uniform mat3 R;uniform vec3 center;uniform float lengthPx,phase,power,flatfish;
in vec3 pos,nor;in vec2 tex;in float bone;
out vec3 N;out vec2 uv;out vec3 local;
void main(){
vec3 p=pos;p.x-=.5;float a=max(0.,pos.x-.22);
float tail=.19*power*a*a*sin(phase-6.8*a);
p.z+=tail*(1.-flatfish);p.y+=tail*flatfish;
p.y+=.007*power*cos(phase*.5+pos.x*5.);
if(bone==8.)p.y-=.007*power*(1.+sin(phase));
if(bone==11.||bone==12.)p.z+=.013*power*sin(phase*.5)*(pos.x-.21)*8.;
vec3 xy=R*p*lengthPx+center;
gl_Position=vec4(xy.x/640.-1.,1.-xy.y/360.,-xy.z/3000.,1.);
N=R*nor;uv=tex;local=p;
}""",fragment_shader="""#version 330
in vec3 N;in vec2 uv;in vec3 local;
uniform sampler2D skin;uniform float water,clock,mat;out vec4 col;
void main(){
vec3 n=normalize(N);if(n.z<0.)n=-n;
vec3 l=normalize(vec3(-.37,-.74,.52));vec3 v=vec3(0,0,1);
vec3 base=texture(skin,uv).rgb;vec3 h=normalize(l+v);
float spec=pow(max(dot(n,h),0.),mat==2.?68.:24.);
float ridge=pow(1.-max(n.z,0.),3.);
vec3 c=base*(.68+.45*max(dot(n,l),0.)+.09*n.z);
c+=spec*vec3(.22,.26,.29)+ridge*vec3(.08,.15,.18);
c+=vec3(.08,.10,.12)*pow(max(dot(n,normalize(vec3(.18,.25,1))),0.),55.);
if(mat==1.)c=mix(c,vec3(.11,.24,.27),.13);
if(water>0.){
float ripple=sin(local.x*23.+clock*2.+sin(local.y*30.+clock));
c*=vec3(.57,.93,1.04)*(.93+.11*ripple);c=mix(c,vec3(.035,.23,.28),water);
}
if(water<0.)c=vec3(.042,.13,.15);
col=vec4(c,1.);
}""")
def RX(a):return np.array([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]])
def RY(a):return np.array([[cos(a),0,sin(a)],[0,1,0],[-sin(a),0,cos(a)]])
def RZ(a):return np.array([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]])
flip=np.diag([1,-1,1]);models={}
for i,name in enumerate(names+["Atlantic"+n for n in names]):
 tex=Image.open(art/(name+'.png'))
 skin=ctx.texture(tex.size,3,tex.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes());skin.build_mipmaps()
 for lod in [0,1]:
  f=open(art/(name+('Shoal' if lod else '')+'.bytes'),'rb');n,m=struct.unpack('<ii',f.read(8));f.read(14*12)
  v=np.fromfile(f,'<f4',n*9).reshape(-1,9);ind=np.fromfile(f,'<i4',m*4).reshape(-1,4)
  buf=ctx.buffer(v.tobytes())
  models[i,lod]=(skin,[(j,ctx.vertex_array(prog,[(buf,'3f 3f 2f 1f','pos','nor','tex','bone')],ctx.buffer(ind[ind[:,3]==j,:3].tobytes()))) for j in range(3) if np.any(ind[:,3]==j)])
def fish(i,x,y,w,rot=None,time=0,power=0,water=0,z=0,low=False):
 if rot is None:rot=RX(pi/2 if i%5==4 else 0)
 prog['R'].write((flip@rot).T.astype('f4').tobytes())
 prog['center'].value=(x,y,z)
 prog['lengthPx'].value=w;prog['phase'].value=time*[16,19,11,8,5][i%5]
 prog['flatfish'].value=float(i%5==4);prog['power'].value=power;prog['water'].value=water;prog['clock'].value=time
 tex,vaos=models[i,int(low)];tex.use()
 for j,vao in vaos:prog['mat'].value=j;vao.render()
def read(bg):
 a=Image.frombytes('RGB',(W,H),fb.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
 bg.paste(a,(0,0),a.getchannel(1).point([0]+[255]*255))
 return bg
F='/usr/share/fonts/truetype/dejavu/DejaVuSans'
from functools import lru_cache
@lru_cache(None)
def font(sz,b):return ImageFont.truetype(F+('-Bold' if b else '')+'.ttf',sz)
cream='#f3f0dd';gold='#f8b75e';teal='#86d6cd';ink='#0a222b'
def label(im,x,y,txt,sz=20,c=cream,b=False,anchor='lm'):
 ImageDraw.Draw(im).text((x,y),txt,font=font(sz,b),fill=c,anchor=anchor)
def head(im,title,sub='',num='01'):
 d=ImageDraw.Draw(im);d.rectangle((0,0,W,80),fill='#061b24');d.rectangle((40,19,45,62),fill=gold)
 label(im,63,32,title,25,cream,True);label(im,64,60,sub,15,teal)
 label(im,1233,31,'MINNOW    /    1.8     +     '+num,16,gold,True,'rm');label(im,1234,59,'OFFLINE  3D    /    NOT UNITY',14,cream,True,'rm')
def plate(t=0,mono=False):
 fb.clear();im=Image.new('RGB',(W,H),'#eae6d9' if mono else '#102e38');d=ImageDraw.Draw(im)
 for k in range(12):
  x=170+87*k;d.line((x,94,x,675),'#c4c1b8' if mono else '#23404a')
  label(im,x,692,str(k*10),15,ink if mono else teal,True,'mm')
 label(im,1190,692,'cm',15,ink if mono else teal,True)
 for j,i in enumerate([1,0,2,3,4]):
  y=[117,181,276,417,577][j]
  if i==4:y=581
  label(im,24,y,names[i],19,ink if mono else cream,True)
  label(im,25,y+24,'%g cm'%(sizes[i]*100),15,ink if mono else gold)
  w=870*sizes[i]
  rot=RX(0 if i!=4 else .33)@RY(t*2*pi)
  fish(i,170+w/2,y,w,rot,t,0,-1 if mono else 0)
 read(im);head(im,'At the measuring board','Typical trial lengths    /    One grid interval is 10 cm.    '+('Silhouettes' if mono else 'Stationary camera'))
 return im
def hero(i,t):
 fb.clear();im=Image.new('RGB',(W,H),'#0c2833')
 fish(i,640,370,1010,RY(2*pi*t)@RX((pi/2 if i%5==4 else 0)+.31*sin(t*4*pi)),t*2,.17)
 read(im);head(im,names[i],['Pacific mackerel   /   Five finlets per edge','Pacific herring   /   Silver flank, single dorsal','Alaska pollock   /   Three dorsals, fine jaw','Pacific cod   /   Pale fin margins, chin barbel','Pacific halibut   /   Upper face, paired eyes'][i],'02')
 return im
if __name__=='__main__' and len(sys.argv)==1:
 plate().save('../../../board.jpg',quality=95)
 for i in range(5):hero(i,0).save('../../../turn%d.jpg'%i,quality=94)
rng=np.random.default_rng(51)
dust=rng.uniform(0,1,(340,3));shoal=rng.uniform(-1,1,(45,4))
def gradient(a,b):
 t=np.linspace(0,1,H)[:,None,None]
 return Image.fromarray(np.repeat(((1-t)*np.array(a)+t*np.array(b)).astype(np.uint8),W,1))
ocean=gradient([34,120,125],[2,27,40]);sky=gradient([152,178,188],[44,90,103])
def under(t):
 im=ocean.copy();d=ImageDraw.Draw(im,'RGBA')
 for i in range(15):
  x=99*i-80+25*sin(t+i)
  d.polygon([(x,0),(x+60,0),(x-210,640),(x-370,640)],fill=(129,218,200,7))
 for a,b,c in dust:
  x=(a*W-t*11*c)%W;y=(b*H-c*t*8)%H
  d.ellipse((x,y,x+c*2,y+c*2),(220,235,212,round(90*c)))
 return im
def footer(im,s,tag=''):
 ImageDraw.Draw(im).rectangle((0,641,W,720),fill='#071f2a')
 label(im,42,680,s,21,cream,True);label(im,1230,680,tag,18,gold,True,'rm')
def school(i,t):
 fb.clear();im=under(t)
 if i>=3:
  d=ImageDraw.Draw(im,'RGBA')
  d.polygon([(0,530),(400,490),(900,525),(1280,492),(1280,720),(0,720)],(96,98,76,150))
  for a,b,c in dust:
   x=(a*W+t*20)%W;y=525+b*140
   d.ellipse((x,y,x+33*c,y+6*c),(29,56,55,140))
 n=[24,42,14,6,2][i]
 for j,(a,b,c,e) in enumerate(shoal[:n]):
  u=t-2-.65*a
  x=640+560*a-65*(t-2)+90*c
  y=374+b*[116,63,183,65,20][i]+[0,0,0,55,42][i]
  w=[195,137,242,309,450][i]*(1-.28*c)
  turn=.32*cos(2*t+j);roll=.18*sin(t*4+e);pitch=.09*cos(2*t+j)
  if i==0:y+=np.sign(b)*149*np.exp(-u*u*3);turn+=.95*sign(b)*np.exp(-u*u*4)
  elif i==1:y+=78*sin(a*1.5+t*1.4);roll+=1.36*np.exp(-u*u*10);turn=.44*sin(u*2);pitch=.2*cos(a*1.5+t*1.4)
  elif i==2:y+=58*sin(2*t+e);pitch=.36*cos(2*t+e)
  elif i==3:y+=14*cos(t*3+e);pitch=.16*sin(t*3)
  else:x=330+665*j-72*(t-2);y=453-119*np.exp(-u*u*2)+35*j;roll=.58+.19*cos(t*2);turn=.1;pitch=.14*sin(u*3)
  fish(i,x,y,w,RZ(pitch)@RY(turn)@RX(roll),t+j*.15,.8,.13+.2*(c+1),-c*300,j>14)
 read(im);head(im,names[i]+'    /    Swimming study','Choreographed school    •    Articulated mesh preview','03')
 footer(im,['Split around the bow, then regroup','A turn passes through the ribbon','Loose layers rise and settle','Small groups follow the bottom','A short lift, then a low glide'][i],['GULL INLET','BELL BANK','GULL INLET','NEEDLE SOUND','NEEDLE SOUND'][i]);return im
sign=np.sign
nets=[np.fromfile('net%d.bin'%i,'<f4').reshape(-1,860) for i in range(3)]
def curtain(i,t):
 fb.clear();time=2.2+t*.82;frame=nets[i][int(time*50)]
 mesh=frame[2:776].reshape(-1,2,3);sw=frame[776:].reshape(-1,7)
 im=under(t);d=ImageDraw.Draw(im,'RGBA')
 a=.93 if i!=2 else .45
 def xy(p):
  x,y,z=p;return float(725+185*((x-17)*cos(a)+z*sin(a))),float(303-38*y+98*(z*cos(a)-(x-17)*sin(a))) if i==1 else float(186+160*(-y+(z*cos(a)-(x-17)*sin(a))*.28))
 for j in range(128):
  A,B,C,D=xy(mesh[j,0]),xy(mesh[j,1]),xy(mesh[j+1,0]),xy(mesh[j+1,1])
  if max(A[0],C[0])<0 or min(A[0],C[0])>1280 or A[1]<35:continue
  d.polygon([A,B,D,C],(3,26,37,78))
  def pt(a,b,u):return tuple(np.add(a,np.subtract(b,a)*u))
  for u in np.arange(0,1,.2):
   s=pt(A,C,u);e=pt(B,D,u);d.line([s,e],(127,173,157,140),1)
  for u in np.arange(0,1,.05):d.line([pt(A,B,u),pt(C,D,u)],(153,191,171,140),1)
  d.line([A,C],(244,156,60,244),5);d.line([B,D],(219,193,113,255),5)
  x,y=A;d.ellipse((x-9,y-7,x+9,y+7),(245,126,36,255))
  x,y=B;d.ellipse((x-5,y-6,x+5,y+6),(35,39,38,255))
 for j,f in enumerate(sw):
  p=xy(f[:3]);vx,vy,vz=f[3:6];r=f[-1]
  trail=[xy(q[776+j*7:779+j*7]) for q in nets[i][int(time*50)-34:int(time*50):3]]
  d.line(trail,(255,188,68,240) if r else (134,225,224,150),2)
  fish(1,*p,54,RY(pi-a+atan2(vz,vx))@RZ(-vy*.38)@RX(.44*sin(t*4+j)),time+j,.98,.06,60*f[2])
  if r:label(im,p[0],p[1]-22,'#%02d'%(j+1),13,gold,True,'mm')
 read(im);head(im,['A    /    Early closure','B    /    Open side','C    /    Shallow weighted edge'][i],'C# replay    •    Seed 27    /    12 tracked herring    /    Gold trails mark actual crossings','04')
 footer(im,['The school turns along the mesh','Five fish peel through the seam','Five clear the hem before it sinks'][i],['AT LOCK    12 / 12','AT LOCK    07 / 12','AT LOCK    07 / 12'][i]);return im
def surface(t):
 im=sky.copy();d=ImageDraw.Draw(im,'RGBA')
 for j in range(3):
  pts=[(x,234-19*j-(30+6*j)*sin(x*.008+j*.5)-21*cos(x*.018+j*.5)-7*sin(x*.12+j)) for x in range(-1,W+3,3)]
  d.polygon(pts+[(W,300),(0,300)],(38,70,77,97))
 d.rectangle((0,253,W,H),(29,75,90))
 for a,b,c in dust:
  x=(a*W+t*c*21)%W;y=253+b*b*420+3*sin(3*t+54*a)
  d.line([(x,y),(x+42*c,y+1),(x+72*c,y-1)],(159,208,210,round(c*85)),int(1+b*3))
 d.line([(0,581),(W,628)],'#10222e',25);d.line([(0,573),(W,620)],'#c2c1b0',7)
 return im
def glove(d,x,y,side,grip=1):
 d.line((x+side*240,y+220,x+side*50,y+36),'#132f37',106)
 d.line((x+side*235,y+215,x+side*45,y+38),'#c17424',90)
 d.line((x+side*77,y+60,x+side*30,y+22),'#102a32',82)
 d.ellipse((x-48,y-25,x+46,y+41),'#c45d24','#512e20',3)
 for j in range(4):
  a=x+side*(j-2)*19;b=y-53+grip*30+3*(j-1)**2
  d.rounded_rectangle((a-11,b,a+11,y+17),10,'#e98938','#7b3f20',2);d.line((a-7,b+11,a+5,b+10),'#f3ad60',3)
 d.line((x-side*41,y+17,x-side*15,y-8),'#ee9137',17)
rods=[np.loadtxt('rod%d.csv'%i,delimiter=',') for i in [1,3]]
lead=np.loadtxt('lead.csv',delimiter=',')
def rod(i,t,reveal):
 x,z,depth,load,slack,pull,warn,surge,wind=rods[i][int(t*50)]
 im=surface(t);d=ImageDraw.Draw(im)
 px=635+82*x;py=290+12*(12-z)+24*depth
 knots=[]
 for j in range(75):
  a=j/74;knots.append((535+(px-535)*a*.85+pull*a*115,630-820*a+(326+load*230+depth*14)*a*a))
 for j in range(74):d.line(knots[j:j+2],('#c99e57' if j%11==4 else '#0a1820'),int(21-j*.23))
 for j in range(3,75,12):
  X,Y=knots[j];d.ellipse((X+1,Y-5,X+11,Y+5),outline=cream,width=2)
 tip=knots[-1];d.line([tip,((px+tip[0])/2+100*slack,(py+tip[1])/2+80*slack),(px,py)],'#f0f6df',2)
 d.ellipse((px-17,py-3,px+17,py+3),outline='#94cdd1',width=2)
 glove(d,544,580,-1)
 d.arc((978,295,1208,525),180,359,'#10202b',24);d.arc((980,297,1206,523),180,180+178*min(1,load),gold,17)
 label(im,1093,394,'%d%%'%(load*100),26,cream,True,'mm')
 label(im,1093,436,'SLACK' if slack>.05 else 'SURGE' if surge else 'RISING' if warn else 'TENSION',16,cream,True,'mm')
 head(im,('Mackerel' if i==0 else 'Pollock') if reveal else 'Blind call    /    Rod '+('A' if i==0 else 'B'),'C# rod trace    •    First-person camera study    /    Scripted angler','05')
 footer(im,(['Side run, slack, then a reversal','Two dives with a pause between'][i] if reveal else 'What would you do with the reel?'),('DEPTH   %.2f m     /     SLACK   %.2f m'%(max(0,depth),slack)) if reveal else 'REEL' if wind else 'EASE' if load>.5 else 'HOLD')
 return im
def haul(t,reveal):
 im=surface(t);d=ImageDraw.Draw(im);j=int(t*50);L=lead[j]
 head(im,'Read the lead    /    '+('Breakdown' if reveal else 'Blind call'),'Matched presentation    •    C# resistance cues on a common baseline    /    Illustrative lead position','06')
 for i,x in enumerate([230,640,1050]):
  p=0 if i==1 else L[0 if i==2 else 2];force=0 if i==1 else L[1 if i==2 else 3]
  dx=116*(sin(j*.0292) if i==0 else p)
  d.line((x,558,x+dx,320),'#dba456',6);d.ellipse((x+dx-11,315,x+dx+11,325),outline=teal,width=2)
  for h in (-1,1):
   a=x+h*44;d.rounded_rectangle((a-32,502,a+32,600),17,'#071a25','#8b9998',6)
   d.line((a-13,521,a-13,579),'#7a857b',7)
  label(im,x,145,['Halibut','Snag','Cod'][i] if reveal else 'ABC'[i],27,ink,True,'mm')
  d.rectangle((x-146,212,x+146,225),ink);d.rectangle((x-146,212,x-146+90+.145*force,225),gold)
 footer(im,'Broadside travel                  Fixed lead                      Head shakes' if reveal else 'Which one needs the cradle? Which one is stuck?','THREE LEADS');return im
hands=[np.loadtxt('hands%d.csv'%i,delimiter=',') for i in range(3)]
def carry(i,t):
 fb.clear();im=surface(t);d=ImageDraw.Draw(im)
 d.polygon([(0,412),(W,412),(W,H),(0,H)],'#536465')
 for j in range(10):d.line((0,424+j*26,W,424+j*26),'#425153',2)
 d.line((0,303,1280,303),'#172d37',15);d.line((0,298,1280,298),'#b4bbad',4)
 for x in [33,638,1248]:d.line((x,299,x,412),'#aab2a7',13)
 x,y,z,holder,buck,mode=hands[i][min(329,int(t*50))]
 X=545+395*x;Y=599-254*y
 if i==2:
  d.rounded_rectangle((934,401,1200,608),12,'#bcb9a0',ink,4);d.rectangle((944,386,1190,417),ink)
  d.rounded_rectangle((940,269,1197,390),7,'#d1d3be',ink,5)
 if mode!=3:
  fish(0,X,Y,234,RZ(.13*sin(t*15)*buck+(.49*(t-3.68) if mode==1 else 0))@RX(.3),t,1.55*buck+.08)
  read(im)
 if mode==3:d.rectangle((934,392,1200,427),'#8abcbc')
 glove(d,288,349+(0 if holder==1 else min(150,500*max(0,t-3.7))),-1,float(holder==1))
 if i==0:glove(d,803,349,1,float(holder==2))
 head(im,['Gloved transfer','Dropped on deck','Open chest'][i],'C# handling trace    /    Staged glove poses    •    Slow motion during flight','07')
 footer(im,['Three protected seconds, then the first flick','The body bounces and settles on the deck','The stock debit waits for deposit'][i],['IN HAND','AIRBORNE','LOOSE','DEPOSITED','LOST'][int(mode)])
 return im
def belly(t):
 fb.clear();im=Image.new("RGB",(W,H),"#0c2833");fish(4,640,378,1000,RX(pi/2+pi*t/4),t,.23);read(im);head(im,"Halibut    /    Bank","Upper face to pale underside","02");return im
def reel(target,shots):
 fps=24
 with sp.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r',str(fps),'-i','-','-an','-c:v','libx264','-threads','4','-crf','17','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',target],stdin=sp.PIPE) as pipe:
  for f,d in shots:
   for j in range(int(fps*d)):pipe.stdin.write(f(j/fps).tobytes())
  pipe.stdin.close()
if __name__=='__main__' and len(sys.argv)>1:
 a=sys.argv[1]
 if a=='models':
  reel('../../../Minnow-1.8-Specimens.mp4',[(lambda t:plate(0,True),2),(lambda t:plate(t/6),6)]+[(lambda t,i=i:hero(i,t/5),5) for i in range(5)]+[(lambda t:belly(t),4)])
 if a=='action':
  reel('../../../Minnow-1.8-At-Sea.mp4',[(lambda t,i=i:school(i,t),4) for i in range(5)]+[(lambda t,i=i:curtain(i,t),6) for i in range(3)]+[(lambda t,i=i:carry(i,2.3+t*.5),6) for i in range(3)])
 if a=='blind':
  reel('../../../Minnow-1.8-Read-the-Line.mp4',sum(([ (lambda t,i=i,r=r:rod(i,t,r),6) for i in range(2)]+[(lambda t,r=r:haul(t,r),6)] for r in (False,True)),[]))
