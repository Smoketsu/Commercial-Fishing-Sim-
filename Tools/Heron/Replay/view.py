from geometry import *
from math import sin,cos,pi,sqrt
import moderngl as gl,json,os,sys,time,io
from PIL import Image,ImageDraw,ImageFont
V=lambda *x:np.array(x,dtype='f')
I=np.eye(3,dtype='f')
def norm(x):return x/(np.linalg.norm(x)+1e-8)
def rot(r):
 c,s=cos(r),sin(r)
 return np.array([[c,0,s],[0,1,0],[-s,0,c]],'f')
def tilt(r):
 c,s=cos(r),sin(r)
 return np.array([[1,0,0],[0,c,-s],[0,s,c]],'f')
def roll(r):
 c,s=cos(r),sin(r)
 return np.array([[c,-s,0],[s,c,0],[0,0,1]],'f')
def look(o,t):
 z=norm(t-o);x=norm(np.cross(V(0,1,0),z));y=np.cross(z,x)
 return np.stack([x,y,z]).astype('f')
def proj(o,t,fov):
 d=1/np.tan(fov*pi/360);r=look(o,t)
 v=np.eye(4);v[:3,:3]=r;v[:3,3]=-r@o
 return (np.array([[d*H/W,0,0,0],[0,d,0,0],[0,0,1.0004,-.060],[0,0,1,0]])@v).astype('f')
W=int(os.getenv('WIDTH','1280'));H=W*9//16
ctx=gl.create_standalone_context(backend='egl')
fb=ctx.simple_framebuffer((W,H));fb.use()
pr=ctx.program(vertex_shader="""#version 330
in vec3 v,n,c;in vec2 uv;out vec2 st;uniform mat4 vp;uniform mat3 R;uniform vec3 P;
out vec3 p,N,C;
void main(){st=uv;p=R*v+P;N=R*n;C=c;gl_Position=vp*vec4(p,1.);}
""",fragment_shader="""#version 330
in vec3 p,N,C;in vec2 st;uniform sampler2D atlas;uniform bool textured;out vec4 frag;uniform vec3 eye;uniform int room;
void main(){
vec3 n=normalize(N),e=normalize(eye-p),sun=normalize(vec3(0.44,.79,-.38));
if(dot(n,e)<0.)n=-n;
float wrap=.62+.22*n.y;
float lit=max(0.,dot(n,sun));
float ao=1.;
if(p.y>-.01 && p.x<-.98 && p.z>4.58 && p.z<10.15 && p.y<2.24)lit*=.27;
vec3 light=vec3(.85,.96,1.)*wrap+vec3(.64,.51,.34)*lit;
float gloss=.19*pow(max(0.,dot(normalize(sun+e),n)),29.);
if(room==2||p.y<-.18&&room==1){
 float u=(p.z-4.)/3.;vec3 L=vec3(.08-p.x,-.42-p.y,(round(u)-u)*3.);
 light=vec3(.41,.56,.64)*(.92+n.y*.27)+vec3(.91,1.,1.)*max(0.,dot(n,normalize(L)))*3./(1.7+dot(L,L));
 gloss=.22*pow(max(dot(normalize(normalize(L)+e),n),0.),24.);
 if(p.y< -2.0)ao*=.87;
 if(p.z>6.5&&abs(p.x)>.86)ao*=.90;
}else if(p.z>12.56&&p.z<16.1&&p.y>1.04&&p.y<3.26&&abs(p.x)<2.2){
 light=vec3(.53,.63,.66)*(.86+n.y*.34)+vec3(.78,.66,.45)*max(0.,dot(n,normalize(vec3(sign(p.x)*.85,3.1,14.6)-p)));
}else if(p.y<-.07&&room==0)ao*=.69;
float rim=pow(1.-max(dot(n,e),0.),4.)*.067;
vec3 col=(textured?texture(atlas,st).rgb:C)*light+gloss+rim*vec3(.61,.81,.83);
col=col*ao+vec3(.013,.023,.03);col=col/(1.+.28*max(col-.72,0.));
frag=vec4(col,1.);}
""")
sky=ctx.program(vertex_shader="""#version 330
out vec2 uv;void main(){
vec2 a=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);uv=a;gl_Position=vec4(a,.9999,1.);}
""",fragment_shader="""#version 330
in vec2 uv;uniform mat3 inv;uniform vec3 cam;uniform float t,travel;out vec4 frag;
float hash(vec2 p){vec3 q=fract(p.xyx*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float rnd(vec2 p){vec2 a=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(a),hash(a+vec2(1,0)),f.x),mix(hash(a+vec2(0,1)),hash(a+1.),f.x),f.y);}
void main(){
vec3 r=normalize(inv*vec3(uv,1));vec3 fog=vec3(.76,.836,.85);
if(r.y>=-.0001){
vec2 q=r.xz/max(.05,r.y);
float cloud=rnd(q*.82)+.4*rnd(q*2.)+.2*rnd(q*5.);
vec3 c=mix(fog,vec3(.32,.54,.68),smoothstep(.0,.56,r.y));
frag=vec4(mix(c,vec3(.91,.89,.82),smoothstep(.61,1.23,cloud)*.62*smoothstep(0.,.105,r.y)),1);return;}
float d=-cam.y/r.y;vec2 p=cam.xz+r.xz*d;
vec2 q=p+vec2(0.,travel);
float a=rnd(q*vec2(.88,1.7)+vec2(.65*t,.2*t));
float b=rnd(q*vec2(3.,8.)+t*.5);
float c=rnd(q*vec2(8.,23.)-t*.7);
float wave=sin(q.y*1.1+q.x*.53+t*1.29)*.09;
float f=clamp(a*.50+b*.28+c*.18+wave,0.,1.);
float gleam=pow(max(f,0.),7.);
vec3 col=mix(vec3(.035,.14,.19),vec3(.24,.46,.51),f)+vec3(.68,.74,.77)*gleam;
float wake=abs(abs(p.x)-3.28-max(0.,-p.y+1.)*.18);
float w=(1.-smoothstep(0.,1.2,wake))*(1.-smoothstep(8.,16.,p.y))*(1.-smoothstep(0.,19.,-p.y))*(.24+.76*smoothstep(0.,6.,travel));
col=mix(col,vec3(.79,.90,.9),smoothstep(.35,.8,w*(.14+b+c*.8)));
col=mix(col,fog,.78*pow(1.+r.y,5.)+.22*smoothstep(40.,250.,d));
frag=vec4(col,1);}
""")
back=ctx.vertex_array(sky,[])
def vao(buf):return ctx.vertex_array(pr,[(buf,'3f 3f 3f','v','n','c')])
tex=Image.open(io.BytesIO(image_bytes)).convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
atlas=ctx.texture(tex.size,3,tex.tobytes());atlas.build_mipmaps();atlas.use(0)
parts={k:ctx.vertex_array(pr,[(ctx.buffer(np.c_[a,uvs[k]].astype('f').tobytes()),'3f 3f 3f 2f','v','n','c','uv')]) for k,(a,p) in m.items()}
buf=ctx.buffer(reserve=6000000,dynamic=True);crewVA=vao(buf)
def show(k,P=None,R=I):
 if k=='Wheelhouse_glazing':return  # Transparent glass omitted in the depth-only pass.
 pr['textured'].value=True
 pr['P'].value=tuple(m[k][1] if P is None else P)
 pr['R'].write(R.T.astype('f').tobytes());parts[k].render()
def capsule():
 pts=[]
 for y,r in [(-.5,.1),(-.43,.8),(-.30,1),(.3,1),(.43,.8),(.5,.1)]:
  pts.append([[r*cos(a),y,r*sin(a),cos(a),0 if abs(y)<.32 else np.sign(y)*(.8 if r>.5 else 7),sin(a)] for a in np.arange(13)*pi/6])
 A=np.array(pts,'f')
 return np.stack([A[:-1,:-1],A[1:,:-1],A[1:,1:],A[:-1,:-1],A[1:,1:],A[:-1,1:]],2).reshape(-1,6)
mesh=capsule()
def colour(h):return np.array(list(bytes.fromhex(h)),'f')/255
styles=['345577','eac035','e76a32','b83429','248e8b','528bcc']
navy=colour('152833');boot=colour('1c2529');stripe=colour('ecf5d4')
def person(w,i,h,prev,t):
 p=V(*h['Pos'].values());base=rot(h['Yaw']*pi/180)
 s0=V(*prev['Pos'].values());speed=min(1.,np.linalg.norm((p-s0)[::2])*5.2)
 step=sin(t*9.3+i*1.8)*speed
 lift=.026*abs(step)+.008*sin(t*3+i)
 y=lift
 jacket=colour(styles[i]);skin=colour(['ce8861','9c5e38','e4ac83','8f5938','bd7e4f','c9936a'][i])
 def body(a,b,rx,rz,col):
  a,b=V(*a),V(*b);up=norm(b-a)
  right=norm(np.cross(up,V(0,0,1)))
  if np.linalg.norm(right)<.1:right=V(1,0,0)
  objs.append((base@np.stack([right*rx,(b-a),np.cross(right,up)*rz],1),base@((a+b)*.5)+p,col))
 def lump(x,y,z,rx,ry,rz,col):body([x,y-ry,z],[x,y+ry,z],rx,rz,col)
 work=i==0 or i==1 and (t<3.5 or t>26) or i==3 and t>5 and t<18 or i==4 and t>17 and t<26 or i==5 and 20<t<28.5 or i==2 and t>24 and t<34.3
 bend=.068 if work else .01
 # Oilskins, two-piece flotation vest, reflective tapes, waterproof boots.
 body([0,.75+y,0],[0,1.47+y,bend],.237,.169,jacket)
 lump(0,.91+y,.003,.239,.053,.176,navy)
 for q in (-1,1):
  x=q*.117
  body([x,1+y,bend],[x,1.46+y,bend+.013],.119,.179,navy)
  body([x,1.28+y,bend],[x,1.34+y,bend],.122,.189,stripe)
  body([x,1.02+y,bend],[x,1.11+y,bend],.12,.184,jacket)
 lump(0,1.44+y,bend,.182,.085,.167,jacket)
 lump(0,1.573+y,bend+.024,.119,.155,.129,skin)
 lump(0,1.56+y,bend+.147,.029,.035,.029,skin)
 lump(0,1.691+y,bend,.134,.092,.144,jacket if i!=0 else stripe)
 lump(0,1.644+y,bend+.032,.152,.018,.179,jacket if i!=0 else navy)
 for q in (-1,1):
  lump(q*.05,1.592+y,bend+.142,.012,.009,.012,navy)
  x=q*.117;dz=q*step*.265;up=max(0,q*cos(t*9.3+i*1.8))*speed*.115
  knee=[x,.503+up*.5,.048+dz*.56+up];foot=[x,.115+up,dz]
  body([x,.94+y,0],knee,.118,.117,jacket)
  body(knee,foot,.094,.093,navy)
  lump(x,.087+up,dz+.041,.097,.084,.167,boot)
  lump(x,.262+up,dz*.84,.097,.034,.102,stripe)
  shoulder=V(q*.217,1.368+y,bend)
  pulse=sin(t*7+q*1.3)
  if h['Box']: hand=V(q*.275,1.067,.598)
  elif work:hand=V(q*(.192+pulse*.023),1.12+.065*pulse+(.12 if i==0 else 0),.505+.06*cos(t*6+q))
  else:hand=V(q*.296,.816+y,-dz+.11)
  elbow=(shoulder+hand)*.5+V(q*.085,-.107,-.117)
  body(shoulder,elbow,.089,.088,jacket);body(elbow,hand,.084,.08,jacket)
  body(shoulder*.38+elbow*.62,shoulder*.22+elbow*.78,.096,.096,stripe)
  lump(*hand,.068,.082,.088,navy)
 if h['Box']:show('boxP0',p+base@V(0,1.06,.65),base)
def crew():
 a,b,c=(np.stack(x) for x in zip(*objs))
 v=mesh[:,:3]@a.transpose(0,2,1)+b[:,None,:]
 n=mesh[:,3:]@(a/(np.sum(a*a,axis=1,keepdims=True)+1e-8)).transpose(0,2,1)
 data=np.concatenate([v,n,np.broadcast_to(c[:,None,:],v.shape)],axis=2).astype('f')
 pr['textured'].value=False;buf.write(data.tobytes());pr['P'].value=(0,0,0);pr['R'].write(I.tobytes());crewVA.render(vertices=data.size//9)
frames=[json.loads(l)['sim'] for l in open('crew.jsonl')]
def state(t):return frames[min(len(frames)-1,max(0,round(t*50)-1))]
def scene(t,o,target,fov=65,room=0,hide=-1):
 global objs
 w=state(t);o=V(*o);target=V(*target);vp=proj(o,target,fov)
 fb.clear(.06,.14,.17,1)
 if room!=2:
  ctx.disable(gl.DEPTH_TEST)
  E=roll(np.deg2rad(w['Roll']))@tilt(-np.deg2rad(w['Pitch']))
  sky['inv'].write((E@np.linalg.inv(vp[:3,:3])).T.astype('f').tobytes())
  sky['cam'].value=tuple(E@(o-V(0,0,9))+V(0,w['Heave'],9))
  sky['travel'].value=w['Z'];sky['t'].value=t;back.render(vertices=3)
 ctx.enable(gl.DEPTH_TEST)
 pr['vp'].write(vp.T.tobytes());pr['eye'].value=tuple(o);pr['room'].value=room
 for k in parts:
  if k.startswith(('box','skid','slot','light','toggle','warning','link','arm','palm','crew','swing','camLever','shoal','wing','drum','gate')):continue
  if room!=2 and k.startswith(('11_','10_','09_','15_','liner')):continue
  if room==2 and k.startswith(('01_','02_','03_','04_','05_','06_','07_','08_','13_','14_')):continue
  show(k)
 spin=(4-w['NetTime'])*3 if w['NetPhase']==1 else -(6-w['NetTime'])*3 if w['NetPhase']==3 else 0
 hub=V(-2.07,1.15,1.07);R=tilt(spin)
 if room!=2:
  show('drum',hub-R@hub,R)
  if w['NetPhase']:
   s=(1-w['NetTime']/4 if w['NetPhase']==1 else w['NetTime']/6 if w['NetPhase']==3 else 1)
   show('wing',(-10,-w['Heave']+.11*sin(t),2),I*max(.002,s))
  if w['Raw']+w['Sorted']+w['Cut']>0: show('shoal',(-2.38 if w['Raw'] else -2.08,1.008,5.17 if w['Raw'] else 6.67 if w['Sorted'] else 8.17))
 if room==2:
  for j,z in enumerate([7.05,7.85,8.65,9.45,10.25,11.05,6.91,7.68,9.75,10.55,11.35,12.15]):
   s=-1 if j<6 else 1
   show('swing',(1.084*s,0,z-.34),rot(-s*2.775*w['Gate'][j]))
   show('toggle' if w['Shut'][j] else 'warning',(1.023*s,-1.209,z+.329))
   for a in range(w['Count'][j]):show('boxP'+str(a%4),(s*(1.917 if a<4 else 1.398),-1.958+a%4*.294,z),rot(pi if s<0 else 0))
 show('light2' if w['CanFeed'] else 'light1')
 for j in range(2):
  if w['Waiting']>j:
   show('slot'+str(j));y=-1.45+.46*j
   if j==w['Waiting']-1:y+=(.88-y)*w['Drop']
   show('skid'+str(j),(1.57,y,8.67));show('boxP1',(1.57,y+.147,8.67))
 for j in range(2):
  p=m['gate'+str(j)][1].copy();p[1]=(.8 if w['CanFeed'] else 1.01) if j==0 else (-1.54 if w['Waiting'] and w['Drop']<=0 else -1.31)
  show('gate'+str(j),p)
 objs=[]
 for j,h in enumerate(w['Crew']):
  if h['Lower']!=(room==2) or j==hide:continue
  person(w,j,h,state(t-.12)['Crew'][j],t)
 if objs:crew()
 return Image.frombytes('RGB',(W,H),fb.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
