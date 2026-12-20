screen="""#version 330
out vec2 uv;
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2-1,0,1);}"""
depth="""#version 330
in vec3 pos;
uniform mat4 light;
void main(){gl_Position=light*vec4(pos,1);}"""
empty="""#version 330
void main(){}"""
base="""#version 330
uniform float time,scale,aspect;
uniform vec3 eye,fw,rt,up,sun;
uniform sampler2D rip;
uniform sampler2DShadow shadow;
uniform mat4 light,mvp;
uniform vec2 center;
uniform float radius;
float noise(vec2 p){return texture(rip,p).r;}
float swell(vec2 p){
 return -.8+.073*sin(1.08*p.x-.67*p.y+time*1.83)+.045*sin(.5*p.x+1.89*p.y+time*2.34)+.085*sin(time*1.32);
}
vec3 fog=vec3(.69,.77,.77);
float shade(vec3 p){
 vec3 v=(light*vec4(p,1)).xyz*.5+.5;
 if(max(abs(v.x-.5),abs(v.y-.5))>.498)return 1.;
 return texture(shadow,v-vec3(0,0,.0014));
}
vec3 atmosphere(vec3 ray){
 float d=max(dot(ray,sun),0.);
 float f=clamp(ray.y*2.3,0.,1.);
 vec3 c=mix(vec3(.94,.83,.67),vec3(.28,.57,.73),sqrt(f));
 vec2 q=ray.xz/(.065+max(.0,ray.y))*.144;
 float a=noise(q*.34-time*.002)+.41*noise(q*1.32+time*.002);
 c=mix(c,vec3(.95,.93,.83),smoothstep(.52,1.05,a)*.81);
 c+=vec3(.9,.62,.33)*(.4*pow(d,12.)+1.2*pow(d,120.));
 return c;
}
"""
sky=base+"""
in vec2 uv;out vec4 color;
void main(){
 vec2 xy=uv*2-1;vec3 ray=normalize(fw+scale*(rt*xy.x*aspect+up*xy.y));
 ray.y+=.018*sin(time*1.41)*ray.x+.011*sin(time*1.66)*ray.z;
 vec3 c=atmosphere(ray);
 float bearing=atan(ray.z,-ray.x);
 float hh=ray.y;
 float distant=.027+.124*texture(rip,vec2(bearing*.32,.6)).g+.053*sin(bearing*5.2);
 float coast=.002+.051*texture(rip,vec2(bearing*.64,.25)).b+.023*sin(6.*bearing+.95);
 float pine=texture(rip,vec2(bearing*3.2,.15)).r;
 float forest=coast+.018*pine+.009*(1.-abs(fract(bearing*161.)-.5)*2.);
 if(hh<distant)c=mix(vec3(.36,.485,.54),fog,smoothstep(-.04,distant,.14-hh)*.76);
 if(hh<forest)c=mix(vec3(.055,.171,.15),fog,.19+pine*.095-.16*hh+.105*smoothstep(.02,.0,hh));
 if(hh>0.&&hh<.004+.004*pine)c=vec3(.31,.354,.345);if(hh<0.)c=mix(vec3(.21,.34,.39),fog,clamp(.71+hh*3.,0.,.71));
 color=vec4(c,1.);
}"""
vs=base+"""
in vec3 pos,norm,tint;
out vec3 p,n,c;
void main(){p=pos;n=norm;c=tint;gl_Position=mvp*vec4(pos,1);}"""
lit=base+"""
in vec3 p,n,c;out vec4 color;
void main(){
 vec3 N=normalize(n);vec3 V=normalize(eye-p);if(dot(N,V)<0.)N=-N;
 vec2 st=p.xz+vec2(.43,1.2)*p.y;
 vec3 tex=texture(rip,st*.95).rgb;
 float grain=noise(st*4.);
 float scuff=tex.x*.53+grain*.47;
 float spec=pow(max(dot(normalize(sun+V),N),0.),43.);
 float occ=shade(p+N*.007);
 float diffuse=max(dot(N,sun),0.);
 float fres=pow(1.-max(dot(N,V),0.),3.);
 vec3 coat=c*(.89+.19*scuff);
 if(c.b>c.r*.95&&c.g<.67)coat=mix(coat,vec3(.48,.21,.09),.58*smoothstep(.715,.87,scuff));
 vec3 hemi=mix(vec3(.53,.54,.53),vec3(.79,.88,.96),N.y*.5+.5);
 vec3 col=coat*hemi+vec3(1,.89,.66)*(.52*diffuse*coat+.42*spec)*(.12+.88*occ);
 col+=fres*vec3(.13,.18,.22)+.062*max(0.,N.y)*vec3(.5,.8,1.);
 col*=.82+.18*smoothstep(0.,.21,p.y+.006);
 if(p.y<0.)col*=.97;
 if(c.g>c.r*1.8&&c.b<c.g*1.1&&p.z<-4.65&&p.x>-2.42&&p.y>.8){
 float rid=.5+.5*sin(342.*p.z+7.*sin(88.*p.y+93.*p.x+min(1.75,time)*11.));
 col*=.68+.52*rid;
 }
 color=vec4(col,1);
}"""
net=base+"""
in vec3 p,n,c;out vec4 color;
void main(){
 vec2 ss=vec2(n.x+n.y,n.x-n.y);
 vec2 dd=max(fwidth(ss),vec2(.0001));
 vec2 r=abs(fract(ss-.5)-.5);
 vec2 line=(1.-smoothstep(vec2(.018),.055+dd*.6,r))*min(vec2(1),.11/dd);
 float a=max(line.x,line.y);
 float k=noise(p.xz+.6*p.y);
 vec3 col=mix(vec3(.012,.086,.091),vec3(.26,.49,.46),k*.58+.22*sin(n.x*1.43));
 if(n.z>1.5)col=vec3(.065,.17,.165)+.085*k;
 float fill=n.z>.5&&n.z<1.5?.58:.082;
 color=vec4(col,max(fill,.91*a));
}"""
sea=base+"""
in vec2 uv;out vec4 color;
void main(){
 vec2 xy=uv*2-1;vec3 ray=normalize(fw+scale*(rt*xy.x*aspect+up*xy.y));
 float vy=ray.y+.018*sin(time*1.41)*ray.x+.011*sin(time*1.66)*ray.z;
 if(vy>=-.003)discard;
 float t=(-.8-eye.y)/vy;
 vec2 q=eye.xz+t*ray.xz;
 float weight=smoothstep(.03,.23,-vy);
 t+=weight*(swell(q)+.8)/vy;
 q=eye.xz+t*ray.xz;
 float dy=swell(q);
 t+=weight*(dy+.8-(eye.y+t*vy+.8))/vy;
 vec3 pt=eye+t*ray;
 vec4 clip=mvp*vec4(pt,1);
 gl_FragDepth=clip.z/clip.w*.5+.5;
 vec2 st=pt.xz;
 vec3 tex=texture(rip,st*.11+vec2(.021,.033)*time).rgb;
 vec3 b=texture(rip,st*vec2(.27,.39)+vec2(-.038,.026)*time+tex.rg*.061).rgb;
 vec2 slope=.37*(tex.rg-.5)+.245*(b.rg-.5)+.09*vec2(cos(1.08*q.x-.67*q.y+time*1.83),cos(.5*q.x+1.89*q.y+time*2.34));
 vec3 N=normalize(vec3(slope.x,1.,slope.y));
 vec3 rr=reflect(ray,N);
 float fs=pow(1.-max(0.,dot(-ray,N)),3.);
 vec3 water=mix(vec3(.025,.20,.256),vec3(.066,.426,.447),tex.g*.88);
 vec3 reflection=mix(vec3(.15,.31,.34),vec3(.77,.87,.94),smoothstep(.02,.42,rr.y));
 vec3 col=mix(water,reflection,.16+.69*fs+.23*max(0.,b.b-.42));
 float gl=pow(max(0.,dot(rr,sun)),170.);
 col+=vec3(1,.89,.64)*1.4*gl;
 float d=length(pt.xz-center);
 float fizz=texture(rip,st*.96+time*vec2(.18,.08)).g;
 float foam=(1.-smoothstep(.0,.35,abs(d-radius-.03)))*.78+(1.-smoothstep(.02,.59,abs(pt.x+2.3)))*.61;
 foam+=step(d,radius)*.43;
 float waves=sin(d*35.-time*8.+tex.g*6.);
 foam+=step(d,radius)*.25*smoothstep(.75,1.,waves);
 col=mix(col,vec3(.88,.97,1.),smoothstep(.59,.81,b.b*.37+tex.b*.4+fizz*.29)*min(foam,1.));
 col*=.83+.17*shade(pt);
 col=mix(col,vec3(.47,.61,.657),smoothstep(16.,170.,t)*.76);
 color=vec4(col,.75+.19*fs-.285*step(d,radius));
}"""
post="""#version 330
in vec2 uv;out vec4 color;
uniform sampler2D frame,ui;
void main(){
 vec3 c=texture(frame,uv).rgb;
 vec4 overlay=texture(ui,vec2(uv.x,1.-uv.y)).bgra;
 float v=dot(uv-.5,uv-.5);
 c*=1.-.47*v;
 c*=.34+.66*smoothstep(0.,.20,uv.y);
 c*=.43+.57*smoothstep(0.,.128,1.-uv.y);
 c=clamp((c-.43)*1.095+.43,0.,1.);
 color=vec4(overlay.rgb+(1.-overlay.a)*c,1.);
}"""
