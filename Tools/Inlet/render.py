import os,sys,numpy as np,moderngl as gl,json,time,subprocess
from PIL import Image
from math import sin,cos,pi
W=int(os.getenv('W',1152));H=W*9//16
ctx=gl.create_standalone_context(backend='egl')
def vec(*a):return np.array(a,dtype='f')
def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-8)
def mat(eye,target,angle=50,ortho=0):
 z=unit(eye-target);x=unit(np.cross(z,vec(0,1,0)));y=np.cross(x,z)
 a=np.eye(4);a[:3,:3]=[x,y,z];a[:3,3]=-a[:3,:3]@eye
 if ortho:return np.diag([1/ortho,1/ortho,-1/240,1])@a
 f=1/np.tan(angle*pi/360)
 return np.array([[f*H/W,0,0,0],[0,f,0,0],[0,0,-1.00012,-.1],[0,0,-1,0]])@a
from village import village,shoreline
from pilot import pilot
reel=os.getenv('VILLAGE')
breeze=os.getenv('INLET_AIR')=='1'
pts=[]
def add(v,c,i):
 v=np.array(v,'f').reshape(-1,3,3);a,b,d=v.transpose(1,0,2);n=unit(np.cross(b-a,d-a))
 rgb=np.array(c,dtype='i').reshape(-1,1)
 rgb=(rgb>>np.array([16,8,0])&255)/255.
 pts.append(np.column_stack([v.reshape(-1,3),n.repeat(3,0),np.broadcast_to(rgb,(len(a)*3,3)),np.full(len(a)*3,i)]).astype('f'))
with open(os.getenv('INLET_DATA','scene.bin'),'rb') as file:
 N=int.from_bytes(file.read(4),'little')
 for i in range(N):
  v=np.fromfile(file,'f',int.from_bytes(file.read(4),'little')*4).reshape(-1,4)
  add(v[:,:3],v[:,3].copy().view('i'),i)
 anim=np.fromfile(file,'f').reshape(-1,N,4,4)
total=lambda:sum(len(p) for p in pts)
coast=total()
def box(p,dim,c,idx):
 a=np.array([[x,y,z] for x in [-1,1] for y in [-1,1] for z in [-1,1]])*np.array(dim)*.5+p
 add(a[[0,2,3,0,3,1,4,5,7,4,7,6,0,1,5,0,5,4,2,6,7,2,7,3,0,4,6,0,6,2,1,3,7,1,7,5]],c,idx)
box([-14,.19,-96],[5,.96,34],0x48585e,N)
for x in (-8,8):
 for z in (-84,-108):
  box([x,.33,z],[.71,2.14,.71],0xdf432a if x<0 else 0x158e6e,N)
  box([x,1.54,z],[.41,.42,.41],0xffda81,N)
quay=total()
for k,b in json.load(open('boat.json')).items():
 for key,a in b['faces'].items():
  if key=='30617B':continue
  c={'Resin':'344e56','Helm':'14212b','Skin':'889da1','House':'dedfd5','Tread':'6a7e80','Buoy':'ef581c','Chart':'91ad9e','Marks':'dad5ad'}.get(key,key)
  add(np.array(a)[:,[0,2,1]],int(c,16),N+1)
boat=total()
box([-14,2.05,-96],[4,2.8,12],0x1f646d,N)
box([-14,3.55,-96],[4.6,.2,12.6],0xe8e7cf,N)
box([-11.98,1.69,-96],[.08,2,6],0x132a37,N)
for i in range(-4,5):box([-11.46,.28,-96+3.65*i],[.28,1.28,.45],0x13222b,N)
for i in range(17):
 a=(i+1)*pi/9;h=26+14*sin(i*3.71)+8*cos(i*2)
 def ridge(j,k):
  b=j*pi/8;t=k*pi/9;x=67*cos(b)*sin(t);y=h*cos(t);z=39.5*sin(b)*sin(t)
  roll=.227*cos(3*i);x,y=cos(roll)*x-sin(roll)*y,sin(roll)*x+cos(roll)*y
  return [x*cos(a)+(z+225)*sin(a),y-9,-x*sin(a)+(z+225)*cos(a)-96]
 add([[ridge(j,k),ridge(j,k+1),ridge(j+1,k),ridge(j+1,k),ridge(j,k+1),ridge(j+1,k+1)] for j in range(16) for k in range(9)],0x425858,N)
end=total()
review=[]
if reel=='pilot':
 # Apply the runtime distance switch to the actual reduced meshes, independent of shot framing.
 import struct
 path=os.path.join(os.path.dirname(os.getenv('INLET_DATA','scene.bin')),'detail.bin')
 with open(path,'rb') as file:
  assert int.from_bytes(file.read(4),'little')==N
  off=0
  for i in range(N):
   parent,radius,count=struct.unpack('<ifi',file.read(12))
   near=(off,len(pts[i]))
   off+=near[1]
   reduced=near
   if count:
    v=np.fromfile(file,'f',count*4).reshape(-1,4)
    reduced=(total(),count)
    add(v[:,:3],v[:,3].copy().view('i'),i)
   review.append((parent,radius,near,reduced))
buff=ctx.buffer(np.vstack(pts))
vs='''#version 330
in vec3 pos,normal,color; in float id;
uniform mat4 vp,models[192];uniform float reflectY;
out vec3 n,w,c;out vec2 dial;
void main(){
 dial=vec2(-1);
 // Integrated helm display lies in a single rectangle on the vessel, in local metres.
 if(int(id)==BOAT_ID && abs(pos.z-3.342)<.0001 && abs(pos.x)<=.4033 && abs(pos.y-1.25)<=.1729)
   dial=vec2(.5)+vec2(pos.x,pos.y-1.25)/vec2(.8064,.3456);
 mat4 m=models[int(id)];
 w=(m*vec4(pos,1)).xyz;
 n=mat3(m)*(normal/vec3(1.,1.,max(.001,dot(m[2].xyz,m[2].xyz))));
 c=color;
 gl_Position=vp*vec4(w.x,w.y*reflectY,w.z,1);
}
'''
vs=vs.replace('BOAT_ID',str(N+1))
common='''
uniform vec3 eye,sun; uniform float late,t;
float hash(vec2 p){vec3 a=fract(p.xyx*vec3(.1031,.1030,.0973));a+=dot(a,a.yzx+33.33);return fract((a.x+a.y)*a.z);}
float noise(vec2 p){vec2 i=floor(p);vec2 f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
vec3 mist(){return mix(vec3(.8,.865,.89),vec3(1,.677,.456),late);}
vec3 sky(vec3 r){
 float h=max(r.y,0.);
 vec3 sk=mix(mist(),mix(vec3(.18,.485,.68),vec3(.245,.29,.47),late),sqrt(min(1.,h*1.7)));
 vec2 uv=r.xz/(h+.11)*vec2(2.5,4.)+t*.012;
 float clouds=noise(uv)*.55+noise(uv*2.4)*.28+noise(uv*6.)*.12+noise(uv*16.)*.05;
 float light=max(dot(sun,r),0.);
 return mix(sk,mix(vec3(1,.97,.91),vec3(.93,.51,.36),late),smoothstep(.48,.72,clouds)*smoothstep(.01,.24,h)*.72)+vec3(1,.77,.52)*(.19*pow(light,9.)+.43*pow(light,470.)+2.*smoothstep(.999962,.99998,light));}
'''
fs='''#version 330
in vec3 n,w,c;in vec2 dial;uniform sampler2D gauges;out vec4 outc;
uniform float reflectY;uniform mat4 lightvp;uniform sampler2D shadowmap;
'''+common+'''
void main(){
 if(reflectY<0. && w.y<0.)discard;
 vec3 dir=normalize(eye*vec3(1,reflectY,1)-w);vec3 N=normalize(n);if(dot(N,dir)<0.)N=-N;
 vec3 p=(lightvp*vec4(w+N*.04,1.)).xyz*.5+.5;
 float sh=1.;
 if(all(lessThan(abs(p.xy-.5),vec2(.499)))){
 float z=texture(shadowmap,p.xy).r;sh=smoothstep(-.00024,.00001,z-p.z+.00018);}
 float dist=distance(w,eye);
 float grain=hash(floor(w.xz*105.+w.y*vec2(42.,159.)));
 float wear=noise(w.xy*5.+w.z*.8)+noise(w.zy*vec2(1.,43.)+w.x);
 vec3 rgb=c*(.87+wear*.118+(grain-.5)*.089);
 vec3 amb=mix(vec3(.57,.67,.79),vec3(.42,.43,.556),late)*(.85+.21*N.y);
 vec3 warm=mix(vec3(.64,.56,.39),vec3(.84,.427,.182),late);
 vec3 col=rgb*(amb+warm*sh*max(0.,dot(N,sun)))+vec3(.06,.072,.078)*sh*pow(max(dot(normalize(dir+sun),N),0.),36.);
 if(c.r>.97 && c.g>.67 && w.y>2.45)col+=c*.95;
 if(dial.x>-.002 && dial.y>-.002)col=texture(gauges,clamp(dial,0.,1.)).rgb;
 if(late>.2 && w.x< -9.){float a=length(vec3(w.x+16.5,w.y-3.74,mod(w.z+98.5,5.)-2.5));col+=vec3(1,.56,.18)*late*.65*exp(-a*.84)*smoothstep(84.,88.,-w.z)*smoothstep(110.,105.,-w.z);}
 col=mix(col,mist(),1.-exp(-dist*FOG));
 outc=vec4(col,1);}
'''
flat='''#version 330
out vec2 st;void main(){vec2 a=vec2((gl_VertexID<<1)&2,gl_VertexID&2);st=a;gl_Position=vec4(a*2.-1.,0,1);}'''
ocean='''#version 330
uniform mat4 inv;uniform sampler2D refl;
in vec2 st;out vec4 outc;
'''+common+'''
void main(){
 vec4 a=inv*vec4(st*2.-1.,0.,1.);vec3 r=normalize(a.xyz/a.w-eye);
 if(r.y>-.0001){outc=vec4(sky(r),1);gl_FragDepth=1.;return;}
 float d=-eye.y/r.y;vec3 p=eye+d*r;
 vec2 uv=p.xz*vec2(1.3,4.3); float q=noise(uv+vec2(t*.66,-t*1.63))-.5;
 float f=noise(uv*.33+vec2(t*.61,t*.58))-.5;
 float z=noise(uv*2.1+vec2(-t*.75,t*2.2))-.5;
 float v=.74*q+.83*f+.41*z;
 vec3 N=normalize(vec3(.14*f+.117*z,1.,v*.28));
 vec3 rr=reflect(r,N);rr.y=abs(rr.y);
 vec4 above=texture(refl,clamp(st+vec2(f*.021,v*.045)*min(1.,32./d),.001,.999));
 vec3 mirror=mix(sky(rr),above.rgb,above.a);
 float fr=.16+.72*pow(1.-max(0.,dot(-r,N)),3.);
 vec3 base=mix(vec3(.032,.245,.262),vec3(.036,.105,.143),late)*(.9+v*.69);
 vec3 col=mix(base,mirror,fr)+vec3(1,.84,.57)*1.8*pow(max(0.,dot(rr,sun)),390.);
 col=mix(col,mist(),1.-exp(-d*FOG));outc=vec4(col,1.);
 gl_FragDepth=1.00006-.05/(d*dot(r,normalize((inv*vec4(0,0,0,1)).xyz/(inv*vec4(0,0,0,1)).w-eye)));
}'''
fs=fs.replace('FOG','.00155' if reel in ('coast','pilot') else '.0028')
ocean=ocean.replace('FOG','.00155' if reel in ('coast','pilot') else '.0026')
if breeze:
 # Remove the old decorative noise from the sky behind the new HDRP pass.
 ocean=ocean.replace('smoothstep(.48,.72,clouds)','0.')
 fs=fs.replace('float z=texture(shadowmap,p.xy).r;sh=smoothstep(-.00024,.00001,z-p.z+.00018);','''
 sh=0.;
 for(int x=-2;x<=2;x++)
 for(int y=-2;y<=2;y++){
  float z=texture(shadowmap,p.xy+vec2(x,y)/2048.).r;
  sh+=.04*smoothstep(-.00024,.00001,z-p.z+.00018);
 }''')
world=ctx.program(vertex_shader=vs,fragment_shader=fs)
if os.path.exists('boat.json-Helm.tga'):
 gauge=Image.open('boat.json-Helm.tga').convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
 plane=ctx.texture(gauge.size,3,gauge.tobytes(),alignment=1)
else:
 plane=ctx.texture((1,1),3,bytes([20,33,43]))
plane.build_mipmaps()
world['gauges']=2;plane.use(2)
depth=ctx.program(vertex_shader=vs,fragment_shader='#version 330\nvoid main(){}')
water=ctx.program(vertex_shader=flat,fragment_shader=ocean)
vao=ctx.vertex_array(world,[(buff,'3f 3f 3f 1f','pos','normal','color','id')])
svao=ctx.vertex_array(depth,[(buff,'3f 24x 1f','pos','id')])
sea=ctx.vertex_array(water,[])
def target(w,h):return ctx.framebuffer(ctx.texture((w,h),4),ctx.depth_renderbuffer((w,h)))
out=target(W,H);mirror=target(W//2,H//2);sz=2048 if breeze else 1536
tex=ctx.depth_texture((sz,sz));tex.compare_func='';tex.filter=(gl.NEAREST,gl.NEAREST)
shadow=ctx.framebuffer(depth_attachment=tex)
world['shadowmap']=1;water['refl']=0;ctx.enable(gl.DEPTH_TEST);ctx.depth_func='<='
def put(prog,k,m):prog[k].write(m.T.astype('f').tobytes())
from pathlib import Path
from trees import Trees
trees=Trees(ctx,Path(os.getenv('INLET_DATA','scene.bin')).parent)
if breeze:
 from air import Air
 air=Air(ctx,Path(os.getenv('INLET_DATA','scene.bin')).parent,trees,W,H,flat)
 zbuf=ctx.depth_texture((W,H));zbuf.compare_func='';zbuf.filter=(gl.NEAREST,gl.NEAREST)
 out=ctx.framebuffer(ctx.texture((W,H),4),zbuf)
def frame(j):
 t=j/24; old=t<3;late=float(t>=60)
 sun=unit(vec(.77,.73,-.48) if not late else vec(-.6,.22,-.77))
 models=np.repeat(np.eye(4,dtype='f')[None],192,0)
 models[:N]=anim[j]; hull=vec(0,.8,-96)
 if t<6:
  eye=vec(7,4,-87);tar=vec(-15,3.15,-96);fov=48
 elif t<13:
  eye=vec(-8-.33*(t-6),2.1,-94.6-.46*(t-6));tar=vec(-13.67,1.6,-96.66);fov=38
 elif t<30:
  hull[2]+=96*((t-13)/17)**1.38;hull[1]+=.055*sin(t*1.83)
  eye=hull+vec(0,1.63,2.57);yaw=-.76*np.exp(-((t-21)/2.5)**2)+1.34*np.exp(-((t-25.6)/2.3)**2)
  tar=eye+vec(sin(yaw),.006*sin(t)+.055*sin(yaw)**2,cos(yaw));fov=74
 elif t<38:
  eye=vec(40+.45*(t-30),1.36,-20);tar=vec(47.65+.28*max(0,t-35)**2,0,-16+2*sin(.13*(t-15)));fov=25
 elif t<43:
  eye=vec(5+(t-38)*3.6,19,-6);tar=vec(-6,3,-67);fov=62
 elif t<54:
  x=2.25*(t+23-54-17)
  eye=vec(x*.44,1.22,69+.34*(t-43));tar=vec(x-.72,0,83);fov=21
 elif t<60:
  eye=vec(9,2.1,141);tar=vec(2.35*(t-66),1.3,187);fov=14
 elif t<70:
  u=(t-60)/10;hull=vec(12*(1-u),.8+.06*sin(t),-3-81*u)
  models[N+1,0,0]=models[N+1,2,2]=-1
  eye=hull+vec(0,1.63,-2.57);tar=eye+vec(-.16,-.016,-1);fov=66
 else:
  eye=vec(10-(t-70)*1.75,5-(t-70)*.53,-75-(t-70)*1.2);tar=vec(-12,2.5,-94);fov=43
 if reel:
  old=False;late=float(t>=38)
  hull=vec(0,.8+.035*sin(t*1.83),-96)
  sun=unit(vec(.62,.61,.77) if not late else vec(-.79,.17,-.4))
  eye,tar,fov=village(t,vec)
  eye[1]+=.021*sin(2*t)
 if reel=='coast':
  late=float(t>=23)
  sun=unit(vec(.72,.53,.57) if not late else vec(-.92,.22,.27))
  eye,tar,fov=shoreline(t,vec)
  if 15<=t<23:
   models[N+1,0,0]=models[N+1,2,2]=-1
   hull=eye-vec(0,1.63,-2.57)
   hull[1]+=.04*sin(1.84*t);eye[1]=hull[1]+1.63
 if reel=='pilot':
  late=0.;sun=unit(vec(.81,.56,.34))
  hull,basis,eye,tar=pilot(t+2 if breeze else t)
  models[N+1,:3,:3]=basis
  fov=59
  if breeze:
   eye,tar,hull,fov,sun,late=air.shot(j,trees,hull,basis,eye,tar)
  elif trees.groups:
   clock=238+t
   if t>=26:
    # Stationary second shot, facing the mainland from open water.
    clock=810+450*min(1.,(t-26)/10)
    eye=vec(29,3.6+.05*sin(t*1.7),-19)
    tar=eye+vec(-.935,.215,-.356)
    fov=52
    hull=vec(20,-100,0)
   a=int(clock)
   sun=unit(trees.sun[a]+(clock-a)*(trees.sun[min(a+1,len(trees.sun)-1)]-trees.sun[a]))
   late=max(0.,min(1.,(clock-860)/400))
 models[N+1,3,:3]=hull
 for prog in [world,depth]:prog['models'].write(models.tobytes())
 vp=mat(eye,tar,fov)
 center=tar if t<13 or 30<=t<38 or t>=70 else eye
 light=mat(center+sun*100,center,ortho=22 if 6<=t<13 or 30<=t<38 else 98)
 if reel:
  light=mat(tar+sun*100,tar,ortho=5 if 13<=t<32 else 53)
 if reel=='coast':light=mat(tar+sun*100,tar,ortho=130)
 if reel=='pilot':
  center=eye+unit(tar-eye)*45
  light=mat(center+sun*100,center,ortho=81)
 groups=[]
 if review:
  active=[]
  distances=np.linalg.norm(models[:N,3,:3]-eye,axis=1)
  for i,(parent,radius,near,far) in enumerate(review):
   show=(parent<0 or active[parent]) and distances[i]<radius and models[i,3,1]>-450
   active.append(show)
   if not show:continue
   first,count=near if distances[i]<=165 else far
   if groups and groups[-1][0]+groups[-1][1]==first:groups[-1][1]+=count
   else:groups.append([first,count])
  groups.append([coast,boat-coast])
 def draw(v):
  if groups:
   for first,count in groups:v.render(vertices=count,first=first)
  elif old:v.render(vertices=end-coast,first=coast)
  else:v.render(vertices=boat)
 trees.prepare(eye,tar,sun,late)
 shadow.use();shadow.clear(depth=1);put(depth,'vp',light);depth['reflectY']=1.;draw(svao);trees.draw(light,depth=True)
 tex.use(1);put(world,'vp',vp);put(world,'lightvp',light);put(water,'inv',np.linalg.inv(vp))
 for prog in (world,water):
  prog['eye']=tuple(eye);prog['sun']=tuple(sun);water['t']=t;prog['late']=late
 mirror.use();mirror.clear(0,0,0,0);world['reflectY']=-1.;draw(vao);trees.draw(vp,-1)
 out.use();out.clear();mirror.color_attachments[0].use(0);sea.render(vertices=3);world['reflectY']=1.;draw(vao);trees.draw(vp)
 if breeze:return air.finish(out,eye,vp)
 return out.read(components=3)
if __name__=='__main__':
 for t in map(float,sys.argv[1:]):
  t0=time.time();im=Image.frombytes('RGB',(W,H),frame(round(t*24))).transpose(Image.Transpose.FLIP_TOP_BOTTOM);im.save(f'{t}.jpg',quality=94);print(t,time.time()-t0,flush=True)
