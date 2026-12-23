"""Offline GL replay of the portable capture. Use repository root and supply the staging directory."""
import math,sys,struct,io,os,subprocess
from pathlib import Path
from math import sin,cos,pi
from PIL import Image
import moderngl as gl
import numpy as np
here=Path(sys.argv[1]);res=Path('Assets/Minnow/Resources/Engineering')
w,h=1280,720
ctx=gl.create_standalone_context(backend='egl')
ctx.enable(gl.DEPTH_TEST)
fbo=ctx.simple_framebuffer((w,h),components=3)
depth=ctx.depth_texture((1536,1536));depth.compare_func='';depth.repeat_x=depth.repeat_y=False;depth.use(1)
shadow=ctx.framebuffer(depth_attachment=depth)
vert="""#version 330
uniform mat4 obj,vp,light;
in vec3 pos,norm;in vec2 uv;out vec2 tex;out vec3 point,N;out vec4 shadow;
void main(){vec4 wp=obj*vec4(pos,1.);point=wp.xyz;tex=uv;N=mat3(obj)*norm;gl_Position=vp*wp;shadow=light*wp;}
"""
frag="""#version 330
uniform sampler2D albedo,depth;uniform vec3 eye,tint;uniform float glow;
in vec3 point,N;in vec2 tex;in vec4 shadow;out vec4 colour;
void main(){
 vec3 n=normalize(N); vec3 l=normalize(vec3(-.55,1.25,1.5));
 vec3 v=normalize(eye-point);vec3 halfdir=normalize(v+l);
 vec3 surf=tint.x<0.?texture(albedo,tex).rgb:tint;
 vec3 sp=shadow.xyz*.5+.5;float shade=0.;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
 shade+=smoothstep(-.0005,.0004,texture(depth,sp.xy+.00094*vec2(i,j)).r-sp.z+.00091)/9.;
 float lambert=max(0.,dot(l,n));float spec=pow(max(0.,dot(n,halfdir)),44.);
 vec3 fill=vec3(.51,.63,.7)*(.89+.23*n.y+.06*n.x);
 vec3 key=vec3(.69,.56,.40)*shade*(lambert+.1);
 vec3 lit=surf*(fill+key)+spec*shade*vec3(.27,.22,.14);
 lit+=vec3(.42,.62,.78)*.23*pow(1.-max(0.,dot(n,v)),3.);
 lit+=vec3(.08,.105,.12)*max(0.,dot(n,normalize(vec3(.67,-.2,.34))));
 lit+=surf*glow;
 vec2 q=gl_FragCoord.xy/vec2(1280.,720.)-.5;
 lit*=1.-.64*dot(q,q);
 colour=vec4(lit,1.);
}"""
prog=ctx.program(vertex_shader=vert,fragment_shader=frag)
sp=ctx.program(vertex_shader=vert,fragment_shader='#version 330\nvoid main(){}')
prog['depth']=1;prog['albedo']=0
def mat(m):return np.array(m,'f4').T.tobytes()
def norm(v):return v/np.linalg.norm(v)
def look(eye,at,roll=0):
 Z=norm(eye-at);X=norm(np.cross([sin(roll),cos(roll),0],Z));Y=np.cross(Z,X);out=np.eye(4)
 out[:3,:3]=[X,Y,Z];out[:3,3]=-out[:3,:3]@eye;return out
def xform(p,rz=0,rx=0,s=1):
 a=rz*pi/180;b=rx*pi/180
 m=np.array([[cos(a),-sin(a),0,p[0]],[sin(a)*cos(b),cos(a)*cos(b),-sin(b),p[1]],[sin(a)*sin(b),cos(a)*sin(b),cos(b),p[2]],[0,0,0,1.]])
 m[:3,:3]*=s;return m
def va(buf):
 return (ctx.vertex_array(sp,[(buf,'3f 20x','pos')]),ctx.vertex_array(prog,[(buf,'3f 3f 2f','pos','norm','uv')]))
def pack(name):
 data=(res if name not in ['Set','Leak','Sump'] else here)/(name+'.bytes')
 out={}
 with data.open('rb') as f:
  size,total=struct.unpack('<ii',f.read(8));im=Image.open(io.BytesIO(f.read(size)))
  tex=ctx.texture(im.size,3,im.tobytes(),alignment=1);tex.build_mipmaps();tex.anisotropy=4
  for j in range(total):
   key=f.read(24).rstrip(b'\0').decode()
   x,y,z,count=struct.unpack('<3fi',f.read(16));buf=ctx.buffer(f.read(count*32))
   out[key]=([x,y,z],va(buf),tex)
 return out
sets=[pack(k) for k in ['Board','Drum','Line','Service','Leak','Set','Sump','Seal']]
light=np.diag([.61,.78,-.30,1.])@look(np.array([-.55,1.25,1.5]),np.zeros(3))
light[2,3]-=.6;prog['light'].write(mat(light));sp['vp'].write(mat(light))
hands=[ctx.buffer(reserve=6144*32) for i in range(5)];bindings=list(map(va,hands))
def frames():
 f=(here/'frames.bin').open('rb')
 for num in range(960):
  info=struct.unpack('<24f',f.read(96));m=struct.unpack('<i',f.read(4))[0];arm=[]
  if m:
   xyz=np.frombuffer(f.read(12*m),'<f4').reshape(-1,3)
   for _ in range(5):
    n=struct.unpack('<i',f.read(4))[0]
    ids=np.frombuffer(f.read(n*2),'<u2');arm.append(xyz[ids])
  yield num,info,arm
def draw(num,info,arm):
 i,x,y,z,req,used,on,trip,warn,cut,turns,water,holes,pump,heat,blocked,clear,ready,priority,ask,bypass,held,patch,finished=info
 t=num/24;i=int(i);on=int(on);trip=int(trip)
 eye=np.array([x+.021*sin(1.58*t),y+.012*sin(2*t),z+.02*sin(.7*t)])
 aim=np.array([.019*sin(.9*t),-.046+.012*cos(t),0])
 if i==3:aim[1]=-.074
 if i==2:eye[0]+=.11*cos(t*.96)
 if i>=4:eye[0]+=.071*(1 if i==4 else -1)
 f=1/math.tan(math.radians([64,64,61,46,62,62][i]/2))
 project=np.array([[f*h/w,0,0,0],[0,f,0,0],[0,0,-1.01,-.06],[0,0,-1,0]])@look(eye,aim,.012*sin(t*1.4))
 prog['vp'].write(mat(project));prog['eye']=tuple(eye)
 items=[]
 show=dict(ready=ready,priority=priority,request=ask,buzz=warn,braked=not(on&1),primed=ready,cutlive=on&4,stopped=held,bypass=bypass,jam=0,hook=blocked and clear,wrench=patch,jet=1,**{f"weed{n}":blocked and n>=clear//80 for n in range(3)},flow=not blocked,hot=blocked,port=int(holes)&1,star=int(holes)&2,pump=pump)
 dials={'DEMAND':req/8,'BUS LOAD':used/6,'BILGE':water/100,'HEAT':heat/100,'WATER':water/100}
 for group in ([5,i] if i<3 else [6,3] if i==3 else [4,7]):
  for key,(pos,mesh,tex) in sets[group].items():
   pos=pos.copy();rz=rx=0;s=1;glow=0
   if key in show and not show[key]:continue
   if key in show and key not in ('weed0','weed1','weed2','hook','wrench','jet','flow','bypass'):glow=.53
   if key in dials:rz=120-240*min(1,dials[key])
   if key.startswith('lever'):pos[1]=-.186 if trip&(1<<int(key[-1])) else -.154 if on&(1<<int(key[-1])) else -.218
   if key.startswith('run'):
    if not on&(1<<int(key[-1])):continue
    glow=.55
   if key.startswith('flag') and not trip&(1<<int(key[-1])):continue
   if key.startswith('weed') and int(key[-1])==clear//80:pos[2]+=.0014*(clear%80)
   if key=='flow':rz=t*303
   if key=='tray':pos[0]+=.74*cut/400
   if key=='knife':pos[1]+=.058*sin(cut*.125664)
   if key=='spool':rx=turns*3
   if key.startswith('jet') and group==4:
    if not int(holes)&(1<<(i-4)):continue
    s=1+.18*sin(t*26+int(key[-1]))
    rz=4*sin(t*22+int(key[-1]))
   if group==7:
    # shortcut: the capture holds no bolt levels, so the plate shows once a bolt turns. Add PortPlate and StarPlate to show each one.
    fixed=not int(holes)&(1<<(i-4)) # This side is sealed.
    if not fixed and not patch or fixed and key in ('jet','wrench'):continue
    pos[2]+=.035
    if key=='wrench':pos[0]-=.165;pos[1]+=.1;rz=60-1.2*patch
   items.append((mesh,mat(xform(pos,rz,rx,s)),tex,(-1.,0.,0.),glow,-1))
 for k,a in enumerate(arm):
  if not len(a):continue
  n=-np.cross(a[1::3]-a[::3],a[2::3]-a[::3]);n/=np.maximum(.00000001,np.linalg.norm(n,axis=1))[:,None]
  n*=np.where(((eye-a[::3])*n).sum(axis=1)>0,1,-1)[:,None]
  v=np.column_stack((a,np.repeat(n,3,axis=0),np.zeros((len(a),2))))
  hands[k].write(v.astype('f4').tobytes())
  col=[(.91,.54,.066),(.91,.9,.76),(.065,.105,.12),(.86,.22,.055),(.27,.09,.052)][k]
  items.append((bindings[k],mat(np.eye(4)),None,col,0,len(a)))
 for j,(target,shader) in enumerate([(shadow,sp),(fbo,prog)]):
  target.use();target.clear(.08,.14,.16)
  for vao,m,tex,tint,glow,n in items:
   shader['obj'].write(m)
   if j:
    if tex:tex.use(0)
    shader['tint']=tint;shader['glow']=glow
   vao[j].render(vertices=n)
 return fbo.read(alignment=1)
if len(sys.argv)>2:
 for num,info,arm in frames():
  if num in map(int,sys.argv[2:]):
   buf=draw(num,info,arm)
   Image.frombytes('RGB',(w,h),buf,'raw','RGB',0,-1).save(here/f'f{num}.jpg',quality=92)
else:
 pipe=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','24','-i','-','-vf','vflip','-c:v','libx264','-threads','3','-preset','veryfast','-crf','15','-pix_fmt','yuv420p',str(here/'silent.mp4')],stdin=subprocess.PIPE)
 for num,info,arm in frames():
  pipe.stdin.write(draw(num,info,arm))
  if num%100==0:print(num,flush=True)
 pipe.stdin.close();assert pipe.wait()==0
