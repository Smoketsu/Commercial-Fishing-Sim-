"""Offline 3-D storyboard. Run from an output folder with a sounds/ subdirectory."""
import moderngl as gl,numpy as np,sys,os,subprocess as sp
from math import *
from fittings import art,blue,steel,brass,grip,dark,cream,rope
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from scipy.io import wavfile
from scipy.signal import resample_poly
import random
W,H=1152,648
FPS=24
A=np.array
I=np.eye(3);X,Y,Z=I
def unit(v):return v/max(1e-7,np.linalg.norm(v))
def rx(a):return A([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]])
def ry(a):return A([[cos(a),0,sin(a)],[0,1,0],[-sin(a),0,cos(a)]])
def rz(a):return A([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]])
def align(d):
 y=unit(d);x=unit(np.cross(y,Z if abs(y[2])<.9 else X));return A([x,y,np.cross(x,y)]).T
def look(eye,t):
 z=unit(eye-t);x=unit(np.cross(Y,z));m=np.eye(4);m[:3,:3]=[x,np.cross(z,x),z];m[:3,3]=-m[:3,:3]@eye;return m
def smooth(t,a,b):
 v=min(1,max(0,(t-a)/(b-a)));return v*v*(3-2*v)
def mix(a,b,t):return A(a)*(1-t)+A(b)*t
ctx=gl.create_standalone_context(backend='egl')
ctx.enable(gl.DEPTH_TEST)
screen=ctx.simple_framebuffer((W,H));depth=ctx.depth_texture((1536,1536));depth.repeat_x=depth.repeat_y=False
shadow=ctx.framebuffer(depth_attachment=depth)
vs="""#version 330
in vec3 v,n,o,a,b,c,col;
uniform mat4 m,sm; uniform float t;
out vec3 N,P,C; out vec4 S;
float wave(vec2 q){return .12*sin(q.x*1.1+t*1.8)+.15*cos(q.y*.9+t)+.06*sin(q.x*3.+q.y*1.7-t*2.)+.025*sin(q.y*4.-q.x*5.+3.*t);}
void main(){
 mat3 R=mat3(a,b,c);P=o+R*v;C=col;N=normalize(transpose(inverse(R))*n);
 if(col.r<0.){vec2 q=P.xz;float w=wave(q);P.y+=w;N=normalize(vec3(w-wave(q+vec2(.02,0)),.02,w-wave(q+vec2(0,.02))));}
 S=sm*vec4(P,1.);gl_Position=m*vec4(P,1.);
}"""
fs="""#version 330
in vec3 N,P,C;in vec4 S;out vec4 frag;
uniform vec3 eye,sun;uniform float t,wet;uniform sampler2DShadow depth;
float hash(vec2 p){vec3 q=fract(p.xyx*vec3(.1031,.103,.0973));q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float noise(vec2 p){vec2 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),u.x),u.y);}
void main(){
 vec3 v=normalize(eye-P),n=normalize(N); if(dot(n,v)<0.)n=-n;
 vec2 uv=P.xz+P.y*vec2(.31,1.21);
 float gr=hash(gl_FragCoord.xy),d=length(eye-P);
 vec3 s=S.xyz*.5+.5;float vis=1.;
 if(max(abs(s.x-.5),abs(s.y-.5))<.499)vis=texture(depth,vec3(s.xy,s.z-.0011));
 vec3 al=C;
 float fre=pow(1.-max(0.,dot(n,v)),4.);
 float f=noise(uv*11.)*.5+noise(uv*87.)*.25+noise(uv*2.5)*.25;
 if(C.r<0.){
 n=normalize(n+vec3(.22*noise(uv*8.+t)-.11,0,.25*noise(uv*5.-t)-.125));
 al=mix(vec3(.025,.19,.24),vec3(.66,.83,.88),fre);
 al+=.23*smoothstep(.68,.83,f)*max(0.,n.y);
 }else{
 al*=.76+.40*f;
 al=mix(al,vec3(.39,.205,.1),smoothstep(.68,.84,f)*.64);
 }
 float glint=pow(max(dot(normalize(sun+v),n),0.),C.r<0.?94.:47.);
 vec3 c=al*(vec3(.38,.49,.57)+.16*n.y+max(0.,dot(n,sun))*vec3(.81,.69,.51)*(.13+.87*vis))+vec3(1.,.91,.71)*vis*glint*.75+fre*.09;
 c=mix(c,vec3(.69,.8,.84),1.-exp(-d*.014));
 if(wet>0.){
 float ray=sin(P.x*3.+P.z*2.+t)*.03+sin(P.z*9.+P.x*13.+t)*.02;
 c=mix(c*vec3(.65,.99,1.)+ray,vec3(.037,.29,.32),1.-exp(-d*.19));}
 vec2 st=gl_FragCoord.xy/vec2(1152,648)-.5;
 frag=vec4(pow(max(c,vec3(0.)),vec3(.89))*(1.-.48*dot(st,st))+(gr-.5)*.029,1.);
}"""
program=ctx.program(vertex_shader=vs,fragment_shader=fs)
dp=ctx.program(vertex_shader=vs,fragment_shader='#version 330\nvoid main(){}')
def make(name):
 from scipy.spatial import ConvexHull
 if name=='water':
  x,z=np.meshgrid(np.linspace(-42,42,290),np.linspace(-42,42,290))
  i=np.arange(x.size).reshape(x.shape)[:-1,:-1].reshape(-1,1)
  v=np.c_[x.ravel(),x.ravel()*0,z.ravel()];idx=(i+[0,290,1,1,290,291]).reshape(-1,3)
  return v[idx].reshape(-1,3),np.tile(Y,(idx.size,1))
 if name=='box':v=A([[i,j,k] for i in (-.5,.5) for j in (-.5,.5) for k in (-.5,.5)])
 elif name=='rod':v=A([[cos(i*pi/7)*.5,y,sin(i*pi/7)*.5] for i in range(14) for y in [-.5,.5]])
 else:
  n=112 if name=='ball' else 30;y=(np.arange(n)+.5)/n*2-1;r=np.sqrt(1-y*y);a=np.arange(n)*2.399963
  v=np.c_[np.sin(a)*r,y,np.cos(a)*r]*.5
 h=ConvexHull(v);pts=v[h.simplices].reshape(-1,3)
 return pts,pts*2 if name=='ball' else np.repeat(h.equations[:,:3],3,axis=0)
types={}
for name in ['box','ball','rock','rod','water']:
 pts,norms=make(name)
 buf=ctx.buffer(np.c_[pts,norms].astype('f').tobytes());inst=ctx.buffer(reserve=1024*256)
 vao=[ctx.vertex_array(pr,[(buf,'3f 3f','v','n'),(inst,'3f 3f 3f 3f 3f /i','o','a','b','c','col')],skip_errors=True) for pr in [dp,program]]
 types[name]=(inst,vao,[])
@lru_cache(None)
def color(c):return [-1,0,0] if c=='sea' else [int(c[j:j+2],16)/255 for j in [0,2,4]]
def obj(kind,pos,dim,c,r=I):
 types[kind][2].append([*pos,*(r*dim).T.flat,*color(c)])
def ball(pos,dim,c,r=I):obj('ball',pos,dim,c,r)
def box(pos,dim,c,r=I):obj('box',pos,dim,c,r)
def rod(a,b,w,c):
 d=A(b)-a;norm=sqrt(d@d)
 if norm<.00001:return
 y=d/norm;x=unit(np.cross(y,Z if abs(y[2])<.9 else X))
 obj('rod',A(a)+d*.5,[w*2,norm,w*2],c,A([x,y,np.cross(x,y)]).T)
def line(a,b,w,c,sag=0):
 last=A(a)
 for u in np.arange(1,13)/12:
  v=mix(a,b,u)-Y*(sag*4*u*(1-u));rod(last,v,w,c);last=v
def kit(name,off=0*X,r=I,scale=1):
 for kind,*v in art[name]:
  a=off+r@A(v[:3])*scale
  if kind=='rod':rod(a,off+r@A(v[3:6])*scale,v[6]*scale,v[-1])
  else:obj(kind,a,A(v[3:6])*scale,v[-1],r)
def glove(a,b,toward,g=0):
 a=A(a);b=A(b);u=unit(b-a);k=unit(toward);side=unit(np.cross(k,Y));k2=unit(np.cross(side,k))
 rod(a,b-.08*u,.068,'CB581E');rod(b-.16*u,b-.123*u,.072,brass);rod(b-.108*u,b-.047*u,.063,dark)
 ball(b,[.122,.079,.15],'E59C35',A([side,k2,k]).T)
 for j in range(4):
  m=b+side*((j-1.5)*.025)+k*.042;end=m+k*(.046-.013*g)-k2*.009;tip=end+k*(.033-.035*g)-k2*(.012+.027*g)
  rod(m,end,.014,'E4A142');ball(end,[.029]*3,'D48B31');rod(end,tip,.013,'6B4722');ball(tip,[.026]*3,'553719')
 rod(b+side*.05,b+k*.048+side*.061-k2*.028,.021,'EEAB4F')
def human(p,yaw,arm=0):
 r=ry(yaw)
 def h(x,y,z):return p+r@A((x,y,z))
 for j in (-1,1):
  rod(h(.14*j,.1,.08*j),h(j*.1,.85,0),.107,dark);ball(h(.15*j,.08,.08*j+.08),(.2,.17,.32),dark,r)
  rod(h(.19*j,1.32,0),h(.27*j,1,.2),.096,grip);glove(h(.27*j,1,.2),h(.14*j,1.09+arm,.52),r@Z,1)
 ball(h(0,1.09,0),(.53,.82,.43),grip,r);rod(h(0,.84,0),h(0,.93,0),.26,brass)
 ball(h(0,1.56,.05),(.32,.37,.32),'BD7950',r);ball(h(0,1.69,.02),(.37,.24,.38),dark,r)
 rod(h(0,1.595,.02),h(0,1.65,.02),.19,blue)
def fish(p,t,flat=False,r=I,size=1):
 def pt(x,y,z):return p+size*r@A([x,y,z])
 def f(pos,d,c,rot=I):ball(pt(*pos),A(d)*size,c,r@rot)
 width=.43 if flat else .18;top='716649' if flat else '607256'
 f((0,0,0),(width,.14 if flat else .227,.86),top)
 f((0,-.032,0),(width*.96,.11 if flat else .19,.79),'D7D3B2')
 f((0,.005,.305),(.29 if flat else .19,.144,.285),top)
 kick=sin(t*10)*.44
 f((.075*kick,.002,-.353),(width*.36,.095,.31),top,ry(-kick))
 f((.24*kick,.005,-.529),(.23 if flat else .048,.06 if flat else .182,.18),top,ry(-kick))
 for j in (-1,1):
  f((width*.418*j,.004,0),(.107,.036,.59 if flat else .21),'998657',ry(.21*j))
  f((.071*j,.069,.35),(.036,.027,.042),'D8AE4A');f((.071*j,.079,.35),(.022,.019,.028),'0A1E25')
 for j in range(24):
  f((sin(j*35)*width*.32,.064 if flat else .10,(j/24-.5)*.49),(.024,.013,.032),'AC9E6A')
def sea(t):
 obj('water',[0,-1.2,0],[1,1,1],'sea')
 for i in range(36):
  a=i*.29;obj('rock',(34*cos(a),-3,34*sin(a)),(14,8+6*sin(i*43)**2,11),'466068')
def deck(t,angle,near=True):
 kit('Hull');kit('Rack');kit('Lead');kit('Wheel',[-2.69,1.22,5.22],rz(angle))
 for i in range(12):
  a=A([-1.69,.959,4.57+i*1.2/11]);kit('Hook',a);rod(a+Y*.11,a+Y*.16-X*.4,.003,rope)
  if i<5:ball(a+Y*.039+Z*.046,(.045,.049,.052),'E4764B')
 for i in range(8):box((-2.15+.07*(i%4),.95,5.16+.105*(i//4)),(.065,.045,.077),'CC6642',ry(i))
 if near:sea(t)
def bubbles(p,t,s=1):
 for i in range(60):
  u=(i*.137+t*1.3)%1
  ball(p+A([sin(i*871)*u,.06+u*(1-u)*2,cos(i*351)*u])*.63*s,[s*.019*(1-u*.8)]*3,'C6E9EA')
def frame(sec):
 for _,_,arr in types.values():arr.clear()
 wet=False;sky=(.55,.71,.78);sz=4;fov=49
 if sec<6:
  t=sec;deck(t,0,False);a=A([-1.69,.959,5.115]);k=smooth(t,.45,1.7)-smooth(t,4.18,5.26)
  v=a+A([.18*k,.19*k,-.04*k]);kit('Hook',v)
  eye=A([-.988,1.524,5.21+.06*sin(t)]);target=A([-1.71,1.065+.086*k,5.18]);sz=1.6;fov=42
  u=smooth(t,.9,3.27);j=smooth(t,3.75,4.98)
  bait=mix([-2.02,.973,5.25],v+Y*.045+Z*.055,u);bait[1]+=.14*sin(pi*u)
  ball(bait,(.052,.053,.058),'EB7753');ball(bait+Y*.006+X*.018,(.024,.043,.047),'FCC29B')
  left=bait+Z*.09+Y*.025+X*.023+j*(X*.13+Z*.18)
  glove([-.93,1.07,5.53],left,-Z-X*.2,u)
  right=v+Y*.116-Z*.064+X*.018+(1-k)*.06*X
  glove([-.96,1.015,4.86],right,Z-X*.4,k)
  line(v+.112*Y,[-2.3,1.14,5.22],.004,rope,.062)
 elif sec<12:
  t=sec-6;deck(t,-t*4.3);sz=15
  human(A([-.95,0,4.95]),-pi/2,.13*sin(t*4));human(A([-.75,.72,14.4]),0)
  u=smooth(t,0,1.22)
  flag=A([-3.48-1.26*u,1.36-2.52*u+.17*sin(t*3),5.22-t*1.19])
  kit('A',flag,rx(.14*sin(t*3)))
  g=A([-3.53,1.35,5.22]);line(g,flag,.026,rope,.31*u);kit('Weight',flag-Y*(.35+.65*u))
  if .93<t<1.9:bubbles(flag,t,1.6)
  for i in range(4):
   k=((t*.56+i*.25)%1)
   v=mix(g,flag,k)-Y*(.31*u*4*k*(1-k));rod(v,v-Y*.21,.009,rope);kit('Hook',v-Y*.34,I,1.3)
  eye=A([-7.5-t*1.22,3.18+.47*t,1.5-.99*t]);target=A([-2.26,.8,4.35+.14*t]);fov=57
 elif sec<18:
  t=sec-12;wet=True;sky=(.03,.29,.32);sz=7
  box([0,-.18,0],[40,.3,40],'63715E')
  for i in range(95):
   obj('rock',[sin(854*i)*4,-.02,cos(i*55)*5],[.53,.21,.34],'66725C')
  k=smooth(t,.05,3.6);h=1.52-1.05*k
  for i in range(-4,4):
   v=A([.11*sin(i+t),h+.09*cos(i+t),i*1.37]);end=A([.11*sin(i+1+t),h+.09*cos(i+1+t),(i+1)*1.37])
   line(v,end,.013,rope,.075)
   b=v+A([.29+.05*sin(t+i),-.27,.16]);line(v,b,.006,cream,.067)
   kit('Hook',b-Y*.113,I,1.16);ball(b-Y*.086+.05*Z,[.065,.05,.064],'E87841')
  for i in range(82):ball((cos(i*77)*2,(t*.115+i*.477)%3,sin(77*i)*3),[.009]*3,'BBDFD2')
  u=smooth(t,1.4,5);fish(A([.66+.05*sin(t*2),.91-.73*u,-2.05+1.84*u]),t,False,ry(-.47),.93)
  fish(A([-.73,.22,2.5-.53*t]),t*.7,True,ry(pi),1.13)
  eye=A([2.24,1.83-.91*k,1.67-.32*t]);target=A([.08,h-.12,0]);fov=47
 elif sec<26:
  t=sec-18;sz=8
  if t<4:
   deck(t,0);human(A([-.9,0,4.86]),-pi/2,.135*sin(t*3))
   v=A([-6.3, -1.25, 5.3]);g=A([-3.53,1.34,5.22])
   line(g,v,.025,brass,.021+.027*sin(t*34))
   eye=A([-6.77,2.02,3.22+.14*t]);target=A([-2.94,1.13,5.2])
   fov=57
  else:
   u=smooth(t,4.12,6.8);deck(t,-min(1.9,t-4)*4.6)
   human(A([-.9,0,4.89]),-pi/2,.07);human(A([-.75,.72,14.35]),0)
   g=A([-3.53,1.35,5.22]);v=A([-6.32+2.66*u,-1.14,5.3-3.6*u])
   line(g,v,.031,brass,.05+sin(pi*u)*.91)
   for i in range(4):ball(mix(g,v,i/4)-Y*(sin(pi*u)*.91+.05)*4*i/4*(1-i/4),[.077]*3,cream)
   eye=A([-10,7.3,4.64-2.35*u]);target=A([-2,1,5.65]);sz=16;fov=57
 else:
  t=sec-26;deck(t,t*3.22 if t<3.9 else 12.56)
  u=smooth(t,0,4.32);k=smooth(t,4.32,6.45);a=smooth(t,6.45,7.58)
  p=A([-4.12+.36*u+1.71*k,-1.57+3.12*u+.51*sin(pi*k)-.31*k,5.28])
  roll=.48*sin(10*t)*(1-k)+.13*sin(t*17)
  r=rz(roll)@rx(-.67*(1-u))@ry(.16*sin(t*7)*(1-k))
  fish(p,t,True,r,1.22)
  if .36<t<1.92:bubbles(A([-4,-1.2,5.22]),t,1.5)
  sling=p-.11*Y-Y*(1-smooth(t,1.56,3.43))*.57;kit('Sling',sling,I,1.24)
  hook=p+r@A([.04,.04,.49])+a*(Y*.27+X*.17)
  kit('Hook',hook,I,1.21);line(hook+Y*.139,[-3.54,1.35,5.22],.009,rope,.09+.25*k)
  if t<4.32:eye=A([-6.07,1.44+u*.89,6.55]);target=p+.24*Y;sz=5;fov=49
  else:
   eye=A([-.91,1.81,5.91]);target=p+Z*.11;fov=56;sz=4
   glove([-.92,1.13,6.08],hook+Y*.125+X*.049,-Z,1)
   glove([-.96,1.03,4.92],sling+X*.24-Z*.27+Y*.204,-X,.86)
   rod(sling+.21*X-.29*Z,sling+.8*X-.29*Z,.023,brass)
 return render(sec,eye,target,sky,sz,fov,wet)
def render(sec,eye,target,sky,sz,fov,wet=False):
 sun=unit(A([-.52,.83,.38]))
 sm=np.diag([2/sz,2/sz,-.032,1.])@look(target+sun*25,target);sm[2,3]-=.8
 a=1/tan(fov*pi/360);m=A([[a*H/W,0,0,0],[0,a,0,0],[0,0,-1.0002,-.042],[0,0,-1,0]])@look(eye,target)
 for j,pr in enumerate([dp,program]):
  if not j:shadow.use();shadow.clear(depth=1)
  else:
   screen.use();screen.clear(*sky,depth=1);depth.use(0)
   pr['eye'].value=tuple(eye);pr['sun'].value=tuple(sun);pr['wet'].value=float(wet)
   pr['sm'].write(sm.T.astype('f').tobytes())
  pr['m'].write((m if j else sm).T.astype('f').tobytes());pr['t'].value=sec
  for name,(buf,vao,arr) in types.items():
   if not arr or (not j and name=='water'):continue
   if not j or name=='water':buf.write(A(arr,'f').tobytes())
   vao[j].render(instances=len(arr))
 return Image.frombytes('RGB',(W,H),screen.read(components=3),'raw','RGB',0,-1)
def audio():
 rate=24000
 samples=np.zeros((rate*34,2))
 def cue(n,start,duration,gain,pan=0,pitch=1):
  hz,w=wavfile.read('sounds/'+n+'.wav')
  w=w.astype(float);w=w/max(1,np.abs(w).max())
  count=int(duration*rate);u=np.arange(count)
  y=np.interp(u*hz/rate*pitch%len(w),np.arange(len(w)),w)
  y*=np.minimum(1,np.minimum(u,count-u)/min(2400,count*.13))*gain
  i=int(start*rate);samples[i:i+count]+=y[:,None]*[1-pan*.65,1+pan*.65]
 for start,end in [(0,12),(18,34)]:
  cue('Water',start,end-start,.16,.28)
  cue('Exhaust',start,end-start,.155,-.31,.83)
  cue('Rigging',start,end-start,.046,-.1)
 for t in [1.43,3.38,4.96,6.15,19.65,21.83,24.96,30.22,32.71,33.51]:cue('Latch',t,.41,.29,-.23)
 for t,d,pit in [(6.14,5.86,.97),(18,1.6,.68),(20.24,.65,.55),(22.2,1.81,.89),(25.16,5.01,1.04)]:cue('Winch',t,d,.31,-.41,pit)
 for t in [7.04,27.14,28.24]:cue('Slap1',t,.92,.43,.43)
 for t in [19.4,20.89,24.2,30.11]:cue('Shift',t,.47,.42,-.22)
 for t in [28.1,28.85,30.8,31.74,32.84]:cue('Fish0',t,.61,.29,.18)
 cue('Water',12,6,.31,.1,.31);cue('Spray',12.33,5.37,.14,-.27,.38)
 wavfile.write('bed.wav',rate,(np.tanh(samples*1.52)*32000).astype('int16'))
def movie():
 audio()
 dest='Needle-Sound-1.6.mp4'
 stream=sp.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','bed.wav','-c:v','libx264','-crf','18','-threads','3','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',dest],stdin=sp.PIPE)
 fonts=[ImageFont.truetype('/usr/share/fonts/truetype/open-sans/OpenSans-'+f+'.ttf',s) for f,s in [('Bold',16),('Bold',25),('Regular',20)]]
 chapters=[(0,'01    BAIT THE RACK','Lift 06 by the leader.','Pinch one portion onto the hook.','Park it in the sixth slot.'),
 (6,'02    SET FROM A','Deck   /   Yellow flag away.','Helm   /   Steady ahead.','Keep space between the leaders.'),
 (12,'03    ON THE BOTTOM','The weighted line sinks.','Each hook starts fishing as it settles.','A cod turns toward the bait.'),
 (18,'04    SNAG AT 07','Rail   /   Seven’s stuck. Brake on.','Rail   /   Still holding. Turn into the lead.','Helm   /   Lined up. Ease out, then test.'),
 (26,'05    HALIBUT ON 06','Rail   /   Seven’s clear. Six is kicking.','Deck   /   Cradle underneath. Take the weight.','Rail   /   Lift the hook free.')]
 for i in range(34*FPS):
  t=i/FPS;im=frame(t);draw=ImageDraw.Draw(im,'RGBA')
  j=max(k for k,c in enumerate(chapters) if t>=c[0]);c=chapters[j];v=t-c[0]
  cue=c[2+int(v>[1.72,1.61,1.79,2.05,2.96][j])+int(v>[4.21,3.71,4.01,4.26,6.26][j])]
  draw.rectangle((0,0,W,48),(7,26,34,225));draw.text((26,12),'NEEDLE SOUND     /     BLUE HERON B2                                      ',font=fonts[0],fill='#F5D582')
  draw.text((W-26,12),'OFFLINE 3D PREVIEW    /    1.6',anchor='ra',font=fonts[0],fill='#EFF4F4')
  draw.rectangle((0,H-72,W,H),(5,24,31,238))
  draw.text((25,H-57),c[1],font=fonts[1],fill='#F6C159');draw.text((W-26,H-53),cue,font=fonts[2],fill='white',anchor='ra')
  draw.rectangle((0,H-5,W*t/34,H),'#E5A441')
  if j==3:
   load=(.84+.045*sin(35*t)) if v<4.24 else .84-.76*smooth(v,4.24,6)+.21*smooth(v,6.3,7.42)
   draw.rectangle((28,72,314,146),(5,24,31,215));draw.text((42,82),'07    /    LINE LOAD',font=fonts[0],fill='white')
   draw.rectangle((42,117,298,130),'#56676A');draw.rectangle((42,117,42+256*load,130),'#FF7248' if load>.65 else '#5BD2C2')
  stream.stdin.write(im.tobytes())
 stream.stdin.close();assert stream.wait()==0
if __name__=='__main__':movie()
