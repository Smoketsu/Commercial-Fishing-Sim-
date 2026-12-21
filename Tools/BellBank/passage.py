"""Offline OpenGL helm rushes. Run at repo root. All world coordinates in chart metres."""
from pathlib import Path
import numpy as np, moderngl as gl, json,sys,time,math
from PIL import Image
from math import sin,cos,pi
root=Path(sys.argv[1])
w=int(sys.argv[2]);h=w*9//16
track=np.fromfile(root/'voyage.bin','f').reshape(-1,48)
panel=np.memmap(root/'panel.bin','u1','r').reshape(-1,384,896,4)
bank=json.load(open('Docs/BellBank/BellBank.json'))
C=gl.create_standalone_context(backend='egl')
ms=C.simple_framebuffer((w,h),samples=4)
out=C.simple_framebuffer((w,h))
reflect=C.texture((w//2,h//2),4)
mirror=C.framebuffer([reflect],C.depth_renderbuffer(reflect.size))
reflect.repeat_x=reflect.repeat_y=False
reflect.use(3)
night='--night' in sys.argv
if night:
    import lantern
    shadow=C.texture((1440,25),1,(root/'beam.f32').read_bytes(),dtype='f4')
    shadow.repeat_y=False
    shadow.use(5)
    glow=C.texture3d((720,25,65),1,(root/'scatter.r8').read_bytes())
    glow.repeat_x=True
    glow.repeat_y=glow.repeat_z=False
    glow.filter=(gl.LINEAR,gl.LINEAR)
    glow.use(6)
def pg(v,f):
    if night:f='#define NIGHT\n'+f
    return C.program(vertex_shader='#version 330\n'+v,fragment_shader='#version 330\n'+f)
def raw(p,arr,fmt,*keys):
    return C.vertex_array(p,[(C.buffer(arr.astype('f')),fmt,*keys)])
def texture(im):
    im=im.convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    o=C.texture(im.size,3,im.tobytes());o.build_mipmaps()
    return o
cloud=C.texture((512,512),1,(root/'air.r8').read_bytes())
cloud.build_mipmaps();cloud.use(2)
waterNoise=C.texture((512,512),3,np.random.default_rng(83).integers(256,size=(512,512,3),dtype='u1').tobytes())
waterNoise.build_mipmaps();waterNoise.use(4)
light="""
uniform sampler2D clouds;
uniform float bank;
uniform vec3 eye;
uniform float t;
vec3 sun=normalize(vec3(.92,.29,.2));
#ifdef NIGHT
vec3 haze=vec3(.135,.208,.282)+.001*bank;
vec3 amber=vec3(1.,.60,.28);
vec3 lamp=vec3(154.,28.,365.);
vec3 moon=normalize(vec3(-.38,.177,.91));
float nightLight(vec3 p, vec3 origin,float spread){
 vec3 z=p-origin;return 1./(1.+dot(z,z)/spread);
}
uniform vec3 optic;
""" + (lantern.occlusion if night else '') + """
float blink(){
 float a=radians(50.+30.*t);
 return pow(max(dot(normalize(eye.xz-lamp.xz),vec2(sin(a),cos(a))),0.),150.);
}
#else
vec3 haze=mix(vec3(.71,.783,.815),vec3(.654,.714,.739),sqrt(bank));
#endif
float air(vec2 uv){return texture(clouds,uv).r;}
float veil(vec3 d,float r,float clear){
 if(bank<=0.)return 1.-exp(-r*clear);
 float sigma=mix(1./975.,1./37.,bank);
 vec2 uv=normalize(d).xz;
 float wisps=air(.33*uv+t*vec2(.006,.0009)+d.y*.0009);
 float slope=1.+.38*(wisps-.5);
 return 1.-exp(-r*sigma*slope);
}

vec3 skyColor(vec3 d){
 float y=max(.001,d.y);
 vec2 p=d.xz/(y+.045)*.077+t*vec2(-.00065,.00018);
 float b=air(p)+.32*(air(p*2.8+1.5)-.5)+.15*(air(p*7.)-.5);
#ifdef NIGHT
 float f=length(d-moon);
 vec3 col=mix(vec3(.158,.237,.348),vec3(.012,.032,.084),smoothstep(.0,.53,y));
 float warm=pow(max(0.,-d.x),5.)*exp(-y*10.);
 col+=warm*vec3(.22,.102,.056);
 col+=vec3(.34,.43,.53)*exp(-f*6.)+vec3(.75,.81,.85)*exp(-f*37.);
 vec2 star=d.xz/(d.y+.5)*590.;
 vec2 id=floor(star);
 float seed=fract(sin(dot(id,vec2(12.989,78.233)))*4375.);
 col+=smoothstep(.996,1.,seed)*max(0.,1.-length(fract(star)-.5)*3.)*.71*smoothstep(.05,.25,y);
 col=mix(col,vec3(1.,.96,.82),1.-smoothstep(.017,.019,f));
 vec3 cloud=vec3(.062,.102,.164)+exp(-f*4.)*vec3(.21,.256,.31)+vec3(.13,.07,.05)*warm;
 return mix(col,cloud,smoothstep(.40,.755,b)*.94);
#else
 float f=max(0.,dot(d,sun));
 float light=pow(f,9.);
 vec3 col=mix(haze,vec3(.255,.41,.53),smoothstep(0.,.64,y));
 vec3 cloud=mix(vec3(.93,.925,.90),vec3(.33,.41,.477),smoothstep(.33,.77,b));
 col=mix(col,cloud,smoothstep(.29,.48,b));
 col+=vec3(1,.85,.66)*(.28*light+.51*pow(f,170.))*(1.13-b);
 return mix(haze,col,smoothstep(.0,.12,y)*exp(-bank*3.9));
#endif
}
"""
sky=pg("""in vec2 q;uniform mat3 rays;out vec3 dir;
void main(){dir=rays*vec3(q,1);gl_Position=vec4(q,.99999,1);}""",light+"""
in vec3 dir;out vec4 color;void main(){color=vec4(skyColor(normalize(dir)),1);}""")
quad=raw(sky,np.array([[-1,-1],[3,-1],[-1,3]]),'2f','q')
land=pg("""uniform mat4 vp;uniform float flip;in vec3 xyz,n,c;out vec3 P,N,B;
void main(){P=xyz;N=n;B=c;gl_Position=vp*vec4(xyz.x,xyz.y*flip,xyz.z,1);}""",light+"""
uniform float flip;in vec3 P,N,B;out vec4 color;
void main(){
 if(flip<0.&&P.y<=0.)discard;
 vec3 d=P-eye;
 float r=length(d);
 vec2 uv=vec2(P.x+.38*P.z,P.y+.07*P.z);
 float stone=air(uv*vec2(.027,.035));
 float stain=air(uv*vec2(.105,.013));
 float band=air(uv*vec2(.006,.11));
 vec3 n=normalize(N);
 float sunward=max(.0,dot(n,normalize(vec3(.75,.71,-.48))));
 vec3 c=B*(.68+.16*n.y+.52*sunward)*(.64+.47*stone+.21*stain+.07*band);
 if(B.r>.86&&B.b<.62)c+=B*.31;
 if(B.r>.98&&B.g>.77)c=vec3(1.16,.97,.67);
 if(abs(P.x-870.)<114.&&abs(P.z-830.)<114.){
    c*=.62+.5*stone+.5*stain+.34*(band-.5);
    c+=vec3(.15,.16,.13)*smoothstep(.46,.71,n.y)*smoothstep(7.,23.,P.y);
    c+=vec3(.35,.35,.32)*smoothstep(.63,.74,stain)*smoothstep(16.,27.,P.y);
    c*=.55+.45*smoothstep(1.,4.,P.y);
 }
#ifdef NIGHT
 vec3 lit=vec3(.19,.281,.435)*(.50+.7*max(n.y,0.)+.3*abs(n.x));
 if(P.x<245.){
  float apron=nightLight(P,vec3(204,6,285),36.)+nightLight(P,vec3(204,6,315),36.);
  float works=nightLight(P,vec3(192,5,291),45.)+nightLight(P,vec3(189,6,307),39.);
  lit+=apron*vec3(.97,.685,.415)+vec3(1.15,.63,.26)*works;
  lit+=vec3(.85,.70,.54)*nightLight(P,vec3(164.,12.,365.),92.);
  lit+=vec3(1.,.32,.09)*nightLight(P,vec3(157.,25.,315.),38.);
  lit+=vec3(.22,.36,.47)*nightLight(P,vec3(188.,12.,342.),110.);
  if(P.x>207.)lit+=vec3(.4,.39,.32)*nightLight(P,eye,256.);
 }
 c=B*lit*(.77+.38*stone+.13*stain);
 if(B.r>.98&&B.g>.79&&B.g<.89&&B.b>.49&&B.b<.59)c=vec3(1.5,1.07,.54);
 if(B.r>.945&&B.g>.65&&B.g<.78&&B.b<.26)c=vec3(1.,.57,.11)*(.71+.18*cos(t));
 if(length(P.xz-lamp.xz)<4.&&P.y>26.97&&P.y<29.05)c+=vec3(.45,.38,.25)+blink();
 vec3 rel=P-lamp;
 float reach=dot(rel,optic);
 if(reach>3.&&reach<510.){
   float radial=length(rel-optic*reach)/(.95+.061*reach);
   if(radial<1.25){
     float receive=visible(rel,2.0)*(.33+.67*abs(dot(n,optic)));
     float flux=(.35*exp(-6.*radial*radial)+.13*exp(-2.8*radial*radial))/(1.+.00002*reach*reach);
     c+=vec3(1.,.92,.72)*flux*receive*(1.-smoothstep(410.,510.,reach));
   }
 }
 c=mix(c,haze,1.-exp(-r*.00114));
#else
 c=mix(c,haze,veil(d,r,.00142));
 c=mix(c,haze,smoothstep(1100.,1830.,r));
 if(P.x<155.)c=mix(c,haze,.65*smoothstep(.31,.65,air(vec2(P.z*.0012-t*.003,P.y*.005)))*smoothstep(45.,90.,P.y));
 #endif
 float opacity=flip<0.?exp(-bank*r/37.):1.;
 color=vec4(c*opacity,opacity);
}""")
def faces(a,c):
    a=np.asarray(a).reshape(-1,3,3)
    n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])
    n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-7)
    return np.column_stack([a.reshape(-1,3),np.repeat(n,3,0),np.broadcast_to(c,(len(a)*3,3))])
def batch(arr):return raw(land,np.vstack(arr),'3f 3f 3f','xyz','n','c')
def rgb(s):return np.array(list(bytes.fromhex(s)))/255
def box(center,half,paint,angle=0):
    x,y,z=half
    corners=np.array([[x*i,y*j,z*k] for i in [-1,1] for j in [-1,1] for k in [-1,1]])
    corners=corners@np.array([[cos(angle),sin(angle),0],[-sin(angle),cos(angle),0],[0,0,1]])+center
    return faces(corners[[0,1,3,0,3,2,4,6,7,4,7,5,1,5,7,1,7,3,0,2,6,0,6,4,0,4,5,0,5,1,2,3,7,2,7,6]],rgb(paint))
# Only scenery from the earlier harbor export. Never import its flat water plane.
port=np.fromfile(root/'Port.bin','u1').reshape(-1,20)
assert np.all(port[-6:,19]==0) and np.all(port[:-6,19]!=0)
port=port[:-6]
v=port[:,:12].copy().view('f4')
n=port[:,12:15].view('i1')/127.
quay=batch([np.column_stack([276-v[:,1],v[:,2]+.785,v[:,0]+300,-n[:,1],n[:,2],n[:,0],port[:,16:19]/255])])
if night:
    tower=batch([faces(np.asarray(v),rgb(col)) for col,v in json.load(open(root/'beacon.json')).items()])
stones=np.fromfile(root/'teeth.bin','f').reshape(-1,3)
breaks=stones[-12:]+[870,0,830]
rock=[faces(stones[:-12]+[870,0,830],rgb('475051'))]
for side in bank['rocks']:
    rock.append(faces(np.array(side)[:,[0,2,1]]+[870,0,830],rgb('434C4D')))
teeth=batch(rock)
terrain=[]
for polygon in bank['land'][1:3]:
    ring=np.array(polygon);ct=ring.mean(0)
    pts=np.vstack([np.linspace(a,b,16,endpoint=False) for a,b in zip(ring,np.roll(ring,-1,0))])
    last=None
    for j in range(24):
        f=j/23;x,z=(pts*(1-f)+ct*f).T
        y=np.minimum(f*9,1)*(32+22*np.sin(.031*x)*np.cos(.016*z)+61*f+4*np.sin(.19*x)+2*np.cos(.19*z))-4
        a=np.column_stack((x,y,z))
        if last is not None:
            for q in [(last,a,np.roll(a,1,0)),(last,np.roll(a,1,0),np.roll(last,1,0))]:
                tri=np.stack(q,axis=1)
                geom=faces(tri,rgb('414948') if j<4 else rgb('646844'))
                geom[:,4]=abs(geom[:,4])
                terrain.append(geom)
        last=a
islands=batch(terrain)
tender=json.load(open(root/'tender.json'))
aircraft=np.fromfile(root/'air.bin','f').reshape(300,-1,3)
sea=pg("""
uniform mat4 vp;uniform vec3 eye;uniform float t,amp,course;
in vec2 grid;out vec3 P;
float wave(float k,float a,vec2 p){return sin(k*dot(p,vec2(sin(a),cos(a)))+sqrt(9.81*k)*t);}
void main(){
 vec2 p=grid+eye.xz;vec2 u=p-vec2(225.,396.);
 float h=amp*(.58*wave(.156,course,u)+.32*wave(.231,course+.19,u)+.21*wave(.49,course-.68,u)+.086*wave(.91,course+.52,u));
 P=vec3(p.x,h*(1.-smoothstep(105.,410.,length(grid))),p.y);gl_Position=vp*vec4(P,1);
}""",light+"""
uniform sampler2D mirror,ripples;
uniform vec2 viewport;
uniform vec2 sources[12],shoal;
uniform float amp;
in vec3 P;out vec4 color;
void main(){
 vec3 d=normalize(P-eye);float r=length(P-eye);
 vec2 u=P.xz-vec2(225,396);
 vec2 slope=vec2(0);
 for(int j=0;j<4;j++){
    float a=vec4(1.93,2.12,1.25,2.45)[j],k=vec4(.156,.231,.49,.91)[j];
    vec2 f=vec2(sin(a),cos(a));
    slope+=f*amp*k*vec4(.58,.32,.21,.086)[j]*cos(k*dot(u,f)+sqrt(9.81*k)*t);
 }
 vec3 a=texture(ripples,(u*vec2(.75,1.3)+t*.41)/512.).rgb-.5;
 vec3 b=texture(ripples,(u*vec2(3.,4.1)-t*.79)/512.).rgb-.5;
 vec3 c=texture(ripples,(u*10.+t*1.4)/512.).rgb-.5;
 slope+=a.xy*.115+b.xy*.088+c.xy*.047;
 vec3 n=normalize(vec3(-slope.x,1.,-slope.y));
 vec3 ray=reflect(d,n);
 float rim=pow(1.-clamp(dot(-d,n),.0,1.),3.);
 vec3 col=mix(vec3(.045,.155,.18)+vec3(.036,.081,.07)*P.y,skyColor(vec3(ray.x,abs(ray.y),ray.z)),.19+.43*rim);
 vec2 st=gl_FragCoord.xy/viewport+vec2(.044,.135)*slope*(1.-smoothstep(50.,350.,r));
 vec4 m=textureLod(mirror,clamp(st,.002,.998),1.1);
 col=col*(1.-.76*m.a)+.76*m.rgb;
 float spec=max(0.,dot(sun,ray))*(1.-.08*bank);
 col+=vec3(1.,.91,.73)*(.23*pow(spec,95.)+.69*pow(spec,540.))*(1.-smoothstep(25.,150.,r));
 #ifdef NIGHT
 col=mix(vec3(.012,.049,.078),skyColor(vec3(ray.x,abs(ray.y),ray.z)),.16+.54*rim);
 vec2 uv=gl_FragCoord.xy/viewport;
 vec2 disp=(.22+.78*rim)*slope*vec2(.17,.48);
 vec4 ref=textureLod(mirror,clamp(uv+disp,.002,.998),.55);
 col=col*(1.-.79*ref.a)+.79*ref.rgb;
 vec3 glint=vec3(.56,.66,.8)*pow(max(0.,dot(moon,ray)),390.);
 col+=glint*(1.-ref.a)*.66;
 if(eye.x<800.){
    vec2 k=normalize(P.xz-eye.xz);
    vec3 fire=vec3(0);
    for(int i=0;i<9;i++){
        vec2 pos=i==0?lamp.xz:i==1?vec2(204.,315.):i==2?vec2(204.,285.):i==3?vec2(188.,304.):i==4?vec2(191.,292.):vec2(i<7?217.:233.,(i==5||i==7)?288.:312.);
        vec2 delta=pos-eye.xz;
        float z=length(delta);
        vec2 u=delta/z;
        float lateral=k.x*u.y-k.y*u.x;
        float expected=(i==0?28.:i<5?6.:1.36)/max(1.,z-r);
        float sparkle=exp(-abs(lateral+dot(slope,vec2(u.y,-u.x))*.62)*91.-abs(expected-ray.y)*6.);
        fire+=sparkle*step(r,z)*(i==0?(.45+1.65*blink()):i<5?1.34:1.22)*exp(-z*.003)*(i==0?vec3(.78,.87,1.):amber);
    }
    col+=fire;
 }
 #endif
 float foam=0.;
 if(length(P.xz-vec2(870.,830.))<115.){
   for(int i=0;i<12;i++){
     float l=length(P.xz-sources[i]);
     foam=max(foam,1.-smoothstep(1.,13.+3.*sin(1.55*t-float(i)),l));
   }
 }
 foam=max(foam,.77*(1.-smoothstep(.1,9.,length(P.xz-shoal))));
 float froth=smoothstep(.25,.76,foam+.47*a.z+.62*b.z+.4*c.z);
 col=mix(col,vec3(.86,.93,.92),min(1.,foam*1.55)*(.28+.7*froth));
 #ifdef NIGHT
 col=mix(col,vec3(.52,.63,.71),foam*.53);
 color=vec4(mix(col,haze,veil(P-eye,r,.002)),1.);
 #else
 color=vec4(mix(col,haze,veil(P-eye,r,.00285)),1.);
 #endif
}""")
x=np.arange(-133,134);x=x*.29+np.sign(x)*np.maximum(abs(x)-88,0)**3*.023
grid=np.stack(np.meshgrid(x,x),-1).astype('f')
n=len(x);a=np.arange(n*n).reshape(n,n)[:-1,:-1]
idx=np.stack([a,a+1,a+n,a+n,a+1,a+n+1],-1).astype('i')
water=C.vertex_array(sea,[(C.buffer(grid),'2f','grid')],C.buffer(idx))
sea['sources'].write(breaks[:,[0,2]].astype('f').tobytes())
sea['mirror']=3;sea['ripples']=4;sea['viewport']=(w,h)
for prog in [sea,sky,land]:prog['clouds']=2
if night:land['ranges']=5
boat=pg("""uniform mat4 vp;uniform mat3 rot;uniform vec3 org;
in vec3 xyz,n,c;in vec2 uv;out vec2 tex;out vec3 P,N,B;
void main(){P=org+rot*xyz;tex=uv;N=rot*n;B=c;gl_Position=vp*vec4(P,1);}""","""
uniform sampler2D skin;uniform int kind;uniform vec3 eye;
in vec2 tex;in vec3 P,N,B;out vec4 color;
void main(){
#ifdef NIGHT
 if(kind==2){color=vec4(texture(skin,tex).rgb*vec3(.76,.89,.82),1.);return;}
#else
 if(kind==2){color=vec4(texture(skin,tex).rgb,1);return;}
 #endif
 vec3 a=texture(skin,tex).rgb*B;
 vec3 n=normalize(N);
 float key=max(0.,dot(n,normalize(vec3(.5,.9,-.3))));
 vec3 v=normalize(eye-P);
 float rim=pow(1.-abs(dot(n,v)),4.);
 vec3 b=a*(vec3(.47,.54,.60)+.14*n.y+vec3(.46,.41,.33)*key)+.076*rim;
 #ifdef NIGHT
 float dash=exp(-abs(P.y-eye.y+.62)*2.8)*exp(-length(P-eye)*.37);
 b=b*vec3(.185,.266,.358)+a*vec3(.69,.263,.086)*dash+.055*rim*vec3(.41,.63,.91);
 if(kind==1)color=vec4(.08,.17,.26,.028+.042*rim);
 else color=vec4(b,1.);
 #else
 if(kind==1)color=vec4(.18,.32,.38,.035+.04*rim);
 else color=vec4(b,1.);
 #endif
}""")
models=[];groups={}
for name,g in json.load(open(root/'hull.json')).items():
    for paint,vs in g['faces'].items():
        k="Helm" if paint=="Helm" else g["maps"][paint]
        c=rgb(paint) if len(paint)==6 else np.ones(3)
        groups.setdefault(k,[]).append(np.column_stack([np.array(vs)[:,[0,2,1]],np.array(g['normals'][paint])[:,[0,2,1]],np.tile(c,(len(vs),1)),g['uv'][paint]]))
for k,arr in sorted(groups.items(),key=lambda x:x[0]==''):
    if k=='Helm':
        helm=tex=C.texture((896,384),4)
    else:
        tex=texture(Image.open('Assets/Minnow/Art/Marks.png' if k=='Marks' else root/('hull.json-'+k+'-Colour.tga')) if k else Image.new('RGB',(2,2),'white'))
    models.append((tex,raw(boat,np.vstack(arr),'3f 3f 3f 2f','xyz','n','c','uv'),2 if k=='Helm' else 1 if not k else 0))
spray=pg("""in vec3 pos;in float scale;uniform mat4 vp;uniform float height,bank;out float alpha;
void main(){gl_Position=vp*vec4(pos,1);alpha=exp(-max(gl_Position.w,0.)*bank/37.);gl_PointSize=clamp(height*scale/gl_Position.w,1.,22.);}""","""
in float alpha;out vec4 color;
void main(){float r=length(2.*gl_PointCoord-1.);color=vec4(.97,1.,1.,.81*alpha*(1.-smoothstep(.0,1.,r)));}""")
def mist(t,shoal,org):
    b=np.arange(12)[:,None];j=np.arange(64)[None,:]
    tm=(t+17+b*.77+.22*np.sin(j*8.7))%(4.35+.6*np.cos(b*3))
    speed=5.6+3.3*np.sin(j*11.7+b)
    age=tm*4.905/speed
    sz=(.28+.32*(1+np.cos(2.37*j)))*(1-age*.8)
    u=np.radians(j*137.5)
    cloud=np.stack([breaks[:,0,None]+np.sin(u)*(1.5+tm*2.5)-tm*1.6,.26+tm*(speed-4.905*tm),breaks[:,2,None]+np.cos(u)*(1.5+tm*2.5),sz],axis=-1)[age<1]
    if shoal[0]>0:
        k=np.arange(160)
        time=(t+k*.413)%.74
        jumps=np.stack([shoal[0]+np.sin(k*19+t*.42)*k*.048,.29+time*(2.9-4.905*time)+np.sin(k*8.6)*.12,shoal[1]+np.cos(k*19+t*.42)*k*.048,.11+.047*np.sin(k)],-1)
        cloud=np.vstack([cloud,jumps])
    return cloud
def dynamics(r):
    t=r[0];pieces=[];shoal=[-200.,-200.]
    for i,(x,z) in enumerate([bank['low'],bank['pair']]):
        y=.19*sin(t*1.7+i)
        pieces+=[box([x,y,z],[1.26,.77,1.26],'FBB434'),box([x,y+2,z],[.16,2+i,.16],'24282A')]
        if i==0:pieces.append(box([x,y+3,z],[.73,.75,.73],'FAB634'))
        else:
            for k in [2.8,4.7]:pieces.append(box([x,y+k,z],[.64,.64,.64],'FAB634',pi/4))
    for i in range(2):
        x,y,z,dx,dy,dz=r[36+i*6:42+i*6]
        if math.hypot(x-r[3],z-r[5])>900:continue
        for col,vs in tender.items():
            pieces.append(faces(np.array(vs)@np.array([[dz,0,-dx],[0,1,0],[dx,0,dz]])+[x,.14*sin(t*1.3+i),z],rgb('AA4932' if i and col=='235979' else col)))
    if not night and r[3]<400:
        gull=aircraft[int(t*12.5)%300,4:,:]
        pieces.append(faces(gull,rgb('DEE3DF')))
    for x,y,z,feed in r[20:36].reshape(-1,4):
        if not feed or math.hypot(x-r[3],z-r[5])>210:continue
        shoal=[x,z]
        for i in range(9):
            a=t*(.59+.022*i)+i*2.4
            c=np.array([x+(5+i*.8)*sin(a),1.23+(3+i*.42)*(.55+.5*cos(2*a)),z+(5+i*.8)*cos(a)])
            along=np.array([cos(a),0,-sin(a)])
            for s in [-1,1]:
                u=s*np.array([sin(a),0,cos(a)])
                elbow=c+.48*u+[0,.18+.19*sin(16*t+i),0]
                tip=c+.94*u+[0,.12+.48*sin(16*t+i-.55),0]-.19*along
                pieces.append(faces([c+.2*along,c-.28*along,elbow+.12*along,c-.28*along,elbow-.13*along,elbow+.12*along,elbow+.12*along,elbow-.13*along,tip],rgb('E9EBE6')))
                pieces.append(faces([elbow-.13*along,tip,tip-.18*along],rgb('253040')))
    return batch(pieces),shoal
def camera(i,yaw,pitch,fov,lean=0,bank=0):
    for p in [land,sky,sea,spray]:
        if 'bank' in p:p['bank']=float(bank)
    r=track[i];rot=r[6:15].reshape(3,3).T;org=r[3:6]
    eye=org+rot@np.array([lean,1.63,2.57])
    a,b=np.radians([yaw,pitch])
    fw=rot@np.array([sin(a)*cos(b),sin(b),cos(a)*cos(b)])
    side=rot@np.array([cos(a),0,-sin(a)])
    up=np.cross(fw,side)
    y=math.tan(math.radians(fov/2));x=y*w/h
    m=np.vstack((side/x,up/y,fw*1.000035,fw))
    vp=np.column_stack((m,-m@eye+[0,0,-.1,0])).T.astype('f').tobytes()
    if night:
        axis=lantern.direction(float(r[0]))
        land['optic']=tuple(axis)
    if night and 'eye' in sky:sky['eye'].value=tuple(eye)
    sky['rays'].write(np.stack([side*x,up*y,fw]).astype('f').tobytes())
    for p in [sky,land,sea]:
        if p!=sky:p['eye']=tuple(eye)
        p['t']=float(r[0])
    for p in [sea,land,boat,spray]:p['vp'].write(vp)
    boat['eye']=tuple(eye);boat['org']=tuple(org);boat['rot'].write(rot.T.astype('f').tobytes())
    sea['course']=float(r[1]);sea['amp']=float(r[2])
    actors,shoal=dynamics(r)
    sea['shoal']=tuple(shoal)
    def drawland(flip):
        land['flip']=flip
        actors.render();teeth.render();islands.render()
        if night:tower.render()
        if org[0]<(1180 if night else 735) or yaw<-90:quay.render()
    mirror.use();mirror.clear(0,0,0,0);C.enable_only(gl.DEPTH_TEST);drawland(-1.)
    reflect.build_mipmaps()
    ms.use();ms.clear();C.enable_only(gl.NOTHING);quad.render()
    C.enable_only(gl.DEPTH_TEST);drawland(1.)
    water.render();actors.release()
    C.enable(gl.BLEND|gl.PROGRAM_POINT_SIZE)
    C.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
    cloud=mist(r[0],shoal,org)
    if len(cloud):
        spray['height']=h*1.8
        drops=raw(spray,cloud,'3f 1f','pos','scale');drops.render(gl.POINTS);drops.release()
    if night:
        lantern.cast(C,vp,eye,r[0],h,raw,pg,axis)
    C.disable(gl.BLEND);helm.write(panel[i//5]);helm.build_mipmaps()
    for tex,mesh,kind in models:
        tex.use(0);boat['kind']=kind
        if kind==1:C.enable(gl.BLEND)
        mesh.render()
    C.copy_framebuffer(out,ms)
    return Image.frombytes('RGB',(w,h),out.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
def test():
    for i,yaw,pitch,fov in [(0,-94,1,65),(9,0,-6,60),(50,29,-5,52),(95,0,-5,56),(129,-19,-3,46),(159,-54,2,40),(177,-91,2,48),(195,21,-3,51),(340,-18,-3,53),(356,-45,-2,46)]:
        tick=time.perf_counter()
        camera(i*25,yaw,pitch,fov).save(root/f'test{i}.jpg',quality=94)
        print(i,round(time.perf_counter()-tick,3),flush=True)
if __name__=='__main__':test()
