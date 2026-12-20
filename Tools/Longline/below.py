"""Offline camera for the BottomWatch drill. From repository root after --bottom."""
import numpy as np, moderngl as gl, struct, sys, subprocess as sp
from PIL import Image,ImageDraw,ImageFont
from math import pi,sin,cos,tan,sqrt
from pathlib import Path
from scipy.ndimage import gaussian_filter1d as smooth
from functools import lru_cache
a=np.array
W,H=1280,720
rng=np.random.default_rng(1542)
def norm(q):return q/np.maximum(.000001,np.linalg.norm(q,axis=-1,keepdims=True))
def view(o,d):
 z=norm(o-d);x=norm(np.cross([0,1,0],z));y=np.cross(z,x)
 m=np.eye(4);m[:3,:3]=a([x,y,z]);m[:3,3]=-m[:3,:3]@o
 return m
def RX(b):return a([[1,0,0],[0,cos(b),-sin(b)],[0,sin(b),cos(b)]])
def RY(b):return a([[cos(b),0,sin(b)],[0,1,0],[-sin(b),0,cos(b)]])
def RZ(b):return a([[cos(b),-sin(b),0],[sin(b),cos(b),0],[0,0,1]])
art=Path('Assets/Minnow/Longline/Specimens')
trace=np.loadtxt('bottom.csv',delimiter=',').reshape(-1,6,43)
ctx=gl.create_standalone_context(backend='egl')
fb=ctx.simple_framebuffer((W,H))
shadow=ctx.depth_texture((1024,1024));shadow.repeat_x=shadow.repeat_y=False
sf=ctx.framebuffer(depth_attachment=shadow)
ctx.enable(gl.DEPTH_TEST)
vs="""#version 330
uniform mat4 vp,sun;in vec3 pos,nor,col;out vec3 N,C,P,L;
void main(){gl_Position=vp*vec4(pos,1);N=nor;C=col;P=pos;L=(sun*vec4(pos,1)).xyz*.5+.5;}"""
fs="""#version 330
in vec3 N,C,P,L;out vec4 frag;
uniform vec3 eye;uniform sampler2D skin,grain;uniform sampler2DShadow sm;uniform float t;
void main(){
 vec3 D=P-eye,v=normalize(-D),n=normalize(N),l=normalize(vec3(-.38,1.,.25));
 float dist=length(D);
 vec2 q=P.xz+vec2(.38,-.25)*P.y;
 vec3 fog=mix(vec3(.025,.132,.155),vec3(.072,.475,.537),smoothstep(-.55,.76,-v.y));
 float beam=sin(17.*v.x+7.*v.y+.28*t+sin(v.z*11.+t*.09));
 fog+=vec3(.02,.043,.04)*beam;
 vec3 base=C;
 if(C.x< -1.5){frag=vec4(fog,1);return;}
 float metallic=0.,shine=.11;
 if(C.x<-.8){
   vec3 g=texture(grain,P.xz*.57).rgb;
   float beds=.5+.5*sin(P.x*9.+P.z*15.+2.8*g.b+1.2*sin(P.x*3.));
   base=mix(vec3(.17,.18,.146),vec3(.64,.57,.41),.34*g.g+.33*g.b+.24*g.r+.09*beds);
   base*=.71+.5*g.r+.25*(g.b-.5);
   n=normalize(vec3(g.r-.5,1.,g.g-.5));shine=.032;
 }else if(C.x<0.){
   base=texture(skin,C.yz).rgb;shine=.243;
   base=pow(base,vec3(1.13))*1.22;
 }else if(C.b>C.r&&C.b>.5){metallic=.36;shine=.78;}
 if(dot(n,v)<0.)n=-n;
 float sh=1.;
 if(max(abs(L.x-.5),abs(L.y-.5))<.495){
  sh=texture(sm,L-vec3(.001,.001,.0015))+texture(sm,L-vec3(-.001,.001,.0015))
    +texture(sm,L-vec3(.001,-.001,.0015))+texture(sm,L-vec3(-.001,-.001,.0015));
  sh=.22+.195*sh;
 }
 vec2 uv=q*vec2(5.,8.);
 float w=sin(uv.x+t*.74+1.4*sin(uv.y*.85+t*.45))+sin(uv.y-t*.54+.91*cos(uv.x*.7+t*.57));
 float ripple=.93+.18*w+.36*exp(-12.*abs(w-.43));
 float diff=max(0.,dot(l,n));
 float rim=pow(1.-max(0.,dot(n,v)),3.);
 float spec=pow(max(0.,dot(n,normalize(l+v))),25.+metallic*100.);
 vec3 c=base*(vec3(.41,.53,.56)+sh*diff*ripple*vec3(.71,.75,.65)+n.y*.08);
 c+=shine*(vec3(.94,1.,1.)*spec*sh+rim*vec3(.36,.66,.7));
 c*=vec3(.94,1.07,1.08);
 c=mix(fog,c,exp(-max(0.,dist-.5)*vec3(.24,.158,.132)));
 vec2 u=gl_FragCoord.xy/vec2(1280,720)-.5;
 frag=vec4(c*(1.04-.65*dot(u,u)),1);
}"""
p=ctx.program(vertex_shader=vs,fragment_shader=fs)
spg=ctx.program(vertex_shader='#version 330\nuniform mat4 sun;in vec3 pos;void main(){gl_Position=sun*vec4(pos,1);}',fragment_shader='#version 330\nvoid main(){}')
for key,j in [('skin',0),('grain',1),('sm',2)]:p[key].value=j
from scipy.ndimage import gaussian_filter
noise=rng.normal(size=(1024,1024))
grain=[]
for k in [0,2,19]:
 g=gaussian_filter(noise,k,mode='wrap');grain.append(np.clip(120+g/g.std()*54,0,255))
sand=ctx.texture((1024,1024),3,np.stack(grain,axis=-1).astype('u1').tobytes());sand.build_mipmaps()
def mat(prog,key,m):prog[key].write(m.T.astype('f4').tobytes())
class Object:
 def __init__(self,verts,idx):
  self.buf=ctx.buffer(verts.astype('f4').tobytes());ix=ctx.buffer(idx.astype('i4').tobytes())
  self.vao=ctx.vertex_array(p,[(self.buf,'3f 3f 3f','pos','nor','col')],ix)
  self.sh=ctx.vertex_array(spg,[(self.buf,'3f 24x','pos')],ix)
class Fish:
 def __init__(self,k):
  self.flat=k=='Halibut'
  im=Image.open(art/(k+'.png')).convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
  self.skin=ctx.texture(im.size,3,im.tobytes());self.skin.build_mipmaps()
  with open(art/(k+'.bytes'),'rb') as f:
   n,m=struct.unpack('<ii',f.read(8));self.b=b=np.fromfile(f,'<f4',42).reshape(14,3)
   self.v=v=np.fromfile(f,'<f4',n*9).reshape(-1,9)
   faces=np.fromfile(f,'<i4',m*4).reshape(-1,4)
  self.obj=Object(v,faces[:,:3])
  x=v[:,0];ix=np.clip(np.searchsorted(b[:8,0],x)-1,0,6)
  w=np.clip((x-b[ix,0])/(b[ix+1,0]-b[ix,0]),0,1)
  spec=v[:,8]>=0;ix[spec]=v[spec,8];w[spec]=0
  self.i,self.j,self.w=ix,np.minimum(ix+1,13),w[:,None,None]
 def pose(self,r):
  mats=np.zeros((14,3,4),'f4')
  for j,b in enumerate(self.b):
   rot=RZ if ((j<8 or j in (11,12)) and self.flat or j==8 and not self.flat or j==13) else RY
   m=mats[j-1 if 0<j<8 else 0]
   rr=m[:,:3] if j else np.eye(3)
   pos=rr@b+m[:,3]
   mats[j,:,:3]=rr@rot(np.deg2rad(r[29+j]));mats[j,:,3]=pos-mats[j,:,:3]@b
  tr=mats[self.i]*(1-self.w)+mats[self.j]*self.w
  R=RY(r[11])@RZ(r[12])@RX(r[13]);u=self.v;out=np.empty_like(u)
  for c in (0,3):out[:,c:c+3]=np.einsum('ijk,ik->ij',tr[:,:,:3],u[:,c:c+3])@R.T
  out[:,:3]=(out[:,:3]+tr[:,:,3]@R.T)*r[17]+r[8:11]
  out[:,6]=-.5;out[:,7:]=u[:,6:8]
  self.obj.buf.write(out.tobytes());self.skin.use()
  return out[:,1].min()
cod,flat=Fish('Cod'),Fish('Halibut')
if 'check' in sys.argv:
 for i in [0,1,5]:
  fish=flat if i==5 else cod
  vals=[(fish.pose(r),r[0]/50) for r in trace[:,i] if r[18] and r[9]<1.6]
  print(i,min(vals),flush=True)
  assert min(vals)[0]>0, "Seabed penetration"
 sys.exit()

@lru_cache(None)
def grid(n,k):
 j=(np.arange(n-1)[:,None]*k+np.arange(k)).ravel()
 l=j+1-(j%k==k-1)*k
 return np.stack([j,l,l+k,l+k,j+k,j],axis=-1).ravel()
def batch():
 global vert,face,num
 vert=[];face=[];num=0
def add(v,n,c,i):
 global num
 m=np.empty((v.size//3,9),'f4');m[:,:3]=v.reshape(-1,3);m[:,3:6]=n.reshape(-1,3);m[:,6:]=c
 vert.append(m);face.append(i+num);num+=len(m)
def finish():return Object(np.vstack(vert),np.concatenate(face))
@lru_cache(None)
def unit(k):
 u,v=np.meshgrid(np.arange(k)*2*pi/k,np.linspace(-pi/2,pi/2,k//2+1))
 return np.stack([np.cos(u)*np.cos(v),np.sin(v),np.sin(u)*np.cos(v)],-1).reshape(-1,3),grid(k//2+1,k)
def egg(o,sz,c,k=12):
 n,ix=unit(k);add(o+n*sz,norm(n/sz),c,ix)
def tube(points,rad,c,k=8):
 m=a(points);d=norm(np.gradient(m,axis=0));u=norm(np.cross(d,np.eye(3)[np.argmin(np.max(abs(d),axis=0))]));v=np.cross(d,u)
 b=np.arange(k)[:,None]*2*pi/k
 n=u[:,None]*np.cos(b)+v[:,None]*np.sin(b)
 add(m[:,None]+n*np.asarray(rad).reshape(-1,1,1),n,c,grid(len(m),k))
batch()
add(a([[-80,0,-80],[-80,0,80],[80,0,80],[80,0,-80]]),a([[0,1,0]]*4),[-1,0,0],a([0,1,2,2,3,0]))
egg(a([0,0,12]),[47,43,51],[-2,0,0],20)
ground=finish()
batch()
for j in range(5450):
 x,z=rng.uniform(-3.4,5.3),rng.uniform(-5,34)
 r=.003+.069*rng.random()**5
 if abs(x-1.14)<1.27:r*=.58
 color=rng.uniform(.13,.49)*a([1.10,1,.86])
 if j%17==0:color=a([.74,.67,.5])
 egg(a([x,0,z]),r*rng.uniform([.8,.21,.55],[1.55,.72,1.27]),color,6)
for i in range(160):
 x=rng.choice([-1,1])*rng.uniform(1.95,3.4)+.56;z=rng.uniform(-4,32)
 for j in range(4):
  h=rng.uniform(.06,.43);q=rng.uniform(-.25,.25)
  tube([[x,0,z],[x+q*.31,h*.4,z+.02],[x+q*.76,h*.8,z+.035],[x+q+.06,h,z+.1]],[.006,.025,.013,.001],[.22,.285,.1],4)
chunks=[]
# Bin the static gravel by world Z so the camera only processes nearby stones.
start=0
groups={}
for v,f in zip(vert,face):
 groups.setdefault(round(v[0,2]/2)*2,[]).append((v,f-start));start+=len(v)
for z,items in groups.items():
 batch()
 for v,idx in items:add(v[:,:3],v[:,3:6],v[:,6:],idx)
 chunks.append((z,finish()))
dust=ctx.program(vertex_shader="""#version 330
uniform mat4 vp; uniform vec3 eye,stir;uniform float t,age;in vec4 dotp;out vec4 c;
void main(){
vec3 u=dotp.xyz;float k=dotp.w;
vec3 v=mod(u*8.+vec3(t*.084+.057*sin(t+u.z*6.),.042*t,u.x*.04)-eye+4.,8.)-4.;
float size=1.25+k*2.8;
float alpha=.53*k*smoothstep(0.,.49,length(v))*(1.-smoothstep(2.,4.,length(v)));
c=vec4(.73,.91,.81,alpha);
if(gl_VertexID<420){
float f=clamp(age,0.,1.);
v=stir+vec3((u.x-.5)*(.67+f)+age*.16,.012+u.y*(.015+.32*f),(u.z-.5)*(.36+.57*f))-eye;
size=16.+k*44.;c=vec4(.56,.54,.41,.093*max(0.,1.-age*.61)*smoothstep(0.,.19,age));
}
gl_Position=vp*vec4(v+eye,1);gl_PointSize=clamp(size/max(.12,gl_Position.w),1.,70.);
}""",fragment_shader="""#version 330
in vec4 c;out vec4 color;
void main(){float q=length(gl_PointCoord-.5);color=vec4(c.rgb,c.a*(1.-smoothstep(.02,.5,q)));}""")
points=ctx.simple_vertex_array(dust,ctx.buffer(rng.random((5200,4)).astype('f4').tobytes()),'dotp')
metal=[.71,.79,.83];brass=[.97,.57,.18];twine=[.93,.91,.73]
def rig(rows,i,t,one):
 batch()
 u=np.linspace(0,1,52)[:,None]
 for j,r in enumerate(rows):
  if r[25]!=1:continue
  knot=r[2:5];e=r[5:8]
  if j==int(r[24]):
   pt=r[26:29] if t>22 else knot+[0,0,-7]
  else:pt=rows[j-1,2:5]
  if j==5 and t<22:tube([knot,knot+[0,0,7]],.015,[.52,.36,.16])
  rope=knot+(pt-knot)*u
  if abs(pt[1]-knot[1])<.45:rope[:,0]+=.19*np.sin(u[:,0]*pi)
  tube(rope,.016,[.52,.33,.13])
  if j!=i and one:continue
  egg(knot,[.037,.036,.071],brass)
  tube([knot+[0,0,-.129],knot+[0,0,-.073]],.021,[.98,.24,.06])
  eye=e+[-.052,.033,.014]
  gap=eye-knot
  sag=max(0,.94**2-gap@gap)**.5
  bow=norm(np.cross(gap,[0,-1,.03]))
  chain=knot+gap*u+np.sin(pi*u)*sag*(bow*.414+[0,-.155,.01*sin(t*3)])
  chain[:,1]=np.maximum(.012,chain[:,1])
  tube(chain,.0054,twine)
  tube(chain[3:8],.0095,metal)
  # Eye, shank and tapered return point at the lip.
  b=np.linspace(0,pi*2,17)
  tube(eye+.013*np.stack([np.cos(b),np.sin(b),b*0],1),.0038,metal)
  b=np.linspace(pi,2*pi+.8,20)
  path=e+np.stack([-.018+.034*np.cos(b),-.019+.032*np.sin(b),.014+0*b],1)
  tube(np.vstack([eye,path]),np.r_[np.full(16,.0054),np.linspace(.005,.0004,5)],metal)
  if r[19]:
   for k in range(5):
    egg(e+[-.03+.013*k,-.021+.006*sin(k*2),.017],[.02,.032-.002*k,.022],[1,.31+.081*(k%2),.145])
    egg(e+[-.03+.013*k,-.005,.029],[.008,.015,.011],[1,.75,.46])
  if j==0 and 6.7<=t<7.37:
   egg(r[8:11]+[-.016,0,.018],[.025,.018,.014],[1,.38,.195])
 return finish()

# Screen seconds, local hook, trace clock. The bites and lift are slowed down.
shots=[
 (0,0,[0,3.8,5.2],[.3,3.0,4.12],"The groundline settles","The weighted line lands first. The bait drifts down after it."),
 (5.2,0,[0,1.35,2.65,4],[5.14,6.31,6.97,7.94],"Bait thief","A small cod takes the bait and leaves a bare hook."),
 (9.2,1,[0,2.6,4.0,6],[8.23,11.15,11.82,13.47],"Pacific cod","A quick strike pulls the slack out of the leader."),
 (15.2,5,[0,3.2,4.8,7],[13.53,17.75,18.46,20.44],"Pacific halibut","The halibut glides in low and turns against the hook."),
 (22.2,1,[0,1.1,7.4],[23.42,24.7,30.16],"Cod on the line","Short bursts swing the leader from side to side."),
 (29.6,5,[0,1.3,9.4],[45.68,47.16,55.34],"Halibut under load","Watch the body roll as the line lifts clear of the bottom.")]
def shot(t):
 k=max(j for j,q in enumerate(shots) if q[0]<=t)
 t0,i,keys,vals,title,sub=shots[k];s=t-t0
 time=np.interp(s,keys,vals);n=round(time*50)-1
 return k,i,s,time,n,title,sub
def camera(k,i,s,r,n):
 e=r[5:8];f=r[8:11];tie=r[2:5]
 if k==0:
  u=s/5.2
  target=tie+[.52,.25+.15*sin(u*pi),.76-.68*u]
  offset=a([2.3-1.8*u,1.05-.32*u,3.43-1.8*u])
 elif k<=3:
  L=r[17]
  target=e+[.34*L,.065,0]+(f-e)*.36
  if k==1:
   target[0]=max(.92,target[0]);target[1]=max(.195,target[1])
   offset=[-.24+s*.13,.32,1.14+.07*cos(s*1.5)]
  elif k==2:offset=[-.32+.098*s,.37,1.19+.46*min(1,abs(s-3.4)*.47)]
  else:offset=[-.47+.105*s,1.34+.29*cos(s*.78),1.26-.29*cos(s*.78)]
 else:
  rows=trace[n-11:n+12,i]
  eye=rows[:,5:8].mean(0);knot=rows[:,2:5].mean(0)
  height=max(0,min(1,eye[1]-.1))
  target=eye*.79+knot*.21+[r[17]*.32,.045-height*r[17]*.33,0]
  if k==4:offset=[.46*sin(.79*s),.49-.63*height,1.85+.14*cos(s*1.9)]
  else:offset=[-.52+.81*sin(s*.41),1.68-.93*height,1.68+.78*height]
 return target+a(offset),target
@lru_cache(None)
def font(sz,style):
 name=['inter/Inter_400Regular','inter/Inter_700Bold','barlow-condensed/BarlowCondensed_700Bold'][style]
 return ImageFont.truetype('/usr/share/fonts/truetype/artifacts/'+name+'.ttf',sz)
fade=Image.new('RGB',(W,H),'#02131d')
y=np.arange(H)
mask=Image.fromarray((np.clip(np.maximum(1-y/112,(y-525)/183),0,1)[:,None]**1.36*218*np.ones((1,W))).astype('uint8'))
def draw(t):
 k,i,s,time,n,title,sub=shot(t)
 rows=trace[n];r=rows[i]
 eye,target=camera(k,i,s,r,n)
 proj=np.zeros((4,4));proj[0,0]=1.62;proj[1,1]=2.88;proj[2,2:]=[-1.0003,-.042];proj[3,2]=-1
 vp=proj@view(eye,target)
 light=np.diag([.41,.41,-.085,1.])@view(target+a([-.38,1,.25])*0.1,target)
 g=rig(rows,i,time,k>0);objs=[g]
 if r[18] and k:
  fish=flat if i==5 else cod;fish.pose(r);objs.append(fish.obj)
 sf.use();sf.clear(depth=1);mat(spg,'sun',light)
 for obj in objs:obj.sh.render()
 fb.use();fb.clear();mat(p,'vp',vp);mat(p,'sun',light);p['eye'].value=eye;p['t'].value=time
 sand.use(1);shadow.use(2);ctx.depth_func='<'
 for obj in objs:obj.vao.render()
 if target[1]<4.6:
  for z,obj in chunks:
   if abs(z-target[2])<5:obj.vao.render()
 ground.vao.render()
 ctx.enable(gl.BLEND|gl.PROGRAM_POINT_SIZE)
 mat(dust,'vp',vp);dust['eye'].value=eye;dust['t'].value=time
 dust['stir'].value=tuple([r[2]+(.7 if k else 0),0,r[4]])
 dust['age'].value=float(time-[3,6.7,11.6,18.2,24.85,47.52][k]);points.render(gl.POINTS)
 ctx.disable(gl.BLEND)
 g.sh.release();g.vao.release();g.buf.release()
 im=Image.frombytes('RGB',(W,H),fb.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
 im.paste(fade,mask=mask)
 d=ImageDraw.Draw(im)
 cream='#fff9e8';copper='#ffbb67';teal='#94e1d4'
 def txt(x,y,b,sz,style=0,c=cream,anchor='lm'):
  d.text((x,y),b,font=font(sz,style),anchor=anchor,fill=c,stroke_width=1,stroke_fill='#0c252c')
 txt(50,43,'NEEDLE SOUND',25,2);txt(205,44,'/    LONGLINE     1.6',16,1,teal)
 txt(1230,44,'OFFLINE  3D  PREVIEW',16,1,cream,'rm')
 txt(50,573,['01     /     SET','02     /     HOOK  01','03     /     HOOK  02','04     /     HOOK  06','05     /     HAUL   •   02','06     /     HAUL   •   06'][k],17,1,copper)
 txt(48,612,title,40,1);txt(50,661,sub,22)
 if k>=4:
  txt(1230,603,'LEADER STRAIN',16,1,teal,'rm')
  for j in range(24):
   d.rectangle((972+11*j,631,978+11*j,651),fill=(teal if j<17 else copper) if j<r[21]*24 else '#33505a')
 else:
  txt(1230,651,'9 m   /   SAND & GRAVEL',16,1,teal,'rm')
 if t>38.48:im=Image.blend(im,fade,(t-38.48)/.52)
 return im
if __name__=='__main__':
 if 'test' in sys.argv:
  for i,x in enumerate(map(float,sys.argv[2:])):draw(x).save('still%02d.jpg'%i,quality=93)
 else:
  part=int(sys.argv[1]) if len(sys.argv)>1 else 0
  pieces=int(sys.argv[2]) if len(sys.argv)>2 else 1
  out=sp.Popen(f'ffmpeg -loglevel error -y -f rawvideo -s 1280x720 -pix_fmt rgb24 -r 25 -i - -an -c:v libx264 -preset veryfast -crf 16 -threads 2 -pix_fmt yuv420p silent{part}.mp4'.split(),stdin=sp.PIPE)
  for i in range(975*part//pieces,975*(part+1)//pieces):
   out.stdin.write(draw(i/25).tobytes())
   if not i%25:print(i,flush=True)
  out.stdin.close();assert out.wait()==0
