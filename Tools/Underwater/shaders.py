base="""
#version 330
uniform vec3 eye,fw,rt,up;
uniform float aspect,scale,time;
uniform sampler2D rip;
vec3 sea(vec3 ray){
 float u=smoothstep(-.62,.85,ray.y);
 return mix(vec3(.009,.064,.123),vec3(.059,.49,.536),u*u+.17*u);
}
float wave(vec2 p){
 return texture(rip,p*.13+vec2(.026,-.015)*time).r*.6 + texture(rip,p*.33+vec2(.016,.024)*time).g*.4;
}
float glint(vec3 p){
 vec2 q=(p.xz+p.y*vec2(-.53,.22))*.5;
 float a=wave(q);
 return smoothstep(.72,.99,1.-abs(a-.48)*4.)*.6+.4*a;
}
"""
screen="""#version 330
out vec2 uv;
void main(){
 vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
 uv=p;gl_Position=vec4(2*p-1,0,1);
}"""
water=base+"""
in vec2 uv; out vec4 color;
void main(){
 vec2 p=uv*2.-1.;
 vec3 ray=normalize(fw+scale*(p.x*rt*aspect+p.y*up));
 vec3 c=sea(ray);
 vec3 sun=normalize(vec3(-.25,1.,.45));
 float lum=pow(max(dot(ray,sun),0.),5.);
 float t=-eye.y/max(.0001,ray.y);
 vec2 pt=eye.xz+ray.xz*t;
 float h=wave(pt*vec2(.58,1.2));
 vec2 off=vec2(h,wave(pt+17.))*1.6;
 float sparkle=wave(pt*vec2(.48,1.15)+off);
 float glow=pow(sparkle,3.)*1.8;
 vec3 surf=mix(vec3(.018,.22,.27),vec3(.57,.996,.94),smoothstep(.24,.86,sparkle));
 surf+=vec3(.52,.8,.72)*(glow*lum+smoothstep(.69,.78,sparkle)*.56);
 c=mix(c,surf,exp(-.075*t));
 vec2 screenRay=vec2(p.x-.44*p.y,p.y);
 float shafts=texture(rip,screenRay*vec2(.62,.015)+time*.014).r;
 shafts+=.52*texture(rip,screenRay*vec2(1.32,.02)-time*.009).r;
 c+=vec3(.36,.91,.81)*(.21*lum+.21*pow(shafts,3.)*(.29+uv.y*uv.y));
 color=vec4(c,1);
}
"""
world=base+"""
uniform mat4 mvp;
in vec3 pos,norm,tint;
out vec3 p,n,c;
void main(){
 p=pos;n=norm;c=tint;gl_Position=mvp*vec4(pos,1);
}
"""
lit=base+"""
in vec3 p,n,c; out vec4 color;
void main(){
 vec3 v=eye-p; float d=length(v);v/=d;
 vec3 N=normalize(n);if(dot(N,v)<0.)N=-N;
 vec3 L=normalize(vec3(-.23,1.,.35));
 float spec=pow(max(0.,dot(N,normalize(L+v))),29.);
 float rim=pow(1.-max(dot(N,v),0.),2.);
 float light=glint(p);
 vec3 col=c*(.68+.5*max(0.,dot(N,L))+.47*light)*vec3(.93,.99,1.04);
 col+=vec3(.66,.96,1.)*(.48*spec+.19*rim)*smoothstep(.02,.2,c.g);
 color=vec4(mix(sea(-v),col,exp(-d*.069)),1);
}"""
web=base+"""
in vec3 p,n,c; out vec4 color;
void main(){
 vec3 v=eye-p;float d=length(v);v/=d;
 vec2 s=vec2(n.x+n.y,n.x-n.y);
 vec2 dd=max(fwidth(s),vec2(.001));
 vec2 r=abs(fract(s-.5)-.5);
 vec2 strands=(1.-smoothstep(vec2(.01),.038+dd*.7,r))*min(vec2(1),.075/dd);
 float a=max(strands.x,strands.y);
 float light=glint(p);
 vec3 thread=mix(vec3(.009,.064,.078),vec3(.37,.58,.51),.15+.49*light+.12*sin(n.x*.6));
 float rope=1.-smoothstep(.006,.006+fwidth(n.z),min(n.z,1.-n.z));
 float seam=1.-smoothstep(.058,.058+fwidth(n.x),min(n.x,c.x-n.x));
 vec3 cord=n.z<.5?vec3(.84,.60,.22):vec3(.91,.52,.16);
 rope=max(rope,seam);
 vec3 col=mix(thread*vec3(.87,1.,1.),cord,rope);
 float intensity=exp(-.067*d);
 color=vec4(mix(sea(-v),col,intensity),max(rope,(.125+.87*a)*min(1.,intensity*1.55)));
}"""
dots=base+"""
uniform mat4 mvp;
in vec3 pos;
out float intensity;
void main(){
 vec3 world=eye+mod(pos-eye+10.+vec3(sin(pos.z+time*.74)*.12,time*.097,time*.084),20.)-10.;
 float d=distance(world,eye);
 intensity=.57*smoothstep(.35,1.8,d)*exp(-.19*d);
 gl_Position=mvp*vec4(world,1);gl_PointSize=clamp(11./d,1.3,8.);
}"""
spark="""#version 330
in float intensity;out vec4 color;
void main(){color=vec4(.71,.99,.96,intensity*(1.-smoothstep(.0,.48,distance(gl_PointCoord,vec2(.5)))));}"""
grade="""#version 330
in vec2 uv;
out vec4 color;
uniform sampler2D frame,ui;
void main(){
 vec4 over=texture(ui,vec2(uv.x,1.-uv.y)).bgra;
 vec3 col=texture(frame,uv).rgb;
 vec2 coord=uv-.5;
 float vignette=1.-.88*dot(coord,coord);
 col*=vignette*(.34+.66*smoothstep(0.,.23,uv.y))*(.40+.60*smoothstep(0.,.17,1.-uv.y));
 color=vec4(col*(1.-over.a)+over.rgb,1.);
}"""
